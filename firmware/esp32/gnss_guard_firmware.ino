// GNSS GUARD — ESP32 firmware scaffold.
// Protocol: newline-delimited JSON. hub.py is the ONLY serial reader.
// Hardware-specific sections are marked TODO; fill after the BOM answers.

#include <ArduinoJson.h>

// TODO(hw): include GPS library, Wire, LCD library, LED/buzzer definitions
// const int PIN_LED_R = ...; const int PIN_LED_G = ...; const int PIN_LED_Y = ...;
// const int PIN_BUZZER = ...;

unsigned long lastFrameMs = 0;
String lastVerdict = "BOOT";
const long FRAME_INTERVAL_MS = 20; // 50 Hz target

void setup() {
  Serial.begin(115200);
  // TODO(hw): Wire.begin(); GPS.begin(9600 or module baud); LCD.begin(); pins OUTPUT
}

void loop() {
  pollVerdict();
  if (millis() - lastFrameMs >= FRAME_INTERVAL_MS) {
    sendSensorFrame();
    lastFrameMs = millis();
  }
  applyIndicators();
}

void sendSensorFrame() {
  StaticJsonDocument<512> doc;
  // TODO(hw): read real GPS + IMU + barometer; never invent values.
  doc["ts"] = millis() / 1000.0;
  doc["fix"] = 0;                 // set 1 with valid lat/lon
  doc["lat"] = nullptr;           // fill from module
  doc["lon"] = nullptr;
  doc["alt"] = nullptr;
  doc["speed"] = 0.0;
  doc["sats"] = 0;
  // doc["hdop"] = ...; doc["snr"] = array; doc["imu"]={ax,ay,az,gx,gy,gz}; doc["baro"]={pressure_hpa,temp_c};
  serializeJson(doc, Serial);
  Serial.write('\n');
}

void pollVerdict() {
  if (!Serial.available()) return;
  String line = Serial.readStringUntil('\n');
  StaticJsonDocument<256> doc;
  if (deserializeJson(doc, line)) return;
  const char* v = doc["verdict"] | "BOOT";
  lastVerdict = v;
  // LCD update happens in applyIndicators with attack_type/doc["reasons"]
}

void applyIndicators() {
  // TODO(hw): map lastVerdict to LED states and transition-only buzzer chirps;
  // render LCD lines: state word, attack_type, lat/lon, sats. No continuous tone.
}
