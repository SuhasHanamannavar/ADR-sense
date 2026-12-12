import { initTransport, onAck, send, Config } from "./transport.js";

const state = { lastSeq: {}, history: [], transport: null };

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

function pushHistory(cmd, params, status) {
  state.history.unshift({ seq: state.lastSeq[cmd] || "-", time: new Date().toLocaleTimeString(), cmd, params: JSON.stringify(params), status });
  const body = document.getElementById("historyBody");
  body.innerHTML = state.history.slice(0, 20).map((h) =>
    `<tr><td>${h.seq}</td><td>${h.time}</td><td>${h.cmd}</td><td>${h.params}</td><td>${h.status}</td></tr>`
  ).join("") || `<tr><td colspan="5" class="muted">No commands yet.</td></tr>`;
}

onAck((ack) => {
  if (!ack) return;
  chip(ack.cmd, ack.status);
  document.getElementById("stMode").textContent = ack.status === "APPLIED" ? ack.cmd : (ack.status === "FAILED" ? "FAILED" : document.getElementById("stMode").textContent);
  document.getElementById("stLast").textContent = `#${ack.seq} ${ack.status}`;
  document.getElementById("cvSeq").textContent = `#${ack.seq}`;
  if (["ARMED", "APPLIED", "FAILED"].includes(ack.status)) pushHistory(ack.cmd, {}, ack.status);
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
    if (out.status !== "SENT") chip(mode, out.status);
    pushHistory(mode, params, "SENT");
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
  if (out.status !== "SENT") chip("RESET", out.status);
  pushHistory("RESET", {}, "SENT");
  document.getElementById("stMode").textContent = "IDLE";
}

document.getElementById("jumpDist").addEventListener("input", (e) =>
  document.getElementById("jumpDistVal").textContent = e.target.value);
document.getElementById("dragRate").addEventListener("input", (e) =>
  document.getElementById("dragRateVal").textContent = parseFloat(e.target.value).toFixed(1));

document.getElementById("reconnect").addEventListener("click", async () => {
  state.transport = await initTransport();
  document.getElementById("cvTransport").textContent = state.transport.mode;
  document.getElementById("cvUrl").textContent = Config.supabaseUrl;
});

(async function init() {
  state.transport = await initTransport();
  document.getElementById("cvTransport").textContent = state.transport.mode;
  document.getElementById("cvUrl").textContent = Config.supabaseUrl;
  document.getElementById("stRelay").textContent = state.transport.mode.toUpperCase();
})();
