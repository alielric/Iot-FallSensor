"""
Telegram bildirimi. Telegram botlarına basit bir HTTPS isteğiyle mesaj gönderilebilir:
  POST https://api.telegram.org/bot<TOKEN>/sendMessage   {chat_id, text}
Token ve chat_id .env dosyasından gelir, kodda yazmaz.
"""

import requests


class TelegramNotifier:
    def __init__(self, token, chat_id):
        self.url = f"https://api.telegram.org/bot{token}/sendMessage"
        self.chat_id = chat_id

    def send(self, text):
        """Mesajı gönderir. Başarılıysa True, değilse False döner.
        İnternet ya da Telegram sorunu programı çökertmesin diye hatayı yakalıyoruz."""
        try:
            response = requests.post(
                self.url,
                data={"chat_id": self.chat_id, "text": text},
                timeout=10,  # Telegram cevap vermezse sonsuza kadar bekleme
            )
            if response.ok:
                return True
            # Hata durumunda Telegram'ın açıklamasını yaz (URL'yi yazmıyoruz, içinde token var)
            print(f"[TELEGRAM] Hata {response.status_code}: {response.text}")
        except requests.RequestException as e:
            print(f"[TELEGRAM] Bağlantı hatası: {type(e).__name__}")
        return False
