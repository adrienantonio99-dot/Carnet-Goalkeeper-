"""Statistiques de référence des gardiens pros à partir des données ouvertes StatsBomb déjà téléchargées.
Une ligne par gardien et par compétition-saison (au moins 8 matchs comme titulaire)."""
import os
# Dossier des données ouvertes StatsBomb (https://github.com/statsbomb/open-data), dossier « data »
DATA = os.environ.get('STATSBOMB_DATA', 'open-data/data')
HERE = os.path.dirname(os.path.abspath(__file__))

import json, os, math, collections
D = os.path.join(DATA, 'events')
MD = os.path.join(DATA, 'matches')
Y = 0.9144
sig = lambda z: 1 / (1 + math.exp(-z))
# compétition-saison de chaque match
comp = {}
for c in os.listdir(MD):
    for f in os.listdir(os.path.join(MD, c)):
        try:
            for m in json.load(open(os.path.join(MD, c, f))):
                comp[str(m['match_id'])] = m['competition']['competition_name'] + ' ' + m['season']['season_name']
        except Exception:
            pass

def xg_model(px, py, body, sit, ovo, ast, nd):
    if sit == 'pen': return 0.76
    y = px - 34; x = py
    d = math.hypot(y, x); a = math.atan2(7.32 * x, x * x + y * y - 13.3956)
    z = -1.836 + 1.885 * a - 0.092 * d
    z += {'head': -1.181, 'heel': -1.042, 'other': -0.806}.get(body, 0)
    z += {'fast': 0.256, 'sp': -0.138, 'fk': 0.967}.get(sit, 0)
    z += 0.522 if ovo else 0
    z += {'thru': 0.887, 'cut': 0.034, 'cross': -0.188}.get(ast, 0)
    if sit != 'fk': z += -0.377 * (nd - 1)
    return min(0.97, max(0.003, sig(z)))

def xgot_model(p, sit, gx, gz, defl, screen):
    lat = min(1, abs(gx) / 3.66); h = min(1, max(0, gz) / 2.44); l15 = lat ** 1.5; hl = h * lat
    if sit == 'pen': return sig(0.665 + 0.363 * (2.6 * l15 + 1.3 * hl + 0.4 * h))
    lp = math.log(p / (1 - p))
    return sig(0.279 + 0.957 * lp + 1.222 * l15 + 2.416 * hl - 0.743 * h + (0.832 if defl else 0) + (0.386 if screen else 0))

def in_tri(px, py, sx, sy):
    def sg(ax, ay, bx, by, cx, cy): return (ax - cx) * (by - cy) - (bx - cx) * (ay - cy)
    d1 = sg(px, py, sx, sy, 120, 36); d2 = sg(px, py, 120, 36, 120, 44); d3 = sg(px, py, 120, 44, sx, sy)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))

K = collections.defaultdict(lambda: collections.Counter())
for fn in sorted(os.listdir(D)):
    mid = fn[:-5]
    ev = json.load(open(os.path.join(D, fn)))
    byid = {e['id']: e for e in ev}
    gk_of = {}
    for e in ev:
        if e['type']['name'] == 'Starting XI':
            for p in e['tactics']['lineup']:
                if p['position']['name'] == 'Goalkeeper':
                    gk_of[e['team']['id']] = p['player']['id']
    teams = list(gk_of.keys())
    if len(teams) != 2: continue
    keys = {t: (gk_of[t], comp.get(mid, '?')) for t in teams}
    conceded = collections.Counter()
    for t in teams: K[keys[t]]['matches'] += 1
    for e in ev:
        tn = e['type']['name']
        if tn == 'Goal Keeper' and e['team']['id'] in keys and e.get('player', {}).get('id') == gk_of[e['team']['id']]:
            g = e['goalkeeper']; ty = g.get('type', {}).get('name')
            if ty in ('Shot Saved', 'Shot Saved to Post'):
                k = K[keys[e['team']['id']]]
                oc = g.get('outcome', {}).get('name')
                k['sv_known'] += 1
                if oc == 'Success': k['catch'] += 1
                elif oc in ('In Play Danger', 'Saved Twice'): k['axis'] += 1
                elif oc == 'Touched Out': k['tip'] += 1
                if g.get('technique', {}).get('name') == 'Diving': k['dive'] += 1
                if 'Foot' in g.get('body_part', {}).get('name', ''): k['feet'] += 1
        if tn != 'Shot': continue
        s = e['shot']; typ = s['type']['name']
        if typ == 'Kick Off': continue
        def_team = [t for t in teams if t != e['team']['id']]
        if not def_team: continue
        k = K[keys[def_team[0]]]
        x, y = e['location'][:2]
        pp = e.get('play_pattern', {}).get('name', '')
        sit = 'pen' if typ == 'Penalty' else 'fk' if typ == 'Free Kick' else 'fast' if pp == 'From Counter' else 'sp' if (typ == 'Corner' or pp in ('From Corner', 'From Free Kick', 'From Throw In')) else 'open'
        out = s['outcome']['name']; on = out in ('Goal', 'Saved', 'Saved to Post')
        if sit == 'pen':
            k['pen_f'] += 1
            if out in ('Saved', 'Saved to Post'): k['pen_s'] += 1
            if out == 'Goal': k['pen_g'] += 1
        ff = s.get('freeze_frame') or []
        gk = None; nd = 0; screen = 0
        for p in ff:
            if not p['teammate'] and p.get('position', {}).get('name') == 'Goalkeeper': gk = p['location']
        for p in ff:
            if not p['teammate'] and p.get('position', {}).get('name') != 'Goalkeeper' and in_tri(p['location'][0], p['location'][1], x, y): nd += 1
        # écart du gardien à la bissectrice (mètres), tirs hors penalty
        if gk and sit != 'pen' and x < 119:
            Sx, Sy = 34 + (y - 40) * Y, (120 - x) * Y
            Kx, Ky = 34 + (gk[1] - 40) * Y, (120 - gk[0]) * Y
            a1x, a1y, a2x, a2y = 30.34 - Sx, -Sy, 37.66 - Sx, -Sy
            n1 = math.hypot(a1x, a1y) or 1; n2 = math.hypot(a2x, a2y) or 1
            bx, by = a1x / n1 + a2x / n2, a1y / n1 + a2y / n2
            if by < -1e-6 and Ky < Sy:
                ix = Sx + (Ky - Sy) / by * bx
                k['dev_sum'] += abs(Kx - ix); k['dev_n'] += 1
        if not on: continue
        k['on'] += 1
        if out == 'Goal': k['goals'] += 1; conceded[def_team[0]] += 1
        else: k['saves'] += 1
        bp = s['body_part']['name']; tech = s.get('technique', {}).get('name', '')
        body = 'head' if bp == 'Head' else 'heel' if tech == 'Backheel' else 'other' if bp == 'Other' else 'foot'
        ast = 'none'
        kp = byid.get(s.get('key_pass_id'))
        if kp and 'pass' in kp:
            pa = kp['pass']
            ast = 'thru' if (pa.get('through_ball') or pa.get('technique', {}).get('name') == 'Through Ball') else 'cut' if pa.get('cut_back') else 'cross' if pa.get('cross') else 'none'
        p = xg_model(34 + (y - 40) * Y, (120 - x) * Y, body, sit, bool(s.get('one_on_one')), ast, nd)
        el = s.get('end_location') or []
        if len(el) >= 3:
            ex, ey, ez = el
            if out == 'Goal' or ex >= 119.5: gy = ey
            elif ex - x > 1: gy = y + (ey - y) * min(1.3, (120 - x) / (ex - x))
            else: gy = ey
            xo = xgot_model(p, sit, (gy - 40) * Y, ez * Y, bool(s.get('deflected')), 0)
        else:
            xo = xgot_model(p, sit, 2.0, 1.0, False, 0)
        k['xgot'] += xo
    for t in teams:
        if conceded[t] == 0: K[keys[t]]['cs'] += 1

rows = []
for (pid, cs), k in K.items():
    if k['matches'] < 8 or k['on'] < 25: continue
    n = k['matches']
    r = dict(comp=cs, matches=n,
             saves_pm=k['saves'] / n, save_pct=100 * k['saves'] / k['on'], gc_pm=k['goals'] / n, gp_pm=(k['xgot'] - k['goals']) / n,
             cs_rate=k['cs'] / n, pen_s_pm=k['pen_s'] / n, pen_c_pm=k['pen_g'] / n,
             pen_pct=(100 * k['pen_s'] / k['pen_f']) if k['pen_f'] >= 3 else None,
             dev=(k['dev_sum'] / k['dev_n']) if k['dev_n'] >= 30 else None,
             catch_pct=(100 * k['catch'] / k['sv_known']) if k['sv_known'] >= 20 else None,
             axis_pm=k['axis'] / n, axis_pct=(100 * k['axis'] / k['sv_known']) if k['sv_known'] >= 20 else None,
             sv_above=100 * (k['xgot'] - k['goals']) / k['on'], sv_exp=100 * (1 - k['xgot'] / k['on']))
    rows.append(r)
print(len(rows), 'gardiens-saisons', collections.Counter(r['comp'] for r in rows))
dist = {}
for key in ['saves_pm', 'save_pct', 'gc_pm', 'gp_pm', 'cs_rate', 'pen_s_pm', 'pen_c_pm', 'pen_pct', 'dev', 'catch_pct', 'axis_pm', 'axis_pct', 'sv_above', 'sv_exp']:
    v = sorted(round(r[key], 3) for r in rows if r[key] is not None)
    dist[key] = v
    q = lambda p: v[min(len(v) - 1, int(p * len(v)))]
    print('%-10s n=%3d  p10 %.2f  p50 %.2f  p90 %.2f' % (key, len(v), q(.1), q(.5), q(.9)))
json.dump(dist, open(os.path.join(HERE, 'reperes_gardiens_pros.json'), 'w'))
