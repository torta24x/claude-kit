# CI traps: what made runs red, and the check that catches it here first

Read before the first line of code; run the guard set before each merge. Source: the last 14 days of red runs of a desk repo (38 test runs, 13 browser runs) and the lessons table of an app repo (78 rows).

## The top causes
| # | Cause | How often | The check that catches it in minutes |
|---|---|---|---|
| 1 | A guard test that pins a list nobody updated: routes, page files, timers, config keys a page reads, words in docs, line length | 14 of 38 test runs | the guard set (below), before each merge |
| 2 | A built file is stale (a bundle made from source that changed) | 10 | run the bundle script after every change of its sources; the guard set compares |
| 3 | A helper file under test/ is picked up as a test | 12, one cause | helpers live in test/fixtures or test/helpers; run the same glob as CI once: node --test test/*.test.mjs |
| 4 | A test measures time on a busy machine (a limit in ms, a fixed wait) | 6, and most reds of the app repo | wait for a condition, never for a time; no upper limit under 10 s; hold runs while the load is over the limit |
| 5 | Frozen answers changed by accident (a new key, another count) | 3 | the frozen-answers test of the area; a wanted change is named in the test, never re-recorded in silence |
| 6 | A browser run looks for an old word or a control that moved | 8 browser runs | change the words of the page and of its browser script in the same commit; locate by test id |
| 7 | A module or program is there on this machine and not on the runner | 3 | run the clean-container walk once per feature |
| 8 | Two tests take the same port | seen twice this week | ask the system for a free port at the moment of use, and try again on "in use" |
| 9 | The machine: disk under the floor, memory, too many networks or file watchers, several heavy runs at once | about a third of the reds of the app repo | look at disk, load and the run lock before a push; one full run at a time |
| 10 | A merge brings in changes that make a branch's own test stale | 9 rows of the app repo | merge the newest main first, then run the touched tests and the guard set on the merged head |

## Small traps of this week
- In one-line code a // comment in the middle swallows the rest of the line. Put comments on a line of their own.
- "sk-" followed by many letters looks like a key to the public scan, also inside a file name such as desk-shows-...; made-up addresses are built at run time.
- A runner that gives code 1 for "nothing found" and for "out of time" hides a fault. Use a command that ends with 0 when it read everything.
- A test that is true by itself proves nothing: take the thing away once and see it red.
- A shape that only the made-up box has (an API filter, a tmux name, a small file) passes here and fails live: try it once on the real thing, reading only.
- A state or cache file keyed by the parent process id is shared between runs in a container: there the parent pid is 1 every time, so a reused work folder loads an old run's data. Key it by an id made once per run.
- One green run of a red that comes and goes proves nothing: compare how often it fails over 3 runs of each side, and read the screenshot of the failure first.
- A push over SSH fails when the pre-push hook runs for more than about 10 minutes: GitHub drops the idle link. For a long pre-push, push over HTTPS, or keep the SSH link alive (ServerAliveInterval).

## The rule for a fast round
1. Each work branch: its own tests and the guard set (about 90 seconds). Nothing else.
2. The merged head: the full suite once, in one run, with the load under the limit. A red goes back to its branch; rerun only the red files, then the full suite once more at the end.
3. Scan for private words before the push. Then push once.
