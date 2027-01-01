// Vitest (environment: jsdom). Motion on: starts at the start value, width reserved,
// reaches the final value. Mutation check: make CountUp render format(value) as the start
// text; the first assertion must go red.
import { render, screen, waitFor } from '@testing-library/react';
import { expect, it, vi } from 'vitest';

vi.stubGlobal('matchMedia', (q: string) => ({
  matches: false, media: q, onchange: null,
  addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, dispatchEvent: () => false,
}));
const { CountUp } = await import('../react/CountUp');

it('motion on: 0 first, 5ch reserved, then 1,949', async () => {
  render(<CountUp value={1949} durationS={0.2} />);
  const el = screen.getByTestId('count-up');
  expect(el.textContent).toBe('0');
  expect(el.style.minWidth).toBe('5ch');
  await waitFor(() => expect(el.textContent).toBe('1,949'), { timeout: 2000 });
});
