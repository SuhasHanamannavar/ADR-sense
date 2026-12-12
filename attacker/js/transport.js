// Transport abstraction: Supabase Realtime (primary) or LAN POST /attack.
// https Vercel page never calls an http LAN endpoint (mixed content).
export const Config = window.GNSS_CONFIG;

let supabase = null;
let cmdChannel = null;
let seq = 0;
const listeners = { ack: [], status: [], telemetry: [] };

async function loadSupabase() {
  for (const url of [
    "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm",
    "https://esm.sh/@supabase/supabase-js@2?bundle",
  ]) {
    try { return await import(url); } catch (_) {}
  }
  throw new Error("Supabase SDK unreachable");
}

export async function initTransport() {
  if (Config.useLanFallback) {
    setConn("LAN fallback", true);
    return { mode: "lan" };
  }
  if (!Config.supabaseUrl || Config.supabaseUrl.includes("YOUR-PROJECT-REF")) {
    setConn("RELAY · UNCONFIGURED", false);
    return { mode: "unconfigured" };
  }
  try {
    const mod = await loadSupabase();
    supabase = mod.createClient(Config.supabaseUrl, Config.supabaseAnonKey);
    const ackChannel = supabase.channel(Config.channelAcks);
    ackChannel.on("broadcast", { event: "ack" }, (msg) => {
      listeners.ack.forEach((fn) => fn(msg.payload));
    }).subscribe((status) => {
      const ok = status === "SUBSCRIBED";
      setConn(ok ? "RELAY · CONNECTED" : `RELAY · ${status}`, ok);
      listeners.status.forEach((fn) => fn({ mode: "relay", status, ok }));
    });
    const telChannel = supabase.channel(Config.channelTelemetry || "gnss-guard-telemetry");
    telChannel.on("broadcast", { event: "telemetry" }, (msg) => {
      listeners.telemetry.forEach((fn) => fn(msg.payload));
    }).subscribe();
    cmdChannel = supabase.channel(Config.channelCommands);
    cmdChannel.subscribe();
    return { mode: "relay", channel: ackChannel };
  } catch (err) {
    setConn("RELAY · UNAVAILABLE", false);
    return { mode: "offline", error: String(err) };
  }
}

export function onAck(fn) { listeners.ack.push(fn); }
export function onTransportStatus(fn) { listeners.status.push(fn); }
export function onTelemetry(fn) { listeners.telemetry.push(fn); }

export async function send(cmd, params = {}) {
  seq += 1;
  const envelope = { cmd, params, ts: Date.now(), seq };
  const out = { ...envelope, status: "SENT" };
  if (Config.useLanFallback) {
    try {
      const res = await fetch(`${location.origin}/attack`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(envelope),
      });
      const ack = await res.json();
      out.status = ack.status || "FAILED"; out.ack = ack;
    } catch (e) { out.status = "FAILED"; out.ack = { detail: String(e) }; }
    listeners.ack.forEach((fn) => fn({ seq: out.seq, cmd, status: out.status, detail: out.ack?.detail || "" }));
    return out;
  }
  if (!supabase || !cmdChannel) { out.status = "FAILED"; return out; }
  await cmdChannel.send({
    type: "broadcast", event: "cmd", payload: envelope,
  });
  return out;
}

function setConn(text, on) {
  const el = document.getElementById("connBadge");
  if (!el) return;
  el.textContent = text; el.className = "conn " + (on ? "on" : "off");
}
