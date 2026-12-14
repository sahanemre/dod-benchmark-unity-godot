"""
S2 (carpisma) analizi (tez): 4 yapilandirma x 5 N x 10 kosu, parity.

Olcum penceresi KARE sayisiyla tanimlidir (N<=10K: kare 61-660, N>=50K: kare
31-150); dort yapilandirma ayni simulasyon karelerini olcer.

Girdi:
  results/benchmarks/s2/s2_runs.csv   S2 tam set
  results/benchmarks/s1/s1_runs.csv   S1 parity tam set (S2'nin ek maliyeti icin)
  results/benchmarks/s2_nocollide/s2_runs.csv  (varsa) S2 kontrol kosusu, carpisma
      kapali; carpisma maliyeti = S2 - S2(no-collide) (T6, fig_s2_collision_cost)

Cikti:
  results/analysis/s2/*.csv + README.md   tablolar ve ozet
  results/figures/s2/*.png|pdf            IEEE uyumlu (gri tonlama) sekiller

Istatistik: n = 10 kosu; ortalama, SD, %95 GA (t), CV. Oranlarin %95 GA'si:
log-oranda delta yontemi, t kantili, Welch-Satterthwaite serbestlik derecesi.
Iki grup farki: Welch t-testi; her tablo (T2, T3, T6) bir test ailesi olarak
Holm-Bonferroni ile duzeltilir.

Calistirma:  python analysis/analyze_s2.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "results" / "benchmarks"
OUT_T = ROOT / "results" / "analysis" / "s2"
OUT_F = ROOT / "results" / "figures" / "s2"
OUT_T.mkdir(parents=True, exist_ok=True)
OUT_F.mkdir(parents=True, exist_ok=True)

CONFIG = {("unity", "oop"): "Unity OOP", ("unity", "dod"): "Unity DOTS",
          ("godot", "oop"): "Godot OOP", ("godot", "dod"): "Godot DOD"}
ORDER = ["Unity OOP", "Unity DOTS", "Godot OOP", "Godot DOD"]
ENTITY_COUNTS = [1_000, 5_000, 10_000, 50_000, 100_000]
WINDOW = {n: ("61-660", 600) if n <= 10_000 else ("31-150", 120) for n in ENTITY_COUNTS}

STYLE = {
    "Unity OOP":  dict(color="0.55", linestyle="-",  marker="o"),
    "Unity DOTS": dict(color="0.35", linestyle="--", marker="s"),
    "Godot OOP":  dict(color="0.75", linestyle="-.", marker="^"),
    "Godot DOD":  dict(color="0.05", linestyle=":",  marker="D"),
}
plt.rcParams.update({"font.size": 10, "font.family": "serif",
                     "axes.edgecolor": "black", "axes.linewidth": 0.8})


def load(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["config"] = [CONFIG[(e, p)] for e, p in zip(df["engine"], df["paradigm"])]
    df["private_mb"] = df["process_private_bytes"] / (1024 * 1024)
    return df


def summary(values) -> dict:
    v = np.asarray(values, dtype=float)
    n = len(v)
    sd = v.std(ddof=1)
    return {"n": n, "mean": v.mean(), "sd": sd,
            "ci95": stats.t.ppf(0.975, n - 1) * sd / np.sqrt(n), "cv_pct": 100 * sd / v.mean()}


def ratio_ci(a, b) -> tuple:
    """mean(a)/mean(b) ve %95 GA: log-oranda delta yontemi; kantil t dagilimindan,
    serbestlik derecesi Welch-Satterthwaite (Welch testiyle tutarli)."""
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
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def nfmt(n: int) -> str:
    return f"{n:,}".replace(",", ".")


s2 = load(BENCH / "s2" / "s2_runs.csv")
s1 = load(BENCH / "s1" / "s1_runs.csv")


def cell(df, cfg, n, col="mean_frame_time_ms"):
    return df[(df.config == cfg) & (df.N == n)].sort_values("run_index")[col].to_numpy()


# T1: ana tablo
t1 = []
for cfg in ORDER:
    for n in ENTITY_COUNTS:
        g = s2[(s2.config == cfg) & (s2.N == n)]
        s = summary(g.mean_frame_time_ms)
        t1.append({"config": cfg, "N": n, "window_frames": WINDOW[n][0], "runs": s["n"],
                   "frame_ms_mean": s["mean"], "frame_ms_sd": s["sd"], "frame_ms_ci95": s["ci95"],
                   "cv_pct": s["cv_pct"], "fps": 1000 / s["mean"],
                   "private_mb_mean": g.private_mb.mean(), "private_mb_sd": g.private_mb.std(ddof=1),
                   "pairs_mean": g.collision_pairs_mean.mean(),
                   "focus_lost_runs": int(g.focus_lost.sum()),
                   "graphics_api": "/".join(sorted(g.graphics_api.unique()))})
t1 = pd.DataFrame(t1)
t1.to_csv(OUT_T / "t1_s2_summary.csv", index=False, float_format="%.4f")

# T2: DOD hizlanmasi
t2 = []
for eng, oop, dod in (("Unity", "Unity OOP", "Unity DOTS"), ("Godot", "Godot OOP", "Godot DOD")):
    for n in ENTITY_COUNTS:
        a, b = cell(s2, oop, n), cell(s2, dod, n)
        r, lo, hi = ratio_ci(a, b)
        t2.append({"engine": eng, "N": n, "oop_ms": a.mean(), "dod_ms": b.mean(),
                   "speedup": r, "ci95_lo": lo, "ci95_hi": hi, "p_welch": welch(a, b)})
t2 = pd.DataFrame(t2)
t2["p_holm"] = holm(t2.p_welch)
t2.to_csv(OUT_T / "t2_s2_dod_speedup.csv", index=False, float_format="%.4f")

# T3: motorlar arasi
t3 = []
for level, uc, gc in (("OOP", "Unity OOP", "Godot OOP"), ("DOD", "Unity DOTS", "Godot DOD")):
    for n in ENTITY_COUNTS:
        a, b = cell(s2, uc, n), cell(s2, gc, n)
        r, lo, hi = ratio_ci(a, b)
        t3.append({"level": level, "N": n, "unity_ms": a.mean(), "godot_ms": b.mean(),
                   "unity_over_godot": r, "ci95_lo": lo, "ci95_hi": hi, "p_welch": welch(a, b)})
t3 = pd.DataFrame(t3)
t3["p_holm"] = holm(t3.p_welch)
t3.to_csv(OUT_T / "t3_s2_cross_engine.csv", index=False, float_format="%.4f")

# T4: is yuku kontrolu. Godot OOP ve DOD referansla bit duzeyinde ayni (dogrulama),
# ayni run_index (ayni seed) icin birebir ayni cift sayisini verir. Unity'nin
# ayni run_index'teki sapmasi float yuvarlamasindan gelir.
t4 = []
for n in ENTITY_COUNTS:
    ref = cell(s2, "Godot DOD", n, "collision_pairs_mean")
    row = {"N": n, "godot_dod_pairs": ref.mean(),
           "godot_oop_identical": bool(np.array_equal(ref, cell(s2, "Godot OOP", n, "collision_pairs_mean")))}
    for cfg, key in (("Unity OOP", "unity_oop"), ("Unity DOTS", "unity_dots")):
        dev = 100 * (cell(s2, cfg, n, "collision_pairs_mean") / ref - 1)
        row[f"{key}_pairs"] = cell(s2, cfg, n, "collision_pairs_mean").mean()
        row[f"{key}_dev_mean_pct"] = dev.mean()
        row[f"{key}_dev_maxabs_pct"] = np.abs(dev).max()
    t4.append(row)
t4 = pd.DataFrame(t4)
t4.to_csv(OUT_T / "t4_s2_workload_check.csv", index=False, float_format="%.4f")

# T5: S1 -> S2 ek maliyet (ayni yapilandirma ve N, parity, 1920x1080, D3D12).
# Kare basina carpisma maliyeti ~ (S2 - S1) / kesisen cift. Not: Unity'de S2 dunyasi
# ve kamerasi S1'den farklidir; fark carpismaya ek olarak bu kucuk farki da icerir.
t5 = []
for cfg in ORDER:
    for n in ENTITY_COUNTS:
        a, b = cell(s2, cfg, n), cell(s1, cfg, n)
        pairs = cell(s2, cfg, n, "collision_pairs_mean").mean()
        extra = a.mean() - b.mean()
        t5.append({"config": cfg, "N": n, "s1_ms": b.mean(), "s2_ms": a.mean(), "extra_ms": extra,
                   "s2_over_s1": a.mean() / b.mean(), "pairs": pairs,
                   "ns_per_pair": 1e6 * extra / pairs if pairs > 0 else np.nan})
t5 = pd.DataFrame(t5)
t5.to_csv(OUT_T / "t5_s1_to_s2_cost.csv", index=False, float_format="%.4f")

# T6: saf carpisma maliyeti = S2 - S2(no-collide). Iki kosu arasindaki tek fark
# carpisma adimi (DOTS'ta chunk -> dizi toplama ve geri yazma dahil).
NC_PATH = BENCH / "s2_nocollide" / "s2_runs.csv"
t6 = None
if NC_PATH.exists():
    nc = load(NC_PATH)
    t6 = []
    for cfg in ORDER:
        for n in ENTITY_COUNTS:
            a, b = cell(s2, cfg, n), cell(nc, cfg, n)
            if len(b) < 2:
                continue
            diff = a.mean() - b.mean()
            se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
            dof = se ** 4 / ((a.var(ddof=1) / len(a)) ** 2 / (len(a) - 1) + (b.var(ddof=1) / len(b)) ** 2 / (len(b) - 1))
            half = stats.t.ppf(0.975, dof) * se
            pairs = cell(s2, cfg, n, "collision_pairs_mean").mean()
            t6.append({"config": cfg, "N": n, "nocollide_ms": b.mean(), "s2_ms": a.mean(),
                       "collision_ms": diff, "collision_ci95": half, "collision_share_pct": 100 * diff / a.mean(),
                       "pairs": pairs, "ns_per_pair": 1e6 * diff / pairs, "ns_per_pair_ci95": 1e6 * half / pairs,
                       "p_welch": welch(a, b)})
    t6 = pd.DataFrame(t6)
    t6["p_holm"] = holm(t6.p_welch)
    t6.to_csv(OUT_T / "t6_collision_cost.csv", index=False, float_format="%.4f")

    # T7: iki DOD uygulamasinin bilesenleri (Unity DOTS / Godot DOD). Toplam kare
    # suresi = carpismasiz kisim + carpisma. Oran > 1: Godot DOD daha hizli.
    t7 = []
    for n in ENTITY_COUNTS:
        for part, ua, ga in (("toplam (S2)", cell(s2, "Unity DOTS", n), cell(s2, "Godot DOD", n)),
                             ("carpismasiz", cell(nc, "Unity DOTS", n), cell(nc, "Godot DOD", n))):
            r, lo, hi = ratio_ci(ua, ga)
            t7.append({"N": n, "part": part, "dots_ms": ua.mean(), "godot_dod_ms": ga.mean(),
                       "dots_over_godot": r, "ci95_lo": lo, "ci95_hi": hi, "p_welch": welch(ua, ga)})
        # Carpisma = S2 - carpismasiz (dort bagimsiz grup). Oranin GA'si: log-oranda delta
        # yontemi, Welch-Satterthwaite df (dort varyans bileseni). N < 10K'da fark gurultu
        # duzeyinde oldugu icin oran verilmez.
        if n >= 10_000:
            groups = [cell(s2, "Unity DOTS", n), cell(nc, "Unity DOTS", n),
                      cell(s2, "Godot DOD", n), cell(nc, "Godot DOD", n)]
            vm = [g.var(ddof=1) / len(g) for g in groups]
            cd = groups[0].mean() - groups[1].mean()
            cg = groups[2].mean() - groups[3].mean()
            comps = [vm[0] / cd ** 2, vm[1] / cd ** 2, vm[2] / cg ** 2, vm[3] / cg ** 2]
            dof = sum(comps) ** 2 / sum(c ** 2 / (len(g) - 1) for c, g in zip(comps, groups))
            se = np.sqrt(sum(comps))
            r = cd / cg
            t = stats.t.ppf(0.975, dof)
            t7.append({"N": n, "part": "carpisma (S2 - carpismasiz)", "dots_ms": cd, "godot_dod_ms": cg,
                       "dots_over_godot": r, "ci95_lo": r * np.exp(-t * se), "ci95_hi": r * np.exp(t * se),
                       "p_welch": np.nan})
    t7 = pd.DataFrame(t7)
    t7.to_csv(OUT_T / "t7_dod_components.csv", index=False, float_format="%.4f")


# --------------------------------------------------------------------- sekiller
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


fig, ax = plt.subplots(figsize=(6.5, 4.2))
for cfg in ORDER:
    d = t1[t1.config == cfg]
    ax.errorbar(d.N, d.frame_ms_mean, yerr=d.frame_ms_ci95, label=cfg, linewidth=1.5, markersize=5,
                markerfacecolor="white", markeredgewidth=1.2, capsize=3, **STYLE[cfg])
ax.axhline(1000 / 60, color="0.6", linestyle="--", linewidth=0.8)
ax.text(1050, 1000 / 60 * 1.08, "60 FPS", fontsize=8, color="0.4")
log_axes(ax, "Mean Frame Time (ms)")
ax.set_title("S2 (Collision): Frame Time vs. Entity Count (10 runs, 95% CI)")
ax.legend(fontsize=8, frameon=True, edgecolor="black")
save(fig, "fig_s2_frametime")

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
        ax.text(b.get_x() + b.get_width() / 2, v * 1.12, f"{v:.1f}$\\times$",
                ha="center", va="bottom", fontsize=7.5)
ax.set_yscale("log")
ax.axhline(1, color="black", linewidth=0.8, linestyle="--")
ax.set_ylim(0.5, t2.ci95_hi.max() * 2.5)
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda y, _: f"{y:g}"))
ax.set_xticks(x)
ax.set_xticklabels([f"{n:,}" for n in ENTITY_COUNTS])
ax.set_xlabel("Entity Count")
ax.set_ylabel("DOD Speedup over OOP ($\\times$, log)")
ax.set_title("S2 (Collision): DOD Speedup over OOP per Engine (95% CI)")
ax.legend(fontsize=8, frameon=True, edgecolor="black")
ax.grid(axis="y", which="both", alpha=0.25, color="0.7")
save(fig, "fig_s2_speedup")

fig, ax = plt.subplots(figsize=(6.5, 4.0))
for cfg in ORDER:
    d = t5[t5.config == cfg]
    ax.plot(d.N, d.s2_over_s1, label=cfg, linewidth=1.5, markersize=5,
            markerfacecolor="white", markeredgewidth=1.2, **STYLE[cfg])
ax.axhline(1, color="black", linewidth=0.8, linestyle="--")
log_axes(ax, "S2 / S1 Frame Time Ratio")
ax.set_title("Cost of Adding Collision: S2 Frame Time Relative to S1")
ax.legend(fontsize=8, frameon=True, edgecolor="black")
save(fig, "fig_s2_vs_s1")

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
ax.set_title("S2: Process Private Memory after Warm-up (mean $\\pm$ SD)")
ax.legend(fontsize=8, frameon=True, edgecolor="black")
save(fig, "fig_s2_memory")


if t6 is not None and len(t6):
    fig, ax = plt.subplots(figsize=(6.5, 4.0))
    for cfg in ORDER:
        # 1K-5K: fark olcum gurultusu / Godot DOD'da goruntu tabani duzeyinde; cizilmez
        d = t6[(t6.config == cfg) & (t6.N >= 10_000)]
        ax.errorbar(d.N, d.ns_per_pair, yerr=d.ns_per_pair_ci95, label=cfg, linewidth=1.5, markersize=5,
                    markerfacecolor="white", markeredgewidth=1.2, capsize=3, **STYLE[cfg])
    log_axes(ax, "Collision Cost per Intersecting Pair (ns)")
    ax.set_title("S2: Collision Cost per Intersecting Pair (N $\\geq$ 10,000, 95% CI)")
    ax.legend(fontsize=8, frameon=True, edgecolor="black")
    save(fig, "fig_s2_collision_cost")


# ------------------------------------------------------------------------- rapor
def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


L = ["# S2 (çarpışma) — analiz özeti", "",
     "Bu dosya `analysis/analyze_s2.py` tarafından üretilir; elle düzenlemeyin.",
     "Her hücre 10 bağımsız koşu (ayrı süreç, seed = 1000 + run_index). Ölçüm penceresi kare",
     "sayısıyla tanımlı: N ≤ 10K için kare 61–660, N ≥ 50K için kare 31–150; dört yapılandırma",
     "aynı simülasyon karelerini ölçer. GA = %95 güven aralığı (t). FPS = 1000 / ortalama kare süresi.",
     "", "## T1. Ana sonuçlar", ""]
L.append(md_table(
    ["Konfig", "N", "Kare süresi (ms) ± GA", "SD", "CV", "FPS", "Bellek (MB)", "Çift / kare"],
    [[r.config, nfmt(r.N), f"{tr(r.frame_ms_mean, 3)} ± {tr(r.frame_ms_ci95, 3)}", tr(r.frame_ms_sd, 3),
      f"%{tr(r.cv_pct, 1)}", tr(r.fps, 1), tr(r.private_mb_mean, 0), tr(r.pairs_mean, 1)]
     for r in t1.itertuples()]))
L += ["", "## T2. DOD hızlanması (OOP / DOD kare süresi)", ""]
L.append(md_table(
    ["Motor", "N", "OOP (ms)", "DOD (ms)", "Hızlanma", "%95 GA", "p (Welch, Holm)"],
    [[r.engine, nfmt(r.N), tr(r.oop_ms, 3), tr(r.dod_ms, 3), f"{tr(r.speedup)}×",
      f"{tr(r.ci95_lo)}–{tr(r.ci95_hi)}", fmt_p(r.p_holm)] for r in t2.itertuples()]))
L += ["", "## T3. Motorlar arası (Unity / Godot; > 1 ise Godot daha hızlı)", ""]
L.append(md_table(
    ["Düzey", "N", "Unity (ms)", "Godot (ms)", "Unity/Godot", "%95 GA", "p (Welch, Holm)"],
    [[r.level, nfmt(r.N), tr(r.unity_ms, 3), tr(r.godot_ms, 3), f"{tr(r.unity_over_godot)}×",
      f"{tr(r.ci95_lo)}–{tr(r.ci95_hi)}", fmt_p(r.p_holm)] for r in t3.itertuples()]))
L += ["", "## T4. İş yükü kontrolü (ölçülen karelerde ortalama kesişen çift)", "",
      "Godot OOP ve DOD aynı seed'de birebir aynı değeri verir (referansla bit düzeyinde aynı).",
      "Unity sapması = aynı run_index'te Godot'a göre fark (float yuvarlaması).", ""]
L.append(md_table(
    ["N", "Godot (OOP = DOD)", "Godot OOP birebir", "Unity OOP sapma (ort. / maks.)", "Unity DOTS sapma (ort. / maks.)"],
    [[nfmt(r.N), tr(r.godot_dod_pairs, 1), "evet" if r.godot_oop_identical else "HAYIR",
      f"%{tr(r.unity_oop_dev_mean_pct, 2)} / %{tr(r.unity_oop_dev_maxabs_pct, 2)}",
      f"%{tr(r.unity_dots_dev_mean_pct, 2)} / %{tr(r.unity_dots_dev_maxabs_pct, 2)}"] for r in t4.itertuples()]))
L += ["", "## T5. Çarpışmanın ek maliyeti (S2 − S1, aynı yapılandırma ve N)", "",
      "Kare başına ek süre ve kesişen çift başına yaklaşık maliyet. Unity'de S2 dünyası/kamerası",
      "S1'den biraz farklıdır; fark yalnızca çarpışmadan gelmez.", ""]
L.append(md_table(
    ["Konfig", "N", "S1 (ms)", "S2 (ms)", "Ek (ms)", "S2/S1", "ns / çift"],
    [[r.config, nfmt(r.N), tr(r.s1_ms, 3), tr(r.s2_ms, 3), tr(r.extra_ms, 3), f"{tr(r.s2_over_s1)}×",
      tr(r.ns_per_pair, 0) if r.N >= 5000 else "–"] for r in t5.itertuples()]))
if t6 is not None and len(t6):
    L += ["", "## T6. Saf çarpışma maliyeti (S2 − S2 çarpışmasız, aynı kod ve kareler)", "",
          "Kontrol koşusunda yalnızca çarpışma adımı atlanır (DOTS'ta toplama/geri yazma dahil).",
          "GA: Welch (iki ortalama farkı). Düşük N'de fark ölçüm gürültüsüne yakın olabilir.",
          "ns / çift = toplam çarpışma süresi / kesişen çift; grid kurma ve kesişmeyen aday",
          "kontrollerini de içerir. Çift sayısı küçükken (1K–5K) bu sabit kısım baskındır.", ""]
    L.append(md_table(
        ["Konfig", "N", "Çarpışmasız (ms)", "S2 (ms)", "Çarpışma (ms) ± GA", "Payı", "ns / çift ± GA", "p (Welch, Holm)"],
        [[r.config, nfmt(r.N), tr(r.nocollide_ms, 3), tr(r.s2_ms, 3),
          f"{tr(r.collision_ms, 3)} ± {tr(r.collision_ci95, 3)}", f"%{tr(r.collision_share_pct, 0)}",
          f"{tr(r.ns_per_pair, 0)} ± {tr(r.ns_per_pair_ci95, 0)}", fmt_p(r.p_holm)] for r in t6.itertuples()]))
    L += ["", "## T7. İki DOD uygulaması: bileşenler (Unity DOTS / Godot DOD; > 1 ise Godot DOD daha hızlı)", ""]
    L.append(md_table(
        ["N", "Bileşen", "DOTS (ms)", "Godot DOD (ms)", "DOTS/Godot", "%95 GA", "p (Welch)"],
        [[nfmt(r.N), r.part, tr(r.dots_ms, 3), tr(r.godot_dod_ms, 3), f"{tr(r.dots_over_godot, 3)}×",
          "–" if np.isnan(r.ci95_lo) else f"{tr(r.ci95_lo, 3)}–{tr(r.ci95_hi, 3)}",
          "–" if np.isnan(r.p_welch) else fmt_p(r.p_welch)] for r in t7.itertuples()]))

L += ["", "## Veri kalitesi", "",
      f"- {len(s2)} koşu; odak kaybı: {int(s2.focus_lost.sum())}; grafik API: "
      f"{', '.join(sorted(s2.graphics_api.unique()))}; pencere: {', '.join(sorted(s2.window_mode.unique()))}.",
      f"- En yüksek CV: %{tr(t1.cv_pct.max(), 1)} ({t1.loc[t1.cv_pct.idxmax(), 'config']}, "
      f"N={nfmt(int(t1.loc[t1.cv_pct.idxmax(), 'N']))}).",
      "", "## Şekiller", "",
      "`results/figures/s2/`: fig_s2_frametime, fig_s2_speedup, fig_s2_vs_s1, fig_s2_memory"
      + (", fig_s2_collision_cost" if t6 is not None and len(t6) else "") + " (png + pdf)."]
(OUT_T / "README.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
