// imu_serial.ino — Part A: 9축 IMU 값을 USB 시리얼로 확인한다 (BLE 사용 전 센서 점검)
// 보드: Arduino Nano 33 BLE  (FQBN: arduino:mbed_nano:nano33ble)
//
// IMU_REV 를 보드에 맞게 고친다 (보드 뒷면 인쇄 확인)
//   1 : Nano 33 BLE (Rev1)  — LSM9DS1          → 라이브러리 Arduino_LSM9DS1
//   2 : Nano 33 BLE Rev2    — BMI270 + BMM150  → 라이브러리 Arduino_BMI270_BMM150
#define IMU_REV 1

#if IMU_REV == 2
  #include "Arduino_BMI270_BMM150.h"
#else
  #include <Arduino_LSM9DS1.h>
#endif

float ax, ay, az;   // 가속도 [g]
float gx, gy, gz;   // 각속도 [dps = °/s]
float mx, my, mz;   // 지자기 [uT]
unsigned long lastPrint = 0;

void setup() {
  Serial.begin(115200);
  while (!Serial) {}                      // 시리얼 모니터를 열 때까지 기다린다 (READY / ERR 줄을 놓치지 않도록)

  if (!IMU.begin()) {
    Serial.println("ERR IMU begin 실패 - IMU_REV 값과 보드를 확인");
    while (1) {}
  }
  Serial.print("READY IMU_REV=");
  Serial.print(IMU_REV);
  Serial.print(" accel/gyro ");
  Serial.print(IMU.accelerationSampleRate());
  Serial.print(" Hz, mag ");
  Serial.print(IMU.magneticFieldSampleRate());
  Serial.println(" Hz");
}

void loop() {
  // 새 값이 준비된 센서만 읽어 최신값을 갱신한다
  if (IMU.accelerationAvailable())  IMU.readAcceleration(ax, ay, az);
  if (IMU.gyroscopeAvailable())     IMU.readGyroscope(gx, gy, gz);
  if (IMU.magneticFieldAvailable()) IMU.readMagneticField(mx, my, mz);

  if (millis() - lastPrint >= 200) {      // 5 Hz 로 출력
    lastPrint = millis();
    Serial.print("A ");  Serial.print(ax, 2); Serial.print(' ');
    Serial.print(ay, 2); Serial.print(' ');   Serial.print(az, 2);
    Serial.print(" | G "); Serial.print(gx, 1); Serial.print(' ');
    Serial.print(gy, 1); Serial.print(' ');   Serial.print(gz, 1);
    Serial.print(" | M "); Serial.print(mx, 1); Serial.print(' ');
    Serial.print(my, 1); Serial.print(' ');   Serial.println(mz, 1);
  }
}
