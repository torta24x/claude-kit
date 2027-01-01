// Approval / workflow flow: a dot walks the edges in order, the node it reaches pulses.
// Nodes come from the workflow config (never hardcoded stage names).
// Colours: the product tokens --brand --border --text --bg. Another repo: map to its own tokens.
// Reduced motion: no dot (not rendered), the current node keeps a solid ring.
import { animate, useReducedMotion } from 'motion/react';
import { useEffect, useRef, useState } from 'react';

export type FlowNode = { id: string; label: string; x: number; y: number };
type Props = { nodes: FlowNode[]; current?: string; stepS?: number };
const W = 140, H = 44;

export function FlowDot({ nodes, current, stepS = 1.2 }: Props) {
  const reduce = useReducedMotion();
  const paths = useRef<(SVGPathElement | null)[]>([]);
  const dot = useRef<SVGCircleElement>(null);
  const [hit, setHit] = useState<{ id: string; n: number } | null>(null);
  const edges = nodes.slice(1).map((b, i) => {
    const a = nodes[i];
    return `M${a.x + W} ${a.y + H / 2} L${b.x} ${b.y + H / 2}`;
  });
  const key = nodes.map((n) => `${n.id}:${n.x}:${n.y}`).join('|');
  useEffect(() => {
    if (reduce || edges.length === 0) return;
    let i = 0, n = 0, stop = false, ctl: { stop: () => void } | undefined;
    const run = () => {
      const p = paths.current[i];
      if (!p || stop) return;
      const len = p.getTotalLength();
      ctl = animate(0, 1, {
        duration: stepS, ease: 'linear',
        onUpdate: (f) => {
          const pt = p.getPointAtLength(len * f);
          dot.current?.setAttribute('cx', String(pt.x));
          dot.current?.setAttribute('cy', String(pt.y));
        },
        onComplete: () => { setHit({ id: nodes[i + 1].id, n: ++n }); i = (i + 1) % edges.length; run(); },
      });
    };
    run();
    return () => { stop = true; ctl?.stop(); };
  }, [reduce, key, stepS]);
  if (nodes.length === 0) return null;
  const vbW = Math.max(...nodes.map((n) => n.x)) + W + 8;
  const vbH = Math.max(...nodes.map((n) => n.y)) + H + 8;
  return (
    <svg viewBox={`0 0 ${vbW} ${vbH}`} role="img" aria-label="Workflow steps" style={{ width: '100%', height: 'auto' }}>
      {edges.map((d, i) => (
        <path key={i} ref={(el) => { paths.current[i] = el; }} d={d}
          fill="none" stroke="var(--border)" strokeWidth={1.5} strokeDasharray="5 4" />
      ))}
      {nodes.map((n) => (
        <g key={n.id} data-node={n.id}>
          <rect key={hit?.id === n.id ? `hit-${hit.n}` : 'idle'} x={n.x} y={n.y} width={W} height={H} rx={6} fill="var(--bg)"
            stroke={n.id === current ? 'var(--brand)' : 'var(--border)'}
            strokeWidth={n.id === current ? 2.5 : 1.5}
            style={hit?.id === n.id && !reduce ? { animation: 'flowhit .8s ease' } : undefined} />
          <text x={n.x + 12} y={n.y + 27} fill="var(--text)" fontSize={13}>{n.label}</text>
        </g>
      ))}
      {!reduce && edges.length > 0 && (
        <circle ref={dot} data-testid="flow-dot" data-motion r={5} fill="var(--brand)"
          cx={nodes[0].x + W} cy={nodes[0].y + H / 2} />
      )}
      <style>{'@keyframes flowhit{30%{stroke-width:5}}'}</style>
    </svg>
  );
}
