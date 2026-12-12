# S2 v1 (zaman penceresi: 3 s warmup + 10 s ölçüm) — ham veri

200 koşu, 4 yapılandırma × 5 N × 10. Bu veri **tez için nihai değildir**:

- **Godot OOP 50K/100K kare süresi geçersiz:** Godot `_process(delta)`'yı
  `max_physics_steps_per_frame` (8) × 1/60 s = 133,3 ms ile sınırlar. Ölçülen
  133,3 ms bu tavandır; gerçek kare süresi daha uzundur (koşu süreleri 50K'da
  ~54 s, 100K'da ~200 s). Kare sayısı da buna göre: 3 s warmup = 22,5 kare,
  10 s = 75 kare (kare 23–98).
- **50K/100K'da kare başına iş yükü yapılandırmalar arasında farklı:** Çift
  sayısı zamanla güçlü biçimde artar (50K referans: kare 50'de 185 bin, kare
  900'de 863 bin; entity'ler duvarlarda/köşelerde birikir). Zaman penceresi
  hızlı yapılandırmada geç kareleri ölçtüğü için 50K'da Godot DOD kare başına
  ~2,5 kat daha fazla çift işler.

1K–10K verisi geçerlidir (iş yükü farkı ≤ %1,4; tüm kareler < 133 ms).
