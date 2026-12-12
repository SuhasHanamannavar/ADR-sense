/*
 * ADR Sense — ESP32 real-sensor firmware
 * Hardware profile (verified from connected setup):
 *   - I2C (SDA=GPIO21, SCL=GPIO22): MPU-6050 IMU (0x68/0x69), BMP280 Barometer (0x76/0x77)
 *   - UART2 (RX=GPIO16, TX=GPIO17, 9600 baud): GNSS module (TinyGPSPlus)
 *   - USB Serial (115200 baud): newline-delimited JSON frames -> hub.py, verdict JSON <- hub.py
 *
 * Strictly zero fabricated data:
 *   - Missing/disconnected I2C sensors omit "imu" / "baro" fields.
 *   - Missing GNSS fix emits fix=0 with lat=null, lon=null, alt=null, speed=null.
 */

#include <Wire.h>
#include <Adafruit_BMP280.h>
#include <TinyGPSPlus.h>
#include <math.h>
#include <stdarg.h>
#include <string.h>

// ---- Hardware pin configuration ----
static const uint8_t PIN_SDA = 21;
static const uint8_t PIN_SCL = 22;
static const uint8_t PIN_GPS_RX = 16;
static const uint8_t PIN_GPS_TX = 17;
static const uint32_t GPS_BAUD = 9600;
static const uint32_t USB_BAUD = 115200;

// Onboard ESP32 DevKit LED (GPIO2). Set external indicator GPIOs >= 0 if wired.
static const int PIN_LED_BUILTIN = 2;
static const int PIN_LED_G = -1;
static const int PIN_LED_Y = -1;
static const int PIN_LED_R = -1;
static const int PIN_BUZZER = -1;

// ---- Timing ----
static const uint32_t FRAME_INTERVAL_MS = 100;  // 10 Hz
static const uint32_t I2C_RETRY_MS = 5000;
static const uint32_t GPS_MAX_AGE_MS = 3000;

Adafruit_BMP280 bmp(&Wire);
TinyGPSPlus gps;

uint8_t mpuAddr = 0;
bool okBmp = false;
uint32_t lastFrameMs = 0;
uint32_t lastI2cRetryMs = 0;

// ---- Verdict & indicator state ----
enum VerdictState { V_BOOT, V_PROCEED, V_NOT_TRUSTED, V_WARNING };
VerdictState currentVerdict = V_BOOT;
VerdictState prevVerdict = V_BOOT;
char rxBuf[384];
size_t rxLen = 0;

// Non-blocking buzzer chirp pattern state
uint8_t chirpsRemaining = 0;
bool buzzerOn = false;
uint32_t buzzerStepMs = 0;

// ---- I2C helpers ----
bool i2cPresent(uint8_t addr) {
  Wire.beginTransmission(addr);
  return Wire.endTransmission() == 0;
}

bool readRegs(uint8_t addr, uint8_t reg, uint8_t *buf, uint8_t n) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((int)addr, (int)n) != n) return false;
  for (uint8_t i = 0; i < n; i++) buf[i] = Wire.read();
  return true;
}

bool startMpu() {
  uint8_t addr = i2cPresent(0x68) ? 0x68 : (i2cPresent(0x69) ? 0x69 : 0);
  if (!addr) return false;
  Wire.beginTransmission(addr);
  Wire.write(0x6B);  // PWR_MGMT_1
  Wire.write(0x00);  // wake up
  if (Wire.endTransmission() != 0) return false;
  delay(50);
  mpuAddr = addr;
  return true;
}

bool startBmp() {
  const uint8_t addrs[2] = {0x76, 0x77};
  for (uint8_t i = 0; i < 2; i++) {
    uint8_t a = addrs[i];
    if (!i2cPresent(a)) continue;
    uint8_t id = 0;
    if (!readRegs(a, 0xD0, &id, 1) || id == 0) continue;
    if (bmp.begin(a, id)) {
      bmp.setSampling(Adafruit_BMP280::MODE_NORMAL,
                      Adafruit_BMP280::SAMPLING_X2,
                      Adafruit_BMP280::SAMPLING_X16,
                      Adafruit_BMP280::FILTER_X16,
                      Adafruit_BMP280::STANDBY_MS_63);
      return true;
    }
  }
  return false;
}

// ---- Indicator helpers ----
void writePin(int pin, uint8_t level) {
  if (pin >= 0) digitalWrite(pin, level);
}

void triggerChirps(uint8_t count) {
  if (PIN_BUZZER < 0 || count == 0) return;
  chirpsRemaining = count;
  buzzerOn = true;
  buzzerStepMs = millis();
  digitalWrite(PIN_BUZZER, HIGH);
}

void parseVerdictLine(const char *line) {
  const char *p = strstr(line, "\"verdict\"");
  if (!p) return;
  p = strchr(p, ':');
  if (!p) return;
  VerdictState next = currentVerdict;
  if (strstr(p, "\"PROCEED\"") || strstr(p, "\"TRUSTED\"")) next = V_PROCEED;
  else if (strstr(p, "\"NOT TRUSTED\"") || strstr(p, "\"SUSPECT\"")) next = V_NOT_TRUSTED;
  else if (strstr(p, "\"WARNING\"") || strstr(p, "\"REJECTED\"")) next = V_WARNING;
  if (next != currentVerdict) {
    prevVerdict = currentVerdict;
    currentVerdict = next;
    if (next == V_NOT_TRUSTED) triggerChirps(1);
    else if (next == V_WARNING) triggerChirps(2);
  }
}

void pollVerdict() {
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      rxBuf[rxLen] = '\0';
      if (rxLen > 0) parseVerdictLine(rxBuf);
      rxLen = 0;
    } else if (rxLen < sizeof(rxBuf) - 1) {
      rxBuf[rxLen++] = c;
    } else {
      rxLen = 0;  // overflow guard
    }
  }
}

void applyIndicators() {
  uint32_t now = millis();
  if (PIN_BUZZER >= 0 && chirpsRemaining > 0) {
    if (buzzerOn && now - buzzerStepMs >= 90) {
      digitalWrite(PIN_BUZZER, LOW);
      buzzerOn = false;
      buzzerStepMs = now;
      chirpsRemaining--;
    } else if (!buzzerOn && chirpsRemaining > 0 && now - buzzerStepMs >= 90) {
      digitalWrite(PIN_BUZZER, HIGH);
      buzzerOn = true;
      buzzerStepMs = now;
    }
  }

  bool blinkFast = ((now / 150) % 2) == 0;
  bool blinkSlow = ((now / 450) % 2) == 0;

  switch (currentVerdict) {
    case V_PROCEED:
      writePin(PIN_LED_G, HIGH);
      writePin(PIN_LED_Y, LOW);
      writePin(PIN_LED_R, LOW);
      writePin(PIN_LED_BUILTIN, HIGH);
      break;
    case V_NOT_TRUSTED:
      writePin(PIN_LED_G, LOW);
      writePin(PIN_LED_Y, HIGH);
      writePin(PIN_LED_R, LOW);
      writePin(PIN_LED_BUILTIN, blinkFast ? HIGH : LOW);
      break;
    case V_WARNING:
      writePin(PIN_LED_G, LOW);
      writePin(PIN_LED_Y, LOW);
      writePin(PIN_LED_R, blinkSlow ? HIGH : LOW);
      writePin(PIN_LED_BUILTIN, blinkSlow ? HIGH : LOW);
      break;
    default:
      writePin(PIN_LED_G, LOW);
      writePin(PIN_LED_Y, LOW);
      writePin(PIN_LED_R, LOW);
      writePin(PIN_LED_BUILTIN, LOW);
      break;
  }
}

void sendSensorFrame() {
  // Read MPU-6050 if present
  bool haveImu = false;
  float ax_ms2 = 0, ay_ms2 = 0, az_ms2 = 0;
  float gx_rads = 0, gy_rads = 0, gz_rads = 0;
  if (mpuAddr) {
    uint8_t b[14];
    if (readRegs(mpuAddr, 0x3B, b, 14)) {
      int16_t rawAx = (int16_t)((b[0] << 8) | b[1]);
      int16_t rawAy = (int16_t)((b[2] << 8) | b[3]);
      int16_t rawAz = (int16_t)((b[4] << 8) | b[5]);
      int16_t rawGx = (int16_t)((b[8] << 8) | b[9]);
      int16_t rawGy = (int16_t)((b[10] << 8) | b[11]);
      int16_t rawGz = (int16_t)((b[12] << 8) | b[13]);
      const float ACCEL_SCALE = 9.80665f / 16384.0f;
      const float GYRO_RAD_SCALE = (3.14159265f / 180.0f) / 131.0f;
      ax_ms2 = rawAx * ACCEL_SCALE;
      ay_ms2 = rawAy * ACCEL_SCALE;
      az_ms2 = rawAz * ACCEL_SCALE;
      gx_rads = rawGx * GYRO_RAD_SCALE;
      gy_rads = rawGy * GYRO_RAD_SCALE;
      gz_rads = rawGz * GYRO_RAD_SCALE;
      haveImu = true;
    } else {
      mpuAddr = 0;
    }
  }

  // Read BMP280 if present
  bool haveBaro = false;
  float pressureHpa = 0, tempC = 0;
  if (okBmp) {
    float p = bmp.readPressure() / 100.0f;
    float t = bmp.readTemperature();
    if (!isnan(p) && !isnan(t) && p > 100.0f && p < 1200.0f) {
      pressureHpa = p;
      tempC = t;
      haveBaro = true;
    } else {
      okBmp = false;
    }
  }

  // Read live GNSS state from TinyGPSPlus (never fabricate coordinates)
  bool hasFix = gps.location.isValid() && gps.location.age() < GPS_MAX_AGE_MS;
  uint32_t sats = gps.satellites.isValid() ? gps.satellites.value() : 0;

  char out[512];
  int pos = snprintf(out, sizeof(out), "{\"ts\":%.3f,\"fix\":%d", millis() / 1000.0, hasFix ? 1 : 0);
  auto appendf = [&](const char *fmt, ...) {
    if (pos < 0 || pos >= (int)sizeof(out)) return;
    va_list args;
    va_start(args, fmt);
    int n = vsnprintf(out + pos, sizeof(out) - pos, fmt, args);
    va_end(args);
    if (n > 0) pos += n;
  };

  if (hasFix) {
    appendf(",\"lat\":%.7f,\"lon\":%.7f", gps.location.lat(), gps.location.lng());
    if (gps.altitude.isValid() && gps.altitude.age() < GPS_MAX_AGE_MS) {
      appendf(",\"alt\":%.2f", gps.altitude.meters());
    } else {
      appendf(",\"alt\":null");
    }
    if (gps.speed.isValid() && gps.speed.age() < GPS_MAX_AGE_MS) {
      appendf(",\"speed\":%.3f", gps.speed.mps());
    } else {
      appendf(",\"speed\":null");
    }
  } else {
    appendf(",\"lat\":null,\"lon\":null,\"alt\":null,\"speed\":null");
  }

  appendf(",\"sats\":%lu", (unsigned long)sats);
  if (gps.hdop.isValid() && gps.hdop.age() < GPS_MAX_AGE_MS) {
    appendf(",\"hdop\":%.2f", gps.hdop.hdop());
  }

  if (haveImu) {
    appendf(",\"imu\":{\"ax\":%.3f,\"ay\":%.3f,\"az\":%.3f,\"gx\":%.4f,\"gy\":%.4f,\"gz\":%.4f}",
            ax_ms2, ay_ms2, az_ms2, gx_rads, gy_rads, gz_rads);
  }

  if (haveBaro) {
    appendf(",\"baro\":{\"pressure_hpa\":%.2f,\"temp_c\":%.2f}", pressureHpa, tempC);
  }

  appendf("}\n");
  if (pos < (int)sizeof(out)) Serial.print(out);
}

void setup() {
  Serial.begin(USB_BAUD);
  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(100000);
  Serial2.begin(GPS_BAUD, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);

  if (PIN_LED_BUILTIN >= 0) pinMode(PIN_LED_BUILTIN, OUTPUT);
  if (PIN_LED_G >= 0) pinMode(PIN_LED_G, OUTPUT);
  if (PIN_LED_Y >= 0) pinMode(PIN_LED_Y, OUTPUT);
  if (PIN_LED_R >= 0) pinMode(PIN_LED_R, OUTPUT);
  if (PIN_BUZZER >= 0) pinMode(PIN_BUZZER, OUTPUT);

  startMpu();
  okBmp = startBmp();
}

void loop() {
  while (Serial2.available()) {
    gps.encode(Serial2.read());
  }

  pollVerdict();

  uint32_t now = millis();
  if ((!mpuAddr || !okBmp) && now - lastI2cRetryMs >= I2C_RETRY_MS) {
    lastI2cRetryMs = now;
    if (!mpuAddr) startMpu();
    if (!okBmp) okBmp = startBmp();
  }

  if (now - lastFrameMs >= FRAME_INTERVAL_MS) {
    lastFrameMs = now;
    sendSensorFrame();
  }

  applyIndicators();
}
