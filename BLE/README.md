# 15주차 BLE 통신 Lab.4 — 실습 코드

지능형IoT통신시스템 · Arduino Nano 33 BLE (9축 IMU) + Jetson (Python bleak)

| 파일 | 실행 위치 | Part |
|---|---|---|
| `imu_serial/imu_serial.ino` | Nano 33 BLE | A — 9축 값 시리얼 출력 |
| `ble_led/ble_led.ino` | Nano 33 BLE | B — LED Read/Write |
| `ble_imu/ble_imu.ino` | Nano 33 BLE | C~F — IMU Notify + LED + 전송 주기 |
| `ble_common.py` | Jetson | 공통 (UUID, 장치 찾기, 패킷 해석) |
| `ble_scan.py`, `ble_explore.py`, `ble_led.py` | Jetson | B |
| `imu_receive.py` | Jetson | C |
| `imu_tilt.py` | Jetson | D |
| `imu_webapp.py`, `imu_webapp.html` | Jetson + 브라우저 | E — 9축 자세 시각화 웹앱 (`http://<Jetson IP>:8080`, `--demo`로 보드 없이 확인) |
| `ble_mqtt_bridge.py` | Jetson | F (선택, `paho-mqtt` 필요) |

## 사용 방법 (Jetson)

이 폴더는 원본이다. 직접 고치지 말고 개인 폴더로 복사해 사용한다.

```bash
git -C ~/ai_iot pull                                   # 팀 대표 1회
mkdir -p ~/ble_lab/s1234 && cp -rn ~/ai_iot/BLE/. ~/ble_lab/s1234/     # 각자 (s + 학번 끝 4자리)
cd ~/ble_lab/s1234
diff ~/ai_iot/BLE/ble_imu/ble_imu.ino ble_imu/ble_imu.ino             # 내가 고친 줄 확인
```

스케치 맨 위의 `IMU_REV`(1: Nano 33 BLE, 2: Rev2)와 `DEVICE_NAME`(`N33-` + 학번 끝 4자리)을 고친 뒤 업로드한다.

```bash
pip3 install --user bleak
arduino-cli core install arduino:mbed_nano
arduino-cli lib install ArduinoBLE Arduino_LSM9DS1 Arduino_BMI270_BMM150
arduino-cli compile --fqbn arduino:mbed_nano:nano33ble ble_imu
arduino-cli upload -p /dev/ttyACM0 --fqbn arduino:mbed_nano:nano33ble ble_imu
python3 imu_receive.py --name N33-1234
python3 imu_webapp.py --name N33-1234      # 브라우저: http://<Jetson IP>:8080
```
