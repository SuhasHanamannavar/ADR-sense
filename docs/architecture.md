# Architecture — GNSS GUARD / GNSS GUARD

Mandatory architecture from the master implementation prompt; changes require the owner's approval before implementation.

## 1. Process topology

```
LAPTOP 1 (attacker)                     LAPTOP 2 (defender)
┌──────────────────────┐   WSS relay    ┌────────────────────────────────────┐
│ Attacker Console      │ ─────────────▶ │ hub.py (ONLY serial-port owner)     │
│ (Vercel static site)  │  commands      │  1. serial reader + auto-reconnect │
└──────────────────────┘ ─────────────▶ │  2. attack transform (pre-detector)│
        ▲  ack statuses                  │  3. six detectors + fusion          │
        │                                │  4. WebSocket → defender dashboard  │
        │   Supabase Realtime            │  5. event log JSONL                 │
        │   channels:                    │  6. verdict → ESP32 over serial    │
        │   gnss-guard-commands          │  7. relay subscriber + acks         │
        │   gnss-guard-acks              │  8. LAN fallback: POST /attack,    │
        │                                │     serves /attacker page          │
        │  fallback (internet down):     └────────────────────────────────────┘
        │  http://L2-IP:8000/attacker ──▶   POST /attack (plain HTTP)
                                         ┌────────────────────────────────────┐
                                         │ ESP32 ←→ GPS + IMU + barometer      │
                                         │ USB serial, JSON lines ≤ 50 Hz      │
                                         │ LCD · LED · buzzer                  │
                                         └────────────────────────────────────┘
```

## 2. Hard constraints

1. **Vercel = static only.** No serial access, no WebSocket server, no persistent process. It hosts the Attacker Console (and optionally a read-only dashboard copy).
2. **One serial owner.** `hub.py` opens the COM port exactly once; the dashboard, relay client and fallback web UI never open it.
3. **Attacks are applied before detection** to the GPS fields of an `attacked` copy; `raw` readings are preserved untouched.
4. **Offline by default.** The dashboard works with Wi-Fi off; the map is drawn locally from coordinates; no online map tiles.
5. **No fabricated data.** Missing sensors render as `unavailable`; disconnected hardware renders `disconnected`; zero-valued valid readings render `0`. These three states are visually distinct.

## 3. Command channel

### Primary — Supabase Realtime (chosen per prompt; free tier, browser + Python SDK support)

- Console publishes broadcast to `gnss-guard-commands`:
  `{"cmd":"JUMP|DRAG|REPLAY|JAM|RESET","params":{...},"ts":<ms>,"seq":<int>}`
- Hub subscribes outbound (no inbound port, no public IP).
- Hub publishes acks to `gnss-guard-acks`:
  `{"seq":n,"cmd":"...","status":"RECEIVED|ARMED|APPLIED|FAILED","detail":"...","ts":...}`
- Console state machine: `SENT` after publish → `RECEIVED` on ack RECEIVED → `ARMED` on ARMED → `APPLIED` when a subsequent frame reports the mode active with transformed fields; `FAILED` terminates with reason. Sequence numbers validate ordering and discard stale commands.

### Fallback — LAN HTTP (internet down)

- Hub serves the same attacker page at `/attacker` and exposes `POST /attack` accepting the same JSON envelope.
- The https Vercel page must never call an http LAN endpoint (mixed content); the LAN page is served over plain http and switches transport automatically based on its own origin.
- Both paths are built; transport selection lives in `attacker/js/transport.js`.

## 4. hub.py internal pipeline (per serial frame)

1. Read & validate JSON line from serial (`hub/serial_reader.py`).
2. Copy `raw` → `attacked`; apply active attack transform (`hub/attacks/`).
3. Feed `attacked` to the six detectors (`hub/detectors/`).
4. Fuse outputs (`hub/fusion.py`) → `{state, attack_type, nis, nis_threshold, cusum, dh, dr_timer, sigma, reasons[]}`.
5. Broadcast frame to dashboard WebSocket; write JSONL event when state/mode changes; send verdict line to ESP32.
6. Relay thread independently subscribes; ack publication goes out on command receipt and after application confirmation.

## 5. Fusion decision logic (documented, configurable)

- **Hard evidence → REJECTED:** NIS above threshold; physics teleport/speed breach; replay suspicion limit reached; JAM with long GNSS outage while IMU moves; baro altitude difference above absolute threshold.
- **Soft evidence → SUSPECT:** CUSUM accumulating above warning level; NIS between warning and threshold; moderate baro delta; HDOP/SNR degradation; single transient signal drop.
- **TRUSTED:** no active flags; soft evidence cleared.
- Missing data never flips state to rejected; it marks that check `unavailable` and the verdict `degraded`. Confidence `sigma` aggregates available check weights; `dh` is dead-reckoning age in seconds since last trusted GPS fix; `dr_timer` counts time coasting under JAM.

## 6. Technology choices (component-level; architecture unchanged)

| Concern | Choice | Reason |
|---|---|---|
| Local web/WS server | FastAPI + Uvicorn | Single process serves dashboard, fallback page, POST API and WebSocket |
| Serial | pyserial, reconnect thread | Only COM-port owner |
| Relay transport | Supabase Realtime broadcast over WebSocket | Outbound-only, free tier, browser-compatible |
| Defender dashboard | Static HTML/CSS/JS + canvas | No build step; offline; served by hub |
| Attacker console | Static HTML/CSS/JS | Zero-config Vercel deploy; same UI reused for LAN fallback |
| Detectors | Pure Python stdlib | Unit-testable without hardware; no numpy dependency required |

## 7. Environment and secrets

- `.env` holds relay keys and serial settings; `.env.example` documents every variable; `.env` is git-ignored.
- No credentials are written into the static sites; the anon key is publishable client-side, the service role key is never used in the browser.
