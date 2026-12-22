# -*- coding: utf-8 -*-
r"""
check_noise_direction.py  -  Hangi log gurultulu? (..00 mu, ..10/..11 mi?)


Mantik: Resmi aciklamaya gore gurultu (izlerin %20'sinde bir olay silinir/tasinir/kopyalanir) logda
yeni "dogrudan-takip" (directly-follows) cifti ve yeni iz varyantlari uretir. Gurultulu log,
temiz logdan daha FAZLA farkli directly-follows cifti ve daha fazla farkli iz varyanti icerir.
"""
import os, re, glob, statistics as st
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINES = []
def out(s=""):
    print(s); LINES.append(str(s))
pat = re.compile(r"pdc2025_(\d{6})(\d{2})\.xes$", re.I)
files = {}
for p in glob.glob(os.path.join(ROOT, "**", "*.xes"), recursive=True):
    if os.sep + "venv" + os.sep in p: continue
    m = pat.search(os.path.basename(p))
    if m: files.setdefault(m.group(1), {}).setdefault(m.group(2), p)
TAG = re.compile(r"<(string|boolean|int|date|float|id)\b([^>]*)>", re.I)
def attr(s, n):
    m = re.search(n + r'\s*=\s*"([^"]*)"', s); return m.group(1) if m else None
def traces(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    res = []
    for tr in re.findall(r"<trace\b.*?</trace>", text, flags=re.S):
        seq = []
        for ev in re.findall(r"<event\b.*?</event>", tr, flags=re.S):
            name = None
            for _, a in TAG.findall(ev):
                if attr(a, "key") == "concept:name": name = attr(a, "value"); break
            seq.append(name)
        res.append(tuple(seq))
    return res
def stats_of(tr):
    edges = set(); 
    for s in tr:
        for a, b in zip(s, s[1:]): edges.add((a, b))
    return len(edges), len(set(tr)), sum(len(s) for s in tr) / max(1, len(tr))
rows = []
for cfg, d in sorted(files.items()):
    if not all(k in d for k in ("00", "10", "11")): continue
    r = {k: stats_of(traces(d[k])) for k in ("00", "10", "11")}
    rows.append((cfg, r))
out(f"Konfigurasyon sayisi: {len(rows)}")
for idx, name in ((0, "farkli directly-follows cifti"), (1, "farkli iz varyanti"), (2, "ortalama iz uzunlugu")):
    for k in ("00", "10", "11"):
        out(f"  ..{k}: ortalama {name}: {st.mean(r[k][idx] for _, r in rows):.2f}")
    gt = sum(1 for _, r in rows if r["10"][idx] > r["00"][idx]); lt = sum(1 for _, r in rows if r["10"][idx] < r["00"][idx])
    out(f"  ..10 > ..00 olan konfigurasyon: {gt}, ..10 < ..00 olan: {lt}  (gurultulu logda 'daha fazla' beklenir)")
    out("")
out("YORUM: ..10/..11 icin directly-follows cifti ve iz varyanti ..00'dan sistematik olarak FAZLAYSA, ..10/..11 gurultuludur ve ..00 gurultusuzdur.")
out("Tersi cikarsa (..00 daha fazla), etiketler ters olabilir:")
open(os.path.join(ROOT, "scripts", "noise_direction_output.txt"), "w", encoding="utf-8").write("\n".join(LINES))
