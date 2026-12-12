// Exact-source Globe Type Study adapter (ThreeUI globe-study).
// Loads the registered canonical HTML, applies the same focus CSS the
// TextPathStudies component injects, and mounts it in an Apple-style frame.
const GLOBE_FOCUS_CSS = `
:root{color-scheme:dark}
html,body,.frame{width:100%!important;height:100%!important;overflow:hidden!important}
body{margin:0!important;background:#08090a!important}
.frame{padding:0!important;background:#08090a!important}
header{display:none!important}
.grid{display:block!important;width:100%!important;height:100%!important;overflow:hidden!important}
.fig{display:none!important}
.fig:nth-child(1){display:flex!important;width:100%!important;height:100%!important;padding:0!important}
.fig::before,.fig::after,.fignum,.fig h3,.fig p{display:none!important}
.art{display:flex!important;width:100%!important;height:100%!important;max-height:none!important;margin:0!important;align-items:center!important;justify-content:center!important}
.plate{width:min(100cqw,100cqh)!important;height:min(100cqw,100cqh)!important}
`;

async function mountGlobeStudy(iframe) {
  try {
    const res = await fetch("/defender/threeui/sources/text-on-a-path-ii.html");
    let src = await res.text();
    src = src.replace(/<title>[\s\S]*?<\/title>/i, "<title>Globe — ThreeUI</title>");
    src = src.replace("</head>", `<style>${GLOBE_FOCUS_CSS}</style>\n</head>`);
    iframe.setAttribute("srcdoc", src);
  } catch (err) {
    console.warn("globe study unavailable", err);
  }
}

const globeFrame = document.getElementById("globeIframe");
if (globeFrame) mountGlobeStudy(globeFrame);
