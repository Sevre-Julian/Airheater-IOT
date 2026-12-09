// In-browser simulation of the air heater control loop.
// Same algorithms as the Python control application:
//   airheater_model.py, lowpass_filter.py and pi_controller.py
(function () {
  "use strict";

  const TS = 0.1;                 // sampling time [s]
  const KH = 3.5, THETA_T = 22.0, THETA_D = 2.0, TENV = 21.5;
  const TF = 0.5;                 // filter time constant [s]
  const WINDOW_S = 120;           // seconds shown in the chart
  const MAX_POINTS = WINDOW_S / TS;

  // ---------- Process model (forward Euler + FIFO delay) ----------
  class AirHeater {
    constructor() { this.reset(); }
    reset() {
      this.delay = new Array(Math.round(THETA_D / TS)).fill(0);
      this.T = TENV;
    }
    step(u) {
      u = Math.min(Math.max(u, 0), 5);
      const uDelayed = this.delay.shift();
      this.delay.push(u);
      this.T += (TS / THETA_T) * (-this.T + KH * uDelayed + TENV);
    }
    measure(noiseStd) {
      // Box-Muller for Gaussian noise
      const g = Math.sqrt(-2 * Math.log(1 - Math.random())) * Math.cos(2 * Math.PI * Math.random());
      return this.T + noiseStd * g;
    }
  }

  // ---------- First-order low-pass filter ----------
  class LowPass {
    constructor(tf, ts) { this.a = ts / (tf + ts); this.y = null; }
    update(x) { this.y = this.y === null ? x : (1 - this.a) * this.y + this.a * x; return this.y; }
  }

  // ---------- PI controller with conditional-integration anti-windup ----------
  class PI {
    constructor(kp, ti) { this.kp = kp; this.ti = ti; this.integral = 0; }
    update(r, y) {
      const e = r - y;
      const candidate = this.integral + (this.kp * TS / this.ti) * e;
      const uUnsat = this.kp * e + candidate;
      const u = Math.min(Math.max(uUnsat, 0), 5);
      const satHigh = uUnsat > 5 && e > 0;
      const satLow = uUnsat < 0 && e < 0;
      if (!(satHigh || satLow)) this.integral = candidate;
      return u;
    }
  }

  // ---------- UI ----------
  const $ = (id) => document.getElementById(id);
  const canvas = $("chart");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");

  const plant = new AirHeater();
  let lpf = new LowPass(TF, TS);
  const pi = new PI(2.30, 6.44);
  let data = [];
  let t = 0, paused = false;

  const state = { sp: 28, manual: false, um: 2, noise: 0.1, speed: 4 };

  function bind(id, key, fmt, outId) {
    const el = $(id);
    const apply = () => { state[key] = parseFloat(el.value); if (outId) $(outId).textContent = fmt(state[key]); };
    el.addEventListener("input", apply);
    apply();
  }
  bind("sp", "sp", (v) => v.toFixed(1), "spVal");
  bind("um", "um", (v) => v.toFixed(1), "umVal");
  bind("noise", "noise", (v) => v.toFixed(2), "noiseVal");
  bind("speed", "speed", (v) => v.toFixed(0), "speedVal");

  document.querySelectorAll('input[name="mode"]').forEach((r) => r.addEventListener("change", () => {
    const manual = document.querySelector('input[name="mode"]:checked').value === "manual";
    if (!manual && state.manual) pi.integral = state.um;   // bumpless transfer to auto
    state.manual = manual;
    $("um").disabled = !manual;
  }));

  function readTuning() {
    const kp = parseFloat($("kp").value), ti = parseFloat($("ti").value);
    if (kp > 0 && ti > 0) { pi.kp = kp; pi.ti = ti; }      // integral kept: bumpless retuning
  }
  $("kp").addEventListener("change", readTuning);
  $("ti").addEventListener("change", readTuning);

  $("pause").addEventListener("click", () => {
    paused = !paused;
    $("pause").textContent = paused ? "Resume" : "Pause";
  });
  $("reset").addEventListener("click", () => {
    plant.reset(); lpf = new LowPass(TF, TS); pi.integral = 0; data = []; t = 0;
  });

  function simStep() {
    const raw = plant.measure(state.noise);
    const filt = lpf.update(raw);
    const u = state.manual ? state.um : pi.update(state.sp, filt);
    plant.step(u);
    data.push({ t, raw, filt, r: state.sp, u });
    if (data.length > MAX_POINTS) data.shift();
    t += TS;
  }

  // ---------- Chart drawing (no external libraries) ----------
  function draw() {
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const pad = { l: 46, r: 46, t: 28, b: 30 };
    const pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
    const tMax = Math.max(t, WINDOW_S), tMin = tMax - WINDOW_S;
    const yMin = 20, yMax = 40;
    const x = (tt) => pad.l + ((tt - tMin) / WINDOW_S) * pw;
    const yT = (v) => pad.t + (1 - (v - yMin) / (yMax - yMin)) * ph;
    const yU = (v) => pad.t + (1 - v / 5) * ph;

    // grid and axes
    ctx.font = "12px Segoe UI, Arial, sans-serif";
    ctx.strokeStyle = "#e6eaf0"; ctx.fillStyle = "#5b6878"; ctx.lineWidth = 1;
    for (let v = yMin; v <= yMax; v += 2) {
      ctx.beginPath(); ctx.moveTo(pad.l, yT(v)); ctx.lineTo(pad.l + pw, yT(v)); ctx.stroke();
      ctx.textAlign = "right"; ctx.fillText(v, pad.l - 6, yT(v) + 4);
      ctx.textAlign = "left"; ctx.fillText(((v - yMin) / 4).toFixed(1), pad.l + pw + 6, yT(v) + 4);
    }
    ctx.textAlign = "center";
    for (let s = Math.ceil(tMin / 20) * 20; s <= tMax; s += 20) ctx.fillText(s + " s", x(s), h - 8);
    ctx.save(); ctx.translate(12, pad.t + ph / 2); ctx.rotate(-Math.PI / 2); ctx.fillText("Temperature [°C]", 0, 0); ctx.restore();
    ctx.save(); ctx.translate(w - 10, pad.t + ph / 2); ctx.rotate(Math.PI / 2); ctx.fillText("u [V]", 0, 0); ctx.restore();

    function line(get, yf, color, width, dash) {
      if (data.length < 2) return;
      ctx.beginPath(); ctx.strokeStyle = color; ctx.lineWidth = width; ctx.setLineDash(dash || []);
      data.forEach((p, i) => { const px = x(p.t), py = yf(get(p)); i ? ctx.lineTo(px, py) : ctx.moveTo(px, py); });
      ctx.stroke(); ctx.setLineDash([]);
    }
    line((p) => p.raw, yT, "rgba(11,92,173,0.25)", 1);
    line((p) => p.u, yU, "#e07b00", 1.5);
    line((p) => p.r, yT, "#d62828", 1.5, [6, 4]);
    line((p) => p.filt, yT, "#0b5cad", 2.2);

    // legend
    const items = [["Filtered", "#0b5cad"], ["Raw", "rgba(11,92,173,0.35)"], ["Set point", "#d62828"], ["u (right axis)", "#e07b00"]];
    let lx = pad.l;
    ctx.textAlign = "left";
    items.forEach(([label, color]) => {
      ctx.fillStyle = color; ctx.fillRect(lx, 9, 14, 4);
      ctx.fillStyle = "#1d2733"; ctx.fillText(label, lx + 18, 15);
      lx += ctx.measureText(label).width + 34;
    });
  }

  function updateKpis() {
    const last = data[data.length - 1];
    if (!last) return;
    $("kT").textContent = last.filt.toFixed(2) + " °C";
    $("kR").textContent = last.r.toFixed(1) + " °C";
    $("kU").textContent = last.u.toFixed(2) + " V";
    const recent = data.slice(-600);
    const mae = recent.reduce((s, p) => s + Math.abs(p.r - p.filt), 0) / recent.length;
    $("kE").textContent = mae.toFixed(2) + " °C";
  }

  let last = performance.now(), acc = 0;
  function frame(now) {
    const dt = Math.min((now - last) / 1000, 0.25);
    last = now;
    if (!paused) {
      acc += dt * state.speed;
      while (acc >= TS) { simStep(); acc -= TS; }
    }
    draw(); updateKpis();
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
})();
