# S1 yeniden koşu — analiz özeti

Bu dosya `analysis/analyze_s1_rerun.py` tarafından üretilir; elle düzenlemeyin.
Kare süresi = 10 s ölçüm penceresinin ortalaması; her hücre 10 bağımsız koşu
(ayrı süreç). GA = %95 güven aralığı (t dağılımı). FPS = 1000 / ortalama kare süresi.
Oranların GA'sı: log-oranda delta yöntemi, t kantili, Welch–Satterthwaite serbestlik derecesi.
p değerleri: Welch t-testi, her tablo (T2–T5) bir aile olarak Holm–Bonferroni ile düzeltilmiş.

## T1. Ana sonuçlar (parity, 10 koşu)

| Konfig | N | Kare süresi (ms) ± GA | SD | CV | FPS | Bellek (MB) |
|---|---|---|---|---|---|---|
| Unity OOP | 1.000 | 2,022 ± 0,026 | 0,037 | %1,8 | 494,6 | 802 |
| Unity OOP | 5.000 | 4,644 ± 0,026 | 0,036 | %0,8 | 215,3 | 823 |
| Unity OOP | 10.000 | 8,581 ± 0,186 | 0,260 | %3,0 | 116,5 | 848 |
| Unity OOP | 50.000 | 40,619 ± 0,452 | 0,632 | %1,6 | 24,6 | 1.148 |
| Unity OOP | 100.000 | 87,296 ± 1,715 | 2,397 | %2,7 | 11,5 | 1.333 |
| Unity DOTS | 1.000 | 2,276 ± 0,027 | 0,038 | %1,7 | 439,3 | 956 |
| Unity DOTS | 5.000 | 2,653 ± 0,076 | 0,107 | %4,0 | 376,9 | 957 |
| Unity DOTS | 10.000 | 3,027 ± 0,021 | 0,029 | %1,0 | 330,3 | 958 |
| Unity DOTS | 50.000 | 4,544 ± 0,012 | 0,016 | %0,4 | 220,0 | 970 |
| Unity DOTS | 100.000 | 7,073 ± 0,032 | 0,045 | %0,6 | 141,4 | 1.034 |
| Godot OOP | 1.000 | 1,582 ± 0,005 | 0,006 | %0,4 | 632,0 | 256 |
| Godot OOP | 5.000 | 4,804 ± 0,048 | 0,067 | %1,4 | 208,2 | 266 |
| Godot OOP | 10.000 | 10,221 ± 0,158 | 0,221 | %2,2 | 97,8 | 278 |
| Godot OOP | 50.000 | 50,020 ± 0,293 | 0,409 | %0,8 | 20,0 | 396 |
| Godot OOP | 100.000 | 100,542 ± 0,782 | 1,093 | %1,1 | 9,9 | 555 |
| Godot DOD | 1.000 | 1,470 ± 0,001 | 0,001 | %0,1 | 680,3 | 253 |
| Godot DOD | 5.000 | 1,508 ± 0,001 | 0,001 | %0,0 | 663,2 | 254 |
| Godot DOD | 10.000 | 1,545 ± 0,001 | 0,002 | %0,1 | 647,2 | 256 |
| Godot DOD | 50.000 | 2,441 ± 0,010 | 0,015 | %0,6 | 409,7 | 279 |
| Godot DOD | 100.000 | 3,212 ± 0,011 | 0,016 | %0,5 | 311,4 | 306 |

## T2. DOD hızlanması (OOP / DOD kare süresi)

| Motor | N | OOP (ms) | DOD (ms) | Hızlanma | %95 GA | p (Welch, Holm) |
|---|---|---|---|---|---|---|
| Unity | 1.000 | 2,022 | 2,276 | 0,89× | 0,87–0,90 | <0,001 |
| Unity | 5.000 | 4,644 | 2,653 | 1,75× | 1,70–1,80 | <0,001 |
| Unity | 10.000 | 8,581 | 3,027 | 2,83× | 2,77–2,90 | <0,001 |
| Unity | 50.000 | 40,619 | 4,544 | 8,94× | 8,84–9,04 | <0,001 |
| Unity | 100.000 | 87,296 | 7,073 | 12,34× | 12,10–12,59 | <0,001 |
| Godot | 1.000 | 1,582 | 1,470 | 1,08× | 1,07–1,08 | <0,001 |
| Godot | 5.000 | 4,804 | 1,508 | 3,19× | 3,15–3,22 | <0,001 |
| Godot | 10.000 | 10,221 | 1,545 | 6,62× | 6,51–6,72 | <0,001 |
| Godot | 50.000 | 50,020 | 2,441 | 20,49× | 20,35–20,63 | <0,001 |
| Godot | 100.000 | 100,542 | 3,212 | 31,31× | 31,05–31,56 | <0,001 |

## T3. Motorlar arası (Unity / Godot kare süresi; > 1 ise Godot daha hızlı)

| Düzey | N | Unity (ms) | Godot (ms) | Unity/Godot | %95 GA | p (Welch, Holm) |
|---|---|---|---|---|---|---|
| OOP | 1.000 | 2,022 | 1,582 | 1,28× | 1,26–1,29 | <0,001 |
| OOP | 5.000 | 4,644 | 4,804 | 0,97× | 0,96–0,98 | <0,001 |
| OOP | 10.000 | 8,581 | 10,221 | 0,84× | 0,82–0,86 | <0,001 |
| OOP | 50.000 | 40,619 | 50,020 | 0,81× | 0,80–0,82 | <0,001 |
| OOP | 100.000 | 87,296 | 100,542 | 0,87× | 0,85–0,89 | <0,001 |
| DOD | 1.000 | 2,276 | 1,470 | 1,55× | 1,53–1,57 | <0,001 |
| DOD | 5.000 | 2,653 | 1,508 | 1,76× | 1,71–1,81 | <0,001 |
| DOD | 10.000 | 3,027 | 1,545 | 1,96× | 1,95–1,97 | <0,001 |
| DOD | 50.000 | 4,544 | 2,441 | 1,86× | 1,85–1,87 | <0,001 |
| DOD | 100.000 | 7,073 | 3,212 | 2,20× | 2,19–2,21 | <0,001 |

## T4. Makale (3 koşu) / published yeniden koşu (10) / parity (10)

| Konfig | N | Makale (ms) | Published (ms) | Published vs makale | Parity (ms) | Parity vs published | p (Welch, Holm) |
|---|---|---|---|---|---|---|---|
| Unity OOP | 1.000 | 2,106 | 1,689 | %-19,8 | 2,035 | %20,5 | <0,001 |
| Unity OOP | 100.000 | 74,864 | 76,404 | %2,1 | 87,252 | %14,2 | <0,001 |
| Unity DOTS | 1.000 | 2,917 | 2,597 | %-11,0 | 2,313 | %-10,9 | <0,001 |
| Unity DOTS | 100.000 | 8,414 | 7,002 | %-16,8 | 7,145 | %2,0 | 0,017 |
| Godot OOP | 1.000 | 1,278 | 1,295 | %1,3 | 1,573 | %21,5 | <0,001 |
| Godot OOP | 100.000 | 121,352 | 117,988 | %-2,8 | 100,399 | %-14,9 | <0,001 |
| Godot DOD | 1.000 | 0,823 | 0,851 | %3,4 | 1,469 | %72,7 | <0,001 |
| Godot DOD | 100.000 | 3,251 | 3,327 | %2,3 | 3,213 | %-3,4 | 0,037 |

## T5. Unity DOTS render pipeline (parity): original vs lean

| N | Original (ms) | Lean (ms) | Fark (ms) | Fark (%) | p (Welch, Holm) |
|---|---|---|---|---|---|
| 1.000 | 2,693 | 2,263 | 0,430 | +%19,0 | <0,001 |
| 100.000 | 8,490 | 7,062 | 1,429 | +%20,2 | <0,001 |

## Revizyon notu (istatistik yöntemi)

Önceki sürümde oranların GA'sı sabit df = n1+n2−2 = 18 ile, p'ler düzeltmesiz verilmişti.
Şimdi: Welch–Satterthwaite df ve tablo bazında Holm. Ortalamalar, oranlar ve yüzdeler değişmedi.
Değişen gösterilen değerler:
- T2 GA sınırları (en fazla 0,02): Unity 10K 2,78→2,77; Unity 50K 9,03→9,04;
  Unity 100K 12,11–12,57 → 12,10–12,59; Godot 5K 3,16→3,15; Godot 10K 6,52–6,71 → 6,51–6,72;
  Godot 100K 31,06→31,05. T3 GA'ları iki ondalıkta değişmedi.
- T4 Unity DOTS 100K parity vs published: p 0,008 → 0,017 (Holm); hâlâ < 0,05.
  Godot DOD 100K: p = 0,037 (Holm sonrası aynı, ailenin en büyük p'si).
- Diğer bütün p değerleri Holm sonrası da < 0,001; hiçbir sonuç değişmedi.

## Veri kalitesi

- Tam set: 200 koşu; A/B profil: 160; A/B pipeline: 40.
- En yüksek CV (tam set): %4,0 (Unity DOTS, N=5,000).
- Odak kaybı (focus_lost=1): tam sette 0, A/B profilde 1, A/B pipeline'da 0 koşu.
- Grafik API: parity koşularının tümü d3d12; published Unity d3d11, Godot d3d12.

## Şekiller

`results/figures/s1_rerun/`: fig_s1r_frametime, fig_s1r_speedup, fig_s1r_profile_ab, fig_s1r_memory, fig_s1r_pipeline_ab (png + pdf).
