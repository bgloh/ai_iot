"""imu_tilt.py — Part D: 기울기(roll/pitch)를 계산하고, 기준을 넘으면 보드의 LED 를 켠다.

센서 값 수신(Notify) → Jetson 에서 판단 → 제어 명령 전송(Write) 의 폐루프 구성.
"""
import argparse
import asyncio

from bleak import BleakClient

from ble_common import UUID_IMU, UUID_LED, add_target_args, decode_imu, find_device, roll_pitch


def bar(angle, width=20):
    """-90° ~ +90° 를 막대 위의 위치로 표시한다."""
    pos = int(round((max(-90, min(90, angle)) + 90) / 180 * width))
    return "[" + "".join("|" if i == pos else ("+" if i == width // 2 else "-") for i in range(width + 1)) + "]"


async def main():
    parser = argparse.ArgumentParser()
    add_target_args(parser)
    parser.add_argument("--on", type=float, default=30.0, help="LED 를 켜는 기울기 [°]")
    parser.add_argument("--off", type=float, default=20.0, help="LED 를 끄는 기울기 [°]")
    parser.add_argument("--time", type=float, default=30.0, help="실행 시간 [초]")
    args = parser.parse_args()
    if args.off >= args.on:
        raise SystemExit("--off 는 --on 보다 작아야 한다 (hysteresis).")

    queue = asyncio.Queue()

    def on_notify(sender, data):
        queue.put_nowait(data)          # callback 안에서는 큐에 넣기만 한다

    device = await find_device(args)
    async with BleakClient(device) as client:
        await client.start_notify(UUID_IMU, on_notify)
        print(f"[ble] 연결됨. 보드를 기울여 본다 (켜짐 > {args.on:.0f}°, 꺼짐 < {args.off:.0f}°)")

        led_on = False
        count = 0
        loop = asyncio.get_running_loop()
        t_end = loop.time() + args.time
        while loop.time() < t_end and client.is_connected:
            try:
                data = await asyncio.wait_for(queue.get(), timeout=2.0)
            except asyncio.TimeoutError:
                print("[ble] 2초 동안 수신이 없다")
                continue
            _, accel, _, _ = decode_imu(data)
            roll, pitch = roll_pitch(accel)
            tilt = max(abs(roll), abs(pitch))

            # hysteresis: 켜는 기준과 끄는 기준을 다르게 두어 경계에서 깜빡이지 않게 한다
            want = led_on
            if not led_on and tilt > args.on:
                want = True
            elif led_on and tilt < args.off:
                want = False
            if want != led_on:
                led_on = want
                await client.write_gatt_char(UUID_LED, bytes([1 if led_on else 0]), response=True)
                print(f"[ble] -> LED {'ON ' if led_on else 'OFF'} (tilt {tilt:.0f}°)")

            count += 1
            if count % 5 == 0:          # 5개마다 한 줄 출력
                print(f"roll {roll:+6.1f}° {bar(roll)}  pitch {pitch:+6.1f}° {bar(pitch)}  LED {'ON' if led_on else 'off'}")

        if client.is_connected:
            await client.stop_notify(UUID_IMU)
            await client.write_gatt_char(UUID_LED, b"\x00", response=True)   # 끝낼 때 LED 를 끈다
    print("[ble] 연결 종료")


asyncio.run(main())
