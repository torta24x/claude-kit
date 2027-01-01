// Playwright. Three gates for any animated page. Chromium only (layout-shift entries exist
// only there). Rename the IDs to the repo scheme (the product repo: `<AREA>-T<n>`, one ID per file,
// e2e/<area>/<area>-t<n>-<slug>.spec.ts, header with the owner's words).
// Contract with the page: every animated element carries a data-motion attribute
// (the snippets set it). MOTION_PAGE = path of the page under test.
import { expect, test } from '@playwright/test';

const PAGE = process.env.MOTION_PAGE ?? '/';
test.skip(({ browserName }) => browserName !== 'chromium', 'layout-shift and frame timing: Chromium only');

// What the page shows for all data-motion elements: text + transform + position.
const snap = () => [...document.querySelectorAll('[data-motion]')].map((e) => {
  const r = e.getBoundingClientRect();
  return `${e.textContent}|${getComputedStyle(e).transform}|${Math.round(r.x)},${Math.round(r.y)}|${e.getAttribute('cx')},${e.getAttribute('cy')}`;
}).join('\n');

test.describe('motion gates', () => {
  test('1 reduced motion: nothing moves, final values shown', async ({ browser }) => {
    const ctx = await browser.newContext({ reducedMotion: 'reduce' });
    const page = await ctx.newPage();
    await page.goto(PAGE);
    await page.waitForLoadState('networkidle');
    expect(await page.getByTestId('flow-dot').count()).toBe(0);
    for (const el of await page.getByTestId('count-up').all()) {
      await expect(el).toHaveText((await el.getAttribute('data-final')) ?? '', { timeout: 100 });
    }
    const a = await page.evaluate(snap);
    await page.waitForTimeout(800);
    expect(await page.evaluate(snap)).toBe(a); // catches rAF loops (Motion, anime.js), not only WAAPI
    expect(await page.evaluate(() => document.getAnimations().filter((x) => x.playState === 'running').length)).toBe(0);
    await ctx.close();
  });

  test('1b motion on: the page does animate (guards a false green on gate 1)', async ({ page }) => {
    await page.goto(PAGE);
    await page.waitForLoadState('networkidle');
    expect(await page.locator('[data-motion]').count()).toBeGreaterThan(0);
    const a = await page.evaluate(snap);
    await page.waitForTimeout(300);
    expect(await page.evaluate(snap)).not.toBe(a);
  });

  test('2 no layout shift while it animates (CLS < 0.01, load shifts excluded)', async ({ page }) => {
    await page.goto(PAGE);
    await page.waitForLoadState('networkidle');
    const cls = await page.evaluate(() => new Promise<number>((done) => {
      let sum = 0;
      new PerformanceObserver((l) => {
        for (const e of l.getEntries() as any[]) if (!e.hadRecentInput) sum += e.value;
      }).observe({ type: 'layout-shift' }); // no buffered: only shifts from now on
      setTimeout(() => done(sum), 2500);
    }));
    expect(cls).toBeLessThan(0.01);
  });

  test('3 frame budget while animating: p95 frame under 20 ms for 2 s', async ({ page }) => {
    await page.goto(PAGE);
    await page.waitForLoadState('networkidle');
    expect(await page.locator('[data-motion]').count()).toBeGreaterThan(0); // measure only a moving page
    const p95 = await page.evaluate(() => new Promise<number>((done) => {
      const d: number[] = []; let last = performance.now(); const end = last + 2000;
      const f = (t: number) => { d.push(t - last); last = t; if (t < end) requestAnimationFrame(f); else {
        d.sort((x, y) => x - y); done(d[Math.floor(d.length * 0.95)]); } };
      requestAnimationFrame(f);
    }));
    expect(p95).toBeLessThan(20); // 60 Hz = 16.7 ms. Run on a quiet box (the build server load under 18).
  });
});
