"""Fig. S2: composition of the Detrend Advisor score and its sensitivity to the low-frequency weight (KYRG002)."""
import sys, numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
REPORT, OUT = sys.argv[1], sys.argv[2]
C = lambda v: v / (1 + v)
rows = [l for l in open(REPORT, encoding='utf-8') if l.startswith('| `')]
keys, X, rep = [], [], []
for l in rows:
    c = [x.strip() for x in l.strip().strip('|').split('|')]
    keys.append(c[0].strip('`')); rep.append(float(c[2]))
    X.append([C(float(c[5])), C(float(c[6])), float(c[3]), float(c[4]), 0.0])
X = np.array(X); w0 = np.array([.15, .35, .15, .15, .20])
S = X @ w0
assert np.allclose(np.round(S, 3), rep, atol=1e-3), (S, rep)
lab = {'exp': 'Mod. neg. exponential', 'linear': 'Linear', 'mean': 'Mean', 'runmean_32': 'Running mean 32 yr',
       'lowess': 'Friedman super smoother', 'hugershoff': 'Hugershoff', 'spline_30': 'Spline 30 yr',
       'spline_60': 'Spline 60 yr', 'spline_120': 'Spline 120 yr', 'age_dep_spline': 'Age-dependent spline',
       'ar': 'Autoregressive', 'rcs': 'Classic RCS'}
o = np.argsort(S)
plt.rcParams.update({'font.size': 8, 'font.family': 'DejaVu Sans'})
fig, ax = plt.subplots(1, 2, figsize=(7.2, 3.4), gridspec_kw=dict(width_ratios=[1.15, 1], wspace=0.45))
a = ax[0]; left = np.zeros(len(keys))
cols = ['#9ecae1', '#b2182b', '#4d4d4d', '#a6a6a6']; names = ['Var(high)', 'Var(low)', 'EPS', 'Rbar']
for j in range(4):
    v = (X[:, j] * w0[j])[o]
    a.barh(range(len(keys)), v, left=left, color=cols[j], label=names[j], height=0.7); left += v
a.set_yticks(range(len(keys))); a.set_yticklabels([lab.get(keys[i], keys[i]) for i in o])
for k, i in enumerate(o): a.text(S[i] + 0.002, k, f'{S[i]:.3f}', va='center', fontsize=6.5)
a.set_xlim(0, 0.25); a.set_xlabel('Weighted contribution to the score')
a.legend(frameon=False, fontsize=6.5, loc='upper center', bbox_to_anchor=(0.45, -0.13), ncol=4); a.set_title('(a) Score composition, goal temp_recon', loc='left', fontsize=8)
# (b) vary the low-frequency weight, others rescaled so that the weights still sum to one
wl = np.linspace(0, 0.6, 241)
others = w0.copy(); others[1] = 0
W = np.array([others * (1 - x) / others.sum() + np.eye(5)[1] * x for x in wl])
SS = W @ X.T
a = ax[1]
show = ['rcs', 'linear', 'exp', 'hugershoff', 'age_dep_spline', 'spline_30']
sty = {'rcs': ('#b2182b', '-'), 'linear': ('#2166ac', '-'), 'exp': ('#4393c3', '--'), 'hugershoff': ('#92c5de', ':'),
       'age_dep_spline': ('#7f7f7f', '-.'), 'spline_30': ('#bdbdbd', '-')}
for k in show:
    i = keys.index(k); a.plot(wl, SS[:, i], color=sty[k][0], ls=sty[k][1], lw=1.1, label=lab[k])
ir = keys.index('rcs'); best_other = np.max(np.delete(SS, ir, axis=1), axis=1)
be = wl[np.argmax(SS[:, ir] > best_other)]
a.axvline(0.35, color='black', lw=0.6); a.text(0.36, 0.97, 'default 0.35', fontsize=6.5, transform=a.get_xaxis_transform(), va='top')
a.axvline(be, color='#b2182b', lw=0.6, ls='--'); a.text(be - 0.01, 0.97, f'RCS first above {be:.2f}', fontsize=6.5, ha='right', va='top', color='#b2182b', transform=a.get_xaxis_transform())
a.set_xlabel('Weight on low-frequency variance'); a.set_ylabel('Score')
a.set_title('(b) Ranking versus the low-frequency weight', loc='left', fontsize=8)
a.legend(frameon=False, fontsize=6, loc='lower left')
fig.savefig(OUT, dpi=300, bbox_inches='tight')
print('break-even w_low =', round(float(be), 3))
