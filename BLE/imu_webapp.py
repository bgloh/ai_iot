"""imu_webapp.py — Part E: 9축 IMU 로 보드의 자세(orientation)를 추정해 웹 브라우저에 3D 로 보여 준다.

  Nano 33 BLE --(BLE Notify)--> Jetson: 이 프로그램 --(HTTP, Server-Sent Events)--> 브라우저

  python3 imu_webapp.py --name N33-1234            # 브라우저에서 http://<Jetson IP>:8080
  python3 imu_webapp.py --demo                     # 보드 없이 모의 데이터로 화면만 확인
"""
import argparse
import asyncio
import json
import math
import os
import random
import time

from ble_common import UUID_IMU, UUID_LED, UUID_PERIOD, add_target_args, decode_imu, find_device, roll_pitch


def wrap(angle):
    """각도를 -180 ~ +180 도 범위로 맞춘다."""
    return (angle + 180.0) % 360.0 - 180.0


class Attitude:
    """상보 필터(complementary filter)로 roll · pitch · yaw 를 추정한다. 단위: 도(°)."""

    def __init__(self, alpha=0.96, bias_samples=20):
        self.alpha = alpha                  # 자이로를 믿는 비율 (나머지는 가속도)
        self.roll = self.pitch = self.yaw = 0.0
        self.heading = 0.0                  # 지자기로 구한 방위 (참고값)
        self.use_mag = False                # True 이면 yaw 를 지자기 방위 쪽으로 천천히 당긴다
        self.bias = [0.0, 0.0, 0.0]         # 자이로 offset (정지 상태의 평균값)
        self._bias_buf = []
        self._bias_n = bias_samples
        self._mag_min = [1e9] * 3
        self._mag_max = [-1e9] * 3
        self._yaw0 = None                   # 지자기 방위의 기준(0점)
        self.ready = False

    def zero_yaw(self):
        self.yaw = 0.0
        self._yaw0 = self.heading

    def update(self, accel, gyro, mag, dt):
        acc_roll, acc_pitch = roll_pitch(accel)

        # 0) 처음 몇 개는 보드가 정지해 있다고 보고 자이로 offset 을 구한다
        if not self.ready:
            self._bias_buf.append(gyro)
            if len(self._bias_buf) >= self._bias_n:
                self.bias = [sum(g[i] for g in self._bias_buf) / len(self._bias_buf) for i in range(3)]
                self.roll, self.pitch = acc_roll, acc_pitch
                self.ready = True
            return
        gx, gy, gz = (gyro[i] - self.bias[i] for i in range(3))

        # 1) 자이로 적분: 각속도 x 시간 = 각도 변화 (빠른 움직임에 정확, 오래 두면 drift)
        roll_g = self.roll + gx * dt
        pitch_g = self.pitch + gy * dt
        self.yaw = wrap(self.yaw + gz * dt)

        # 2) 가속도 보정: 중력 방향으로 구한 각도 쪽으로 조금씩 당긴다 (느리지만 drift 가 없다)
        #    흔들리는 중(가속도 크기가 1 g 에서 벗어남)에는 가속도를 믿지 않는다
        g_norm = math.sqrt(sum(a * a for a in accel))
        k = (1.0 - self.alpha) if 0.8 < g_norm < 1.2 else 0.0
        self.roll = wrap(roll_g + k * wrap(acc_roll - roll_g))
        self.pitch = pitch_g + k * (acc_pitch - pitch_g)

        # 3) 지자기: 기울기를 보정한 수평 성분으로 방위(heading)를 구한다
        for i in range(3):                  # 지금까지의 최소 · 최대값으로 offset(hard-iron)을 추정
            self._mag_min[i] = min(self._mag_min[i], mag[i])
            self._mag_max[i] = max(self._mag_max[i], mag[i])
        mx, my, mz = (mag[i] - (self._mag_min[i] + self._mag_max[i]) / 2 for i in range(3))
        r, p = math.radians(self.roll), math.radians(self.pitch)
        xh = mx * math.cos(p) + my * math.sin(r) * math.sin(p) + mz * math.cos(r) * math.sin(p)
        yh = my * math.cos(r) - mz * math.sin(r)
        self.heading = math.degrees(math.atan2(-yh, xh))
        if self._yaw0 is None:
            self._yaw0 = self.heading
        if self.use_mag:
            self.yaw = wrap(self.yaw + 0.02 * wrap(wrap(self.heading - self._yaw0) - self.yaw))


class Hub:
    """BLE 수신부와 웹 서버가 함께 쓰는 상태."""

    def __init__(self, name):
        self.name = name
        self.att = Attitude()
        self.clients = set()                # 접속한 브라우저마다 큐 1개
        self.cmd = asyncio.Queue()          # 브라우저 → BLE 로 보낼 명령
        self.period = 0.05
        self.last_seq = None
        self.count = self.lost = 0
        self.t0 = time.monotonic()
        self.led = 0
        self.connected = False

    def on_packet(self, data):
        seq, accel, gyro, mag = decode_imu(data)
        if self.count == 0:
            self.t0 = time.monotonic()      # 수신율은 첫 패킷부터 잰다 (scan · 연결 시간 제외)
        step = 1
        if self.last_seq is not None:
            step = (seq - self.last_seq) % 65536 or 1
            self.lost += step - 1
        self.last_seq = seq
        self.count += 1
        self.att.update(accel, gyro, mag, self.period * step)   # dt = 전송 주기 x 순서 번호 차이
        a = self.att
        msg = json.dumps({
            "name": self.name, "seq": seq, "a": accel, "g": gyro, "m": mag,
            "roll": round(a.roll, 1), "pitch": round(a.pitch, 1), "yaw": round(a.yaw, 1),
            "heading": round(a.heading, 1), "ready": a.ready, "use_mag": a.use_mag,
            "rate": round(self.count / max(time.monotonic() - self.t0, 1e-3), 1),
            "lost": self.lost, "led": self.led, "connected": self.connected,
        })
        for q in list(self.clients):
            if q.qsize() < 5:               # 느린 브라우저에는 오래된 값을 쌓아 두지 않는다
                q.put_nowait(msg)


# ------------------------------------------------------------------ 웹 서버 (표준 라이브러리만 사용)
async def handle_http(hub, html, reader, writer):
    try:
        line = (await reader.readline()).decode(errors="replace")
        while (await reader.readline()) not in (b"\r\n", b"\n", b""):
            pass                            # 나머지 header 는 읽고 버린다
        parts = line.split()
        path = parts[1] if len(parts) >= 2 else "/"

        if path.startswith("/events"):      # Server-Sent Events: 연결을 유지하며 값을 계속 보낸다
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n"
                         b"Cache-Control: no-cache\r\nConnection: keep-alive\r\n\r\n")
            q = asyncio.Queue()
            hub.clients.add(q)
            try:
                while True:
                    writer.write(f"data: {await q.get()}\n\n".encode())
                    await writer.drain()
            finally:
                hub.clients.discard(q)
        elif path.startswith("/cmd"):       # 예: /cmd?led=1 , /cmd?zero=1 , /cmd?mag=1
            query = dict(kv.split("=", 1) for kv in path.partition("?")[2].split("&") if "=" in kv)
            if "zero" in query:
                hub.att.zero_yaw()
            if "mag" in query:
                hub.att.use_mag = query["mag"] == "1"
            if "led" in query:
                hub.cmd.put_nowait(1 if query["led"] == "1" else 0)
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 2\r\n\r\nOK")
        else:
            body = html.encode()
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\n"
                         + f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
        await writer.drain()
    except (ConnectionError, asyncio.CancelledError):
        pass
    finally:
        writer.close()


# ------------------------------------------------------------------ 데이터 공급: BLE 또는 모의
async def run_ble(hub, args):
    from bleak import BleakClient           # BLE 연결에만 쓰므로 여기서 import (ble_common 때문에 --demo 도 bleak 필요)

    device = await find_device(args)
    async with BleakClient(device) as client:
        hub.period = int.from_bytes(await client.read_gatt_char(UUID_PERIOD), "little") / 1000
        hub.connected = True
        await client.start_notify(UUID_IMU, lambda sender, data: hub.on_packet(data))
        print(f"[ble] 연결됨 (전송 주기 {hub.period * 1000:.0f} ms). 처음 1초는 보드를 가만히 둔다")
        while client.is_connected:
            try:
                led = await asyncio.wait_for(hub.cmd.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue
            await client.write_gatt_char(UUID_LED, bytes([led]), response=True)
            hub.led = led
            print(f"[ble] -> LED {'ON' if led else 'OFF'}  (브라우저 요청)")
    hub.connected = False
    print("[ble] 연결이 끊어졌다")


async def run_demo(hub):
    """보드 없이 화면을 확인하기 위한 모의 데이터 (천천히 기울었다 돌아온다)."""
    import struct
    hub.connected = True
    print("[demo] 모의 데이터로 동작한다 (BLE 사용 안 함)")
    seq, t = 0, 0.0
    while True:
        await asyncio.sleep(hub.period)
        t += hub.period
        m = max(t - 1.5, 0.0)                # 처음 1.5초는 정지 (자이로 offset 측정 구간)
        roll, pitch = 35 * math.sin(m * 0.8), 20 * math.sin(m * 0.5)
        r, p = math.radians(roll), math.radians(pitch)
        acc = (-math.sin(p), math.sin(r) * math.cos(p), math.cos(r) * math.cos(p))
        gyr = (35 * 0.8 * math.cos(m * 0.8), 20 * 0.5 * math.cos(m * 0.5), 15.0) if m > 0 else (0.0, 0.0, 0.0)
        v = [x * 1000 + random.gauss(0, 8) for x in acc] + [x * 10 + random.gauss(0, 4) for x in gyr]
        v += [180 + random.gauss(0, 3), -60 + random.gauss(0, 3), -390 + random.gauss(0, 3)]
        hub.on_packet(struct.pack("<H9h", seq & 0xFFFF, *[int(round(x)) for x in v]))
        seq += 1
        while not hub.cmd.empty():
            hub.led = hub.cmd.get_nowait()


async def main():
    parser = argparse.ArgumentParser()
    add_target_args(parser)
    parser.add_argument("--port", type=int, default=8080, help="웹 서버 포트")
    parser.add_argument("--demo", action="store_true", help="보드 없이 모의 데이터로 실행")
    args = parser.parse_args()

    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "imu_webapp.html"), encoding="utf-8") as f:
        html = f.read()
    hub = Hub("DEMO" if args.demo else (args.name or args.addr or "?"))
    server = await asyncio.start_server(lambda r, w: handle_http(hub, html, r, w), "0.0.0.0", args.port)
    print(f"[web] http://<Jetson IP>:{args.port}  (VS Code 원격 접속 중이면 http://localhost:{args.port}).  종료: Ctrl+C")
    async with server:
        await (run_demo(hub) if args.demo else run_ble(hub, args))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[web] 종료")
