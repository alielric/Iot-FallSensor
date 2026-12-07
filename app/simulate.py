"""
Telefon olmadan test için sahte ivme verisi gönderir. Telefonun yaptığının aynısını yapar:
20 Hz'de <prefix>/phone/accel topic'ine {"t","x","y","z"} JSON'u publish eder.

Senaryo (~7 sn): 2 sn elde tutma → 0.3 sn serbest düşüş → çarpma → 3.5 sn yerde hareketsiz.
Ayrıca alert topic'ine abone olur; main.py düşmeyi yakalarsa alarmı burada da görürüz.

Çalıştırma (main.py başka bir terminalde çalışırken):
  ..\\.venv\\Scripts\\python simulate.py           → içinde düşme olan veri
  ..\\.venv\\Scripts\\python simulate.py normal    → sadece normal hareket (alarm OLMAMALI)
"""

import json
import os
import random
import sys
import time

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
TOPIC_PREFIX = os.getenv("TOPIC_PREFIX")
ACCEL_TOPIC = f"{TOPIC_PREFIX}/phone/accel"
ALERT_TOPIC = f"{TOPIC_PREFIX}/phone/alert"

G = 9.81
STEP = 0.05  # 50 ms → 20 Hz


def make_scenario(with_fall):
    """Her ölçüm için |a| değerlerini (g cinsinden) içeren bir liste döner."""
    if not with_fall:
        # 7 sn hafif hareket: |a| 0.8g – 1.25g arasında
        return [random.uniform(0.8, 1.25) for _ in range(140)]
    return ([random.uniform(0.9, 1.1) for _ in range(40)]    # 2 sn elde
            + [random.uniform(0.0, 0.2) for _ in range(6)]   # 0.3 sn serbest düşüş
            + [3.8, 1.9, 2.6, 1.2]                           # çarpma + sekmeler
            + [random.uniform(0.95, 1.05) for _ in range(70)])  # 3.5 sn yerde


def to_xyz(g_value):
    """|a| değerini rastgele bir yöne dağıtıp x, y, z (m/s²) üretir."""
    dx, dy, dz = random.gauss(0, 0.2), random.gauss(0, 0.2), 1.0  # çoğunlukla z ekseninde
    length = (dx * dx + dy * dy + dz * dz) ** 0.5
    scale = g_value * G / length
    return dx * scale, dy * scale, dz * scale


def on_message(client, userdata, msg):
    print(f"  >>> ALARM GELDİ ({msg.topic}): {msg.payload.decode()}")


def main():
    with_fall = not (len(sys.argv) > 1 and sys.argv[1] == "normal")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="simulator")
    client.username_pw_set(os.getenv("MQTT_USER"), os.getenv("MQTT_PASS"))
    client.tls_set()
    client.on_message = on_message
    client.connect(os.getenv("MQTT_HOST"), int(os.getenv("MQTT_PORT", "8883")))
    client.subscribe(ALERT_TOPIC, qos=1)
    client.loop_start()  # ağ işlerini arka planda yürüt, biz publish edelim

    scenario = make_scenario(with_fall)
    print(f"{len(scenario)} ölçüm gönderiliyor ({'DÜŞMELİ' if with_fall else 'NORMAL'} senaryo)...")
    for g_value in scenario:
        x, y, z = to_xyz(g_value)
        payload = {"t": int(time.time() * 1000), "x": round(x, 3), "y": round(y, 3), "z": round(z, 3)}
        client.publish(ACCEL_TOPIC, json.dumps(payload), qos=0)
        time.sleep(STEP)

    print("Gönderim bitti. Alarm için 3 sn bekleniyor...")
    time.sleep(3)
    client.loop_stop()
    client.disconnect()


if __name__ == "__main__":
    main()
