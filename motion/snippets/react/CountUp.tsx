// Dashboard card count-up. No layout shift: tabular figures and a fixed width in ch.
// Reduced motion: the effect writes the final value at once (first paint shows the start value).
// A new value re-targets from the number on screen now, not from the old target.
import { animate, useReducedMotion } from 'motion/react';
import { useEffect, useRef } from 'react';
import { MOTION } from './motion-tokens';

type Props = { value: number; format?: (n: number) => string; durationS?: number; from?: number };
const defaultFormat = (n: number) => Math.round(n).toLocaleString('en-US');

export function CountUp({ value, format = defaultFormat, durationS = MOTION.slow * 4, from = 0 }: Props) {
  const ref = useRef<HTMLSpanElement>(null);
  const shown = useRef(from); // the number on screen now
  const fmt = useRef(format);
  fmt.current = format; // a new format function never restarts the count
  const reduce = useReducedMotion();
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (reduce) { shown.current = value; el.textContent = fmt.current(value); return; }
    const ctl = animate(shown.current, value, {
      duration: durationS,
      ease: MOTION.ease,
      onUpdate: (n) => { shown.current = n; el.textContent = fmt.current(n); },
    });
    return () => ctl.stop();
  }, [value, reduce, durationS]);
  return (
    <span ref={ref} data-testid="count-up" data-motion data-final={format(value)}
      style={{ fontVariantNumeric: 'tabular-nums', display: 'inline-block', minWidth: `${format(value).length}ch` }}>
      {format(from)}
    </span>
  );
}
