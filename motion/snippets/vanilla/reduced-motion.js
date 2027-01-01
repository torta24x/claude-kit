// One check for every vanilla page (artifact pages, Dev Desk, the ML repo).
export const reduceMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
// Run fn only while el is on screen. Returns a stop function.
export function whileVisible(el, start, stop) {
  const io = new IntersectionObserver(([e]) => (e.isIntersecting ? start() : stop()));
  io.observe(el);
  return () => { io.disconnect(); stop(); };
}
// ms. Ease for anime.js: import { cubicBezier } from 'animejs'; ease: cubicBezier(.2, .8, .4, 1)
export const T = { fast: 100, base: 150, slow: 200 };
