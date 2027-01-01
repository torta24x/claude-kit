#!/usr/bin/env python3
# Move bare chain-ledger entries to their board namespace (N=NS gives N -> NS:N). Backup, idempotent.
# Default moves: each opus-max ticket of __TICKET_EXCEPTIONS__ into the first folder name of __COMPANY_ROOTS__.
# A value still starting "__" counts as empty: then --move is required.
import argparse, json, os, sys, tempfile


def _site(v):
    return "" if (not v or v.startswith("__")) else v


def default_moves():
    roots = [r.strip() for r in _site("__COMPANY_ROOTS__").split(",") if r.strip()]
    if not roots:
        return []
    ns = roots[0].rstrip("/").split("/")[-1]
    out = []
    for e in _site("__TICKET_EXCEPTIONS__").split(","):
        k, _, n = e.strip().partition(":")
        if k == "opus-max" and n.isdigit():
            out.append("%s=%s" % (n, ns))
    return out


ap = argparse.ArgumentParser()
ap.add_argument("--ledger", required=True)
ap.add_argument("--move", action="append", metavar="N=NS")
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
moves = []
if not (a.move or default_moves()):
    print("no --move given and no default move"); sys.exit(2)
for m in (a.move or default_moves()):
    n, _, ns = m.partition("=")
    if not n or not ns:
        print("bad --move " + m); sys.exit(2)
    moves.append((n, ns))
try:
    with open(a.ledger, "rb") as f:
        raw = f.read()
    led = json.loads(raw.decode("utf-8"))
    if not isinstance(led, dict):
        raise ValueError("not a JSON object")
except Exception as e:
    print("cannot read ledger: %s" % e); sys.exit(2)
bak = a.ledger + ".bak-ns-migrate"
if os.path.exists(bak):
    print("already migrated"); sys.exit(0)
new = dict(led)
applied = 0
for n, ns in moves:
    t = ns + ":" + n
    if n not in new:
        print("%s: nothing to move" % n); continue
    print("%s -> %s" % (n, t))
    applied += 1
    if t in new:
        merged = sorted(set(new[n]) | set(new[t]))
        new = {k: (merged if k == t else v) for k, v in new.items() if k != n}
    else:
        new = {(t if k == n else k): v for k, v in new.items()}
if a.dry_run or not applied:
    sys.exit(0)
# Temp file first, keep the ledger mode, and drop the backup when the swap fails, so a
# failed run is never taken as "already migrated" next time.
mode = os.stat(a.ledger).st_mode & 0o777
fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(a.ledger)))
try:
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(new))
    os.chmod(tmp, mode)
    with open(bak, "wb") as f:
        f.write(raw)
    os.replace(tmp, a.ledger)
except Exception as e:
    for p in (tmp, bak):
        try:
            os.remove(p)
        except OSError:
            pass
    print("write failed, nothing changed: %s" % e); sys.exit(3)
