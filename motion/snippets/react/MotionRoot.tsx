// Put once at the app root. reducedMotion="user" makes every motion component obey
// the OS "reduce motion" setting: transforms stop, opacity changes stay.
import { MotionConfig } from 'motion/react';
import type { ReactNode } from 'react';
import { MOTION } from './motion-tokens';

export function MotionRoot({ children }: { children: ReactNode }) {
  return (
    <MotionConfig reducedMotion="user" transition={{ duration: MOTION.base, ease: MOTION.ease }}>
      {children}
    </MotionConfig>
  );
}
