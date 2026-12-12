// Fill these in the Vercel project environment (public anon key only), or
// deploy the static site and set values in Vercel -> Settings -> Environment.
// The LAN fallback page served by hub at http://L2-IP:8000/attacker ignores
// these keys and posts to its own origin.
window.GNSS_CONFIG = {
  supabaseUrl: "https://txrnrezqvuhxpcrfbfhu.supabase.co",
  supabaseAnonKey: "sb_publishable_P_qTwdNQi6w-oIWlJ6sBOg_ydxlTxj5",
  channelCommands: "gnss-guard-commands",
  channelAcks: "gnss-guard-acks",
  channelTelemetry: "gnss-guard-telemetry",
  useLanFallback: (location.protocol === "http:" && location.hostname !== "localhost")
                  || location.hostname === "localhost",
};
