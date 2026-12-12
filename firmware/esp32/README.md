# ESP32 firmware — integration scaffold

The sketch speaks the JSON line protocol in `docs/serial-protocol.md`:

- **To hub:** one JSON frame per line at up to 50 Hz (`fix, lat, lon, alt, speed, sats, hdop, snr?, imu{}, baro{}`).
- **From hub:** one verdict line per frame (`verdict, attack_type, nis, cusum, dh, dr_timer, sigma, reasons`).

## Hardware questions before wiring (missing in the brief — answer these)

1. ESP32 board variant and USB-serial path; target baud (default 115200).
2. GPS module: UBX NEO-M8N / NMEA module; does it expose SNR per satellite?
3. IMU: model, I2C address, axes orientation; gyro range.
4. Barometer: BMP280 / BME280 / LPS22; sea-level pressure calibration reference.
5. LCD: SSD1306 128x64 I2C? ST7789? Text or graphics library chosen.
6. LED (single RGB or three discrete) and buzzer (passive/active) GPIO numbers.

## Behavior contract

| Verdict | LED | Buzzer | LCD |
|---|---|---|---|
| PROCEED | green solid | silent | state, coordinates, sats |
| NOT TRUSTED | yellow solid | one chirp on transition | state + top reason |
| WARNING | red slow blink | two chirps on transition (never continuous tone) | state + attack_type |

## Build

Use Arduino IDE or PlatformIO. Install `ArduinoJson`, the GPS parser library
for the actual module, the LCD library, and wire I2C/ UART according to the
answers above. `gnss_guard_firmware/gnss_guard_firmware.ino` contains the implemented protocol shell
for MPU-6050 (I2C SDA=21, SCL=22), BMP280 (I2C), and TinyGPSPlus GNSS (UART2 RX=16, TX=17, 9600 baud).
