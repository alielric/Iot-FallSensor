"""
SQLite ile veri saklama. SQLite, tek bir dosyada duran bir veritabanıdır;
sunucu kurmak gerekmez ve Python'un standart kütüphanesinde gelir.

İki tablo var:
  readings : telefondan gelen her ölçüm  (t, x, y, z, magnitude)
  events   : algılanan düşme olayları     (t, type, peak_g)
"""

import os
import sqlite3

# Veritabanı dosyası bu .py dosyasının yanında (app/falls.db) oluşur.
# .gitignore'da "*.db" olduğu için GitHub'a gitmez.
DB_FILE = os.path.join(os.path.dirname(__file__), "falls.db")


class Storage:
    def __init__(self, db_file=DB_FILE):
        # check_same_thread=False: paho-mqtt mesajları kendi iş parçacığında (thread)
        # işler; bağlantıyı orada da kullanabilmek için bu ayar gerekli.
        self.conn = sqlite3.connect(db_file, check_same_thread=False)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS readings (
                t         INTEGER,  -- telefonun zaman damgası (ms)
                x         REAL,     -- m/s²
                y         REAL,
                z         REAL,
                magnitude REAL      -- |a|, g cinsinden
            )""")
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                t      INTEGER,     -- olayın zamanı (ms)
                type   TEXT,        -- şimdilik hep "fall"
                peak_g REAL         -- çarpmadaki en yüksek |a|
            )""")
        self.conn.commit()

    def save_reading(self, t, x, y, z, magnitude):
        # "?" yer tutucuları değerleri güvenli şekilde yerleştirir (SQL injection'a karşı)
        self.conn.execute(
            "INSERT INTO readings (t, x, y, z, magnitude) VALUES (?, ?, ?, ?, ?)",
            (t, x, y, z, magnitude))
        self.conn.commit()

    def save_event(self, t, event_type, peak_g):
        self.conn.execute(
            "INSERT INTO events (t, type, peak_g) VALUES (?, ?, ?)",
            (t, event_type, peak_g))
        self.conn.commit()

    def count_readings(self):
        return self.conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
