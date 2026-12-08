"""
detector.py için küçük testler. Sahte ivme verisiyle senaryolar üretir.
Çalıştırma:  python test_detector.py
(Ek kütüphane gerekmez; her test assert ile kontrol edilir.)
"""

import math
from detector import FallDetector, G

STEP_MS = 50  # 20 Hz → her ölçüm arası 50 ms


def samples(g_value, duration_ms):
    """Belirli bir |a| değerinde (g cinsinden), belirli süre boyunca ölçüm listesi üretir.
    Basitlik için ivmenin tamamını z eksenine koyuyoruz: (0, 0, g*9.81)."""
    count = duration_ms // STEP_MS
    return [g_value] * count


def wave(low, high, duration_ms, period_ms=500):
    """Yürüme/sallama gibi düzenli salınım: |a| low ile high arasında gidip gelir."""
    result = []
    for i in range(duration_ms // STEP_MS):
        phase = (i * STEP_MS) / period_ms * 2 * math.pi
        result.append((low + high) / 2 + (high - low) / 2 * math.sin(phase))
    return result


def run(g_values):
    """g değerleri listesini sırayla dedektöre verir, oluşan olayları döner."""
    detector = FallDetector()
    events = []
    t = 0
    for g in g_values:
        event = detector.update(t, 0, 0, g * G)
        if event:
            events.append(event)
        t += STEP_MS
    return events


def run_timed(pairs):
    """Gerçek kayıtlar için: (zaman_ms, g) çiftlerini sırayla dedektöre verir.
    Gerçek telefonda ölçümler arası süre tam 50 ms değil, o yüzden zamanı da veriyoruz."""
    detector = FallDetector()
    events = []
    for t, g in pairs:
        event = detector.update(t, 0, 0, g * G)
        if event:
            events.append(event)
    return events


# Telefondan GERÇEK kayıt (falls.db'den alındı): telefon yatağa düşürüldü.
# (zaman_ms, |a| g) — 1000 ms'de çarpma (36g), sonra iki sekme (+0.3 sn, +1.25 sn),
# yatak ~3.8 sn sallanıyor, ardından telefon tamamen duruyor (0.99g).
REAL_BED_FALL = [
    (34, 1.02), (84, 0.95), (150, 0.87), (200, 0.84), (217, 0.83), (267, 0.94), (350, 0.89),
    (366, 0.88), (450, 0.89), (500, 0.82), (567, 0.01), (584, 0.01), (634, 0.01), (684, 0.02),
    (734, 0.03), (784, 0.04), (834, 0.05), (883, 0.06), (984, 19.49), (1000, 36.46),
    (1083, 0.03), (1134, 0.03), (1184, 0.03), (1217, 0.03), (1250, 0.03), (1317, 7.14),
    (1367, 3.01), (1417, 0.50), (1484, 1.28), (1517, 2.68), (1601, 1.57), (1660, 1.07),
    (1667, 1.11), (1717, 1.05), (1800, 0.99), (1867, 0.97), (1900, 0.96), (1967, 1.19),
    (1984, 1.13), (2067, 1.05), (2100, 1.12), (2167, 1.31), (2217, 1.55), (2250, 2.83),
    (2300, 2.13), (2350, 1.52), (2401, 1.17), (2484, 0.36), (2501, 0.37), (2551, 0.66),
    (2601, 0.69), (2667, 0.68), (2717, 0.93), (2800, 0.82), (2850, 0.76), (2867, 0.80),
    (2917, 0.87), (2984, 0.90), (3051, 0.86), (3102, 0.81), (3151, 0.84), (3217, 0.78),
    (3266, 0.77), (3284, 0.80), (3334, 0.88), (3417, 1.12), (3450, 1.14), (3517, 1.22),
    (3534, 1.39), (3600, 0.83), (3667, 0.61), (3700, 0.76), (3751, 0.87), (3834, 0.89),
    (3867, 0.84), (3916, 1.05), (3967, 0.81), (4033, 1.36), (4067, 1.27), (4150, 1.25),
    (4167, 1.30), (4217, 1.15), (4284, 1.17), (4351, 1.26), (4401, 1.30), (4417, 1.34),
    (4484, 1.08), (4567, 1.05), (4617, 1.26), (4668, 1.49), (4684, 0.52), (4767, 3.11),
    (4784, 1.15), (4834, 1.05), (4900, 0.96), (4951, 0.96), (5034, 0.99), (5067, 1.00),
    (5100, 0.99), (5184, 0.99), (5217, 0.99), (5250, 0.99), (5318, 0.99), (5367, 0.99),
    (5434, 0.99), (5485, 0.99), (5517, 0.99), (5583, 0.99), (5617, 0.99), (5684, 0.99),
    (5750, 0.99), (5784, 0.99), (5834, 0.99), (5900, 0.99), (5934, 0.99), (5984, 0.99),
    (6067, 0.99), (6100, 0.99), (6168, 0.99), (6201, 0.99), (6267, 1.00), (6317, 0.99),
    (6384, 0.99), (6417, 0.99), (6484, 0.99), (6534, 0.99), (6567, 0.99), (6617, 0.99),
    (6684, 0.99), (6717, 1.00), (6767, 0.99), (6817, 0.99), (6884, 0.99), (6917, 0.99),
    (6967, 0.99), (7051, 0.99), (7100, 0.99), (7150, 0.99), (7217, 0.99), (7250, 0.99),
]


def fall():
    """Gerçekçi bir düşme: ayakta → serbest düşüş → çarpma + sekme → yerde yatma"""
    return (samples(1.0, 1000)      # elde normal
            + samples(0.1, 300)     # 0.3 sn serbest düşüş
            + [3.5, 1.8, 2.7]       # çarpma ve küçük sekmeler
            + samples(1.0, 3000))   # yerde hareketsiz


# --- Senaryolar ---

def test_fall_is_detected():
    events = run(fall())
    assert len(events) == 1, events
    assert events[0]["peak_g"] == 3.5


def test_real_bed_fall_with_bounces():
    # Gerçek telefon kaydı: sekmeler yüzünden hareketsizlik ancak çarpmadan ~3.8 sn sonra
    # başlıyor. Eski kural 5. saniyede vazgeçtiği için bu düşmeyi kaçırıyordu.
    events = run_timed(REAL_BED_FALL)
    assert len(events) == 1, events
    assert events[0]["peak_g"] == 36.46


def test_standing_still_no_alarm():
    assert run(samples(1.0, 10000)) == []


def test_walking_no_alarm():
    # Yürürken |a| kabaca 0.7g ile 1.4g arasında gidip gelir
    assert run(wave(0.7, 1.4, 10000)) == []


def test_hard_shake_no_alarm():
    # Sert sallama: büyük tepe var ama önce serbest düşüş yok
    assert run(wave(0.5, 3.0, 5000) + samples(1.0, 3000)) == []


def test_free_fall_without_impact_no_alarm():
    # Telefonu havaya atıp yumuşakça yakalamak: serbest düşüş var, çarpma yok
    assert run(samples(1.0, 500) + samples(0.1, 300) + samples(1.2, 3000)) == []


def test_impact_too_late_no_alarm():
    # Serbest düşüşten 1.5 sn sonra gelen tepe → aynı olayın parçası sayılmaz
    data = samples(1.0, 500) + samples(0.1, 300) + samples(1.0, 1500) + [3.5] + samples(1.0, 3000)
    assert run(data) == []


def test_picked_up_after_fall_no_alarm():
    # Düştü ama hemen biri aldı ve hareket ettirmeye devam etti → hareketsizlik yok
    data = samples(1.0, 500) + samples(0.1, 300) + [3.5] + wave(0.6, 1.6, 6000)
    assert run(data) == []


def test_cooldown_prevents_duplicate_alarms():
    # Aynı 10 saniye içinde iki düşme → tek alarm
    assert len(run(fall() + fall())) == 1


def test_two_falls_far_apart_give_two_alarms():
    # Araya 10 sn'den uzun bekleme konursa ikinci düşme de yakalanır
    assert len(run(fall() + samples(1.0, 10000) + fall())) == 2


if __name__ == "__main__":
    # Bu dosyadaki "test_" ile başlayan tüm fonksiyonları sırayla çalıştır
    tests = [(name, fn) for name, fn in globals().items() if name.startswith("test_")]
    for name, fn in tests:
        fn()
        print(f"OK  {name}")
    print(f"\nTüm testler geçti ({len(tests)} adet).")
