// Globe Study adapter: Canvas-2D world sphere (drag rotate, wheel zoom, pin markers)
// Shows live GPS location and compares reported GPS vs raw/reference position.
class Globe {
  constructor(canvas) {
    this.cv = canvas; this.ctx = canvas.getContext("2d");
    this.rot = 0.6; this.pitch = 0.32; this.zoom = 1; this.dragging = false;
    this.last = null; this.lat = null; this.lon = null; this.rawLat = null; this.rawLon = null;
    this.active = false;
    this.onPointer();
    this.auto = setInterval(() => { if (!this.dragging) this.rot += 0.0035; this.render(); }, 40);
    this.resize(); window.addEventListener("resize", () => this.resize());
  }
  resize() {
    const dpr = window.devicePixelRatio || 1;
    const r = this.cv.getBoundingClientRect();
    this.cv.width = r.width * dpr; this.cv.height = r.height * dpr;
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.w = r.width; this.h = r.height;
  }
  onPointer() {
    this.cv.addEventListener("pointerdown", e => { this.dragging = true; this.last = [e.clientX, e.clientY]; });
    window.addEventListener("pointermove", e => {
      if (!this.dragging) return;
      const dx = e.clientX - this.last[0]; this.rot += dx * 0.006; this.last = [e.clientX, e.clientY]; this.render();
    });
    window.addEventListener("pointerup", () => this.dragging = false);
    this.cv.addEventListener("wheel", e => { e.preventDefault(); this.zoom = Math.min(1.6, Math.max(0.7, this.zoom - e.deltaY * 0.001)); this.render(); }, { passive: false });
  }
  project(lat, lon) {
    const phi = (90 - lat) * Math.PI / 180, th = lon * Math.PI / 180 + this.rot;
    let x = Math.sin(phi) * Math.cos(th), y = Math.cos(phi), z = Math.sin(phi) * Math.sin(th);
    const c = Math.cos(this.pitch), s = Math.sin(this.pitch);
    const y2 = y * c - z * s, z2 = y * s + z * c;
    const R = Math.min(this.w, this.h) * 0.36 * this.zoom;
    return [this.w / 2 + x * R, this.h / 2 - y2 * R, z2];
  }
  render() {
    const ctx = this.ctx, { w, h } = this;
    ctx.clearRect(0, 0, w, h);
    const cx = w / 2, cy = h / 2, R = Math.min(w, h) * 0.36 * this.zoom;
    const g = ctx.createRadialGradient(cx - R * 0.35, cy - R * 0.4, R * 0.1, cx, cy, R * 1.15);
    g.addColorStop(0, "#243140"); g.addColorStop(1, "#0B0F14");
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.fillStyle = g; ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,.16)"; ctx.lineWidth = 1;
    for (let la = -60; la <= 60; la += 30) {
      ctx.beginPath();
      for (let lo = -180; lo <= 180; lo += 8) {
        const p = this.project(la, lo); if (p[2] < -0.05) continue;
        lo === -180 ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1]);
      }
      ctx.stroke();
    }
    for (let lo = -180; lo < 180; lo += 30) {
      ctx.beginPath();
      for (let la = -90; la <= 90; la += 6) {
        const p = this.project(la, lo); if (p[2] < -0.05) continue;
        la === -90 ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1]);
      }
      ctx.stroke();
    }
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(255,255,255,.3)"; ctx.lineWidth = 1.2; ctx.stroke();
    const pin = (lat, lon, color, pulse) => {
      if (lat == null) return;
      const p = this.project(lat, lon); if (p[2] < 0) return;
      if (pulse) { ctx.beginPath(); ctx.arc(p[0], p[1], 7 + 2 * Math.sin(Date.now() / 300), 0, Math.PI * 2);
        ctx.strokeStyle = color + "55"; ctx.stroke(); }
      ctx.beginPath(); ctx.arc(p[0], p[1], 3.6, 0, Math.PI * 2); ctx.fillStyle = color; ctx.fill();
    };
    pin(this.rawLat, this.rawLon, "#30D158", false);
    pin(this.lat, this.lon, this.active ? "#FF453A" : "#FFD60A", true);
    ctx.fillStyle = "#9BA3AD"; ctx.font = "10px 'JetBrains Mono', monospace";
    ctx.fillText("drag to rotate · wheel to zoom", 8, h - 8);
  }
  update(frame, raw, active) {
    this.lat = frame.lat; this.lon = frame.lon;
    this.rawLat = raw && raw.lat; this.rawLon = raw && raw.lon;
    this.active = active; this.render();
  }
}
const globe = new Globe(document.getElementById("globe"));
window.globe = globe;
