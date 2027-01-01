#!/usr/bin/env python3
"""Disable gstack, reversibly.
- settings.json: hook entries whose command runs from skills/gstack/ move into settings.gstack-off.json (backup kept).
- skills: gstack's skill folders and the gstack checkout move to ~/.claude/skills-off-gstack/.
Undo: python3 gstack-off.py --on
"""
import json, os, shutil, sys, time
H = os.path.expanduser('~/.claude')
SK, OFF = f'{H}/skills', f'{H}/skills-off-gstack'
SET, SAVED = f'{H}/settings.json', f'{H}/settings.gstack-off.json'
EXTRA = {'_gstack-command', 'gstack-ship', 'gstack'}


def gstack_hook(h):
    return 'skills/gstack/' in h.get('command', '')


def off():
    s = json.load(open(SET))
    shutil.copy(SET, f'{SET}.bak-gstack-off-{time.strftime("%m%d%H%M")}')
    saved = {}
    for ev, groups in s.get('hooks', {}).items():
        keep = []
        for g in groups:
            gs = [h for h in g.get('hooks', []) if gstack_hook(h) or g.get('_gstack_source')]
            rest = [h for h in g.get('hooks', []) if not (gstack_hook(h) or g.get('_gstack_source'))]
            if gs:
                saved.setdefault(ev, []).append({**g, 'hooks': gs})
            if rest:
                keep.append({**g, 'hooks': rest})
        s['hooks'][ev] = keep
    json.dump(saved, open(SAVED, 'w'), indent=2)
    json.dump(s, open(SET, 'w'), indent=2)
    os.makedirs(OFF, exist_ok=True)
    g = f'{SK}/gstack'
    own = [d for d in os.listdir(SK) if d != 'gstack' and (os.path.exists(f'{g}/{d}/SKILL.md') or os.path.exists(f'{g}/{d}/SKILL.md.tmpl'))]
    moved = 0
    for d in sorted(set(own) | EXTRA):
        if os.path.exists(f'{SK}/{d}'):
            shutil.move(f'{SK}/{d}', f'{OFF}/{d}')
            moved += 1
    print(f'hooks saved: {sum(len(x) for x in saved.values())} groups; skills moved: {moved}')


def on():
    for d in os.listdir(OFF):
        shutil.move(f'{OFF}/{d}', f'{SK}/{d}')
    s = json.load(open(SET))
    for ev, groups in json.load(open(SAVED)).items():
        s.setdefault('hooks', {}).setdefault(ev, []).extend(groups)
    json.dump(s, open(SET, 'w'), indent=2)
    print('gstack back on')


on() if '--on' in sys.argv else off()
