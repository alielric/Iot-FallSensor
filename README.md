# Telefon ile Düşme Algılama — "Close the Loop" IoT Projesi

İstanbul Üniversitesi · CMPE4638 Introduction to Internet of Things · Dönem Projesi

Telefonun ivmeölçeri veriyi **MQTT** ile gönderir. Laptopta çalışan Python uygulaması bu veriyi
**SQLite**'a kaydeder ve bir **düşme kuralı** uygular. Düşme algılanınca sistem, araya insan girmeden,
**Telegram bildirimi** gönderir ve **alarm topic'ine** yayın yapar. Telefondaki sayfa da bu alarmı
ekranda gösterir.

## Mimari

```mermaid
flowchart LR
    A["📱 Telefon tarayıcısı<br/>docs/index.html<br/>ivmeölçer (x, y, z)"]
    B["☁️ HiveMQ Cloud<br/>MQTT broker"]
    C["💻 Python uygulaması<br/>app/main.py"]
    D[("SQLite<br/>falls.db")]
    E["✈️ Telegram bot"]

    A -- "MQTT over WebSocket + TLS<br/>wss :8884<br/>.../phone/accel (20 Hz)" --> B
    B -- "MQTT + TLS :8883" --> C
    C --> D
    C -- "HTTPS" --> E
    C -- ".../phone/alert" --> B
    B -- ".../phone/alert" --> A
```

| Parça | Görev |
|---|---|
| `docs/index.html` | Telefon tarayıcısında açılır (GitHub Pages). Sensörü okur, 20 Hz'de broker'a gönderir, alarmları gösterir. |
| HiveMQ Cloud | Ücretsiz MQTT broker. Kendi kullanıcı adım/şifremle, sadece TLS ile erişilir. |
| `app/main.py` | Broker'a bağlanır, ölçümleri alır, kaydeder, kuralı çalıştırır, eylemleri yapar. |
| `app/detector.py` | Düşme kuralı (MQTT/DB'den bağımsız, tek başına test edilebilir). |
| `app/storage.py` | SQLite: `readings(t, x, y, z, magnitude)` ve `events(t, type, peak_g)` tabloları. |
| `app/notifier.py` | Telegram Bot API ile mesaj gönderir. |
| `app/simulate.py` | Telefon olmadan test için sahte ivme verisi (içinde düşme olan) gönderir. |
| `app/test_detector.py` | Düşme kuralının sahte verilerle birim testleri. |

Laptop broker'a **dışarı doğru** bağlanır. Port açmak, sunucu ya da domain gerekmez, her şey ücretsizdir.

### Topic yapısı
| Topic | Yön | İçerik |
|---|---|---|
| `cmpe4638/<ogrenci_no>/phone/accel` | telefon → uygulama | `{"t": ms, "x": .., "y": .., "z": ..}` (m/s², yerçekimi dahil) |
| `cmpe4638/<ogrenci_no>/phone/alert` | uygulama → telefon | `{"t": ms, "type": "fall", "peak_g": ..}` |

Öğrenci numarasıyla başlayan bir önek kullanılıyor, böylece başka kişilerin topic'lerine karışılmıyor.

## Neden MQTT?

- **Yayınla/abone ol (pub/sub):** Telefon ile uygulama birbirini tanımaz, ikisi de broker'a bağlanır.
  Telefon veri yayınlar, uygulama abone olur. Aynı yapı tersine de çalışır: uygulama alarm yayınlar,
  telefon abone olur. Yeni bir dinleyici eklemek için (ör. ikinci bir uygulama) kodu değiştirmek gerekmez.
- **Hafif:** Mesaj başlığı yalnızca birkaç bayttır ve bağlantı bir kez açılıp açık kalır. Saniyede 20 mesaj
  gönderirken HTTP'deki gibi her istekte yeni başlıklar ve yeni bağlantı maliyeti olmaz.
- **QoS:** Ölçümler QoS 0 ile gider (biri kaybolsa sorun değil, 50 ms sonra yenisi gelir). Alarmlar
  QoS 1 ile gider (broker alındığını onaylar, alarm kaybolmaz).
- **Güvenlik desteği:** Kullanıcı adı/şifre ile kimlik doğrulama ve TLS şifreleme standart olarak var.
- **Çift yönlü:** Aynı bağlantı üzerinden telefon hem veri gönderir hem alarm alır. HTTP'de bunun için
  telefonun sürekli sunucuyu yoklaması (polling) gerekirdi.

**HTTP ile kıyas:** HTTP istek/cevap modelidir. Telefon her ölçüm için bir POST atardı ve laptopun
dışarıdan erişilebilir bir sunucu olması gerekirdi (port açma, sabit IP). Sunucudan telefona alarm
göndermek de doğrudan mümkün olmazdı. MQTT'de iki taraf da broker'a dışarı doğru bağlandığı için bu
sorunlar yoktur.

**Neden WebSocket üzerinden?** Tarayıcıdaki JavaScript ham TCP soketi açamaz, sadece HTTP ve WebSocket
kullanabilir. Bu yüzden telefon tarafında MQTT, WebSocket içinde taşınır (`wss://…:8884/mqtt`).
Python tarafı doğrudan MQTT/TCP kullanır (`:8883`). Broker iki tarafı da aynı topic'lerde buluşturur.

## Düşme kuralı

`|a| = √(x² + y² + z²) / 9.81` (g cinsinden; telefon dururken ≈ 1g). Üç aşama **sırayla** olursa düşme:

1. **Serbest düşüş:** `|a| < 0.4g` (telefon havada, yerçekimini "hissetmez")
2. **Çarpma:** en geç **1 sn** içinde `|a| > 2.5g`
3. **Hareketsizlik:** ardından **2 sn** boyunca `|a| = 1g ± 0.3`

Hareketsizliğin çarpmadan sonraki **5 sn** içinde başlaması gerekir. Başladıysa, 2 saniyesini
tamamlaması beklenir. Bu ayrıntı gerçek testte ortaya çıktı: yatağa düşen telefon iki kez sekti ve yatak
~3.8 sn sallandı. İlk sürüm bu yüzden düşmeyi kaçırıyordu. Bu kayıt artık `test_detector.py` içinde bir
test olarak duruyor (`test_real_bed_fall_with_bounces`).

Aynı düşme için tekrar alarm verilmemesi için **10 sn cooldown** var. Eşiklerin hepsi
`app/detector.py` dosyasının başında sabit olarak tanımlı. Kural küçük bir durum makinesi olarak
yazıldı: `IDLE → FREE_FALL → IMPACT → (DÜŞME) → IDLE`.

**Telefon tarafında örnekleme:** Telefon saniyede yaklaşık 60 ölçüm üretir, sayfa 20 tane gönderir.
Çarpma tepesi çok kısa sürdüğü (10–50 ms) için her 50 ms'lik pencerede **1g'den en uzak** ölçüm
gönderilir. Böylece tepe kaybolmaz.

## Güvenlik önlemleri

- **Kendi kullanıcım:** HiveMQ Cloud'da varsayılan olmayan, kendi oluşturduğum kullanıcı adı ve şifre kullanılıyor.
- **TLS şifreleme:** Python `:8883` (MQTT over TLS), telefon `wss://:8884` (WebSocket over TLS) kullanıyor.
  Şifresiz port kullanılmıyor. `tls_set()` sunucu sertifikasını da doğruluyor.
- **Şifreler kodda yok:**
  - Python tarafında bütün gizli bilgiler `.env` dosyasında duruyor ve bu dosya `.gitignore`'da.
    Repoda sadece boş şablon `.env.example` var.
  - Web sayfasında kullanıcı adı ve şifre her açılışta input kutusuna yazılıyor. Şifre JS'e gömülü
    değil ve tarayıcıda saklanmıyor.
- Veritabanı dosyası (`*.db`) da GitHub'a gönderilmiyor.
- SQL sorguları `?` yer tutucularıyla yazıldı (SQL injection'a karşı).

## Kurulum

### 1. Hesaplar (bir kez)
- **HiveMQ Cloud:** Ücretsiz bir cluster aç ve *Access Management* bölümünden kendi kullanıcını oluştur.
- **Telegram:** @BotFather ile bot oluşturup token al. Bota bir mesaj at, ardından
  `https://api.telegram.org/bot<TOKEN>/getUpdates` adresinden `chat.id` değerini öğren.

### 2. Python uygulaması (Windows / PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r app\requirements.txt
copy .env.example .env      # sonra .env içini doldur
```

### 3. Web sayfası
Repo ayarlarında **Settings → Pages → Branch: `main`, klasör: `/docs`** seçilir. Sayfa
`https://<kullanici>.github.io/<repo>/` adresinde yayınlanır. Tarayıcı sensör iznini yalnızca HTTPS sayfada verdiği için
GitHub Pages kullanılıyor.

## Çalıştırma

```powershell
cd app
..\.venv\Scripts\python test_detector.py    # kural testleri
..\.venv\Scripts\python main.py             # uygulamayı başlat (açık kalsın)
```

**Telefonla:** Telefonun tarayıcısında sayfayı aç, broker adresi, kullanıcı adı, şifre ve öneki gir, sonra
**Başlat**'a bas ve sensör iznini ver. Telefonu yumuşak bir yüzeye (yatak, minder) düşür.

**Telefonsuz (ikinci terminalde):**
```powershell
cd app
..\.venv\Scripts\python simulate.py          # içinde düşme olan veri → alarm beklenir
..\.venv\Scripts\python simulate.py normal   # sadece normal hareket → alarm olmamalı
```

Kayıtlara bakmak için: `sqlite3 app\falls.db "SELECT * FROM events;"` (ya da DB Browser for SQLite).

## Bilinen sınırlamalar
- Ekran kilitlenince tarayıcı sensör verisini durdurur. Sayfa, destekleyen tarayıcılarda Wake Lock ile
  ekranı açık tutmaya çalışır.
- Python uygulaması laptopta çalışıyor. Laptop kapalıyken alarm üretilmez.
- Kural basit bir eşik kuralıdır. Telefonun gerçekten bir insanla birlikte mi düştüğünü ayırt edemez.
