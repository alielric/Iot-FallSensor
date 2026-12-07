"""
Ana uygulama. Akış:
  1. .env'den gizli bilgileri oku
  2. HiveMQ Cloud broker'ına TLS ile (port 8883) kendi kullanıcı adı/şifremle bağlan
  3. <prefix>/phone/accel topic'ine abone ol
  4. Gelen her ölçümü: SQLite'a yaz → düşme kuralına ver
  5. Düşme olursa: olayı DB'ye yaz + Telegram mesajı at + <prefix>/phone/alert topic'ine publish et

Çalıştırma (app klasöründeyken):  ..\\.venv\\Scripts\\python main.py
"""

import json
import os
from datetime import datetime

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

from detector import FallDetector, magnitude_g
from notifier import TelegramNotifier
from storage import Storage

# --- Ayarlar: hepsi .env dosyasından (proje kökünde), kodda şifre yok ---
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
MQTT_HOST = os.getenv("MQTT_HOST")
MQTT_PORT = int(os.getenv("MQTT_PORT", "8883"))
MQTT_USER = os.getenv("MQTT_USER")
MQTT_PASS = os.getenv("MQTT_PASS")
TOPIC_PREFIX = os.getenv("TOPIC_PREFIX")

ACCEL_TOPIC = f"{TOPIC_PREFIX}/phone/accel"   # telefon buraya ölçüm gönderir
ALERT_TOPIC = f"{TOPIC_PREFIX}/phone/alert"   # biz buraya alarm göndeririz

LOG_EVERY = 20  # her 20 ölçümde bir (≈ saniyede bir) özet satırı yaz

# --- Parçalar ---
storage = Storage()
detector = FallDetector()
notifier = TelegramNotifier(os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID"))
message_count = 0


def log(text):
    """Başında saat olan bir log satırı yazar."""
    print(f"{datetime.now():%H:%M:%S} {text}", flush=True)


def on_connect(client, userdata, flags, reason_code, properties):
    """Broker bağlantı isteğimize cevap verince çağrılır."""
    if reason_code.is_failure:
        log(f"[MQTT] Bağlantı reddedildi: {reason_code}")
        return
    log(f"[MQTT] Bağlandı: {MQTT_HOST}:{MQTT_PORT} (TLS)")
    # Aboneliği burada yapıyoruz: bağlantı koparsa ve paho yeniden bağlanırsa
    # bu fonksiyon tekrar çalışır ve abonelik de yenilenir.
    client.subscribe(ACCEL_TOPIC, qos=0)
    log(f"[MQTT] Abone olundu: {ACCEL_TOPIC}")


def on_disconnect(client, userdata, flags, reason_code, properties):
    log(f"[MQTT] Bağlantı koptu ({reason_code}), yeniden denenecek...")
    # Broker aynı client_id ile ikinci bir bağlantı gelince öncekini atar.
    # İki main.py aynı anda çalışırsa birbirlerini sürekli düşürürler.
    log("[MQTT] (Sürekli kopuyorsa: başka bir pencerede de main.py çalışıyor olabilir, birini kapat.)")


def on_message(client, userdata, msg):
    """accel topic'ine her mesaj geldiğinde çağrılır."""
    global message_count

    # 1) Mesajı çöz: {"t": ms, "x": .., "y": .., "z": ..}
    try:
        data = json.loads(msg.payload)
        t = int(data["t"])
        x, y, z = float(data["x"]), float(data["y"]), float(data["z"])
    except (ValueError, KeyError, TypeError):
        log(f"[UYARI] Bozuk mesaj atlandı: {msg.payload[:80]!r}")
        return

    # 2) Kaydet
    mag = magnitude_g(x, y, z)
    storage.save_reading(t, x, y, z, mag)
    message_count += 1
    if message_count % LOG_EVERY == 0:
        log(f"[VERİ] {message_count} ölçüm alındı | son |a| = {mag:.2f}g")

    # 3) Kuralı kontrol et (durum değişince ekrana yaz ki demoda görünsün)
    old_state = detector.state
    event = detector.update(t, x, y, z)
    if detector.state != old_state and not event:
        log(f"[KURAL] {old_state} -> {detector.state}  (|a| = {mag:.2f}g)")

    # 4) Düşme varsa: eylemler
    if event:
        handle_fall(client, event)


def handle_fall(client, event):
    when = datetime.fromtimestamp(event["t"] / 1000).strftime("%H:%M:%S")
    log(f"[ALARM] *** DÜŞME ALGILANDI *** saat {when}, çarpma {event['peak_g']}g")

    # a) Olayı veritabanına yaz
    storage.save_event(event["t"], "fall", event["peak_g"])

    # b) alert topic'ine publish et (telefondaki sayfa bunu dinliyor)
    #    QoS 1: broker'ın mesajı aldığını onaylamasını istiyoruz, alarm kaybolmasın.
    payload = json.dumps({"t": event["t"], "type": "fall", "peak_g": event["peak_g"]})
    client.publish(ALERT_TOPIC, payload, qos=1)
    log(f"[ALARM] {ALERT_TOPIC} topic'ine gönderildi")

    # c) Telegram bildirimi
    text = f"⚠️ DÜŞME ALGILANDI!\nSaat: {when}\nÇarpma şiddeti: {event['peak_g']} g"
    if notifier.send(text):
        log("[ALARM] Telegram mesajı gönderildi")


def main():
    if not all([MQTT_HOST, MQTT_USER, MQTT_PASS, TOPIC_PREFIX]):
        raise SystemExit("Eksik ayar! .env dosyasını kontrol et (.env.example'a bak).")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="laptop-fall-app")
    client.username_pw_set(MQTT_USER, MQTT_PASS)  # kendi kullanıcı adı/şifrem
    client.tls_set()  # TLS aç: bağlantı şifrelenir, sunucunun sertifikası doğrulanır
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message

    log(f"[MQTT] Bağlanılıyor: {MQTT_HOST}:{MQTT_PORT} ...")
    client.connect(MQTT_HOST, MQTT_PORT)
    try:
        client.loop_forever()  # mesajları dinle; bağlantı koparsa kendisi yeniden bağlanır
    except KeyboardInterrupt:
        log(f"Kapatılıyor. Veritabanındaki toplam ölçüm: {storage.count_readings()}")
        client.disconnect()


if __name__ == "__main__":
    main()
