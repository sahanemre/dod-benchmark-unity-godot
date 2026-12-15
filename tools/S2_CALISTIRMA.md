# S2 (Çarpışma) — Çalıştırma Rehberi

S2, S1'in devamıdır: dört yapılandırmada (Unity OOP, Unity DOTS, Godot OOP,
Godot DOD) **aynı çarpışma algoritması** elle yazılmıştır. Motorların fizik
sistemleri (Rigidbody, Collider, Area2D, PhysicsServer, Unity Physics)
kullanılmaz. S1 koduna ve sonuçlarına dokunulmadı; S2 `--scenario=S2` ile
seçilir.

## Algoritma (her kare, bu sırayla)

1. **Hareket:** S1 ile aynı (`pos += vel·dt`; duvarda hızın işareti döner,
   pozisyon sınıra kıstırılır). Tek fark: S2'de `dt` **sabit 1/60 s**'dir
   (aşağıdaki "Zaman adımı" bölümü).
2. **Broad-phase:** Uniform grid, hücre = 2r. Her kare sıfırdan counting sort
   ile kurulur: hücre başına sayım → prefix sum → indeks/referans dizisi.
   Dinamik liste ya da sözlük yoktur.
3. **Narrow-phase:** Entity i kendi hücresi + 8 komşu hücreye bakar (satır
   satır: dy = −1..1, dx = −1..1). Hücre içinde indeks sırasıyla, yalnızca
   j > i. Test: `d² < (2r)²`.
4. **Tepki:** Kesişen ve yaklaşan çiftte (`(vj − vi)·d < 0`) eşit kütleli
   elastik çarpışma: hızların normal bileşenleri değiş tokuş edilir
   (`f = ((vj−vi)·d)/d²`, `vi += f·d`, `vj −= f·d`). Çiftler sırayla işlenir;
   bir çiftin yeni hızı sonraki çiftlerde kullanılır (Gauss-Seidel).
   Pozisyon düzeltmesi yoktur.
5. **Sayım:** Kare başına kesişen çift sayısı (CSV metriği) ve tepki verilen
   çift sayısı (doğrulama dosyalarında).

**Ortak parametreler (dört yapılandırmada aynı sayılar):**

| Parametre | Değer |
|---|---|
| Dünya | Godot'un mantıksal 1280×720 alanı; hareket sınırları [10, 1270] × [10, 710] |
| r | 3,375 (S1 parity entity'si 6,75) |
| Hücre | 6,75 (= 2r; 187 × 104 hücre) |
| Hız | 300 birim/s |
| Simülasyon adımı (dt) | 1/60 s, sabit; doğrulama **ve** ölçüm modunda |

Unity'de S2 kamerası bu alanı gösterir (orthographic size 360, merkez
640,360); ekranda S1 parity ile aynı boyuttur.

**Zaman adımı:** S2'de simülasyon her modda kare başına sabit dt = 1/60 s
ilerler; gerçek kare süresi simülasyonu etkilemez. Böylece dört yapılandırma
k'ıncı karede aynı simülasyon durumunu (aynı pozisyonlar, aynı çiftler) işler;
kare başına iş yükü aynıdır ve ölçülen tek şey bu işin ne kadar sürdüğüdür.
S1 değişmedi: S1'de dt hâlâ gerçek kare süresidir.

**Ölçüm penceresi (kare sayısıyla):** Kare k, spawn'dan sonraki k'ıncı
simülasyon adımıdır. Dört yapılandırma **aynı kareleri** ölçer; böylece kare
başına iş yükü de aynı olur:

| N | Warmup (ölçülmez) | Ölçüm |
|---|---|---|
| 1K, 5K, 10K | kare 1–60 | kare 61–660 (600 kare) |
| 50K, 100K | kare 1–30 | kare 31–150 (120 kare) |

- Bellek ve görüntü kontrolü warmup'ın son karesinde (W) okunur.
- Her örnek, ölçülen karenin **gerçek süresidir** (kare başlangıçları arası).
- Neden S1'deki gibi saniye tabanlı pencere değil: yüksek N'de çift sayısı
  zamanla güçlü biçimde artar. Saniye tabanlı pencerede hızlı yapılandırma geç
  (daha ağır) kareleri ölçer. İlk S2 koşusunda 50K'da Godot DOD, Godot OOP'tan
  kare başına ~2,5 kat fazla çift işlemişti (`results/benchmarks/s2_v1_timewindow/`).

| Yapılandırma | Sabit dt nasıl uygulanır | Kare süresi (gerçek saat) |
|---|---|---|
| Unity OOP | `S2OopEntity.Update`, `Time.deltaTime` yerine `S2Params.FixedDt` | `Time.unscaledDeltaTime` |
| Unity DOTS | `S2FixedTimeSystem`: SimulationSystemGroup başında `World.PushTime(dt = 1/60)`, sonunda `S2RestoreTimeSystem` ile `PopTime`. S1 `MovementSystem` değişmeden `SystemAPI.Time.DeltaTime` okur. Yalnızca S2'de oluşturulur. | `Time.unscaledDeltaTime` |
| Godot OOP | `EntityS2.fixed_dt = 1/60` (her modda) | ardışık `_process` çağrıları arası `Time.get_ticks_usec` farkı |
| Godot DOD | `MovementWorld.update(FIXED_DT, …)` | ardışık `_process` çağrıları arası `Time.get_ticks_usec` farkı |

Godot'ta `_process(delta)` kullanılmaz. Godot bu değeri
`max_physics_steps_per_frame` (8) × 1/60 s = **133,3 ms** ile sınırlar; daha
uzun kareler yanlış (kısa) ölçülür. İlk S2 koşusunda Godot OOP 50K/100K
tam 133,3 ms görünmüştü. Unity'nin `unscaledDeltaTime`'ı sınırlanmaz.

Önceki sürümdeki `Time.captureDeltaTime` kaldırıldı. Unity'de bu ayar
`unscaledDeltaTime`'ı da değiştirdiği için ölçümde kullanılamazdı. Doğrulama
artık ölçümle aynı kod yolundan geçer.

**Başlangıç durumu:** Dört dilde aynı yazılmış ortak RNG kullanılır (seed
murmur3 fmix32 ile karıştırılır, sonra xorshift32). Seed = 1000 + run_index.
Entity başına 6 çekiliş yapılır: x, y, açı, r, g, b. Hız
`(float)cos((double)açı)·300` ile hesaplanır.

**Paradigma farkı (tek fark):**

| | OOP | DOD |
|---|---|---|
| Veri | Her entity kendi nesnesinde (`pos`, `vel` alanları); motorun transform'u yalnızca çizim için karede bir kez yazılır | SoA dizileri (`px`, `py`, `vx`, `vy`) |
| Grid | Nesne **referansları** | Entity **indeksleri** |
| Unity | `S2OopEntity` (MonoBehaviour, kendi `Update`'inde hareket) + `S2OopManager.LateUpdate`'te `S2OopGrid` | S1 `MovementSystem` + `S2CollisionSystem` (Burst, ana iş parçacığı, Job System yok; chunk'lardan SoA'ya toplama/geri yazma ölçüme dahil) |
| Godot | `EntityS2` (Node2D, kendi `_process`'inde hareket) + `S2ManagerOOP` (`process_priority = 1`, entity'lerden sonra) | `MovementWorld.update` (S1) + `MovementWorld.collide` (C++) |

**Referans uygulama:** `tools/s2_reference/s2_reference.c`, motorsuz C
kodudur ve aynı float32 işlem sırasını izler. `expected/` klasöründe N=1000 ve
N=10000 için (run 1, 300 kare) beklenen çıktılar vardır. Her iki N'de de grid
sonucu O(N²) brute force ile 300/300 karede aynıdır.

## Kontrol edilenler (geliştirme ortamı)

| Yapılandırma | N=1000 (300 kare) | N=10000 (300 kare) | Nasıl |
|---|---|---|---|
| Godot DOD | referansla 300/300 birebir; O(N²) 300/300 | 300/300 birebir | Gerçek Godot 4.6.2 (headless) |
| Godot OOP | 300/300 birebir | 300/300 birebir | Gerçek Godot 4.6.2 (headless) |
| Unity OOP | 300/300 birebir | 300/300 birebir | Çekirdek kod mono ile (Unity olmadan) |
| Unity DOTS | 300/300 birebir | 300/300 birebir | `S2Collision` çekirdeği mono ile (Burst olmadan) |

Sabit dt değişikliğinden sonra ayrıca:
- **Godot DOD ve OOP, ölçüm modunda** (N=1000, gerçek Godot, headless):
  - ilk 300 karede kesişen çift sayısı referansla 300/300 birebir;
  - gerçek kare süresi buna rağmen değişken (OOP'ta 6,7–20 ms);
  - `collision_pairs_mean` DOD'da 45,26, OOP'ta 45,28.
- **Unity OOP:** mono testi `Time.deltaTime` bilerek yanlış (37 ms) iken de
  300/300 birebir.
- **Unity DOTS:** `S2FixedTimeSystem` burada derlenemedi; Unity'de derlenip
  doğrulama koşusuyla kontrol edilecek.

Unity build'inde Mono JIT ve Burst'ün float yuvarlaması referanstan farklı
olabilir. Bu yüzden yörüngeler birkaç kare sonra ayrılır (bkz. "Kabul
ölçütü"). Gerçek sonuç için aşağıdaki doğrulama koşusunu çalıştır.

## 1. Build'ler

Yalnızca parity build'leri gerekir; published build'lere dokunma.

| Yapılandırma | Ne yapılacak | Klasör |
|---|---|---|
| Godot DOD | `cd godot\dod-benchmark-dod` → `scons platform=windows target=template_release`; sonra `demo` projesini **release** (Export With Debug kapalı) export et | `Documents\s1-builds\godot-dod-release\` |
| Godot OOP | **Release** export | `Documents\s1-builds\godot-oop-release\` |
| Unity OOP | Projeyi aç (yeni scriptler derlenir), Development Build kapalı, Build | `Documents\s1-builds\unity-oop\` |
| Unity DOTS | Aynı şekilde | `Documents\s1-builds\unity-dots\` |

- `template_debug`'ı yeniden derleme. Published Godot DOD, makaledeki DLL'i
  kullanır.
- Godot export'u yeni `scenes/S2Main.tscn` sahnesini ve scriptleri içerir
  (Resources → **Export all resources in the project**); ana sahne (S1)
  değişmedi.
- **Godot'ta S2 sahnesi nasıl seçilir:** Godot 4 export şablonları komut
  satırında sahne seçimini (`--scene`) kabul etmez; denenirse çıkış kodu 1
  ile kapanır. Bu yüzden runner, S2 koşusu süresince exe'nin yanına geçici
  bir `override.cfg` yazar (ana sahne = `S2Main.tscn`) ve koşu bitince siler.
  Dosyanın ilk satırı `; run_s1.ps1 S2 gecici ayari ...`dır. Koşu yarıda
  kesilirse bir sonraki çalıştırmada temizlenir. Build klasöründe runner'a ait
  olmayan bir `override.cfg` varsa runner hiç koşmadan durur.
- Aynı build'ler S1'de de kullanılır. `--scenario` verilmezse S1 eskisi gibi
  çalışır.

## 2. Doğrulama (ölçümden önce zorunlu)

```powershell
powershell -ExecutionPolicy Bypass -File tools\run_s1.ps1 -Scenario S2 -Validate
```

Dört yapılandırma, N=1000 ve 10000, 300 kare, sabit dt = 1/60 ile koşar
(8 koşu, birkaç dakika; Godot OOP 10K yaklaşık 15 s). Runner şu tabloları
basar:
- kare başına kesişen çift sayısı: referans ve dört yapılandırma yan yana,
- her yapılandırmanın referansla birebir aynı kare sayısı, ilk fark karesi,
  ilk 50 karede ve tümünde en büyük |fark|,
- O(N²) kontrol sonucu.

Tablo `results\benchmarks\s2_validate\validate_summary.txt` dosyasına da
yazılır.

**Kabul ölçütü:**
- O(N²) hatası 0 olmalı (grid doğru).
- **Godot (GDScript Vector2, C++):** referansla 300/300 birebir.
- **Unity (Mono JIT, Burst):**
  - Referansla birebir başlar, birkaç kare sonra ayrılır.
  - Ayrılmadan önceki kareler birebir olmalı. N=10000'de bu, binlerce çift
    ve tepki demektir; bir mantık hatası bunu sağlayamaz.
  - Ayrıldıktan sonra çift sayıları referansla aynı aralıkta kalmalı.

**Unity neden ayrılır:** Unity'nin Mono JIT'i ve Burst, float işlemleri
referanstan farklı yuvarlayabilir (ara sonuçlar daha yüksek hassasiyette ya
da FMA). Sistem kaotiktir: son basamaktaki (ulp düzeyi) bir fark, bir çiftin
`d² < (2r)²` eşiğini ya da yaklaşma testini birkaç karede değiştirir ve
yörüngeler ayrılır. Referansı yalnızca yuvarlamayı değiştirerek derlemek
aynı tabloyu verir:
- `gcc -O2 -mfma -ffp-contract=fast` (FMA), ya da
- ara sonuçları double'da tutan değişken.

İkisi de normal referanstan Unity OOP ile **aynı karelerde** ayrılır:
N=1000'de kare 24, N=10000'de kare 7.

Windows'taki ilk doğrulamanın sonuçları:

| | ilk fark (N=1000) | ilk fark (N=10000) | O(N²) hata |
|---|---|---|---|
| Godot OOP / DOD | yok (300/300) | yok (300/300) | 0 |
| Unity OOP | 24 | 7 | 0 |
| Unity DOTS | 34 | 7 | 0 |
| Referans, FMA ile | 24 | 7 | – |
| Referans, double ara hesapla | 24 | 7 | – |

Sonuç: dört yapılandırma aynı algoritmayı çalıştırır. Godot'ta kare kare
aynı durum işlenir. Unity'de durum ilk karelerde aynıdır, sonra yalnızca
float yuvarlaması yüzünden ayrılır; iş yükü istatistiksel olarak aynı kalır
(aynı yoğunluk, aynı ortalama çift sayısı). Bunu ölçüm modundaki
`collision_pairs_mean` gösterir (smoke test).

## 3. Smoke test (4 yapılandırma, N = 1000 ve 10000, 1 koşu)

```powershell
powershell -ExecutionPolicy Bypass -File tools\run_s1.ps1 -Scenario S2 -N 1000,10000 -Runs 1 -OutDir results\benchmarks\s2_smoke
```

8 koşu, yaklaşık 4 dakika. Hepsi `OK` olmalı. Birleşik CSV 17 sütunludur
(`scenario=S2`, son sütun `collision_pairs_mean`). Birleşik dosya `s2_runs.csv`.

## 4. Tam S2 ölçümü (parity, 4 yapılandırma × 5 N × 10 koşu)

```powershell
powershell -ExecutionPolicy Bypass -File tools\run_s1.ps1 -Scenario S2
```

Çıktı `results\benchmarks\s2\` altına gider. 200 koşu, tahmini **2–3 saat**.
- Hızlı yapılandırmaların koşuları kısadır.
- Godot OOP 50K'da kare başına ~0,5 s, 100K'da birkaç saniye sürer. 150
  kare + spawn ile tek koşu 100K'da 5–10 dakikayı bulabilir.
- S2'de varsayılan zaman aşımı 1800 s'dir. Koşuyu kesme.

## 5. Kontrol koşusu: çarpışma kapalı (saf çarpışma maliyeti için)

```powershell
powershell -ExecutionPolicy Bypass -File tools\run_s1.ps1 -Scenario S2 -NoCollide
```

- Exe'ye `--no-collide` geçer ve çarpışma adımı (grid, çift testi, tepki)
  atlanır. Unity DOTS'ta chunk → dizi toplama ve geri yazma da atlanır; bu
  veri taşıma bedeli de çarpışma maliyetinin parçası sayılır.
- Dünya, kamera, entity'ler, başlangıç durumu, sabit dt ve ölçülen kareler
  S2 ile aynıdır. `collision_pairs_mean` = 0 yazılır.
- Çıktı `results\benchmarks\s2_nocollide\s2_runs.csv`. 200 koşu, tahmini
  30–40 dk (çarpışma olmadığı için Godot OOP 100K da hızlıdır).
- `analysis/analyze_s2.py` bu dosyayı bulursa T6'yı ve
  `fig_s2_collision_cost`'u üretir:
  - çarpışma maliyeti = S2 − S2 (çarpışmasız), %95 GA (Welch);
  - çift başına ns = bu fark / ölçülen karelerdeki ortalama çift sayısı.
- Çarpışmasız koşuda entity'ler duvarlarda birikmez, yani konumları S2'den
  farklıdır. Hareket ve çizim maliyeti konuma neredeyse bağlı olmadığı için
  bu karşılaştırmayı etkilemez.

## Notlar ve kısıtlar

- **`collision_pairs_mean`:** Ölçülen karelerin ortalama kesişen çift sayısı.
  - Godot OOP ve DOD aynı kareleri bit düzeyinde aynı işler; değerleri
    birebir aynı olmalı.
  - Unity, float yuvarlaması yüzünden ilk karelerden sonra ayrılır (bkz.
    "Kabul ölçütü"). Değerleri yakın çıkar ama birebir değil. Bu fark
    çift sayısının hızla değiştiği yüksek N'de birkaç % olabilir.

  Referans, run 1 (seed 1001), ölçülen kareler:

  | N | 1K | 5K | 10K | 50K | 100K |
  |---|---|---|---|---|---|
  | Ortalama çift | 45,11 | 1262,46 | 5656,30 | 191 546,71 | 914 871,79 |

  Godot (headless, run 1) N=1000 ve 50K'da bu değerleri birebir verdi.
- **Yüksek N'de çift sayısı zamanla artar.** Entity'ler duvarlarda ve
  köşelerde birikir: duvar kıstırması + pozisyon düzeltmesi olmaması. 50K
  referansında duvar şeridindeki entity oranı %2,9'dan 900. karede %20,8'e
  çıkar. Enerji korunur (ortalama hız 300'de sabit). Bu, algoritmanın bir
  özelliğidir; kare tabanlı pencere sayesinde dört yapılandırma aynı kareleri
  ölçer. 100K'da çift sayısı ölçüm penceresinde kare 31'de 786 binden kare
  150'de 1 084 bine çıkar.
- **Yüksek N'de yoğunluk çok yüksek.** N=100.000'de alanın kapsama oranı
  yaklaşık %406'dır: entity'ler üst üste biner (kare başına yüz binlerce
  kesişen çift).
- **Godot OOP doğrulamasında O(N²) sütunu yoktur.** GDScript'te 300 kare
  brute force çok yavaştır. Aynı kontrol referans, Godot DOD ve Unity'de
  yapılır.
