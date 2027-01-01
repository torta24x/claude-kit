// Flow diagram with a dot walking the edges (artifact pages, Dev Desk graph, the ML repo docs).
// No bundler: load this file with <script type="module">. Vendor file from README step 2.
// Artifact page: replace the import path with https://cdn.jsdelivr.net/npm/animejs@5.0.0/+esm
import { animate, createMotionPath } from './vendor/anime.esm.min.js';
import { reduceMotion } from './reduced-motion.js';

// svg: the <svg>; edgeSel: selector of edge <path>s in order; onArrive(i) pulses node i+1.
export function walkEdges(svg, edgeSel, { stepMs = 1200, color = 'currentColor', onArrive = () => {} } = {}) {
  if (reduceMotion()) return () => {};
  const edges = [...svg.querySelectorAll(edgeSel)];
  if (!edges.length) return () => {};
  const dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
  dot.setAttribute('r', '5'); dot.setAttribute('fill', color); dot.setAttribute('data-motion', '');
  svg.appendChild(dot);
  let i = 0, cur, stopped = false;
  const step = () => {
    if (stopped) return;
    const { translateX, translateY } = createMotionPath(edges[i]);
    cur = animate(dot, { translateX, translateY, duration: stepMs, ease: 'linear',
      onComplete: () => { onArrive(i); i = (i + 1) % edges.length; step(); } });
  };
  step();
  return () => { stopped = true; cur?.pause(); dot.remove(); };
}
