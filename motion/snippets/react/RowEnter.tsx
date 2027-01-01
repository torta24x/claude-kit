// Datagrid row enter: only rows ADDED after first paint fade and rise 4 px.
// Transform + opacity only, so no layout shift. Never animate the first load (big lists).
import { AnimatePresence, motion } from 'motion/react';
import { useEffect, useRef } from 'react';
import { MOTION } from './motion-tokens';

type Row = { id: string; cells: React.ReactNode[] };

export function AnimatedRows({ rows }: { rows: Row[] }) {
  const first = useRef(true);
  const initial = first.current ? false : { opacity: 0, y: 4 };
  useEffect(() => { first.current = false; }, []);
  return (
    <AnimatePresence initial={false}>
      {rows.map((r) => (
        <motion.tr key={r.id} initial={initial} animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, transition: { duration: MOTION.fast } }}
          transition={{ duration: MOTION.base, ease: MOTION.ease }}>
          {r.cells.map((c, i) => <td key={i}>{c}</td>)}
        </motion.tr>
      ))}
    </AnimatePresence>
  );
}
// Virtualised grid (TanStack Virtual, AG Grid): skip motion.tr. Add a CSS class to new
// row ids for one 150 ms keyframe instead (see vanilla/row-flash.css).
