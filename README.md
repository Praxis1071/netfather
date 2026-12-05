# NetFather

**NetFather**, Linux masaüstü için geliştirilen, Flatpak olarak dağıtılması hedeflenen sade bir **canlı yerel ağ izleme uygulamasıdır**.

Uygulama, kullanıcının bağlı olduğu yerel ağı keşfeder ve cihazların çevrimiçi/çevrimdışı durumunu anlaşılır, görsel ve sürekli güncellenen bir ağ haritasında gösterir.

> NetFather ağ yönetmez. Cihazları engellemez, bağlantılarını değiştirmez ve trafik içeriklerini izlemez. Yalnızca yerel ağda gözlemlenebilen cihaz durumunu gösterir.

## Kullanım

1. NetFather'ı aç.
2. **Canlı İzle** düğmesine bas.
3. Router/gateway merkezde, keşfedilen cihazlar çevresinde gösterilen canlı ağ haritasını izle.
4. Bir cihaza tıklayarak mevcut gözlem ayrıntılarını görüntüle.
5. İstediğinde izlemeyi durdur.

## Ürün ilkeleri

- Tek amaç: yerel ağ cihazlarının canlı durumunu izlemek.
- Tek ana akış: açılış → Canlı İzle → canlı harita.
- Sade GTK4 + Libadwaita arayüzü.
- Router/gateway merkezli, radyal ve pencereye uyum sağlayan ağ haritası.
- Yeni cihaz, çevrimiçi/çevrimdışı değişimi ve son görülme için ölçülü animasyonlar.
- Renk yanında ikon ve metinle erişilebilir durum anlatımı.
- Bilinmeyen hostname, MAC veya üretici bilgisi tahmin edilmez.
- İzleme yalnızca kullanıcının bağlı olduğu yerel ağla sınırlıdır.
- Normal kullanıcı yetkileriyle ve Flatpak sandbox sınırları içinde çalışma hedefi.
- Veriler cihazda kalır; bulut hesabı veya uzaktaki analiz servisi yoktur.
- Ağ paketlerinin içeriği, ziyaret edilen siteler ve kullanıcı trafiği toplanmaz.

## Görsel yön

Haritanın merkezindeki gateway, düşük yoğunluklu bir ışık halesi ve yavaş nefes alan durum halkasıyla odak noktasıdır. Cihazlar merkez çevresinde dengeli halkalara yerleşir. İnce bağlantı çizgileri cihazların aynı yerel ağ/gateway çevresinde gözlemlendiğini anlatır; fiziksel kablo veya doğrulanmış L2 topolojisi iddiasında bulunmaz.

Animasyonlar yalnızca gerçek durum değişikliklerini ve izleme etkinliğini anlamayı kolaylaştırır. Sürekli hareketli dekoratif efektler, gereksiz grafikler ve dikkat dağıtan neon efektleri kullanılmaz. Sistem azaltılmış hareket tercihine saygı gösterilir.

## Teknoloji

- Python 3.12+
- GTK4
- Libadwaita
- Linux ağ komşu tablosu / rtnetlink tabanlı keşif ve durum takibi
- Yerel ve asgari veri saklama

Flatpak paketlemesi için gerekli runtime, izinler ve ağ keşif uyumluluğu halen geliştirme kapsamındadır. Flatpak sandbox içinde çalıştığı gerçek sistem testleri tamamlanmadan dağıtım desteği tamamlandı olarak sunulmayacaktır.

## Geliştirme

Geliştirme ortamı için GTK4, Libadwaita, PyGObject ve Python 3.12+ gerekir. Depoda:

```bash
python -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install -e .
python -m pytest -q
```

Fish için etkinleştirme:

```fish
source .venv/bin/activate.fish
```

## Yol haritası

Güncel ve tek geçerli geliştirme planı [ROADMAP.md](ROADMAP.md) içindedir. Flatpak uyumluluk engelleri [docs/FLATPAK-READINESS.md](docs/FLATPAK-READINESS.md) içinde takip edilir.

## Lisans

GNU General Public License v3 or later. Ayrıntılar için [LICENSE](LICENSE).
