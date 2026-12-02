// ble_led.ino — Part B: BLE 주변장치(Peripheral). central 이 LED 를 Read/Write 한다
// 보드: Arduino Nano 33 BLE  (FQBN: arduino:mbed_nano:nano33ble)
#include <ArduinoBLE.h>

// ★ 자기 학번 끝 4자리로 고친다 (8글자 이내). 강의실에 보드가 여러 대이므로 이름이 겹치면 안 된다
#define DEVICE_NAME "N33-0000"

// 사용자 정의 128-bit UUID (끝자리만 다르다: 0000 = service, 0001 = LED)
#define UUID_SERVICE "15a00000-b1e5-4c0d-8f3a-2026ab1e0000"
#define UUID_LED     "15a00001-b1e5-4c0d-8f3a-2026ab1e0000"

BLEService labService(UUID_SERVICE);
BLEByteCharacteristic ledChar(UUID_LED, BLERead | BLEWrite);   // 1 byte: 0 = OFF, 1 = ON

void onConnect(BLEDevice central) {
  Serial.print("CONNECT ");
  Serial.println(central.address());
  digitalWrite(LEDB, LOW);                 // RGB LED 는 LOW 일 때 켜진다 (파랑 = 연결됨)
}

void onDisconnect(BLEDevice central) {
  Serial.print("DISCONNECT ");
  Serial.println(central.address());
  digitalWrite(LEDB, HIGH);
}

void onLedWritten(BLEDevice central, BLECharacteristic characteristic) {
  byte v = ledChar.value();
  digitalWrite(LED_BUILTIN, v ? HIGH : LOW);   // 주황색 내장 LED
  Serial.print("LED ");
  Serial.println(v ? "ON" : "OFF");
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_BUILTIN, OUTPUT);
  pinMode(LEDB, OUTPUT);
  digitalWrite(LEDB, HIGH);

  if (!BLE.begin()) {
    while (1) {                            // BLE 시작 실패: 내장 LED 를 빠르게 깜빡인다
      digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN));
      delay(100);
    }
  }

  BLE.setLocalName(DEVICE_NAME);           // scan 결과에 보이는 이름
  BLE.setDeviceName(DEVICE_NAME);          // 연결 후 GAP 서비스에서 읽히는 이름
  BLE.setAdvertisedService(labService);    // advertising 패킷에 service UUID 를 싣는다

  labService.addCharacteristic(ledChar);
  BLE.addService(labService);
  ledChar.writeValue(0);                   // 초깃값

  BLE.setEventHandler(BLEConnected, onConnect);
  BLE.setEventHandler(BLEDisconnected, onDisconnect);
  ledChar.setEventHandler(BLEWritten, onLedWritten);

  BLE.advertise();                         // advertising 시작
  Serial.print("READY ");
  Serial.print(DEVICE_NAME);
  Serial.print(" addr=");
  Serial.println(BLE.address());
}

void loop() {
  BLE.poll();                              // BLE 이벤트 처리 (handler 가 여기서 호출된다)
}
