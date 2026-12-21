import os
# Dossier des données ouvertes StatsBomb (https://github.com/statsbomb/open-data), dossier « data »
DATA = os.environ.get('STATSBOMB_DATA', 'open-data/data')
HERE = os.path.dirname(os.path.abspath(__file__))
import json, os, csv, math
D = os.path.join(DATA, 'events')
Y = 0.9144
rows = []
def in_tri(px, py, sx, sy):
    # point inside triangle shooter (sx,sy) - post1 (120,36) - post2 (120,44)
    def sign(ax, ay, bx, by, cx, cy): return (ax - cx) * (by - cy) - (bx - cx) * (ay - cy)
    d1 = sign(px, py, sx, sy, 120, 36); d2 = sign(px, py, 120, 36, 120, 44); d3 = sign(px, py, 120, 44, sx, sy)
    neg = d1 < 0 or d2 < 0 or d3 < 0; pos = d1 > 0 or d2 > 0 or d3 > 0
    return not (neg and pos)
def dist_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    if L == 0: return math.hypot(px - ax, py - ay), 0
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy)), t
for fn in sorted(os.listdir(D)):
    ev = json.load(open(os.path.join(D, fn)))
    byid = {e['id']: e for e in ev}
    for e in ev:
        if e['type']['name'] != 'Shot': continue
        s = e['shot']; x, y = e['location'][:2]
        typ = s['type']['name']
        if typ == 'Kick Off': continue
        pp = e.get('play_pattern', {}).get('name', '')
        sit = 'pen' if typ == 'Penalty' else 'fk' if typ == 'Free Kick' else 'fast' if pp == 'From Counter' else 'sp' if (typ == 'Corner' or pp in ('From Corner', 'From Free Kick', 'From Throw In')) else 'open'
        bp = s['body_part']['name']; tech = s.get('technique', {}).get('name', '')
        body = 'head' if bp == 'Head' else 'heel' if tech == 'Backheel' else 'other' if bp == 'Other' else 'foot'
        ast = 'none'
        kp = byid.get(s.get('key_pass_id'))
        if kp and 'pass' in kp:
            pa = kp['pass']
            if pa.get('through_ball') or pa.get('technique', {}).get('name') == 'Through Ball': ast = 'thru'
            elif pa.get('cut_back'): ast = 'cut'
            elif pa.get('cross'): ast = 'cross'
        ff = s.get('freeze_frame') or []
        gk = None; nd = 0; screen = 0
        for p in ff:
            if not p['teammate'] and p.get('position', {}).get('name') == 'Goalkeeper': gk = p['location']
        for p in ff:
            if p.get('position', {}).get('name') == 'Goalkeeper' and not p['teammate']: continue
            lx, ly = p['location']
            if not p['teammate'] and in_tri(lx, ly, x, y): nd += 1
            if gk:
                dd, t = dist_seg(lx, ly, x, y, gk[0], gk[1])
                if dd < 1.0 and 0.1 < t < 0.95: screen = 1
        out = s['outcome']['name']
        on = out in ('Goal', 'Saved', 'Saved to Post')
        el = s.get('end_location') or []
        gx = gz = None
        if on and len(el) >= 2:
            ex, ey = el[0], el[1]; ez = el[2] if len(el) > 2 else None
            if out == 'Goal' or ex >= 119.5:
                gy = ey; zz = ez
            elif ex - x > 1:
                # trajectoire prolongée jusqu'à la ligne de but, mais sans exagérer pour les arrêts loin de la ligne ;
                # la hauteur reste celle de l'arrêt (prolonger la hauteur gonfle artificiellement les tirs arrêtés)
                f = min(1.3, (120 - x) / (ex - x)); gy = y + (ey - y) * f; zz = ez
            else:
                gy = None; zz = None
            if gy is not None:
                gx = (gy - 40) * Y
                gz = zz * Y if zz is not None else None
        rows.append(dict(match=fn[:-5], px=34 + (y - 40) * Y, py=(120 - x) * Y, sit=sit, body=body, ast=ast, ovo=int(bool(s.get('one_on_one'))),
            nd=nd, defl=int(bool(s.get('deflected'))), screen=screen, out=out, goal=int(out == 'Goal'), on=int(on),
            gx='' if gx is None else round(gx, 3), gz='' if gz is None else round(gz, 3),
            kx='' if not gk else round((gk[1] - 40) * Y, 3), kd='' if not gk else round((120 - gk[0]) * Y, 3),
            sbxg=s.get('statsbomb_xg', ''), first=int(bool(s.get('first_time'))), tech=tech))
with open(os.path.join(HERE, 'tirs.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
import collections
print(len(rows), 'tirs', collections.Counter(r['out'] for r in rows).most_common())
print('on target with placement', sum(1 for r in rows if r['on'] and r['gx'] != '' and r['gz'] != ''))
