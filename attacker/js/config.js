// Fill these in the Vercel project environment (public anon key only), or
// deploy the static site and set values in Vercel -> Settings -> Environment.
// The LAN fallback page served by hub at http://L2-IP:8000/attacker ignores
// these keys and posts to its own origin.
window.GNSS_CONFIG = {
  supabaseUrl: "https://YOUR-PROJECT-REF.supabase.co",
  supabaseAnonKey: "YOUR-PUBLISHED_ANON_KEY",
  channelCommands: "gnss-guard-commands",
  channelAcks: "gnss-guard-acks",
  useLanFallback: (location.protocol === "http:" && location.hostname !== "localhost")
                  || location.hostname === "localhost",
};
