import os
# Dossier des données ouvertes StatsBomb (https://github.com/statsbomb/open-data), dossier « data »
DATA = os.environ.get('STATSBOMB_DATA', 'open-data/data')
HERE = os.path.dirname(os.path.abspath(__file__))
import csv, math, random, json
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score

R = list(csv.DictReader(open(os.path.join(HERE, 'tirs.csv'))))
for r in R:
    for k in ('px', 'py', 'nd', 'ovo', 'defl', 'screen', 'goal', 'on'):
        r[k] = float(r[k])
def ang(px, py):
    y = px - 34; x = py
    return math.atan2(7.32 * x, x * x + y * y - 13.3956)
def dist(px, py): return math.hypot(px - 34, py)
sig = lambda z: 1 / (1 + np.exp(-z))

matches = sorted(set(r['match'] for r in R)); random.seed(7); random.shuffle(matches)
test_m = set(matches[:len(matches) // 4])

# ---------------- xG (hors penalty) ----------------
NP = [r for r in R if r['sit'] != 'pen']
XGF = ['ang', 'dist', 'head', 'heel', 'other', 'fast', 'sp', 'fk', 'ovo', 'thru', 'cut', 'cross', 'def1']
def xg_feats(r):
    return [ang(r['px'], r['py']), dist(r['px'], r['py']), r['body'] == 'head', r['body'] == 'heel', r['body'] == 'other',
            r['sit'] == 'fast', r['sit'] == 'sp', r['sit'] == 'fk', r['ovo'], r['ast'] == 'thru', r['ast'] == 'cut', r['ast'] == 'cross', r['nd'] - 1]
X = np.array([xg_feats(r) for r in NP], float); y = np.array([r['goal'] for r in NP])
tr = np.array([r['match'] not in test_m for r in NP])
m = LogisticRegression(C=1e4, max_iter=5000).fit(X[tr], y[tr])
p_new = m.predict_proba(X[~tr])[:, 1]
OLD = dict(b0=-1.954, ang=1.974, dist=-0.069, head=-1.1, heel=-0.6, other=-0.5, fast=0.3, sp=-0.25, fk=0, ovo=1.1, thru=0.45, cut=0.35, cross=-0.25, def1=-0.3)
def old_xg(f):
    z = OLD['b0'] + sum(OLD[k] * v for k, v in zip(XGF, f))
    return min(0.95, max(0.005, 1 / (1 + math.exp(-z))))
p_old = np.array([old_xg(f) for f in X[~tr]])
p_sb = np.array([float(r['sbxg']) for r, t in zip(NP, tr) if not t])
yt = y[~tr]
print('xG test n=%d buts=%d' % (len(yt), yt.sum()))
for name, p in (('ancien modèle', p_old), ('nouveau modèle', p_new), ('StatsBomb xG (référence)', p_sb)):
    print('  %-26s logloss %.4f  AUC %.3f  somme %.0f' % (name, log_loss(yt, np.clip(p, 1e-4, 1 - 1e-4)), roc_auc_score(yt, p), p.sum()))
# refit on all data
m = LogisticRegression(C=1e4, max_iter=5000).fit(X, y)
coef = dict(zip(XGF, m.coef_[0])); coef['b0'] = m.intercept_[0]
# "je ne sais plus" = moyenne pondérée des modalités
n = len(NP)
sh = {k: sum(1 for r in NP if r['body'] == k) / n for k in ('head', 'heel', 'other')}
coef['body_unk'] = sum(sh[k] * coef[k] for k in sh)
sa = {k: sum(1 for r in NP if r['ast'] == k) / n for k in ('thru', 'cut', 'cross')}
coef['ast_unk'] = sum(sa[k] * coef[k] for k in sa)
coef['nd_mean'] = float(np.mean([r['nd'] for r in NP]))
pens = [r for r in R if r['sit'] == 'pen']
coef['pen'] = sum(r['goal'] for r in pens) / len(pens); coef['pen_n'] = len(pens)
print('coef xG', json.dumps({k: round(v, 3) for k, v in coef.items()}))

def xg_new(r):
    if r['sit'] == 'pen': return coef['pen']
    z = coef['b0'] + sum(coef[k] * v for k, v in zip(XGF, xg_feats(r)))
    return min(0.97, max(0.003, 1 / (1 + math.exp(-z))))

# ---------------- xGOT (tirs cadrés avec placement) ----------------
ON = [r for r in R if r['on'] and r['gx'] != '' and r['gz'] != '' and r['sit'] != 'pen']
def place(gx, gz):
    lat = min(1, abs(gx) / 3.66); h = min(1, max(0, gz) / 2.44)
    return lat ** 1.5, h * lat, h
def dt_of(r):
    if r['kx'] == '': return None
    Sx, Sy = r['px'], r['py']; Kx, Ky = 34 + float(r['kx']), float(r['kd']); Tx = 34 + float(r['gx'])
    dx, dy = Tx - Sx, -Sy; L = math.hypot(dx, dy) or 1
    return abs(dx * (Ky - Sy) - dy * (Kx - Sx)) / L
def lg(p): return math.log(p / (1 - p))
FA = ['lxg', 'lat15', 'hlat', 'h', 'defl', 'screen']
def fa(r): return [lg(xg_new(r)), *place(float(r['gx']), float(r['gz'])), r['defl'], r['screen']]
XA = np.array([fa(r) for r in ON]); yA = np.array([r['goal'] for r in ON])
trA = np.array([r['match'] not in test_m for r in ON])
mA = LogisticRegression(C=1e4, max_iter=5000).fit(XA[trA], yA[trA])
pA = mA.predict_proba(XA[~trA])[:, 1]
def old_xgot(r):
    p = old_xg(xg_feats(r)); lat15, hl, h = place(float(r['gx']), float(r['gz']))
    e = 2.6 * lat15 + 1.3 * hl + 0.4 * h
    return 1 / (1 + math.exp(-(-0.24 + lg(p) + e + (0.9 if r['defl'] else 0) + (0.5 if r['screen'] else 0))))
pO = np.array([old_xgot(r) for r, t in zip(ON, trA) if not t]); yAt = yA[~trA]
print('xGOT test n=%d buts=%d' % (len(yAt), yAt.sum()))
for name, p in (('ancien modèle', pO), ('nouveau (sans gardien)', pA)):
    print('  %-26s logloss %.4f  AUC %.3f  somme %.0f' % (name, log_loss(yAt, np.clip(p, 1e-4, 1 - 1e-4)), roc_auc_score(yAt, p), p.sum()))
mA = LogisticRegression(C=1e4, max_iter=5000).fit(XA, yA)
cA = dict(zip(FA, mA.coef_[0])); cA['c0'] = mA.intercept_[0]
print('coef xGOT A', json.dumps({k: round(v, 3) for k, v in cA.items()}))
# avec position du gardien (distance au trajet, plafonnée à 5 m)
ONK = [r for r in ON if dt_of(r) is not None]
FB = FA + ['dt']
XB = np.array([fa(r) + [min(5, dt_of(r))] for r in ONK]); yB = np.array([r['goal'] for r in ONK])
trB = np.array([r['match'] not in test_m for r in ONK])
mB = LogisticRegression(C=1e4, max_iter=5000).fit(XB[trB], yB[trB])
pB = mB.predict_proba(XB[~trB])[:, 1]
pBA = mA.predict_proba(XB[~trB][:, :-1])[:, 1]
print('xGOT avec gardien test n=%d' % (~trB).sum())
for name, p in (('sans gardien', pBA), ('avec distance gardien', pB)):
    print('  %-26s logloss %.4f  AUC %.3f' % (name, log_loss(yB[~trB], np.clip(p, 1e-4, 1 - 1e-4)), roc_auc_score(yB[~trB], p)))
mB = LogisticRegression(C=1e4, max_iter=5000).fit(XB, yB)
cB = dict(zip(FB, mB.coef_[0])); cB['c0'] = mB.intercept_[0]
dts = np.array([min(5, dt_of(r)) for r in ONK])
cB['dt_q'] = [round(float(np.percentile(dts, q)), 2) for q in (20, 50, 80)]
print('coef xGOT B', json.dumps({k: (round(v, 3) if not isinstance(v, list) else v) for k, v in cB.items()}))
# penalties cadrés
PO = [r for r in R if r['sit'] == 'pen' and r['on'] and r['gx'] != '' and r['gz'] != '']
XP = np.array([[2.6 * place(float(r['gx']), float(r['gz']))[0] + 1.3 * place(float(r['gx']), float(r['gz']))[1] + 0.4 * place(float(r['gx']), float(r['gz']))[2]] for r in PO]); yP = np.array([r['goal'] for r in PO])
mP = LogisticRegression(C=1e4, max_iter=5000).fit(XP, yP)
print('pen cadrés n=%d taux but %.2f coef e %.3f c0 %.3f' % (len(PO), yP.mean(), mP.coef_[0][0], mP.intercept_[0]))
json.dump(dict(xg=coef, xgotA=cA, xgotB={k: v for k, v in cB.items()}, pen=dict(c0=float(mP.intercept_[0]), e=float(mP.coef_[0][0]), n=len(PO)),
               n=dict(shots=len(R), np=len(NP), on=len(ON), onk=len(ONK), matches=len(matches))), open(os.path.join(HERE, 'coefficients.json'), 'w'), default=float, indent=1)
