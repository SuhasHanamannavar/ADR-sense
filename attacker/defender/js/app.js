const state = { raw: null, attacked: null, verdict: null, status: {}, origin: null,
  rawPts: [], atkPts: [], imuPts: [], events: [], boot: null, lastMode: "IDLE",
  imuDr: { x: 0, y: 0, vx: 0, vy: 0, yaw: 0, g0: null, lastTs: null } };

function handleMessage(msg) {
  if (!msg) return;
  if (msg.type === "frame") {
    state.raw = msg.raw; state.attacked = msg.attacked; state.verdict = msg.verdict; state.status = msg.status;
    onFrame();
  } else if (msg.type === "event") {
    addEvent(msg.event);
  } else if (msg.type === "status" || msg.type === "hello") {
    state.status = msg.status || state.status;
    if (Array.isArray(msg.events)) {
      state.events = msg.events.slice(-8).reverse();
      renderEvents();
    }
    if (msg.frame) {
      state.raw = msg.frame.raw; state.attacked = msg.frame.attacked; state.verdict = msg.frame.verdict;
      onFrame();
    } else {
      renderStatus();
      renderChecks();
      renderSensors();
    }
  }
}

let ws = null;
function connectWs() {
  const wsProto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${wsProto}://${location.host}/ws`);
  ws.onmessage = (e) => handleMessage(JSON.parse(e.data));
  ws.onclose = () => {
    setConn("serial", false, "WebSocket closed");
    const b = document.getElementById("disconnected");
    if (b) b.hidden = false;
    setTimeout(connectWs, 2000);
  };
  ws.onopen = () => {};
}

async function loadSupabase() {
  for (const url of [
    "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm",
    "https://esm.sh/@supabase/supabase-js@2?bundle",
  ]) {
    try { return await import(url); } catch (_) {}
  }
  throw new Error("Supabase SDK unreachable");
}

async function connectRelay() {
  const cfg = window.GNSS_CONFIG || {};
  if (!cfg.supabaseUrl || cfg.supabaseUrl.includes("YOUR-PROJECT-REF")) {
    setConn("relay", false, "unconfigured");
    setConn("serial", false, "awaiting hub");
    return;
  }
  try {
    const mod = await loadSupabase();
    const sb = mod.createClient(cfg.supabaseUrl, cfg.supabaseAnonKey);
    const ch = sb.channel(cfg.channelTelemetry || "gnss-guard-telemetry");
    ch.on("broadcast", { event: "telemetry" }, (pkt) => {
      handleMessage(pkt.payload);
    }).subscribe((status) => {
      const ok = status === "SUBSCRIBED";
      setConn("relay", ok, ok ? "subscribed" : status);
    });
  } catch (err) {
    setConn("relay", false, "unavailable");
  }
}

const cfg = window.GNSS_CONFIG;
if (cfg && !cfg.useLanFallback) {
  connectRelay();
} else {
  connectWs();
}

function setConn(kind, on, detail) {
  const dot = document.getElementById(kind === "serial" ? "dotSerial" : "dotRelay");
  const txt = document.getElementById(kind === "serial" ? "txtSerial" : "txtRelay");
  if (dot) dot.className = on ? "on" : "off";
  if (txt) txt.textContent = `${kind.toUpperCase()} · ${detail || (on ? "connected" : "disconnected")}`;
}

function renderStatus() {
  const s = state.status || {};
  setConn("serial", s.serial === "connected", s.serial_detail || s.serial);
  setConn("relay", s.relay === "connected", s.relay_detail || s.relay);
  document.getElementById("txtMode").textContent = `MODE · ${s.mode || "IDLE"}`;
  const up = s.uptime ? Math.floor(s.uptime - (state.boot || s.uptime)) : 0;
  if (s.uptime && !state.boot) state.boot = s.uptime;
  document.getElementById("txtUptime").textContent = `up ${up}s`;
  document.getElementById("disconnected").hidden = s.serial === "connected";
  const sub = document.getElementById("mapSub");
  if (sub) {
    if (s.serial !== "connected") sub.textContent = "serial disconnected";
    else if (!state.attacked || !state.attacked.fix) sub.textContent = "awaiting GNSS fix";
    else sub.textContent = `live fix · ${state.attacked.sats ?? 0} sats`;
  }
}

function toENU(lat, lon) {
  if (!state.origin) state.origin = [lat, lon];
  const R = 111320.0;
  const n = (lat - state.origin[0]) * R;
  const e = (lon - state.origin[1]) * R * Math.cos(lat * Math.PI / 180);
  return [e, n];
}

function updateImuDR(r) {
  if (!r || !r.imu || typeof r.imu.ax !== "number") return;
  const ts = typeof r.ts === "number" ? r.ts : Date.now() / 1000;
  const dr = state.imuDr;
  const { ax, ay, az, gx = 0, gy = 0, gz = 0 } = r.imu;
  const gyroNorm = Math.hypot(gx, gy, gz);
  if (!dr.g0) {
    if (gyroNorm < 0.08) dr.g0 = [ax, ay, az];
    dr.lastTs = ts;
    state.imuPts.push([0, 0]);
    return;
  }
  const dt = dr.lastTs != null ? Math.min(0.5, Math.max(0, ts - dr.lastTs)) : 0;
  dr.lastTs = ts;
  if (dt <= 0) return;

  const dax = ax - dr.g0[0];
  const day = ay - dr.g0[1];
  const daz = az - dr.g0[2];
  const dynNorm = Math.hypot(dax, day, daz);

  if (gyroNorm < 0.06 && dynNorm < 0.25) {
    const alpha = 0.05;
    dr.g0[0] += alpha * dax;
    dr.g0[1] += alpha * day;
    dr.g0[2] += alpha * daz;
    dr.vx *= 0.6;
    dr.vy *= 0.6;
  } else {
    if (Math.abs(gz) > 0.025) dr.yaw += gz * dt;
    const fx = Math.abs(dax) > 0.25 ? dax : 0;
    const fy = Math.abs(day) > 0.25 ? day : 0;
    dr.vx = dr.vx * 0.85 + fx * dt * 1.4;
    dr.vy = dr.vy * 0.85 + fy * dt * 1.4;
    dr.x = Math.max(-50, Math.min(50, dr.x + dr.vx * dt));
    dr.y = Math.max(-50, Math.min(50, dr.y + dr.vy * dt));
  }
  state.imuPts.push([dr.x, dr.y]);
  if (state.imuPts.length > 300) state.imuPts.shift();
}

function onFrame() {
  renderStatus();
  const mode = (state.status && state.status.mode) || "IDLE";
  if (mode === "IDLE" && state.lastMode !== "IDLE") {
    state.atkPts = [];
    if (!state.rawPts.length) state.origin = null;
  }
  state.lastMode = mode;

  const a = state.attacked || {};
  if (a.fix && a.lat != null && mode !== "IDLE") {
    state.atkPts.push(toENU(a.lat, a.lon));
    if (state.atkPts.length > 600) state.atkPts.shift();
  }
  const r = state.raw || {};
  if (r.fix && r.lat != null) {
    state.rawPts.push(toENU(r.lat, r.lon));
    if (state.rawPts.length > 600) state.rawPts.shift();
  } else {
    updateImuDR(r);
  }
  if (state.raw && state.raw.fix && state.raw.lat != null && !state.originRaw) state.originRaw = [state.raw.lat, state.raw.lon];
  if (window.globe) globe.update(a, state.raw, state.verdict && state.verdict.state !== "PROCEED");
  renderCompare(a);
  drawMap();
  renderVerdict();
  renderChecks();
  renderSensors();
}

const canvas = document.getElementById("map");
function drawMap() {
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  canvas.width = canvas.clientWidth * dpr; canvas.height = canvas.clientHeight * dpr;
  ctx.scale(dpr, dpr);
  const W = canvas.clientWidth, H = canvas.clientHeight;
  ctx.fillStyle = "#111214"; ctx.fillRect(0, 0, W, H);
  ctx.strokeStyle = "rgba(255,255,255,.06)"; ctx.lineWidth = 1;
  for (let x = 0; x < W; x += 40) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
  for (let y = 0; y < H; y += 40) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }
  const greenPts = state.rawPts.length ? state.rawPts : state.imuPts;
  const pts = [...greenPts, ...state.atkPts];
  if (!pts.length) {
    ctx.fillStyle = "#9BA3AD"; ctx.font = "13px sans-serif";
    ctx.fillText("awaiting GNSS / IMU telemetry", 24, H / 2);
    return;
  }
  let minE = Infinity, maxE = -Infinity, minN = Infinity, maxN = -Infinity;
  pts.forEach(([e, n]) => { minE = Math.min(minE, e); maxE = Math.max(maxE, e); minN = Math.min(minN, n); maxN = Math.max(maxN, n); });
  const span = Math.max(maxE - minE, maxN - minN, 10);
  const scale = Math.min((W - 80) / span, (H - 80) / span);
  const cx = W / 2, cy = H / 2;
  const px = ([e, n]) => [cx + (e - (minE + maxE) / 2) * scale, cy - (n - (minN + maxN) / 2) * scale];

  function track(arr, color, width) {
    if (arr.length < 2) return;
    ctx.strokeStyle = color; ctx.lineWidth = width; ctx.beginPath();
    arr.forEach((p, i) => { const [x, y] = px(p); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
    ctx.stroke();
  }
  track(greenPts, "#30D158", 1.8);
  const lastG = greenPts[greenPts.length - 1];
  if (lastG) {
    const [gx, gy] = px(lastG);
    ctx.fillStyle = "rgba(48,209,88,.18)"; ctx.beginPath(); ctx.arc(gx, gy, 10, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#30D158"; ctx.beginPath(); ctx.arc(gx, gy, 4, 0, Math.PI * 2); ctx.fill();
    if (!state.rawPts.length) {
      const ang = -state.imuDr.yaw;
      ctx.strokeStyle = "#30D158"; ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.moveTo(gx, gy); ctx.lineTo(gx + Math.cos(ang) * 14, gy + Math.sin(ang) * 14); ctx.stroke();
    }
  }
  track(state.atkPts, "#DC3B3B", 1.8);
  const lastA = state.atkPts[state.atkPts.length - 1];
  if (lastA) {
    const [x, y] = px(lastA);
    const sig = (state.verdict && state.verdict.sigma != null) ? state.verdict.sigma : 0.8;
    const r = (1 - sig) * 46 + 8;
    ctx.fillStyle = "rgba(220,59,59,.12)"; ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#DC3B3B"; ctx.beginPath(); ctx.arc(x, y, 4, 0, Math.PI * 2); ctx.fill();
  }
  ctx.fillStyle = "#9BA3AD"; ctx.font = "11px monospace";
  ctx.fillText(state.rawPts.length ? "LIVE GNSS + ATTACK" : "LIVE MPU-6050 DR (NO GPS ANTENNA)", 14, 20);
  // scale bar
  const barM = Math.pow(10, Math.floor(Math.log10(span / 3)));
  const barPx = barM * scale;
  ctx.strokeStyle = "#9BA3AD"; ctx.beginPath(); ctx.moveTo(24, H - 22); ctx.lineTo(24 + barPx, H - 22); ctx.stroke();
  ctx.fillStyle = "#9BA3AD"; ctx.font = "11px sans-serif";
  ctx.fillText(`${barM.toFixed(0)} m`, 28, H - 28);
  document.getElementById("scaleRead").textContent = `1 px ≈ ${(1 / Math.max(scale, 1e-6)).toFixed(2)} m`;
  const a = state.attacked || {};
  document.getElementById("coordRead").textContent = (a.fix && a.lat != null)
    ? `lat ${a.lat.toFixed(6)} · lon ${a.lon.toFixed(6)}`
    : `IMU DR ΔE ${state.imuDr.x.toFixed(2)} m · ΔN ${state.imuDr.y.toFixed(2)} m`;
}

function renderVerdict() {
  const v = state.verdict; if (!v) return;
  const box = document.querySelector(".verdict");
  box.className = "verdict panel " + v.state.toLowerCase().replace(/\s+/g, "-");
  document.getElementById("vWord").textContent = v.state;
  document.getElementById("vAttack").textContent = v.attack_type;
  document.getElementById("vSigma").textContent = v.sigma != null ? v.sigma.toFixed(2) : "—";
  const ul = document.getElementById("vReasons");
  ul.innerHTML = (v.reasons && v.reasons.length) ? v.reasons.map((r) => `<li>${r}</li>`).join("")
    : `<li>all checks within tolerance</li>`;
}

function renderChecks() {
  const checks = (state.verdict && state.verdict.checks) || {};
  const wrap = document.getElementById("detCards");
  const labels = { nis: "01 · NIS", cusum: "02 · CUSUM", barometer: "03 · Barometer",
    physics: "04 · Physics", signal: "05 · Signal", replay: "06 · Replay" };
  wrap.innerHTML = Object.keys(labels).map((k) => {
    const c = checks[k] || { available: false, value: "—", threshold: "—", reason: "waiting", detail: {} };
    const chip = !c.available ? ["na", "N/A"] : c.flag ? ["bad", "ALERT"] : c.warn ? ["warn", "WARN"] : ["ok", "OK"];
    const thr = c.threshold != null ? `thr ${Number(c.threshold).toFixed(2)}` : "no threshold";
    const valTxt = !c.available ? "unavailable" : (typeof c.value === "number" ? c.value : "unavailable");
    const pct = (c.available && c.threshold && typeof c.value === "number" && c.threshold > 0)
      ? Math.min(100, Math.max(0, c.value / c.threshold * 100)) : 0;
    const barCls = c.flag ? "bad" : c.warn ? "warn" : "";
    return `<div class="card"><h3>${labels[k]}<span class="chip ${chip[0]}">${chip[1]}</span></h3>
      <div class="val">${valTxt}</div>
      <div class="bar ${barCls}"><i style="width:${pct}%"></i></div>
      <div class="thr">${thr}</div><div class="why">${c.reason}</div></div>`;
  }).join("");
}

function renderSensors() {
  const disconnected = state.status && state.status.serial !== "connected";
  const a = state.attacked || {};
  const na = disconnected ? "disconnected" : "unavailable";
  const num = (v, d = 2) => (typeof v === "number" ? v.toFixed(d) : na);
  const imu = a.imu;
  const haveImu = imu && typeof imu.ax === "number" && typeof imu.ay === "number" && typeof imu.az === "number";
  const imuN = haveImu
    ? Math.sqrt(imu.ax ** 2 + imu.ay ** 2 + imu.az ** 2).toFixed(2)
    : na;
  const baro = a.baro;
  const items = [
    ["Latitude", a.fix ? num(a.lat, 6) : na],
    ["Longitude", a.fix ? num(a.lon, 6) : na],
    ["GPS alt (m)", a.fix ? num(a.alt) : na],
    ["Speed (m/s)", a.fix ? num(a.speed) : na],
    ["Satellites", typeof a.sats === "number" ? a.sats : na],
    ["HDOP", num(a.hdop)],
    ["Pressure (hPa)", baro && typeof baro.pressure_hpa === "number" ? num(baro.pressure_hpa, 1) : na],
    ["Temp (°C)", baro && typeof baro.temp_c === "number" ? num(baro.temp_c, 1) : na],
    ["IMU norm (m/s²)", imuN],
    ["Accel X (m/s²)", haveImu ? num(imu.ax, 2) : na],
    ["Accel Y (m/s²)", haveImu ? num(imu.ay, 2) : na],
    ["Accel Z (m/s²)", haveImu ? num(imu.az, 2) : na],
    ["Gyro X (rad/s)", imu && typeof imu.gx === "number" ? num(imu.gx, 3) : na],
    ["Gyro Y (rad/s)", imu && typeof imu.gy === "number" ? num(imu.gy, 3) : na],
    ["Gyro Z (rad/s)", imu && typeof imu.gz === "number" ? num(imu.gz, 3) : na],
    ["ESP32 ts (s)", typeof a.ts === "number" ? num(a.ts, 1) : na],
  ];
  document.getElementById("sensorGrid").innerHTML = items.map(([l, v]) =>
    `<div><label>${l}</label><b>${v}</b></div>`).join("");
}

function renderEvents() {
  const ul = document.getElementById("eventList");
  if (!state.events.length) {
    ul.innerHTML = `<li class="muted">no events yet</li>`;
    return;
  }
  ul.innerHTML = state.events.map((e) =>
    `<li><span class="t">${new Date(e.ts).toLocaleTimeString()}</span>${e.kind}: ${e.state || e.mode || e.detail || ""}</li>`).join("");
}

function addEvent(ev) {
  state.events.unshift(ev);
  if (state.events.length > 8) state.events.pop();
  renderEvents();
}

setInterval(() => {
  document.getElementById("txtClock").textContent = new Date().toLocaleTimeString();
}, 1000);
window.addEventListener("resize", drawMap);


function pressureAlt(p) { return 44330 * (1 - Math.pow(p / 1013.25, 1 / 5.255)); }
function hav(lat1, lon1, lat2, lon2) {
  const R = 6371000, p1 = lat1 * Math.PI / 180, p2 = lat2 * Math.PI / 180;
  const dp = (lat2 - lat1) * Math.PI / 180, dl = (lon2 - lon1) * Math.PI / 180;
  const x = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(x));
}
function setTxt(id, v, cls) { const el = document.getElementById(id); if (el) { el.textContent = v; el.className = cls || ""; } }
function renderCompare(a) {
  if (!a) return;
  if (state.originRaw) {
    const [ol, og] = state.originRaw;
    setTxt("cmpRef", ol.toFixed(5) + " · " + og.toFixed(5));
    if (a.lat != null) {
      const d = hav(ol, og, a.lat, a.lon);
      setTxt("cmpDist", d.toFixed(1) + " m", d > 40 ? "bad" : d > 15 ? "warn" : "ok");
    }
  }
  setTxt("cmpGpsAlt", typeof a.alt === "number" ? a.alt.toFixed(1) + " m" : "—");
  const b = a.baro && typeof a.baro.pressure_hpa === "number" ? pressureAlt(a.baro.pressure_hpa) : null;
  setTxt("cmpBaroAlt", b != null ? b.toFixed(1) + " m" : "—");
  const baroCheck = state.verdict && state.verdict.checks && state.verdict.checks.barometer;
  if (baroCheck && baroCheck.available && typeof baroCheck.value === "number") {
    const d = baroCheck.value;
    setTxt("cmpAltDelta", (d >= 0 ? "+" : "") + d.toFixed(1) + " m", Math.abs(d) > 25 ? "bad" : Math.abs(d) > 15 ? "warn" : "ok");
  } else if (b != null && typeof a.alt === "number") {
    const d = a.alt - b;
    setTxt("cmpAltDelta", (d >= 0 ? "+" : "") + d.toFixed(1) + " m", Math.abs(d) > 25 ? "bad" : Math.abs(d) > 15 ? "warn" : "ok");
  }
  const replayCheck = state.verdict && state.verdict.checks && state.verdict.checks.replay;
  if (replayCheck && replayCheck.available && replayCheck.detail) {
    const stationary = !!replayCheck.detail.stationary_imu;
    const moving = (replayCheck.detail.gps_speed || 0) >= 0.35;
    setTxt("cmpMotion", stationary && moving ? "MISMATCH" : stationary ? "AGREE · still" : "AGREE · moving",
           stationary && moving ? "bad" : "ok");
  } else if (!a.imu) {
    setTxt("cmpMotion", "unavailable");
  }
}
