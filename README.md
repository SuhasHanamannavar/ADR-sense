# GNSS GUARD — GNSS Spoofing Detection & Resilient Navigation

End-to-end GNSS spoofing detection and resilient-navigation demonstration.

- **Laptop 1 — Attacker Console** (hosted on Vercel, static): a macOS-inspired utility that publishes spoofing attack commands.
- **Laptop 2 — Defender System** (local Python `hub`): real GPS module + IMU + barometer on an ESP32; six independent detection checks; fusion verdict; local one-screen dashboard; physical LCD / LED / buzzer outputs.

An attack launched on Laptop 1 reaches Laptop 2 over a realtime relay (Supabase Realtime, primary) or the LAN fallback path, is applied at the receiver-output level inside `hub`, and is detected there from real sensor data.

> **Vercel constraint:** Vercel is serverless — no serial port, no persistent WebSocket. It hosts **only** the Attacker Console (and an optional static dashboard copy). `hub.py`, the serial reader, the detector engine and the relay subscriber never run on Vercel.

## Repository layout

```
attacker/        Attacker Console — static site, deployable to Vercel
defender/        Defender Dashboard — static assets served locally by hub
hub/             hub.py: serial owner, attack engine, six detectors, fusion,
                 WebSocket broadcast, relay subscriber, LAN fallback API
firmware/esp32/  ESP32 firmware scaffold: serial JSON protocol, verdict RX,
                 LCD / LED / buzzer driver (board- and sensor-specific TODOs)
recordings/      labelled replay-track CSVs
tests/           pure-Python unit tests for geometry, attacks, detectors, fusion
docs/            design breakdown, architecture, serial protocol
data/            event log JSONL (created at runtime; git-ignored)
```

## Quick start (Laptop 2)

```bash
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                            # fill in relay + serial settings
python -m hub.hub
```

- Dashboard: <http://localhost:8000/>
- LAN fallback attacker page: <http://<laptop2-ip>:8000/attacker>
- Relay: configure `SUPABASE_URL` / `SUPABASE_ANON_KEY`; without them the hub runs LAN-fallback only and reports `relay: offline`.

No hardware connected yet: the serial reader reports `DISCONNECTED`, the dashboard shows the disconnected state, and no sensor values are fabricated. Connect the ESP32 and the stream begins.

## Quick start (Laptop 1, Vercel)

Deploy the `attacker/` directory as a static site (see `vercel.json`). Set environment variables `VITE_PUBLIC_SUPABASE_URL` / `VITE_PUBLIC_SUPABASE_ANON_KEY` (or edit `attacker/js/config.js`). The console publishes commands over Supabase Realtime; when opened on the LAN at `http://<laptop2-ip>:8000/attacker` it uses the local `POST /attack` path automatically and never calls http from an https page.

## The six detection checks

| # | Check | Catches |
|---|-------|---------|
| 1 | NIS — Kalman innovation, chi-square | jumps (JUMP) |
| 2 | CUSUM on innovations | slow drags (DRAG) — the core contribution, never removed |
| 3 | Barometer — pressure altitude vs GPS altitude | altitude spoofing |
| 4 | Physics gates — speed / acceleration / teleport | impossible motion |
| 5 | Signal health — sats / HDOP / SNR deltas | JAM-style degradation |
| 6 | Replay check — IMU stationary vs GPS moving | replayed tracks (REPLAY) |

Fusion outputs `TRUSTED | SUSPECT | REJECTED` with `attack_type`, live numbers, thresholds and `reasons[]`.

## Tests

```bash
pip install pytest
pytest -q
```

## Hardware checklist (blockers before Phases 6–7)

- ESP32 board model and USB-serial setup; GPS module model (NMEA binary vs UBX, SNR availability); IMU model/address; barometer model; LCD type; LED and buzzer wiring; baud rate.
See `docs/architecture.md` and `firmware/esp32/README.md`.
