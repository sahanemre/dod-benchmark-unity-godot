"""
S1 yeniden kosu analizi (tez): 10 tekrar, parity + A/B testleri.

Girdi (tools/run_s1.ps1 ciktilari, birlesik CSV'ler):
  results/benchmarks/s1/s1_runs.csv              tam S1 seti (parity, 4 konfig x 5 N x 10)
  results/benchmarks/s1_ab_profile/s1_runs.csv   published vs parity (N = 1K, 100K)
  results/benchmarks/s1_ab_pipeline/s1_runs.csv  Unity DOTS pipeline original vs lean (parity)
  results/benchmarks/benchmarkresults.xlsx       makaledeki 3 kosu (karsilastirma icin)

Cikti:
  results/analysis/s1_rerun/*.csv   tablolar
  results/analysis/s1_rerun/README.md   tablolarin ozet raporu
  results/figures/s1_rerun/*.png|pdf    IEEE uyumlu (gri tonlama) sekiller

Istatistik:
  - Her hucre: n = 10 kosu; ortalama, standart sapma, %95 GA (t dagilimi), CV.
  - Oranlar (hizlanma vb.): log-oranda delta yontemi, %95 GA; t kantili,
    Welch-Satterthwaite serbestlik derecesi (Welch testiyle tutarli).
  - Iki grup farki: Welch t-testi (esit varyans varsayimi yok). Her tablo (T2-T5)
    bir test ailesi olarak Holm-Bonferroni ile duzeltilir; raporlanan p'ler duzeltilmis.
  - FPS = 1000 / ortalama kare suresi (yayinlanan AvgFPS ile ayni tanim).

Calistirma:  python analysis/analyze_s1_rerun.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import openpyxl
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "results" / "benchmarks"
OUT_T = ROOT / "results" / "analysis" / "s1_rerun"
OUT_F = ROOT / "results" / "figures" / "s1_rerun"
OUT_T.mkdir(parents=True, exist_ok=True)
OUT_F.mkdir(parents=True, exist_ok=True)

CONFIG = {("unity", "oop"): "Unity OOP", ("unity", "dod"): "Unity DOTS",
          ("godot", "oop"): "Godot OOP", ("godot", "dod"): "Godot DOD"}
ORDER = ["Unity OOP", "Unity DOTS", "Godot OOP", "Godot DOD"]
ENTITY_COUNTS = [1_000, 5_000, 10_000, 50_000, 100_000]

# analysis/analyze.py ile ayni gri tonlama stili (siyah-beyaz baskida okunur)
STYLE = {
    "Unity OOP":  dict(color="0.55", linestyle="-",  marker="o"),
    "Unity DOTS": dict(color="0.35", linestyle="--", marker="s"),
    "Godot OOP":  dict(color="0.75", linestyle="-.", marker="^"),
    "Godot DOD":  dict(color="0.05", linestyle=":",  marker="D"),
}
HATCH = {"paper": "", "published": "//", "parity": "..", "original": "//", "lean": ".."}
SHADE = {"paper": "0.85", "published": "0.55", "parity": "0.2", "original": "0.55", "lean": "0.2"}

plt.rcParams.update({"font.size": 10, "font.family": "serif",
                     "axes.edgecolor": "black", "axes.linewidth": 0.8})


# --------------------------------------------------------------------------- veri
def load_runs(sub: str) -> pd.DataFrame:
    df = pd.read_csv(BENCH / sub / "s1_runs.csv")
    df["config"] = [CONFIG[(e, p)] for e, p in zip(df["engine"], df["paradigm"])]
    df["private_mb"] = df["process_private_bytes"] / (1024 * 1024)
    return df


def load_paper() -> pd.DataFrame:
    """Makaledeki 3 kosu (benchmarkresults.xlsx): kosu basina ortalama kare suresi."""
    sheets = {"Unity OOP": "unity-oop", "Unity DOTS": "unity-dod",
              "Godot OOP": "godot-oop", "Godot DOD": "godot-dod"}
    wb = openpyxl.load_workbook(BENCH / "benchmarkresults.xlsx", data_only=True)
    rows = []
    for cfg, prefix in sheets.items():
        for k in (1, 2, 3):
            ws = wb[f"{prefix}-{k}"]
            header = [c.value for c in ws[1]]
            ci, ft = header.index("EntityCount"), header.index("AvgFrameTime_ms")
            for r in ws.iter_rows(min_row=2, values_only=True):
                if r[ci] is None:
                    continue
                rows.append({"config": cfg, "N": int(r[ci]), "run_index": k,
                             "mean_frame_time_ms": float(str(r[ft]).replace(",", "."))})
    return pd.DataFrame(rows)


def summary(values: np.ndarray) -> dict:
    v = np.asarray(values, dtype=float)
    n = len(v)
    mean = v.mean()
    sd = v.std(ddof=1) if n > 1 else 0.0
    half = stats.t.ppf(0.975, n - 1) * sd / np.sqrt(n) if n > 1 else 0.0
    return {"n": n, "mean": mean, "sd": sd, "ci95": half, "cv_pct": 100 * sd / mean if mean else 0.0}


def ratio_ci(a: np.ndarray, b: np.ndarray) -> tuple:
    """mean(a)/mean(b) ve %95 GA: log-oranda delta yontemi, t kantili,
    Welch-Satterthwaite serbestlik derecesi."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    r = a.mean() / b.mean()
    va = a.var(ddof=1) / (len(a) * a.mean() ** 2)
    vb = b.var(ddof=1) / (len(b) * b.mean() ** 2)
    dof = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    t = stats.t.ppf(0.975, dof)
    se = np.sqrt(va + vb)
    return r, r * np.exp(-t * se), r * np.exp(t * se)


def holm(pvals) -> np.ndarray:
    """Holm-Bonferroni duzeltmesi (bir tablo = bir test ailesi)."""
    p = np.asarray(pvals, float)
    order = np.argsort(p)
    m = len(p)
    adj = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (m - rank) * p[idx])
        adj[idx] = min(1.0, running)
    return adj


def welch(a, b) -> float:
    return float(stats.ttest_ind(a, b, equal_var=False).pvalue)


def fmt_p(p: float) -> str:
    return "<0,001" if p < 0.001 else f"{p:.3f}".replace(".", ",")


def tr(x: float, d: int = 2) -> str:
    """Turkce ondalik (rapor icin)."""
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ------------------------------------------------------------------------ tablolar
s1 = load_runs("s1")
ab = load_runs("s1_ab_profile")
pipe = load_runs("s1_ab_pipeline")
paper = load_paper()

# T1: ana tablo (parity, 10 kosu)
t1 = []
for cfg in ORDER:
    for n in ENTITY_COUNTS:
        g = s1[(s1.config == cfg) & (s1.N == n)]
        s = summary(g.mean_frame_time_ms)
        m = summary(g.private_mb)
        t1.append({"config": cfg, "N": n, "runs": s["n"], "frame_ms_mean": s["mean"], "frame_ms_sd": s["sd"],
                   "frame_ms_ci95": s["ci95"], "cv_pct": s["cv_pct"], "fps": 1000 / s["mean"],
                   "private_mb_mean": m["mean"], "private_mb_sd": m["sd"],
                   "focus_lost_runs": int(g.focus_lost.sum()),
                   "graphics_api": "/".join(sorted(g.graphics_api.unique()))})
t1 = pd.DataFrame(t1)
t1.to_csv(OUT_T / "t1_parity_summary.csv", index=False, float_format="%.4f")

# T2: DOD hizlanmasi (OOP / DOD), motor basina
t2 = []
for eng, oop, dod in (("Unity", "Unity OOP", "Unity DOTS"), ("Godot", "Godot OOP", "Godot DOD")):
    for n in ENTITY_COUNTS:
        a = s1[(s1.config == oop) & (s1.N == n)].mean_frame_time_ms
        b = s1[(s1.config == dod) & (s1.N == n)].mean_frame_time_ms
        r, lo, hi = ratio_ci(a, b)
        t2.append({"engine": eng, "N": n, "oop_ms": a.mean(), "dod_ms": b.mean(),
                   "speedup": r, "ci95_lo": lo, "ci95_hi": hi, "p_welch": welch(a, b)})
t2 = pd.DataFrame(t2)
t2["p_holm"] = holm(t2.p_welch)
t2.to_csv(OUT_T / "t2_dod_speedup.csv", index=False, float_format="%.4f")

# T3: motorlar arasi (Unity / Godot kare suresi; > 1: Godot daha hizli)
t3 = []
for level, uc, gc in (("OOP", "Unity OOP", "Godot OOP"), ("DOD", "Unity DOTS", "Godot DOD")):
    for n in ENTITY_COUNTS:
        a = s1[(s1.config == uc) & (s1.N == n)].mean_frame_time_ms
        b = s1[(s1.config == gc) & (s1.N == n)].mean_frame_time_ms
        r, lo, hi = ratio_ci(a, b)
        t3.append({"level": level, "N": n, "unity_ms": a.mean(), "godot_ms": b.mean(),
                   "unity_over_godot": r, "ci95_lo": lo, "ci95_hi": hi, "p_welch": welch(a, b)})
t3 = pd.DataFrame(t3)
t3["p_holm"] = holm(t3.p_welch)
t3.to_csv(OUT_T / "t3_cross_engine.csv", index=False, float_format="%.4f")

# T4: published vs parity (+ makaledeki 3 kosu)
t4 = []
for cfg in ORDER:
    for n in (1_000, 100_000):
        pp = paper[(paper.config == cfg) & (paper.N == n)].mean_frame_time_ms
        pu = ab[(ab.config == cfg) & (ab.N == n) & (ab.profile == "published")].mean_frame_time_ms
        pa = ab[(ab.config == cfg) & (ab.N == n) & (ab.profile == "parity")].mean_frame_time_ms
        t4.append({"config": cfg, "N": n, "paper_ms": pp.mean(), "paper_runs": len(pp),
                   "published_ms": pu.mean(), "published_sd": pu.std(ddof=1),
                   "parity_ms": pa.mean(), "parity_sd": pa.std(ddof=1),
                   "published_vs_paper_pct": 100 * (pu.mean() / pp.mean() - 1),
                   "parity_vs_published_pct": 100 * (pa.mean() / pu.mean() - 1),
                   "p_parity_vs_published": welch(pa, pu)})
t4 = pd.DataFrame(t4)
t4["p_holm"] = holm(t4.p_parity_vs_published)
t4.to_csv(OUT_T / "t4_profile_ab.csv", index=False, float_format="%.4f")

# T5: Unity DOTS pipeline (parity): original vs lean
t5 = []
for n in (1_000, 100_000):
    o = pipe[(pipe.N == n) & (pipe.dots_pipeline == "original")].mean_frame_time_ms
    l = pipe[(pipe.N == n) & (pipe.dots_pipeline == "lean")].mean_frame_time_ms
    t5.append({"N": n, "original_ms": o.mean(), "original_sd": o.std(ddof=1),
               "lean_ms": l.mean(), "lean_sd": l.std(ddof=1),
               "original_vs_lean_ms": o.mean() - l.mean(),
               "original_vs_lean_pct": 100 * (o.mean() / l.mean() - 1), "p_welch": welch(o, l)})
t5 = pd.DataFrame(t5)
t5["p_holm"] = holm(t5.p_welch)
t5.to_csv(OUT_T / "t5_dots_pipeline_ab.csv", index=False, float_format="%.4f")


# ------------------------------------------------------------------------- sekiller
def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT_F / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(OUT_F / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def log_axes(ax, ylabel):
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Entity Count")
    ax.set_ylabel(ylabel)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda y, _: f"{y:g}"))
    ax.grid(True, which="both", alpha=0.25, color="0.7")


# F1: kare suresi vs N (parity, 10 kosu, %95 GA)
fig, ax = plt.subplots(figsize=(6.5, 4.2))
for cfg in ORDER:
    d = t1[t1.config == cfg]
    ax.errorbar(d.N, d.frame_ms_mean, yerr=d.frame_ms_ci95, label=cfg, linewidth=1.5, markersize=5,
                markerfacecolor="white", markeredgewidth=1.2, capsize=3, **STYLE[cfg])
ax.axhline(1000 / 60, color="0.6", linestyle="--", linewidth=0.8)
ax.text(1050, 1000 / 60 * 1.08, "60 FPS", fontsize=8, color="0.4")
log_axes(ax, "Mean Frame Time (ms)")
ax.set_title("S1: Frame Time vs. Entity Count (parity, 10 runs, 95% CI)")
ax.legend(fontsize=8, frameon=True, edgecolor="black")
save(fig, "fig_s1r_frametime")

# F2: DOD hizlanmasi (parity), motor basina
fig, ax = plt.subplots(figsize=(6.5, 4.0))
x = np.arange(len(ENTITY_COUNTS))
w = 0.36
for k, (eng, hatch, shade) in enumerate((("Unity", "//", "0.65"), ("Godot", "..", "0.15"))):
    d = t2[t2.engine == eng]
    yerr = np.vstack([d.speedup - d.ci95_lo, d.ci95_hi - d.speedup])
    bars = ax.bar(x + (k - 0.5) * w, d.speedup, w, yerr=yerr, capsize=3, label=eng,
                  color=shade, edgecolor="black", linewidth=0.8, hatch=hatch,
                  error_kw=dict(ecolor="black", lw=0.8))
    for b, v in zip(bars, d.speedup):
        ax.text(b.get_x() + b.get_width() / 2, v * 1.03 + 0.2, f"{v:.1f}$\\times$",
                ha="center", va="bottom", fontsize=7.5)
ax.axhline(1, color="black", linewidth=0.8, linestyle="--")
ax.set_xticks(x)
ax.set_xticklabels([f"{n:,}" for n in ENTITY_COUNTS])
ax.set_xlabel("Entity Count")
ax.set_ylabel("DOD Speedup over OOP ($\\times$)")
ax.set_ylim(0, t2.ci95_hi.max() * 1.12)
ax.set_title("S1: DOD Speedup over OOP per Engine (parity, 95% CI)")
ax.legend(fontsize=8, frameon=True, edgecolor="black")
ax.grid(axis="y", alpha=0.25, color="0.7")
save(fig, "fig_s1r_speedup")

# F3: makale (3) / published (10) / parity (10), N = 1K ve 100K
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.8))
for ax, n in zip(axes, (1_000, 100_000)):
    d = t4[t4.N == n].set_index("config").loc[ORDER]
    xs = np.arange(len(ORDER))
    for k, (col, key, lab) in enumerate((("paper_ms", "paper", "Paper (3 runs)"),
                                         ("published_ms", "published", "Published (10 runs)"),
                                         ("parity_ms", "parity", "Parity (10 runs)"))):
        ax.bar(xs + (k - 1) * 0.27, d[col], 0.27, label=lab, color=SHADE[key],
               edgecolor="black", linewidth=0.7, hatch=HATCH[key])
    ax.set_xticks(xs)
    ax.set_xticklabels([c.replace(" ", "\n") for c in ORDER], fontsize=8)
    ax.set_ylabel("Mean Frame Time (ms)")
    ax.set_title(f"N = {n:,}")
    ax.grid(axis="y", alpha=0.25, color="0.7")
axes[0].legend(fontsize=7, frameon=True, edgecolor="black")
fig.suptitle("S1: Paper vs. Published Re-run vs. Parity", fontsize=10)
save(fig, "fig_s1r_profile_ab")

# F4: bellek (process private bytes) vs N
fig, ax = plt.subplots(figsize=(6.5, 4.0))
for cfg in ORDER:
    d = t1[t1.config == cfg]
    ax.errorbar(d.N, d.private_mb_mean, yerr=d.private_mb_sd, label=cfg, linewidth=1.5, markersize=5,
                markerfacecolor="white", markeredgewidth=1.2, capsize=3, **STYLE[cfg])
ax.set_xscale("log")
ax.set_xlabel("Entity Count")
ax.set_ylabel("Process Private Bytes (MB)")
ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))
ax.grid(True, which="both", alpha=0.25, color="0.7")
ax.set_title("S1: Process Private Memory after Warm-up (parity, mean $\\pm$ SD)")
ax.legend(fontsize=8, frameon=True, edgecolor="black")
save(fig, "fig_s1r_memory")

# F5: DOTS pipeline A/B
fig, ax = plt.subplots(figsize=(4.6, 3.6))
xs = np.arange(2)
for k, key in enumerate(("original", "lean")):
    ax.bar(xs + (k - 0.5) * 0.36, t5[f"{key}_ms"], 0.36, yerr=t5[f"{key}_sd"], capsize=3,
           label={"original": "Original URP pipeline", "lean": "Lean pipeline"}[key],
           color=SHADE[key], edgecolor="black", linewidth=0.8, hatch=HATCH[key],
           error_kw=dict(ecolor="black", lw=0.8))
for i, row in t5.iterrows():
    ax.text(i, max(row.original_ms, row.lean_ms) * 1.06, f"+{row.original_vs_lean_pct:.0f}%",
            ha="center", fontsize=8)
ax.set_xticks(xs)
ax.set_xticklabels(["N = 1,000", "N = 100,000"])
ax.set_ylabel("Mean Frame Time (ms)")
ax.set_title("Unity DOTS: Render Pipeline A/B (parity)", fontsize=10)
ax.legend(fontsize=7.5, frameon=True, edgecolor="black")
ax.grid(axis="y", alpha=0.25, color="0.7")
ax.set_ylim(0, t5.original_ms.max() * 1.25)
save(fig, "fig_s1r_pipeline_ab")


# --------------------------------------------------------------------------- rapor
def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


lines = ["# S1 yeniden koşu — analiz özeti",
         "",
         "Bu dosya `analysis/analyze_s1_rerun.py` tarafından üretilir; elle düzenlemeyin.",
         "Kare süresi = 10 s ölçüm penceresinin ortalaması; her hücre 10 bağımsız koşu",
         "(ayrı süreç). GA = %95 güven aralığı (t dağılımı). FPS = 1000 / ortalama kare süresi.",
         "Oranların GA'sı: log-oranda delta yöntemi, t kantili, Welch–Satterthwaite serbestlik derecesi.",
         "p değerleri: Welch t-testi, her tablo (T2–T5) bir aile olarak Holm–Bonferroni ile düzeltilmiş.",
         "",
         "## T1. Ana sonuçlar (parity, 10 koşu)", ""]
lines.append(md_table(
    ["Konfig", "N", "Kare süresi (ms) ± GA", "SD", "CV", "FPS", "Bellek (MB)"],
    [[r.config, f"{r.N:,}".replace(",", "."), f"{tr(r.frame_ms_mean, 3)} ± {tr(r.frame_ms_ci95, 3)}",
      tr(r.frame_ms_sd, 3), f"%{tr(r.cv_pct, 1)}", tr(r.fps, 1), tr(r.private_mb_mean, 0)]
     for r in t1.itertuples()]))
lines += ["", "## T2. DOD hızlanması (OOP / DOD kare süresi)", ""]
lines.append(md_table(
    ["Motor", "N", "OOP (ms)", "DOD (ms)", "Hızlanma", "%95 GA", "p (Welch, Holm)"],
    [[r.engine, f"{r.N:,}".replace(",", "."), tr(r.oop_ms, 3), tr(r.dod_ms, 3), f"{tr(r.speedup)}×",
      f"{tr(r.ci95_lo)}–{tr(r.ci95_hi)}", fmt_p(r.p_holm)] for r in t2.itertuples()]))
lines += ["", "## T3. Motorlar arası (Unity / Godot kare süresi; > 1 ise Godot daha hızlı)", ""]
lines.append(md_table(
    ["Düzey", "N", "Unity (ms)", "Godot (ms)", "Unity/Godot", "%95 GA", "p (Welch, Holm)"],
    [[r.level, f"{r.N:,}".replace(",", "."), tr(r.unity_ms, 3), tr(r.godot_ms, 3), f"{tr(r.unity_over_godot)}×",
      f"{tr(r.ci95_lo)}–{tr(r.ci95_hi)}", fmt_p(r.p_holm)] for r in t3.itertuples()]))
lines += ["", "## T4. Makale (3 koşu) / published yeniden koşu (10) / parity (10)", ""]
lines.append(md_table(
    ["Konfig", "N", "Makale (ms)", "Published (ms)", "Published vs makale", "Parity (ms)",
     "Parity vs published", "p (Welch, Holm)"],
    [[r.config, f"{r.N:,}".replace(",", "."), tr(r.paper_ms, 3), tr(r.published_ms, 3),
      f"%{tr(r.published_vs_paper_pct, 1)}", tr(r.parity_ms, 3), f"%{tr(r.parity_vs_published_pct, 1)}",
      fmt_p(r.p_holm)] for r in t4.itertuples()]))
lines += ["", "## T5. Unity DOTS render pipeline (parity): original vs lean", ""]
lines.append(md_table(
    ["N", "Original (ms)", "Lean (ms)", "Fark (ms)", "Fark (%)", "p (Welch, Holm)"],
    [[f"{r.N:,}".replace(",", "."), tr(r.original_ms, 3), tr(r.lean_ms, 3), tr(r.original_vs_lean_ms, 3),
      f"+%{tr(r.original_vs_lean_pct, 1)}", fmt_p(r.p_holm)] for r in t5.itertuples()]))
lines += ["", "## Revizyon notu (istatistik yöntemi)", "",
          "Önceki sürümde oranların GA'sı sabit df = n1+n2−2 = 18 ile, p'ler düzeltmesiz verilmişti.",
          "Şimdi: Welch–Satterthwaite df ve tablo bazında Holm. Ortalamalar, oranlar ve yüzdeler değişmedi.",
          "Değişen gösterilen değerler:",
          "- T2 GA sınırları (en fazla 0,02): Unity 10K 2,78→2,77; Unity 50K 9,03→9,04;",
          "  Unity 100K 12,11–12,57 → 12,10–12,59; Godot 5K 3,16→3,15; Godot 10K 6,52–6,71 → 6,51–6,72;",
          "  Godot 100K 31,06→31,05. T3 GA'ları iki ondalıkta değişmedi.",
          "- T4 Unity DOTS 100K parity vs published: p 0,008 → 0,017 (Holm); hâlâ < 0,05.",
          "  Godot DOD 100K: p = 0,037 (Holm sonrası aynı, ailenin en büyük p'si).",
          "- Diğer bütün p değerleri Holm sonrası da < 0,001; hiçbir sonuç değişmedi."]
lines += ["", "## Veri kalitesi", "",
          f"- Tam set: {len(s1)} koşu; A/B profil: {len(ab)}; A/B pipeline: {len(pipe)}.",
          f"- En yüksek CV (tam set): %{tr(t1.cv_pct.max(), 1)} "
          f"({t1.loc[t1.cv_pct.idxmax(), 'config']}, N={t1.loc[t1.cv_pct.idxmax(), 'N']:,}).",
          f"- Odak kaybı (focus_lost=1): tam sette {int(s1.focus_lost.sum())}, A/B profilde "
          f"{int(ab.focus_lost.sum())}, A/B pipeline'da {int(pipe.focus_lost.sum())} koşu.",
          "- Grafik API: parity koşularının tümü d3d12; published Unity d3d11, Godot d3d12.",
          "",
          "## Şekiller", "",
          "`results/figures/s1_rerun/`: fig_s1r_frametime, fig_s1r_speedup, fig_s1r_profile_ab, "
          "fig_s1r_memory, fig_s1r_pipeline_ab (png + pdf)."]
(OUT_T / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

print("\n".join(lines))
