// Side drawer slide (200 ms) and a tab underline that glides between tabs (150 ms).
// Reduced motion: MotionConfig makes x instant, so the drawer only fades; the underline jumps.
// Colour: the product --brand. Another repo: map to its own token.
import { AnimatePresence, LayoutGroup, motion } from 'motion/react';
import { MOTION } from './motion-tokens';

export function Drawer({ open, onClose, children }: { open: boolean; onClose: () => void; children: React.ReactNode }) {
  return (
    <AnimatePresence>
      {open && (
        <motion.aside key="drawer" role="dialog" aria-modal="false"
          initial={{ x: '100%', opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={{ x: '100%', opacity: 0 }}
          transition={{ duration: MOTION.slow, ease: MOTION.ease }}
          onKeyDown={(e) => { if (e.key === 'Escape') onClose(); }}
          style={{ position: 'fixed', top: 0, right: 0, bottom: 0, width: 'var(--util-w, 37vw)' }}>
          {children}
        </motion.aside>
      )}
    </AnimatePresence>
  );
}

// id: unique per tab bar on the page, so two bars never share one underline.
export function Tabs({ id, tabs, active, onPick }: { id: string; tabs: { id: string; label: string }[]; active: string; onPick: (id: string) => void }) {
  return (
    <LayoutGroup id={id}>
      <div role="tablist" style={{ display: 'flex', gap: 16 }}>
        {tabs.map((t) => (
          <button key={t.id} role="tab" aria-selected={t.id === active} onClick={() => onPick(t.id)}
            style={{ position: 'relative', padding: '8px 0', background: 'none', border: 0 }}>
            {t.label}
            {t.id === active && (
              <motion.span layoutId="tab-underline" transition={{ duration: MOTION.base, ease: MOTION.ease }}
                style={{ position: 'absolute', left: 0, right: 0, bottom: -1, height: 2, background: 'var(--brand)' }} />
            )}
          </button>
        ))}
      </div>
    </LayoutGroup>
  );
}
