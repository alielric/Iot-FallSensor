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
