# -*- coding: utf-8 -*-
r"""
extra_analysis.py  -  PDC2025 ek analizleri (makale revizyonu icin)

Nereye konur : PDC2025\scripts\extra_analysis.py
Nasil calisir: PDC2025 klasorunde, venv aktifken:
    python scripts\extra_analysis.py
(metrics.csv otomatik aranir; bulamazsa yolu verin:
    python scripts\extra_analysis.py results\metrics.csv )

DEGISIKLIK (v2): metrics.csv'de A_long_term, B_loop... sutunlari yoksa, yapi
seviyeleri 'config' ya da '_filename' sutunundan otomatik cikarilir.
Cikarilamazsa, ornek degerler ekrana yazilir (betigi o zaman uyarlariz).

Yapilanlar:
 0. Dogrulama: makaledeki sayilar (288 / 237 / 51 / 12 anlamli kombinasyon) yeniden uretiliyor mu?
 1. Tum test ailelerine (30 yapi + 5 gurultu + 7 timeout) tek BH duzeltmesi
 2. Gurultu kosullari icin ikili karsilastirmalar (bagimsiz Mann-Whitney + eslestirilmis Wilcoxon) ve timeout icin ikili ki-kare
 3. Tekrarli yapi: konfigurasyon duzeyinde (gurultu uzerinden ortalama) analiz
 4. Timeout duyarlilik analizi: (a) tum gurultu kosullarinda tamamlanan konfigurasyonlar, (b) en kotu/en iyi durum atamasi
"""
import os, sys, glob, itertools, re
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
from scipy import stats

LINES = []
def out(s=""):
    print(s)
    LINES.append(str(s))

# ------------------------------------------------------------------ yukle
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTTXT = os.path.join(ROOT, "scripts", "extra_analysis_output.txt")
def save_and_exit(code=1):
    try:
        with open(OUTTXT, "w", encoding="utf-8") as f:
            f.write("\n".join(LINES))
    except Exception:
        pass
    sys.exit(code)

if len(sys.argv) > 1:
    path = sys.argv[1]
else:
    c = glob.glob(os.path.join(ROOT, "results", "**", "metrics.csv"), recursive=True)
    if not c:
        sys.exit("metrics.csv bulunamadi. Yolu verin: python scripts\\extra_analysis.py <yol>")
    path = max(c, key=os.path.getmtime)
raw = pd.read_csv(path)
out(f"Dosya: {path}")
out(f"Satir sayisi (ham): {len(raw)}")
out(f"Sutunlar: {list(raw.columns)}")

low = {c.lower(): c for c in raw.columns}
def find(*cands, exact_first=True):
    for cand in cands:
        if cand in low:
            return low[cand]
    for cand in cands:
        for lc, orig in low.items():
            if cand in lc:
                return orig
    return None

C_ALG = find("algorithm", "algo")
C_FILE = find("filename", "file")
C_ATT = find("attempt")
C_STATUS = find("status")
C_CFG = low.get("config")
M = {}
for m in ("fitness", "precision", "generalization", "simplicity", "f1"):
    M[m] = find(m)
CON = {
    "A_long_term": find("a_long_term", "long_term"),
    "B_loop": find("b_loop", "loop"),
    "C_or": find("c_or_construct", "or_construct"),
    "D_routing": find("d_routing", "routing"),
    "E_optional": find("e_optional", "optional"),
    "F_duplicate": find("f_duplicate", "duplicate"),
}
C_NOISE = find("noise_status", "noise")

# ------------------------------------------------------------------ yapi sutunlari yoksa config/_filename'den turet
ALIAS = {
    "A_long_term": ["a_long_term", "long_term", "longterm", "long-term"],
    "B_loop": ["b_loop", "loop"],
    "C_or": ["c_or_construct", "c_or", "or_construct"],
    "D_routing": ["d_routing", "routing"],
    "E_optional": ["e_optional", "optional"],
    "F_duplicate": ["f_duplicate", "duplicate"],
}

def _extract(series, construct, method):
    letter = construct[0]
    vals = []
    for s in series.astype(str):
        v = None
        if method == "alias":
            for al in ALIAS[construct]:
                m = re.search(r"(?i)(?<![a-z0-9])" + re.escape(al) + r"[\"']?\s*[=:_\-]?\s*[\"']?([A-Za-z0-9.]+)", s)
                if m:
                    v = m.group(1)
                    break
        elif method == "harf_buyuk":
            m = re.search(r"(?<![A-Za-z])" + letter + r"[_=:\-]?(\d+)", s)
            if m:
                v = m.group(1)
        else:  # harf_kucuk_buyuk
            m = re.search(r"(?i)(?<![a-z])" + letter + r"[_=:\-]?(\d+)", s)
            if m:
                v = m.group(1)
        if v is None:
            return None
        vals.append(v)
    res = pd.Series(vals, index=series.index)
    return res if res.nunique() >= 2 else None

missing = [c for c, col in CON.items() if col is None]
if missing:
    sources = [x for x in (C_CFG, C_FILE) if x]
    out(f"Yapi sutunlari dogrudan yok: {missing} -> {sources} icinden cikarilmaya calisiliyor")
    for c in missing:
        done = False
        for src in sources:
            for method in ("alias", "harf_buyuk", "harf_kucuk_buyuk"):
                res = _extract(raw[src], c, method)
                if res is not None:
                    raw[c] = res
                    CON[c] = c
                    out(f"   {c:12s} <- '{src}' ({method}); seviyeler: {res.value_counts().to_dict()}")
                    done = True
                    break
            if done:
                break
        if not done:
            out(f"   {c:12s} <- CIKARILAMADI")
    still = [c for c, col in CON.items() if col is None]
    if still:
        out("")
        out(f"HATA: su yapilar config/_filename icinden cikarilamadi: {still}")
        for src in sources:
            out(f"--- '{src}' sutunundan ornek degerler:")
            for v in raw[src].astype(str).drop_duplicates().head(12):
                out(f"      {v}")
        out("Yukaridaki ornekleri bana gonderin, betigi sizin formata gore uyarlayayim.")
        save_and_exit(1)

need = [C_STATUS, C_NOISE] + list(M.values()) + list(CON.values())
if any(x is None for x in need):
    out("HATA: bazi sutunlar bulunamadi:")
    out(f"  status={C_STATUS} noise={C_NOISE} metrics={M} constructs={CON}")
    out("Sutun adlarini yukaridaki listeden bana gonderin, betigi uyarlayayim.")
    save_and_exit(1)

# ------------------------------------------------------------------ dedup (makaledeki gibi)
df = raw.copy()
if C_ALG and C_FILE and C_ATT:
    df = df.sort_values([C_ALG, C_FILE, C_ATT], kind="mergesort")
    df = df.groupby([C_ALG, C_FILE], sort=False).tail(1)
df = df.reset_index(drop=True)
OK_SET = {"ok", "success", "successful", "completed", "complete", "done", "finished"}
out(f"Status degerleri: {df[C_STATUS].value_counts(dropna=False).to_dict()}")
df["_ok"] = df[C_STATUS].astype(str).str.lower().isin(OK_SET)
if df["_ok"].sum() == 0:
    C_COMP = find("completed")
    if C_COMP is not None:
        df["_ok"] = df[C_COMP].astype(str).str.lower().isin({"true", "1", "1.0", "yes"})
        out(f"UYARI: status degerleri taninmadi; '{C_COMP}' sutunu kullanildi.")
    if df["_ok"].sum() == 0:
        out("UYARI: status degerleri taninmadi; tamamlanan = precision degeri dolu olanlar olarak alindi.")
        df["_ok"] = df[M["precision"]].notna()
df["_to"] = ~df["_ok"]
ok = df[df["_ok"]].copy()
out("")
out("== 0. DOGRULAMA ==")
out(f"Tekrarsiz cift: {len(df)} (makale: 288) | tamamlanan: {len(ok)} (makale: 237) | timeout: {int(df['_to'].sum())} (makale: 51)")

metrics = list(M.keys())
cons = list(CON.keys())
key_cols = [CON[c] for c in cons]
df["_cfg"] = df[key_cols].astype(str).agg("|".join, axis=1)
ok["_cfg"] = ok[key_cols].astype(str).agg("|".join, axis=1)
out(f"Farkli konfigurasyon sayisi: {df['_cfg'].nunique()} (makale: 96)")
out(f"Gurultu etiketleri: {df[C_NOISE].value_counts().to_dict()}")

# ------------------------------------------------------------------ yardimcilar
def bh(p):
    p = np.asarray(p, float)
    res = np.full(len(p), np.nan)
    valid = ~np.isnan(p)
    pv = p[valid]
    n = len(pv)
    if n == 0:
        return res
    o = np.argsort(pv)
    q = pv[o] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.minimum(q, 1.0)
    r = np.empty(n)
    r[o] = q
    res[valid] = r
    return res

def kw(data, group_col, metric_col):
    groups = [g[metric_col].dropna().values for _, g in data.groupby(group_col) if g[metric_col].notna().sum() >= 2]
    if len(groups) < 2:
        return np.nan, np.nan, np.nan
    H, p = stats.kruskal(*groups)
    n = sum(len(g) for g in groups)
    k = len(groups)
    eps = (H - k + 1) / (n - k) if n > k else np.nan
    return H, p, eps

def construct_table(data, label=""):
    rows = []
    for c in cons:
        for m in metrics:
            H, p, e = kw(data, CON[c], M[m])
            rows.append(dict(construct=c, metric=m, H=H, p=p, eps2=e))
    t = pd.DataFrame(rows)
    t["p_bh_within_metric"] = np.nan
    for m in metrics:
        idx = t.index[t.metric == m]
        t.loc[idx, "p_bh_within_metric"] = bh(t.loc[idx, "p"].values)
    t["sig"] = t["p_bh_within_metric"] < 0.05
    return t

def sigset(t):
    return set(zip(t[t.sig].construct, t[t.sig].metric))

def fmt_p(p):
    if pd.isna(p): return "  n/a "
    return "<0.001" if p < 0.001 else f"{p:.3f}"

# ------------------------------------------------------------------ 0. yeniden uretim
base = construct_table(ok)
orig_sig = sigset(base)
out(f"Yapi omnibus testlerinde BH sonrasi anlamli kombinasyon: {len(orig_sig)} (makale: 12)")
for c, m in sorted(orig_sig):
    r = base[(base.construct == c) & (base.metric == m)].iloc[0]
    out(f"   {c:12s} {m:14s} H={r.H:8.2f} p_BH={fmt_p(r.p_bh_within_metric)} eps2={r.eps2:.3f}")

# ------------------------------------------------------------------ 1. tek BH
out("")
out("== 1. TUM TEST AILELERINE TEK BH DUZELTMESI (30 yapi + 5 gurultu + 7 timeout = 42 test) ==")
fam = []
for _, r in base.iterrows():
    fam.append(dict(family="yapi", test=f"{r.construct} x {r.metric}", p=r.p, p_orig=r.p_bh_within_metric))
for m in metrics:
    H, p, e = kw(ok, C_NOISE, M[m])
    fam.append(dict(family="gurultu", test=f"noise x {m}", p=p, p_orig=p))
for c in cons + ["noise"]:
    col = CON[c] if c in CON else C_NOISE
    ct = pd.crosstab(df[col], df["_to"])
    if ct.shape[1] < 2:
        p = np.nan
    else:
        chi, p, dof, _ = stats.chi2_contingency(ct, correction=False)
    fam.append(dict(family="timeout", test=f"timeout x {c}", p=p, p_orig=p))
fam = pd.DataFrame(fam)
fam["p_bh_all42"] = bh(fam["p"].values)
fam["sig_orig"] = fam["p_orig"] < 0.05
fam["sig_all42"] = fam["p_bh_all42"] < 0.05
changed = fam[fam.sig_orig != fam.sig_all42]
out(f"Makaledeki yaklasimla anlamli: {int(fam.sig_orig.sum())} test | tek BH (42 test) ile anlamli: {int(fam.sig_all42.sum())} test")
if len(changed) == 0:
    out("Anlamlilik karari degisen test YOK.")
else:
    out("Karari degisen testler:")
    for _, r in changed.iterrows():
        out(f"   {r.family:8s} {r.test:32s} ham p={fmt_p(r.p)} makaledeki p={fmt_p(r.p_orig)} tek-BH p={fmt_p(r.p_bh_all42)}  ({'anlamli -> degil' if r.sig_orig else 'degil -> anlamli'})")
out("Gurultu ve timeout ailelerinin tek-BH sonuclari:")
for _, r in fam[fam.family != "yapi"].iterrows():
    out(f"   {r.test:32s} ham p={fmt_p(r.p)}  tek-BH p={fmt_p(r.p_bh_all42)}  anlamli={'evet' if r.sig_all42 else 'hayir'}")

# ------------------------------------------------------------------ 2. gurultu ikili
out("")
out("== 2. GURULTU KOSULLARI: IKILI KARSILASTIRMALAR ==")
conds = sorted(df[C_NOISE].dropna().unique())
pairs = list(itertools.combinations(conds, 2))
rows = []
for a, b in pairs:
    for m in metrics:
        xa = ok[ok[C_NOISE] == a][M[m]].dropna()
        xb = ok[ok[C_NOISE] == b][M[m]].dropna()
        U, p = stats.mannwhitneyu(xa, xb, alternative="two-sided")
        rbc = 1 - 2 * U / (len(xa) * len(xb))   # rank-biserial (a'nin b'ye gore)
        # eslestirilmis: ayni konfigurasyon iki kosulda da tamamlanmis
        pa = ok[ok[C_NOISE] == a].groupby("_cfg")[M[m]].mean()
        pb = ok[ok[C_NOISE] == b].groupby("_cfg")[M[m]].mean()
        j = pa.index.intersection(pb.index)
        if len(j) >= 5 and np.any(pa[j].values != pb[j].values):
            try:
                W, pw = stats.wilcoxon(pa[j].values, pb[j].values)
            except ValueError:
                pw = np.nan
        else:
            pw = np.nan
        rows.append(dict(pair=f"{a} vs {b}", metric=m, n_a=len(xa), n_b=len(xb), med_a=xa.median(), med_b=xb.median(),
                         p_mwu=p, r_rb=rbc, n_paired=len(j), p_wilcoxon=pw))
pw_t = pd.DataFrame(rows)
pw_t["p_mwu_bh15"] = bh(pw_t["p_mwu"].values)
pw_t["p_wil_bh15"] = bh(pw_t["p_wilcoxon"].values)
out("Bagimsiz Mann-Whitney U (BH: 15 test uzerinden) ve eslestirilmis Wilcoxon (konfigurasyon bazinda, BH: 15 test):")
for _, r in pw_t.iterrows():
    out(f"   {r.pair:34s} {r.metric:14s} medyan {r.med_a:.3f} vs {r.med_b:.3f} | MWU p_BH={fmt_p(r.p_mwu_bh15)} r={r.r_rb:+.2f} | Wilcoxon (n={int(r.n_paired)}) p_BH={fmt_p(r.p_wil_bh15)}")
out("Timeout icin ikili ki-kare (BH: 3 test):")
rows = []
for a, b in pairs:
    sub = df[df[C_NOISE].isin([a, b])]
    ct = pd.crosstab(sub[C_NOISE], sub["_to"])
    p = stats.chi2_contingency(ct, correction=False)[1] if ct.shape == (2, 2) else np.nan
    ra = df[df[C_NOISE] == a]["_to"].mean() * 100
    rb = df[df[C_NOISE] == b]["_to"].mean() * 100
    rows.append((f"{a} vs {b}", ra, rb, p))
pp = bh([r[3] for r in rows])
for (nm, ra, rb, p), q in zip(rows, pp):
    out(f"   {nm:34s} timeout orani %{ra:.2f} vs %{rb:.2f} | ham p={fmt_p(p)} BH p={fmt_p(q)}")

# ------------------------------------------------------------------ 3. konfigurasyon duzeyi
out("")
out("== 3. TEKRARLI YAPI: KONFIGURASYON DUZEYINDE ANALIZ (gurultu kosullari uzerinden ortalama) ==")
cfgdf = ok.groupby("_cfg").agg({**{M[m]: "mean" for m in metrics}, **{CON[c]: "first" for c in cons}}).reset_index()
out(f"Konfigurasyon sayisi (en az bir tamamlanmis kosulu olan): {len(cfgdf)}")
t3 = construct_table(cfgdf)
s3 = sigset(t3)
out(f"Konfigurasyon duzeyinde BH sonrasi anlamli: {len(s3)} kombinasyon (gozlem duzeyinde: {len(orig_sig)})")
for c, m in sorted(orig_sig | s3):
    r = t3[(t3.construct == c) & (t3.metric == m)].iloc[0]
    out(f"   {c:12s} {m:14s} gozlem duzeyinde={'anlamli' if (c,m) in orig_sig else 'degil':8s} | konf. duzeyinde p_BH={fmt_p(r.p_bh_within_metric)} eps2={r.eps2:.3f} -> {'ANLAMLI' if r.sig else 'degil'}")

# ------------------------------------------------------------------ 4. timeout duyarlilik
out("")
out("== 4. TIMEOUT DUYARLILIK ANALIZI ==")
out("(a) Uc gurultu kosulunda da tamamlanan konfigurasyonlar:")
cnt = ok.groupby("_cfg")[C_NOISE].nunique()
full = cnt[cnt == len(conds)].index
sub = ok[ok["_cfg"].isin(full)]
out(f"   Uc kosulda da tamamlanan konfigurasyon: {len(full)} / {df['_cfg'].nunique()} | gozlem: {len(sub)}")
out(f"   Loop duzeylerine gore konfigurasyon sayisi: {sub.groupby(CON['B_loop'])['_cfg'].nunique().to_dict()}")
t4 = construct_table(sub)
s4 = sigset(t4)
out(f"   Anlamli kombinasyon: {len(s4)} (orijinal: {len(orig_sig)})")
for c, m in sorted(orig_sig):
    r = t4[(t4.construct == c) & (t4.metric == m)].iloc[0]
    out(f"   {c:12s} {m:14s} p_BH={fmt_p(r.p_bh_within_metric)} eps2={r.eps2:.3f} -> {'korunuyor' if r.sig else 'KAYBOLUYOR'}")

out("(b) Timeout'lari en kotu / en iyi deger olarak atama (sinir analizi; 288 gozlemin tamami):")
def impute(mode):
    d = df.copy()
    for m in metrics:
        col = M[m]
        fill = d[col].min() if mode == "min" else d[col].max()
        d[col] = d[col].where(d["_ok"], fill)
    return d
res = {}
for mode in ("min", "max"):
    d = impute(mode)
    res[mode] = construct_table(d)
out(f"   Atama = metrik minimumu: anlamli {len(sigset(res['min']))} | atama = metrik maksimumu: anlamli {len(sigset(res['max']))}")
for c, m in sorted(orig_sig):
    r1 = res["min"][(res["min"].construct == c) & (res["min"].metric == m)].iloc[0]
    r2 = res["max"][(res["max"].construct == c) & (res["max"].metric == m)].iloc[0]
    both = r1.sig and r2.sig
    out(f"   {c:12s} {m:14s} min: p_BH={fmt_p(r1.p_bh_within_metric)} | max: p_BH={fmt_p(r2.p_bh_within_metric)} -> {'her iki uc durumda da korunuyor' if both else 'SONUC TIMEOUT VARSAYIMINA BAGLI'}")

out("")
out("== BITTI ==")
with open(OUTTXT, "w", encoding="utf-8") as f:
    f.write("\n".join(LINES))
print(f"\nCikti kaydedildi: {OUTTXT}")