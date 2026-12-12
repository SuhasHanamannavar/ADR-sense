# Serial protocol — ESP32 ⇄ hub.py

All lines are UTF-8 JSON, one JSON object per line (newline-delimited), baud `SERIAL_BAUD` (default 115200). hub.py is the sole reader. Missing optional fields mean `unavailable`; they are not zeroes.

## 1. ESP32 → hub: sensor frame (up to 50 Hz)

```json
{
  "ts": 12345.67,
  "fix": 1,
  "lat": 43.2964,
  "lon": 5.3698,
  "alt": 12.4,
  "speed": 0.0,
  "sats": 9,
  "hdop": 1.1,
  "snr": [38, 41, 35, 0, 0, 0, 0, 0, 0],
  "imu": { "ax": 0.01, "ay": -0.02, "az": 9.81,
           "gx": 0.001, "gy": 0.000, "gz": -0.002 },
  "baro": { "pressure_hpa": 1013.2, "temp_c": 21.8 }
}
```

| Field | Type | Meaning / validity |
|---|---|---|
| `ts` | float | milliseconds/seconds monotonic on the ESP32; hub stamps receive time too |
| `fix` | int | 0 = no fix (JAM state, lost lock), 1 = 2D/3D fix |
| `lat`,`lon` | float | WGS-84 degrees; only meaningful when `fix=1` |
| `alt` | float | GPS ellipsoidal/mean altitude, metres |
| `speed` | float | ground speed m/s from receiver |
| `sats` | int | tracked/used satellites |
| `hdop` | float | horizontal dilution; omit when unavailable |
| `snr` | number[] | per-satellite SNR dB; omit the array entirely if the module cannot provide it — do not send zeroes as SNR |
| `imu` | object | accel (m/s²) and gyro (rad/s); omit object if absent |
| `baro` | object | `pressure_hpa`, `temp_c`; omit object if absent |

Replay CSV (REPLAY mode) replaces only `lat`,`lon`,`alt` (and `speed` if the track carries it) on the attacked copy; `imu` and `baro` always stay live.

## 2. hub → ESP32: verdict line

```json
{"verdict":"TRUSTED","attack_type":"NONE","nis":1.2,"cusum":0.4,"dh":0.0,"dr_timer":0,"sigma":0.97,"reasons":[],"seq":42}
```

Firmware behavior:

| Verdict | LED | Buzzer | LCD |
|---|---|---|---|
| TRUSTED | green solid | silent | state word, coordinates, sats |
| SUSPECT | yellow solid | one short chirp on transition only | state word + top reason |
| REJECTED | red slow blink | two short chirps on transition; no continuous tone | state word + attack_type |

Buzzer patterns are configurable in the firmware header; state transitions trigger sounds, not every frame.

## 3. Geometry helpers (hub side)

- metres → degrees: `dlat = north_m / 111320.0`; `dlon = east_m / (111320.0 * cos(radians(lat)))`
- pressure → altitude (ISA): `alt = 44330 * (1 - (p/1013.25)^(1/5.255))`
- Optional NMEA checksum (MITM mode only): XOR of characters between `$` and `*`.

## 4. Replay CSV format

`recordings/<name>.csv`, header row, labelled attack events optional:

```csv
ts,lat,lon,alt,speed,label
0.0,43.29640,5.36980,12.0,0.0,TRACK
0.2,43.29641,5.36981,12.1,0.2,TRACK
...
```

Hub replays with live timestamps (`now - replay_start + row.ts`), loops or stops at end per mode config, and emits an event at load.

## 5. Connection contract

- No frame for `SERIAL_TIMEOUT` seconds → reader status `disconnected`; UI shows DISCONNECTED; automatic reconnect with backoff; no crash, no synthetic frame.
- Malformed lines are skipped, counted and logged; they do not reset the detector state.
- Hub must be the only process opening the port; a second opener fails gracefully with a clear log message.
