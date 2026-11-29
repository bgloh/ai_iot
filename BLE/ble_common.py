"""ble_common.py — 15주차 BLE 실습 공통 부분 (UUID, 장치 찾기, IMU 패킷 해석)"""
import math
import struct

from bleak import BleakScanner

UUID_SERVICE = "15a00000-b1e5-4c0d-8f3a-2026ab1e0000"
UUID_LED = "15a00001-b1e5-4c0d-8f3a-2026ab1e0000"      # Read | Write , 1 byte
UUID_IMU = "15a00002-b1e5-4c0d-8f3a-2026ab1e0000"      # Read | Notify, 20 byte
UUID_PERIOD = "15a00003-b1e5-4c0d-8f3a-2026ab1e0000"   # Read | Write , uint16 [ms]

IMU_FORMAT = "<H9h"   # little-endian: uint16 seq + int16 x 9  = 20 byte


def add_target_args(parser):
    """모든 스크립트가 같은 방법으로 대상 보드를 지정한다."""
    parser.add_argument("--name", help="장치 이름 (예: N33-1234)")
    parser.add_argument("--addr", help="장치 주소 (예: AA:BB:CC:DD:EE:FF)")


async def find_device(args, timeout=10.0):
    """--name 또는 --addr 로 보드를 찾는다. 못 찾으면 프로그램을 끝낸다."""
    if not args.name and not args.addr:
        raise SystemExit("--name N33-<학번 끝 4자리> 또는 --addr <주소> 를 지정해야 한다.")
    target = args.addr or args.name
    print(f"[scan] {target} 찾는 중 (최대 {timeout:.0f}초)")
    if args.addr:
        device = await BleakScanner.find_device_by_address(args.addr, timeout=timeout)
    else:
        device = await BleakScanner.find_device_by_name(args.name, timeout=timeout)
    if device is None:
        raise SystemExit(
            f"[scan] {target} 을(를) 찾지 못했다. 전원, 장치 이름, "
            "다른 사람이 이미 연결 중인지 확인한다."
        )
    print(f"[scan] 발견: {device.name}  {device.address}")
    return device


def decode_imu(data):
    """20 byte 패킷 → (seq, accel[g], gyro[dps], mag[uT])"""
    seq, *v = struct.unpack(IMU_FORMAT, data)
    accel = tuple(x / 1000 for x in v[0:3])
    gyro = tuple(x / 10 for x in v[3:6])
    mag = tuple(x / 10 for x in v[6:9])
    return seq, accel, gyro, mag


def roll_pitch(accel):
    """가속도(중력 방향)로 기울기를 계산한다. 단위: 도(°). 정지 상태에서만 정확하다."""
    ax, ay, az = accel
    roll = math.degrees(math.atan2(ay, az))
    pitch = math.degrees(math.atan2(-ax, math.sqrt(ay * ay + az * az)))
    return roll, pitch
