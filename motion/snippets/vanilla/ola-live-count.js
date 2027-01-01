// Live numbers that change often (Dev Desk counts, the ML repo loss/mAP readouts).
// Ola re-targets mid-flight: a new value bends the curve, it does not restart.
// Load order (no bundler): <script src="vendor/ola.min.js"></script> first (classic script,
// sets window.Ola), then <script type="module"> that imports this file.
// ESM page instead: import Ola from 'https://cdn.jsdelivr.net/npm/ola@1.2.2/+esm' and pass it as opts.Ola.
import { reduceMotion } from './reduced-motion.js';

export function liveCount(el, start = 0, { ms = 600, fmt = (n) => Math.round(n).toLocaleString(), Ola = window.Ola } = {}) {
  el.style.fontVariantNumeric = 'tabular-nums';
  el.textContent = fmt(start);
  if (reduceMotion()) return { set: (v) => { el.textContent = fmt(v); }, stop() {} };
  const v = Ola({ value: start }, ms);
  let raf = 0, until = 0;
  const tick = (t) => { el.textContent = fmt(v.value); raf = t < until ? requestAnimationFrame(tick) : 0; };
  return {
    set(n) { v.set({ value: n }); until = performance.now() + ms + 50; if (!raf) raf = requestAnimationFrame(tick); },
    stop() { cancelAnimationFrame(raf); raf = 0; },
  };
}
