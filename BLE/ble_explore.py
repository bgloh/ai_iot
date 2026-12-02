"""ble_explore.py — Part B-2: 연결한 뒤 GATT 구조(service / characteristic)를 출력한다."""
import argparse
import asyncio

from bleak import BleakClient

from ble_common import add_target_args, find_device


async def main():
    parser = argparse.ArgumentParser()
    add_target_args(parser)
    args = parser.parse_args()

    device = await find_device(args)
    async with BleakClient(device) as client:
        print("[ble] 연결됨")
        for service in client.services:
            print(f"Service  {service.uuid}  ({service.description})")
            for ch in service.characteristics:
                props = ", ".join(ch.properties)
                print(f"  Characteristic  {ch.uuid}  [{props}]")
                if "read" in ch.properties:
                    try:
                        value = await client.read_gatt_char(ch)
                        print(f"      값 = {value.hex(' ')}  ({len(value)} byte)")
                    except Exception as e:          # 값을 읽을 수 없어도 나머지 목록은 계속 출력한다
                        print(f"      값 읽기 실패: {e}")
    print("[ble] 연결 종료")


asyncio.run(main())
