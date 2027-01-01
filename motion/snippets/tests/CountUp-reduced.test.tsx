// Vitest (environment: jsdom) + @testing-library/react.
// Install: pnpm add -D vitest@3.2.4 jsdom@26.1.0 @testing-library/react@16.3.0
// One file per mode: motion reads prefers-reduced-motion once per process, and vitest
// isolates files, so each file sets the OS setting before motion loads.
// Mutation check: delete the `if (reduce) {...}` line in CountUp. This test must go red
// (the text stays at the start value '0'; the final value comes frames later).
import { render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';

vi.stubGlobal('matchMedia', (q: string) => ({
  matches: q.includes('reduce'), media: q, onchange: null,
  addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, dispatchEvent: () => false,
}));
const { CountUp } = await import('../react/CountUp');

it('reduced motion: final value right after render', () => {
  render(<CountUp value={1949} />);
  expect(screen.getByTestId('count-up').textContent).toBe('1,949');
});
