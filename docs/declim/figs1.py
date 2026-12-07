import pandas as pd, numpy as np, sys, json
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
R = sys.argv[1]; OUT = sys.argv[2]; APP = sys.argv[3]
B = R + '/DeClim_batch/batch_20261028T071027/data/'
x = pd.ExcelFile(R + '/itrdb/kyrg002__powt_off_all_chronologies.xlsx')
chron = x.parse('rcs_std').set_index('Unnamed: 0')['std']
rwi = x.parse('rcs_rwi').set_index('Unnamed: 0')
depth = rwi.notna().sum(axis=1).reindex(chron.index)

# raw tree means from the .rwl (cores grouped by tree label = first 7 chars)
def read_rwl(p):
    rows = {}
    global prec_by; prec_by = {}
    for ln in open(p, encoding='latin-1'):
        if len(ln) < 12: continue
        sid = ln[:8].strip(); yr = ln[8:12].strip()
        try: y0 = int(yr)
        except: continue
        vals = ln[12:].split()
        for k, v in enumerate(vals):
            try: v = int(v)
            except: break
            if v in (999, -9999):
                prec_by[sid] = 0.01 if v == 999 else 0.001; break
            rows.setdefault(sid, {})[y0 + k] = v
    return rows
raw = read_rwl(R + '/itrdb/kyrg002.rwl')
prec = 0.01
df = pd.DataFrame(raw)
df = df * pd.Series({c: prec_by.get(c, 0.01) for c in df.columns})
print('precisions', set(prec_by.values()), 'mean raw', round(float(df.stack().mean()),3))
trees = sorted({c[:7].upper() for c in df.columns})
tm = pd.DataFrame({t: df[[c for c in df.columns if c[:7].upper() == t]].mean(axis=1) for t in trees})
tm.columns = [f'TREE_{i+1}' for i in range(len(trees))]
ages, curve, rawpts = [], [], []
for c in rwi.columns:
    s = rwi[c].dropna(); r = tm[c].reindex(s.index)
    a = s.index - s.index.min() + 1
    ages.append(a); curve.append((r / s).values); rawpts.append(r.values)
A = np.concatenate(ages); C = np.concatenate(curve); Rw = np.concatenate(rawpts)
rc = pd.Series(C, index=A).groupby(level=0).median()
spread = pd.Series(C, index=A).groupby(level=0).agg(lambda v: np.nanmax(v) - np.nanmin(v)).max()
nage = pd.Series(1, index=A).groupby(level=0).sum()

def season(f):
    c = pd.read_csv(B + f, index_col=0); s = c[['Jul', 'Aug', 'Sep']].sum(axis=1); s.index = s.index + 1; return s
sys.path.insert(0, APP + '/dendro_modules')
import dendro_moving as DM   # DeClim's own prewhitening (RingClim option "Prewhiten both series")
stats = {}
pairs = [('CRU TS 4.10', 'CRU4.10_pet_KYRG002_40.17N_72.58E_nn.csv'),
         ('TerraClimate', 'TerraClimate_pet_KYRG002_40.17N_72.58E_nn.csv'),
         ('ERA5 (ET0)', 'ERA5_et0_fao_evapotranspiration_KYRG002_40.17N_72.58E_nn.csv')]
from scipy import stats as st
for lab, f in pairs:
    j = pd.concat([chron, season(f)], axis=1, join='inner').dropna(); j = j[(j.index >= 1952) & (j.index <= 1995)]
    r, p = st.pearsonr(j.iloc[:, 0], j.iloc[:, 1])
    res, ords = DM._ar_prewhiten_cols(j.to_numpy(dtype=float)); pa, pb = int(ords[0]), int(ords[1])
    ok = np.isfinite(res).all(axis=1); m = int(ok.sum())
    r2, p2 = st.pearsonr(res[ok, 0], res[ok, 1])
    stats[lab] = dict(n=len(j), r=round(r, 3), p=round(p, 4), ar_chron=pa, ar_clim=pb, n_pw=m, r_pw=round(r2, 3), p_pw=round(p2, 4),
                      period=f'{j.index.min()}-{j.index.max()}')
print(json.dumps(stats, indent=1)); print('RC spread across trees (max range of curve at one age, mm):', round(float(spread), 6))

plt.rcParams.update({'font.size': 8, 'font.family': 'DejaVu Sans'})
fig, ax = plt.subplots(3, 1, figsize=(7.0, 8.6), gridspec_kw=dict(hspace=0.5))
a = ax[0]; a.plot(chron.index, chron.values, color='#1f4e79', lw=0.7)
a.axhline(1, color='grey', lw=0.5, ls=':'); a.set_ylabel('RCS STD index'); a.set_xlim(1490, 2000)
a2 = a.twinx(); a2.fill_between(depth.index, depth.values, step='mid', color='#c9c9c9', alpha=0.6, lw=0, zorder=0)
a2.set_ylabel('Sample depth (trees)'); a.set_zorder(a2.get_zorder() + 1); a.patch.set_visible(False)
a.set_title('(a) KYRG002 RCS standard chronology, 1495–1995, and sample depth', loc='left', fontsize=8)
a = ax[1]; a.scatter(A, Rw, s=1.5, color='#9a9a9a', alpha=0.5, lw=0, label='Tree-mean ring width')
a.plot(rc.index, rc.values, color='#b2182b', lw=1.2, label='Regional curve')
a.set_xlabel('Cambial age (rings from the first measured ring)'); a.set_ylabel('Ring width (mm)')
a3 = a.twinx(); a3.plot(nage.index, nage.values, color='black', lw=0.6, ls='--', label='Trees per age'); a3.set_ylabel('Trees per age')
h1, l1 = a.get_legend_handles_labels(); h2, l2 = a3.get_legend_handles_labels(); a.legend(h1 + h2, l1 + l2, loc='upper right', frameon=False)
a.set_title('(b) Regional curve used by dplR rcs() and sample depth by cambial age', loc='left', fontsize=8)
a = ax[2]
a.set_ylim(-3.2, 3.6)
z = lambda s: (s - s.mean()) / s.std()
j = pd.concat([chron, season(pairs[0][1]), season(pairs[1][1])], axis=1, join='outer'); j.columns = ['chron', 'cru', 'tc']
j = j[(j.index >= 1952) & (j.index <= 1995)]
a.plot(j.index, z(j['chron']), color='#1f4e79', lw=1.2, label='RCS STD chronology')
a.plot(j.index, z(j['cru']), color='#d6604d', lw=0.9, label='CRU TS PET, previous Jul–Sep')
a.plot(j.index, z(j['tc']), color='#f4a582', lw=0.9, ls='--', label='TerraClimate PET, previous Jul–Sep')
s1, s2 = stats['CRU TS 4.10'], stats['TerraClimate']
a.text(0.01, 1.0 - 0.02, f"CRU TS: r = {s1['r']:.2f} (p = {s1['p']:.3f}, n = {s1['n']}); prewhitened r = {s1['r_pw']:.2f} (p = {s1['p_pw']:.3f})\n"
       f"TerraClimate: r = {s2['r']:.2f} (p = {s2['p']:.3f}, n = {s2['n']}); prewhitened r = {s2['r_pw']:.2f} (p = {s2['p_pw']:.3f})",
       transform=a.transAxes, fontsize=7, va='top', bbox=dict(fc='white', ec='none', alpha=0.85))
a.set_ylabel('z-score'); a.set_xlabel('Year'); a.legend(loc='upper center', bbox_to_anchor=(0.5, -0.32), frameon=False, fontsize=7, ncol=3)
a.set_title('(c) Chronology and previous-summer potential evapotranspiration, 1952–1995', loc='left', fontsize=8)
fig.savefig(OUT, dpi=300, bbox_inches='tight')
