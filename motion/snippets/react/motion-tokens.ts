// Motion tokens. Values copy the product packages/ui/src/tokens.ts (--t-fast, --t-base, --t-slow, --ease).
// Another repo: change only the four numbers below to match its own tokens.
export const MOTION = {
  fast: 0.1, // 100 ms: hover, press, chip toggle
  base: 0.15, // 150 ms: row enter, tab underline, fade
  slow: 0.2, // 200 ms: drawer, dialog, page panel
  ease: [0.2, 0.8, 0.4, 1] as const, // cubic-bezier(.2,.8,.4,1)
} as const;

// Motion reads seconds. CSS reads ms. Keep both in one place.
export const ms = (s: number) => Math.round(s * 1000);
