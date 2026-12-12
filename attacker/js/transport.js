// Transport abstraction: Supabase Realtime (primary) or LAN POST /attack.
// https Vercel page never calls an http LAN endpoint (mixed content).
export const Config = window.GNSS_CONFIG;

let supabase = null;
let seq = 0;
const listeners = { ack: [] };

export async function initTransport() {
  if (Config.useLanFallback) {
    setConn("LAN fallback", true);
    return { mode: "lan" };
  }
  try {
    const mod = await import("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/dist/esm/index.js");
    supabase = mod.createClient(Config.supabaseUrl, Config.supabaseAnonKey);
    const channel = supabase.channel(Config.channelAcks);
    channel.on("broadcast", { event: "ack" }, (msg) => {
      listeners.ack.forEach((fn) => fn(msg.payload));
    }).subscribe((status) => {
      setConn(status === "SUBSCRIBED" ? "RELAY · CONNECTED" : `RELAY · ${status}`, status === "SUBSCRIBED");
    });
    return { mode: "relay", channel };
  } catch (err) {
    setConn("RELAY · UNAVAILABLE", false);
    return { mode: "offline", error: String(err) };
  }
}

export function onAck(fn) { listeners.ack.push(fn); }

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
    listeners.ack.forEach((fn) => fn({ seq: out.seq, cmd, status: out.status }));
    return out;
  }
  if (!supabase) { out.status = "FAILED"; return out; }
  await supabase.channel(Config.channelCommands).send({
    type: "broadcast", event: "cmd", payload: envelope,
  });
  return out;
}

function setConn(text, on) {
  const el = document.getElementById("connBadge");
  if (!el) return;
  el.textContent = text; el.className = "conn " + (on ? "on" : "off");
}
