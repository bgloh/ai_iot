"""ble_led.py — Part B-3: LED characteristic 을 Write / Read 한다."""
import argparse
import asyncio

from bleak import BleakClient

from ble_common import UUID_LED, add_target_args, find_device


async def main():
    parser = argparse.ArgumentParser()
    add_target_args(parser)
    args = parser.parse_args()

    device = await find_device(args)
    async with BleakClient(device) as client:
        print("[ble] 연결됨.  명령: on / off / read / q")
        loop = asyncio.get_running_loop()
        while client.is_connected:
            # input() 은 기다리는 동안 프로그램을 멈추므로 별도 스레드에서 실행한다
            cmd = (await loop.run_in_executor(None, input, "> ")).strip().lower()
            if cmd == "q":
                break
            elif cmd in ("on", "off"):
                value = bytes([1 if cmd == "on" else 0])
                await client.write_gatt_char(UUID_LED, value, response=True)
                print(f"[ble] -> LED write {value.hex()}")
            elif cmd == "read":
                value = await client.read_gatt_char(UUID_LED)
                print(f"[ble] <- LED read  {value.hex()}  ({'ON' if value[0] else 'OFF'})")
            else:
                print("on / off / read / q 중에서 입력한다")
    print("[ble] 연결 종료")


asyncio.run(main())
