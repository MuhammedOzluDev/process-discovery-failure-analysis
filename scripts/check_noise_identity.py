# -*- coding: utf-8 -*-
r"""
check_noise_identity.py  -  "noisy" (..10) ve "noisy_preclassified" (..11) ayni mi?

Iki sey kontrol eder:
 A) results tablosunda (metrics_latest_deduplicated.csv) ..10 ve ..11 sonuclari ayni mi?
 B) Asil kanit: PDC 2025 egitim loglari (.xes) - ..10 ve ..11 dosyalarinin olay dizileri ayni mi,
    ..11'de tek fark pdc:isPos izleri mi?
"""
import os, re, sys, csv, glob, hashlib
from collections import Counter

LINES = []
def out(s=""):
    print(s)
    LINES.append(str(s))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")

# ------------------------------------------------------------------ A) tablo
out("== A) RESULTS TABLOSU ==")
csv_path = sys.argv[1] if len(sys.argv) > 1 else None
if not csv_path:
    c = glob.glob(os.path.join(ROOT, "results", "**", "metrics_latest_deduplicated.csv"), recursive=True)
    csv_path = c[0] if c else None
if not csv_path or not os.path.exists(csv_path):
    out("metrics_latest_deduplicated.csv bulunamadi (A kismi atlandi).")
else:
    out(f"Dosya: {csv_path}")
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    by = {}
    for r in rows:
        by.setdefault(r["config"], {})[r["noise_status"]] = r
    cols = ["fitness", "precision", "generalization", "simplicity", "f1", "discovered_places", "discovered_transitions"]
    n_cfg = n_same_status = n_ok_pairs = 0
    n_identical = 0
    for cfg, d in by.items():
        if "noisy" in d and "noisy_preclassified" in d:
            n_cfg += 1
            a, b = d["noisy"], d["noisy_preclassified"]
            if a["status"] == b["status"]:
                n_same_status += 1
            if a["status"] == "ok" and b["status"] == "ok":
                n_ok_pairs += 1
                if all(a[c_] == b[c_] for c_ in cols):
                    n_identical += 1
    out(f"Konfigurasyon sayisi (noisy + noisy_preclassified ikisi de var): {n_cfg}")
    out(f"Durumu (ok/fail) ayni olan: {n_same_status} / {n_cfg}")
    out(f"Ikisi de tamamlanan cift: {n_ok_pairs} | 7 cikti degerinin (5 metrik + yer + gecis) hepsi birebir ayni olan: {n_identical}")

# ------------------------------------------------------------------ B) xes
out("")
out("== B) EGITIM LOGLARI (.xes) ==")
pat = re.compile(r"pdc2025_(\d{6})(\d{2})\.xes$", re.I)
files = {}
for p in glob.glob(os.path.join(ROOT, "**", "*.xes"), recursive=True):
    if os.sep + "venv" + os.sep in p:
        continue
    m = pat.search(os.path.basename(p))
    if m:
        files.setdefault(m.group(1), {}).setdefault(m.group(2), p)
cnt = Counter(len(v) for v in files.values())
out(f"Bulunan pdc2025_*.xes konfigurasyonu: {len(files)} | (konfigurasyon basina dosya sayisi dagilimi: {dict(cnt)})")
if not files:
    out("Hic .xes bulunamadi. Egitim loglari PDC2025 klasoru altinda baska bir yerde mi? Konumu bana yazin.")
    open(os.path.join(SCRIPTS, "noise_identity_output.txt"), "w", encoding="utf-8").write("\n".join(LINES))
    sys.exit(0)

TAG = re.compile(r"<(string|boolean|int|date|float|id)\b([^>]*)>", re.I)
def attr(s, name):
    m = re.search(name + r'\s*=\s*"([^"]*)"', s)
    return m.group(1) if m else None

def read_xes(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    traces = []
    for tr in re.findall(r"<trace\b.*?</trace>", text, flags=re.S):
        first_ev = tr.find("<event")
        head = tr if first_ev < 0 else tr[:first_ev]
        tattrs = {}
        for _, a in TAG.findall(head):
            k = attr(a, "key")
            if k:
                tattrs[k] = attr(a, "value")
        seq = []
        for ev in re.findall(r"<event\b.*?</event>", tr, flags=re.S):
            name = None
            for _, a in TAG.findall(ev):
                if attr(a, "key") == "concept:name":
                    name = attr(a, "value")
                    break
            seq.append(name)
        traces.append((tuple(seq), tattrs))
    return text, traces

def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

n_all3 = n_byte_10_11 = n_seq_10_11 = n_seq_00_11 = 0
n_cfg_ispos_11 = n_cfg_ispos_10 = 0
ispos_true = ispos_false = 0
frac_diff_00_10 = []
ntr = []
examples = []
for cfg, d in sorted(files.items()):
    if not all(k in d for k in ("00", "10", "11")):
        continue
    n_all3 += 1
    if sha(d["10"]) == sha(d["11"]):
        n_byte_10_11 += 1
    _, t00 = read_xes(d["00"])
    _, t10 = read_xes(d["10"])
    _, t11 = read_xes(d["11"])
    s00 = [t[0] for t in t00]; s10 = [t[0] for t in t10]; s11 = [t[0] for t in t11]
    ntr.append((len(s00), len(s10), len(s11)))
    if s10 == s11:
        n_seq_10_11 += 1
    if s00 == s11:
        n_seq_00_11 += 1
    if len(s00) == len(s10):
        frac_diff_00_10.append(sum(1 for a, b in zip(s00, s10) if a != b) / max(1, len(s00)))
    p11 = [t[1].get("pdc:isPos") for t in t11]
    p10 = [t[1].get("pdc:isPos") for t in t10]
    if any(v is not None for v in p11):
        n_cfg_ispos_11 += 1
        ispos_true += sum(1 for v in p11 if str(v).lower() == "true")
        ispos_false += sum(1 for v in p11 if str(v).lower() == "false")
    if any(v is not None for v in p10):
        n_cfg_ispos_10 += 1
    if len(examples) < 2:
        examples.append((cfg, len(s10), len(s11), sum(1 for v in p11 if v is not None)))

out(f"..00, ..10 ve ..11 uclusu bulunan konfigurasyon: {n_all3}")
if n_all3:
    out(f"..10 ve ..11 dosyalari bayt bayt ayni: {n_byte_10_11} / {n_all3}")
    out(f"..10 ve ..11 olay dizileri (her izin etkinlik sirasi) ayni: {n_seq_10_11} / {n_all3}")
    out(f"..00 (temiz) ve ..11 olay dizileri ayni: {n_seq_00_11} / {n_all3}  (0 beklenir: ..11 gurultulu)")
    if frac_diff_00_10:
        out(f"..00 ile ..10 arasinda farkli iz orani (ortalama): %{100*sum(frac_diff_00_10)/len(frac_diff_00_10):.1f}  (gurultu orani ~%20 beklenir)")
    out(f"pdc:isPos iz ozniteligi bulunan konfigurasyon: ..11'de {n_cfg_ispos_11} / {n_all3} | ..10'da {n_cfg_ispos_10} / {n_all3}")
    if n_cfg_ispos_11:
        out(f"..11 loglarinda toplam isPos=true iz: {ispos_true} | isPos=false iz: {ispos_false}  (konfigurasyon basina 20 + 20 beklenir)")
    out(f"Ornek konfigurasyonlar (konf., iz sayisi ..10, iz sayisi ..11, ..11'de isPos'lu iz): {examples}")
    out("")
    if n_seq_10_11 == n_all3 and n_cfg_ispos_11 == n_all3 and n_cfg_ispos_10 == 0:
        out("SONUC: ..11 = ..10 ile ayni olay dizileri + ek olarak pdc:isPos iz etiketleri. "
            "Inductive Miner bu etiketleri kullanmadigi icin iki kosul ayni modeli uretir.")
    else:
        out("SONUC: yukaridaki sayilari bana gonderin, yorumlayayim.")

out("")
out("== BITTI ==")
with open(os.path.join(SCRIPTS, "noise_identity_output.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(LINES))
print("\nCikti kaydedildi: scripts\\noise_identity_output.txt")
