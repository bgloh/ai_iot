"""imu_receive.py — Part C: IMU characteristic 의 Notify 를 구독해 9축 값을 출력한다."""
import argparse
import asyncio
import csv
import time

from bleak import BleakClient

from ble_common import UUID_IMU, UUID_PERIOD, add_target_args, decode_imu, find_device


async def main():
    parser = argparse.ArgumentParser()
    add_target_args(parser)
    parser.add_argument("--period", type=int, help="전송 주기 [ms] 를 보드에 Write 한다 (10~1000)")
    parser.add_argument("--time", type=float, default=10.0, help="수신 시간 [초]")
    parser.add_argument("--csv", help="받은 값을 저장할 CSV 파일 이름")
    args = parser.parse_args()

    stat = {"count": 0, "lost": 0, "last_seq": None, "t0": None, "t_last": None, "shown": 0.0}
    rows = []

    def on_notify(sender, data):
        """Notify 가 도착할 때마다 bleak 이 호출한다."""
        now = time.monotonic()
        seq, accel, gyro, mag = decode_imu(data)
        if stat["last_seq"] is not None:
            stat["lost"] += (seq - stat["last_seq"] - 1) % 65536     # 빠진 순서 번호 개수
        else:
            stat["t0"] = now
        stat["last_seq"] = seq
        stat["t_last"] = now
        stat["count"] += 1
        rows.append((f"{now - stat['t0']:.3f}", seq, *accel, *gyro, *mag))
        if now - stat["shown"] >= 0.5:                               # 화면에는 0.5초마다 한 줄
            stat["shown"] = now
            print(
                f"seq {seq:5d} | A {accel[0]:+.2f} {accel[1]:+.2f} {accel[2]:+.2f} g"
                f" | G {gyro[0]:+7.1f} {gyro[1]:+7.1f} {gyro[2]:+7.1f} dps"
                f" | M {mag[0]:+6.1f} {mag[1]:+6.1f} {mag[2]:+6.1f} uT"
            )

    device = await find_device(args)
    async with BleakClient(device) as client:
        print("[ble] 연결됨")
        if args.period is not None:
            await client.write_gatt_char(UUID_PERIOD, args.period.to_bytes(2, "little"), response=True)
        period = int.from_bytes(await client.read_gatt_char(UUID_PERIOD), "little")
        print(f"[ble] 전송 주기 = {period} ms (요청 {1000 / period:.1f} Hz)")

        await client.start_notify(UUID_IMU, on_notify)               # CCCD 에 0x0001 을 쓴다
        print(f"[ble] Notify 구독 시작 — {args.time:.0f}초 동안 수신")
        await asyncio.sleep(args.time)
        await client.stop_notify(UUID_IMU)

    n = stat["count"]
    if n >= 2:
        elapsed = stat["t_last"] - stat["t0"]
        print(f"[결과] 수신 {n}개, 손실 {stat['lost']}개, 평균 수신율 {(n - 1) / elapsed:.1f} Hz")
    else:
        print("[결과] 수신한 패킷이 없다")
    if args.csv:
        with open(args.csv, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["t", "seq", "ax", "ay", "az", "gx", "gy", "gz", "mx", "my", "mz"])
            w.writerows(rows)
        print(f"[결과] {args.csv} 저장 ({len(rows)}행)")


asyncio.run(main())
