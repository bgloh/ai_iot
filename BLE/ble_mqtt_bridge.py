"""ble_mqtt_bridge.py — Part F(선택): BLE 로 받은 IMU 값을 MQTT 로 발행하고, MQTT 명령으로 LED 를 제어한다.

  발행  aiot-hs/<ID>/imu        {"roll": .., "pitch": .., "a": [..], "g": [..], "m": [..]}   (1초에 2번)
  발행  aiot-hs/<ID>/status     online / offline (retain, LWT)
  구독  aiot-hs/<ID>/led/set    ON / OFF  → BLE Write
"""
import argparse
import asyncio
import json

import paho.mqtt.client as mqtt
from bleak import BleakClient

from ble_common import UUID_IMU, UUID_LED, add_target_args, decode_imu, find_device, roll_pitch


async def main():
    parser = argparse.ArgumentParser()
    add_target_args(parser)
    parser.add_argument("--id", required=True, help="학번 (topic 에 사용)")
    parser.add_argument("--broker", default="broker.hivemq.com")
    args = parser.parse_args()

    base = f"aiot-hs/{args.id}"
    loop = asyncio.get_running_loop()
    led_queue = asyncio.Queue()
    latest = {}

    # ---- MQTT (별도 스레드에서 동작한다) ----
    def on_connect(client, userdata, flags, reason_code, properties):
        print(f"[mqtt] {args.broker} 연결: {reason_code}")
        client.subscribe(f"{base}/led/set", qos=1)
        client.publish(f"{base}/status", "online", qos=1, retain=True)

    def on_message(client, userdata, msg):
        text = msg.payload.decode(errors="replace").strip().upper()
        print(f"[mqtt] <- {msg.topic}: {text}")
        if text in ("ON", "OFF"):
            # MQTT 스레드 → asyncio 루프로 안전하게 넘긴다
            loop.call_soon_threadsafe(led_queue.put_nowait, text == "ON")

    mq = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    mq.on_connect = on_connect
    mq.on_message = on_message
    mq.will_set(f"{base}/status", "offline", qos=1, retain=True)
    mq.connect(args.broker, 1883, keepalive=30)
    mq.loop_start()

    # ---- BLE ----
    def on_notify(sender, data):
        latest["data"] = bytes(data)        # 최신 패킷만 보관한다

    device = await find_device(args)
    try:
        async with BleakClient(device) as client:
            await client.start_notify(UUID_IMU, on_notify)
            print(f"[ble] 연결됨. 앱에서 '{base}/#' 를 구독한다. 종료: Ctrl+C")
            while client.is_connected:
                try:
                    on = await asyncio.wait_for(led_queue.get(), timeout=0.5)
                    await client.write_gatt_char(UUID_LED, bytes([1 if on else 0]), response=True)
                    print(f"[ble] -> LED {'ON' if on else 'OFF'}")
                except asyncio.TimeoutError:
                    pass
                if "data" in latest:
                    _, accel, gyro, mag = decode_imu(latest.pop("data"))
                    roll, pitch = roll_pitch(accel)
                    payload = {"roll": round(roll, 1), "pitch": round(pitch, 1), "a": accel, "g": gyro, "m": mag}
                    mq.publish(f"{base}/imu", json.dumps(payload), qos=0)
    finally:
        info = mq.publish(f"{base}/status", "offline", qos=1, retain=True)
        info.wait_for_publish(timeout=3)
        mq.loop_stop()
        mq.disconnect()
        print("[mqtt] 종료")


try:
    asyncio.run(main())
except KeyboardInterrupt:
    pass
