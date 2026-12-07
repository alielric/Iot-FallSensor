"""
Düşme algılama kuralı.

Fikir: Telefon düşerken ivmeölçer üç aşamalı bir iz bırakır:
  1. SERBEST DÜŞÜŞ : Telefon havadayken |a| neredeyse 0'a iner (yerçekimini "hissetmez").
  2. ÇARPMA        : Yere çarptığı an |a| çok büyük bir tepe yapar.
  3. HAREKETSİZLİK : Sonra yerde yatar, |a| yine ~1g olur ve sabit kalır.
Bu üç aşama SIRAYLA ve belirli süreler içinde olursa "DÜŞME" deriz.

Bu dosya MQTT'den, veritabanından, Telegram'dan habersizdir. Sadece sayıları alır,
karar verir. Böylece tek başına test edilebilir (bkz. test_detector.py).
"""

import math

# --- Eşikler (hepsi "g" cinsinden; 1g = 9.81 m/s², telefon masada dururken |a| ≈ 1g) ---
G = 9.81                  # m/s² → g çevirmek için
FREE_FALL_G = 0.4         # |a| bunun altına inerse serbest düşüş başladı say
IMPACT_G = 2.5            # |a| bunun üstüne çıkarsa çarpma oldu say
STILL_TOLERANCE_G = 0.3   # |a| 1g ± bu değer içindeyse "hareketsiz" say

# --- Süreler (milisaniye) ---
IMPACT_WINDOW_MS = 1000   # serbest düşüşten sonra çarpma en geç bu kadar sürede gelmeli
STILL_DURATION_MS = 2000  # çarpmadan sonra bu kadar süre kesintisiz hareketsiz kalmalı
STILL_TIMEOUT_MS = 5000   # çarpmadan sonra hareketsizlik bu süre içinde BAŞLAMAZSA vazgeç
                          # (yatağa düşen telefon sekip sallanabiliyor; başladıysa bitmesini bekleriz)
COOLDOWN_MS = 10000       # bir alarmdan sonra bu süre boyunca yeni alarm verme

# --- Durumlar ---
IDLE = "IDLE"              # normal, bir şey beklemiyoruz
FREE_FALL = "FREE_FALL"    # serbest düşüş gördük, çarpma bekliyoruz
IMPACT = "IMPACT"          # çarpma gördük, hareketsizlik bekliyoruz


def magnitude_g(x, y, z):
    """İvme vektörünün büyüklüğü, g cinsinden: √(x²+y²+z²) / 9.81"""
    return math.sqrt(x * x + y * y + z * z) / G


class FallDetector:
    """Basit bir durum makinesi: IDLE → FREE_FALL → IMPACT → (DÜŞME) → IDLE"""

    def __init__(self):
        self.state = IDLE
        self.free_fall_time = 0     # serbest düşüşün başladığı an (ms)
        self.impact_time = 0        # çarpmanın olduğu an (ms)
        self.still_since = None     # hareketsizliğin başladığı an (ms), yoksa None
        self.peak_g = 0.0           # çarpmadaki en yüksek |a|
        self.last_alert_time = None # son alarmın zamanı (cooldown için)

    def update(self, t, x, y, z):
        """
        Her yeni ölçümde çağrılır. t: milisaniye cinsinden zaman damgası, x/y/z: m/s².
        Düşme tespit edilirse {"t":..., "peak_g":...} döner, aksi halde None.
        """
        g = magnitude_g(x, y, z)

        # Cooldown: az önce alarm verdiysek bir süre hiçbir şeye bakma
        if self.last_alert_time is not None and t - self.last_alert_time < COOLDOWN_MS:
            return None

        if self.state == IDLE:
            if g < FREE_FALL_G:
                self.state = FREE_FALL
                self.free_fall_time = t

        elif self.state == FREE_FALL:
            if g > IMPACT_G:
                # Serbest düşüşten sonra çarpma geldi → 2. aşama
                self.state = IMPACT
                self.impact_time = t
                self.peak_g = g
                self.still_since = None
            elif t - self.free_fall_time > IMPACT_WINDOW_MS:
                # 1 saniye geçti, çarpma gelmedi → yanlış alarm, başa dön
                self.state = IDLE

        elif self.state == IMPACT:
            self.peak_g = max(self.peak_g, g)  # sekmelerde daha büyük tepe olabilir

            if abs(g - 1.0) <= STILL_TOLERANCE_G:
                # Hareketsiz görünüyor; ne zamandır böyle?
                if self.still_since is None:
                    self.still_since = t
                if t - self.still_since >= STILL_DURATION_MS:
                    # Üç aşama da tamam → DÜŞME!
                    event = {"t": t, "peak_g": round(self.peak_g, 2)}
                    self.state = IDLE
                    self.last_alert_time = t
                    return event
            else:
                # Hâlâ hareket var (sekme, biri telefonu aldı...) → sayacı sıfırla
                self.still_since = None

            # Zaman aşımı: çarpmadan 5 sn sonra hâlâ hareket varsa → düşme değil.
            # Ama şu an hareketsizlik sayılıyorsa (still_since dolu) kesmiyoruz;
            # sekmelerden sonra geç başlayan hareketsizliğin 2 saniyesini tamamlamasına izin veriyoruz.
            if self.still_since is None and t - self.impact_time > STILL_TIMEOUT_MS:
                self.state = IDLE

        return None
