import { initTransport, onAck, onTransportStatus, onTelemetry, send, Config } from "./transport.js";

const state = { lastSeq: {}, paramsBySeq: {}, history: [], transport: null };

document.querySelectorAll(".sidebar li").forEach((li) => {
  li.addEventListener("click", () => {
    document.querySelectorAll(".sidebar li").forEach((x) => x.classList.remove("active"));
    li.classList.add("active");
    document.querySelectorAll(".view").forEach((v) =>
      v.classList.toggle("active", v.dataset.view === li.dataset.view));
  });
});

function chip(mode, status) {
  const box = document.getElementById(`life-${mode}`);
  if (!box) return;
  box.querySelectorAll("span").forEach((s) => s.className = "");
  const map = { SENT: 0, RECEIVED: 1, ARMED: 2, APPLIED: 3, FAILED: 4 };
  const idx = map[status];
  if (idx === undefined) return;
  box.children[idx].className = `on-${status.toLowerCase()}`;
}

function pushHistory(seq, cmd, params, status) {
  state.history.unshift({ seq: seq || state.lastSeq[cmd] || "-", time: new Date().toLocaleTimeString(), cmd, params: JSON.stringify(params || {}), status });
  const body = document.getElementById("historyBody");
  body.innerHTML = state.history.slice(0, 20).map((h) =>
    `<tr><td>${h.seq}</td><td>${h.time}</td><td>${h.cmd}</td><td>${h.params}</td><td>${h.status}</td></tr>`
  ).join("") || `<tr><td colspan="5" class="muted">No commands yet.</td></tr>`;
}

onAck((ack) => {
  if (!ack) return;
  chip(ack.cmd, ack.status);
  if (ack.status === "APPLIED" || ack.status === "ARMED") {
    document.getElementById("stMode").textContent = ack.cmd === "RESET" ? "IDLE" : ack.cmd;
  } else if (ack.status === "FAILED") {
    document.getElementById("stMode").textContent = "FAILED";
  }
  document.getElementById("stDefender").textContent = "ONLINE";
  document.getElementById("stLast").textContent = `#${ack.seq} ${ack.status}`;
  document.getElementById("cvSeq").textContent = `#${ack.seq}`;
  if (["ARMED", "APPLIED", "FAILED"].includes(ack.status)) {
    pushHistory(ack.seq, ack.cmd, state.paramsBySeq[ack.seq] || {}, ack.status);
  }
});

onTransportStatus((info) => {
  document.getElementById("stRelay").textContent = info.ok ? "CONNECTED" : info.status;
});

onTelemetry((msg) => {
  if (!msg || !msg.status) return;
  const s = msg.status;
  document.getElementById("stDefender").textContent = s.serial === "connected" ? "SERIAL OK" : "NO SERIAL";
  if (s.mode) document.getElementById("stMode").textContent = s.mode;
});

document.querySelectorAll("[data-send]").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const mode = btn.dataset.send;
    let params = {};
    if (mode === "JUMP") params = { distance_m: parseFloat(document.getElementById("jumpDist").value) };
    if (mode === "DRAG") params = { rate_mps: parseFloat(document.getElementById("dragRate").value) };
    if (mode === "REPLAY") params = { track: document.getElementById("replayTrack").value };
    chip(mode, "SENT");
    const out = await send(mode, params);
    state.lastSeq[mode] = out.seq;
    state.paramsBySeq[out.seq] = params;
    if (out.status !== "SENT") chip(mode, out.status);
    pushHistory(out.seq, mode, params, "SENT");
  });
});

// hold-to-confirm RESET, no modal
const resetBtn = document.getElementById("resetHold");
let holdTimer = null;
function startHold(e) {
  e.preventDefault();
  const ring = resetBtn.querySelector(".ring");
  let p = 0;
  holdTimer = setInterval(() => {
    p += 4;
    ring.style.width = Math.min(p, 100) + "%";
    if (p >= 100) {
      clearInterval(holdTimer); holdTimer = null;
      ring.style.width = "0";
      doReset();
    }
  }, 30);
}
function cancelHold() {
  if (holdTimer) { clearInterval(holdTimer); holdTimer = null; }
  const ring = resetBtn.querySelector(".ring");
  if (ring) ring.style.width = "0";
}
resetBtn.addEventListener("pointerdown", startHold);
resetBtn.addEventListener("pointerup", cancelHold);
resetBtn.addEventListener("pointerleave", cancelHold);

async function doReset() {
  chip("RESET", "SENT");
  const out = await send("RESET", {});
  state.lastSeq.RESET = out.seq;
  state.paramsBySeq[out.seq] = {};
  if (out.status !== "SENT") chip("RESET", out.status);
  pushHistory(out.seq, "RESET", {}, "SENT");
  document.getElementById("stMode").textContent = "IDLE";
}

document.getElementById("jumpDist").addEventListener("input", (e) =>
  document.getElementById("jumpDistVal").textContent = e.target.value);
document.getElementById("dragRate").addEventListener("input", (e) =>
  document.getElementById("dragRateVal").textContent = parseFloat(e.target.value).toFixed(1));

async function refreshLanInfo() {
  if (!Config.useLanFallback) return;
  try {
    const res = await fetch(`${location.origin}/api/status`);
    if (res.ok) {
      const s = await res.json();
      document.getElementById("stDefender").textContent = s.serial === "connected" ? "SERIAL OK" : "NO SERIAL";
      document.getElementById("stMode").textContent = s.mode || "IDLE";
    }
    const tr = await fetch(`${location.origin}/api/tracks`);
    if (tr.ok) {
      const data = await tr.json();
      if (Array.isArray(data.tracks) && data.tracks.length) {
        const sel = document.getElementById("replayTrack");
        sel.innerHTML = data.tracks.map((t) => `<option value="${t}">${t}.csv</option>`).join("");
      }
    }
  } catch (_) {}
}

document.getElementById("reconnect").addEventListener("click", async () => {
  state.transport = await initTransport();
  document.getElementById("cvTransport").textContent = state.transport.mode;
  document.getElementById("cvUrl").textContent = Config.supabaseUrl;
  await refreshLanInfo();
});

(async function init() {
  state.transport = await initTransport();
  document.getElementById("cvTransport").textContent = state.transport.mode;
  document.getElementById("cvUrl").textContent = Config.supabaseUrl;
  document.getElementById("stRelay").textContent = state.transport.mode.toUpperCase();
  await refreshLanInfo();
})();
