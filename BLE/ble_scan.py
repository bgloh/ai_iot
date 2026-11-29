"""ble_scan.py — Part B-1: 주변의 BLE advertising 을 수신해 목록으로 보여 준다."""
import argparse
import asyncio

from bleak import BleakScanner

from ble_common import UUID_SERVICE


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--time", type=float, default=5.0, help="scan 시간 [초]")
    parser.add_argument("--all", action="store_true", help="실습 보드가 아닌 장치도 모두 표시")
    args = parser.parse_args()

    print(f"[scan] {args.time:.0f}초 동안 scan 한다")
    found = await BleakScanner.discover(timeout=args.time, return_adv=True)

    rows = []
    for device, adv in found.values():
        is_lab = UUID_SERVICE in adv.service_uuids      # 실습용 service UUID 를 광고하는가
        if is_lab or args.all:
            rows.append((adv.rssi, device.address, adv.local_name or "(이름 없음)", is_lab))
    rows.sort(reverse=True)                              # RSSI 가 큰(가까운) 순서

    print(f"{'RSSI':>5}  {'주소':<17}  {'이름':<12}  실습 보드")
    for rssi, addr, name, is_lab in rows:
        print(f"{rssi:>5}  {addr:<17}  {name:<12}  {'O' if is_lab else ''}")
    print(f"[scan] 전체 {len(found)}대 중 {len(rows)}대 표시")


asyncio.run(main())
