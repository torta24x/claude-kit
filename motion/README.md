# Motion Guide

Research and implementation guide for UI motion. 
Use it in any repo, on any account. It needs no other context.
Live demos of all 15 repos: the Motion Gallery page (__ARTIFACT_URL__).
Copy-ready code: [snippets/](snippets/) beside this file.

## 1. Big picture (3 picks, 4 "use when", 8 skips)

```mermaid
flowchart LR
  Q{Where does the motion run?} -->|React app: the product| M[Motion 14.14.0<br>motion/react]
  Q -->|Vanilla page: artifact pages,<br>Dev Desk, the ML repo| A[anime.js 5.0.0]
  Q -->|A number that changes often| O[Ola 1.2.2]
  Q -->|Designer gives an After Effects file| L[lottie-web 5.13.0]
  Q -->|Export an animation as GIF| G[gifenc 1.0.3]
  Q -->|Drag-and-drop canvas editor| K[Konva 10.12.0]
  Q -->|Offline explainer video| N[Manim 0.22.1]
```

- Picks (3), each with the reason:
  - **Motion** for React. Official React API, spring and layout animation, one switch
    for reduced motion (`MotionConfig reducedMotion="user"`). MIT.
  - **anime.js** for pages with no React. Timeline, stagger, SVG path follow
    (`createMotionPath`), one ESM file to vendor. MIT. 45 kB gz for the full bundle.
  - **Ola** for live numbers. 0.7 kB gz. A new value bends the curve mid-flight, it does
    not restart. MIT.
- Use when (4): lottie-web, gifenc, Konva, Manim. Only for the case named in section 4.
- Skip (8): Remotion, remotion-dev/skills, Motion Canvas, Lume, TweenJS, Two.js, Shifty,
  affectUI Pro. Reasons in section 3.
- Rule for all: CSS transitions first. Add a library only when CSS cannot do the job
  (spring, sequence, path follow, re-targeting, exit animation in React).

## 2. Motion tokens (4 values, copy into every repo)

| Token | Value | Use |
|---|---|---|
| `--t-fast` | 100 ms | hover, press, chip toggle |
| `--t-base` | 150 ms | row enter, tab underline, fade |
| `--t-slow` | 200 ms | drawer, dialog, panel |
| `--ease` | `cubic-bezier(.2,.8,.4,1)` | all of the above |

- Source: the product `packages/ui/src/tokens.ts` (lines 24, 74-76).
- Motion reads seconds: [snippets/react/motion-tokens.ts](snippets/react/motion-tokens.ts).
- Vanilla reads ms: [snippets/vanilla/reduced-motion.js](snippets/vanilla/reduced-motion.js).
- Longer is allowed only for ambient loops (flow dot 1.2 s per edge, count-up 0.8 s).

## 3. Research: 15 repos (owner sent 14 cut names; remotion-dev/s... = 2 candidates)

| # | Repo | Runtime | Size gz | Licence | Verdict | Why |
|---|---|---|---|---|---|---|
| 1 | [motiondivision/motion](https://github.com/motiondivision/motion) | DOM, SVG (WAAPI + JS) | 71.8 kB full (measured on 15.0.3); tree-shaken less | MIT. Motion+ is a separate paid add-on, not needed | **pick** | best React fit |
| 2 | [juliangarnier/anime](https://github.com/juliangarnier/anime) | DOM, SVG, JS objects | 45.5 kB full ESM (5.0.0) | MIT | **pick** | best vanilla fit |
| 3 | [franciscop/ola](https://github.com/franciscop/ola) | numbers | 0.7 kB | MIT | **pick** | live count-up |
| 4 | [airbnb/lottie-web](https://github.com/airbnb/lottie-web) | SVG, canvas | 46.7 kB light, 76.6 full | MIT | use when | needs designer files; slow repo |
| 5 | [mattdesl/gifenc](https://github.com/mattdesl/gifenc) | canvas to GIF | 3.8 kB | MIT | use when | GIF export only; last release 2021 |
| 6 | [konvajs/konva](https://github.com/konvajs/konva) | canvas 2D | 57.1 kB | MIT (GitHub shows NOASSERTION: two copyright names) | use when | canvas editor only |
| 7 | [ManimCommunity/manim](https://github.com/ManimCommunity/manim) | Python, renders video | n/a | MIT | use when | offline maths clips |
| 8 | [remotion-dev/remotion](https://github.com/remotion-dev/remotion) | React, renders video | ~190 kB with React | **Paid company licence** at 4+ people | skip | licence cost |
| 9 | [remotion-dev/skills](https://github.com/remotion-dev/skills) | agent skills (Markdown) | n/a | no licence file | skip | only useful with Remotion |
| 10 | [motion-canvas/motion-canvas](https://github.com/motion-canvas/motion-canvas) | editor, renders video | ~100 kB | MIT | skip | last stable release Dec 2024 |
| 11 | [flohoeller/affectui](https://github.com/flohoeller/affectui) | React 19 + shadcn copy-in | per file | MIT free items; **Agent Tree and Trace are paid Pro** | skip (idea source) | needs React 19; the product uses 18.3.1 |
| 12 | [jonobr1/two.js](https://github.com/jonobr1/two.js) | SVG, canvas, WebGL | 52.8 kB | MIT | skip | no need for a 2D scene graph |
| 13 | [jeremyckahn/shifty](https://github.com/jeremyckahn/shifty) | tween clock | 5.8 kB | MIT | skip | anime.js covers it |
| 14 | [lume/lume](https://github.com/lume/lume) | WebGL custom elements | 376 kB | MIT | skip | alpha; CDN build broken; fresh install breaks |
| 15 | [CreateJS/TweenJS](https://github.com/CreateJS/TweenJS) | JS objects | 8.5 kB | MIT | skip | no push since 2023-12 |

Licence detail:
- Remotion ([pricing](https://www.remotion.dev/docs/license/pricing)): free for individuals,
  non-profits and for-profit teams of up to 3. A bigger company pays: Creators $25 per
  seat per month; Automators $0.01 per render, $100 per month minimum; Enterprise from
  $500 per month. Player inside a product counts as Automators.
- affectUI ([pricing](https://www.affectui.com/pricing)): 75 free items are MIT. The
  headline Agent Tree and Trace Waterfall are Pro (paid), not in the repo.
- Motion: the core is MIT. Motion+ is a separate paid product. The picks use only the core.

Facts checked on 2026-12-17 from GitHub API, npm registry and each README.
- Pins are not the latest on purpose: each pin is at least 2 weeks old (artifact CDN rule and
  stability). Latest on 2026-12-17: motion 15.0.3, animejs 5.1.0, konva 10.14.0, two.js 0.8.26.
Raw notes per repo (JSON): `__OPS_DIR__/motion/research/<A|B|C|D>/<slug>.json` on the build server.

## 4. What to use where (12 places)

### 4.1 The product (React 18.3.1, Vite, Tailwind 4): 6 places
| Place | Use | Snippet |
|---|---|---|
| App root | `MotionRoot` once: reduced motion + default 150 ms | [MotionRoot.tsx](snippets/react/MotionRoot.tsx) |
| Dashboard card count-up | Motion `animate(from, to, {onUpdate})` | [CountUp.tsx](snippets/react/CountUp.tsx) |
| Approval and workflow flows | SVG paths + dot walks edges, reached node pulses | [FlowDot.tsx](snippets/react/FlowDot.tsx) |
| Datagrid row enter | only new rows, opacity + 4 px rise, 150 ms | [RowEnter.tsx](snippets/react/RowEnter.tsx) |
| Side drawer and tabs | drawer slide 200 ms; tab underline `layoutId` 150 ms | [DrawerTabs.tsx](snippets/react/DrawerTabs.tsx) |
| 3D page (three.js) | keep three.js; tween the camera with Motion `animate(0,1,{onUpdate})` | section 5, step 7 |

- Flow nodes and stages come from the workflow config. Never hardcode stage names.
- Virtualised grids: no `motion.tr`; add the CSS class in
  [row-flash.css](snippets/vanilla/row-flash.css) to new row ids.
- Keep the product laws: dropdown keys, scrollport, frame sheet. Motion never moves the
  scrollport top or a column edge (pin SET-T21 must stay green).

### 4.2 Vanilla pages: 4 places
| Place | Use | Snippet |
|---|---|---|
| Artifact pages | anime.js from `cdn.jsdelivr.net/npm/animejs@5.0.0/+esm`: flow dot, stagger reveal | [anime-flow-dot.js](snippets/vanilla/anime-flow-dot.js) |
| Dev Desk graph (`public/flow.js`, `chainflow.js`) | vendor `anime.esm.min.js`; dot walks the chain edges | [anime-flow-dot.js](snippets/vanilla/anime-flow-dot.js) |
| Dev Desk live counts | Ola re-targets as counts change | [ola-live-count.js](snippets/vanilla/ola-live-count.js) |
| the ML repo web UI (stdlib server, no bundler) | vendor anime.js + Ola into `app/`; loss and mAP readouts | [ola-live-count.js](snippets/vanilla/ola-live-count.js) |

### 4.3 Special cases: 2 places
| Place | Use |
|---|---|
| Dev Desk handoff GIF, reports | gifenc: [gif-export.js](snippets/vanilla/gif-export.js) |
| the ML repo explainer clips (Fourier, epicycles) | Manim, rendered offline to WebM, shown with `<video>` |

## 5. Implement it: step list (10 steps, any repo)

1. Read sections 1, 2 and 4. Pick the row for your place.
2. React repo: `pnpm add motion@14.14.0` (or `npm i motion@14.14.0`).
   Vanilla repo with no bundler:
   `curl -o vendor/anime.esm.min.js https://cdn.jsdelivr.net/npm/animejs@5.0.0/dist/bundles/anime.esm.min.js`
   and `curl -o vendor/ola.min.js https://cdn.jsdelivr.net/npm/ola@1.2.2/ola.min.js`
   (gifenc only if needed: `curl -o vendor/gifenc.esm.js https://cdn.jsdelivr.net/npm/gifenc@1.0.3/dist/gifenc.esm.js`).
   Load order on a no-bundler page: `<script src="vendor/ola.min.js">` (classic, sets
   `window.Ola`), then `<script type="module">` for the snippet files.
   motion@14.14.0 brings motion-dom and motion-utils 14.14.0; peer React 18 or 19.
   Artifact page: import from `https://cdn.jsdelivr.net/npm/animejs@5.0.0/+esm`.
3. Copy the snippets into one folder (the product: `packages/ui/src/motion/`; vanilla: next to
   `vendor/`). Set the four values in `motion-tokens.ts` (or `reduced-motion.js`) to your
   tokens. Colours in the React snippets are the product tokens (`--brand`, `--border`, `--text`,
   `--bg`); map them to your repo's names.
4. React: wrap the app root in `MotionRoot`. Vanilla: call `reduceMotion()` before each
   animation and skip it when true.
5. Copy the snippet for your place. Feed it real data from config, not literals.
6. Use transform and opacity only. Never animate width, height, top or left (layout shift).
7. 3D page: keep three.js. Camera move: `animate(0, 1, { duration: 0.6, onUpdate: f =>
   camera.position.lerpVectors(a, b, f) })`. Under reduced motion, jump to `b`.
8. Write the tests first (section 6). See them fail. Then build until green.
   Test installs: `pnpm add -D vitest@3.2.4 jsdom@26.1.0 @testing-library/react@16.3.0
   @playwright/test` (vitest `environment: 'jsdom'`). Mark each animated element with
   `data-motion` (the snippets do it); the gates read that attribute.
9. Mutation check: delete the reduced-motion branch; unit test 1 and gate 1 must go red.
   Put it back.
10. Add a What's New entry if the repo has one. Record the version pin in the repo docs.

## 6. Tests (3 gates + 1 unit)

| # | Gate | Pass rule | File |
|---|---|---|---|
| 1 | Reduced motion | no flow dot, final values at once, no `data-motion` element changes in 800 ms, 0 running animations | [motion-reduced.spec.ts](snippets/tests/motion-reduced.spec.ts) |
| 1b | Motion on | `data-motion` elements change in 300 ms (stops a false green on gate 1) | same file |
| 2 | No layout shift | CLS under 0.01 over 2.5 s after load (Chromium) | same file |
| 3 | Frame budget | p95 frame under 20 ms over 2 s while animating (Chromium) | same file |
| 4 | Unit: CountUp | reduced motion shows final at once; width reserved in ch | [CountUp-reduced.test.tsx](snippets/tests/CountUp-reduced.test.tsx), [CountUp-motion.test.tsx](snippets/tests/CountUp-motion.test.tsx) |

- Rename IDs to the repo scheme (the product repo: `<AREA>-T<n>`, one ID per file, header with
  the owner's words).
- Run gate 3 on a quiet machine (the build server load under 18). Do not widen the 20 ms bound;
  move the run to a quieter time instead.
- `useReducedMotion` reads the OS setting at page load. A change while the page is open
  takes effect after reload.

## 7. Risk per pick (3 picks, 4 use-when)

| Pick | Licence | Size | Risk | Control |
|---|---|---|---|---|
| Motion 14.14.0 | MIT | ~30-70 kB gz by use (guess) | v15 came out 2026-12-04 (new major) | stay on 14.14.0; test v15 after 2027-01 |
| anime.js 5.0.0 | MIT | 45.5 kB gz full | fast majors (v3, v4, v5 in 2 years) | vendor one file; pin; no auto update |
| Ola 1.2.2 | MIT | 0.7 kB | one maintainer | 60 lines; easy to fork |
| lottie-web 5.13.0 | MIT | 47-77 kB | slow repo, 860+ open issues | only with designer files; light build |
| gifenc 1.0.3 | MIT | 3.8 kB | no release since 2021 | small; fork if needed |
| Konva 10.12.0 | MIT | 57 kB | none known | only for a canvas editor |
| Manim 0.22.1 | MIT | n/a | needs Python 3.11+ and python3.12-dev on the build server | render offline only |

## 8. Status and open items (2)

- Manim clip not made yet. the build server lacks `python3.12-dev` (pycairo build fails).
  Fix: `sudo apt install python3.12-dev`, then rerun the render.
- Docker on the build server answers 500 (Docker socket), so the Manim Docker image was
  not an option either.
