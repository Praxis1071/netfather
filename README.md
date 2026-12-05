# NetFather

**NetFather**, Linux masaüstü için geliştirilen, GTK4 + Libadwaita tabanlı ve Flatpak olarak dağıtılması hedeflenen bir **canlı yerel ağ izleme uygulamasıdır**.

NetFather'ın amacı tek ve nettir: kullanıcının bağlı olduğu yerel ağda gözlemlenebilen cihazları bulmak, cihazların durumunu takip etmek ve bunu sade, anlaşılır, canlı bir ağ haritasında göstermek.

> **NetFather ağ yönetmez; ağı gözlemler.** Cihazları engellemez, bağlantılarını kesmez/değiştirmez, firewall kuralı uygulamaz, port taramaz ve trafik içeriğini izlemez.

## Ürün deneyimi

1. NetFather açılır ve bağlı ağın kısa durumunu gösterir.
2. Kullanıcı **Canlı İzle** düğmesine basar.
3. Uygulama yerel ağ gözlemini başlatır ve canlı haritayı açar.
4. Gateway/router haritanın merkezinde, gözlemlenen cihazlar çevresinde görünür.
5. Kullanıcı bir cihazı seçerek salt-okunur ayrıntılarını inceler.
6. Kullanıcı izlemeyi istediği zaman durdurur.

## Ürün kapsamı

### NetFather'ın yapacakları

- Etkin yerel ağ arayüzünü, yerel adresi ve varsayılan gateway'i belirlemek.
- Linux kernel neighbor tablosundan IPv4/IPv6 cihaz gözlemleri toplamak.
- Desteklenen kernel olaylarıyla cihaz durumunu canlı güncellemek.
- Yeni gözlemleri, çevrimiçi/çevrimdışı/belirsiz durumlarını ve son görülme zamanını göstermek.
- Gateway merkezli radyal ağ haritası ve eşdeğer erişilebilir cihaz listesi sunmak.
- Cihaz IP'si, mevcutsa MAC ve güvenilir kaynaktan gelen hostname gibi bilgileri göstermek.
- Ağ/arayüz değişikliklerini ve veri kaynağı hatalarını güvenli biçimde ele almak.

### Bilinçli olarak yapmayacakları

- Firewall, nftables, trafik engelleme veya erişim kontrolü.
- Cihaz engelleme, bağlantı kesme, profil, kural veya zamanlama.
- Ebeveyn kontrolü ve bant genişliği sınırlama.
- Port, servis sürümü veya işletim sistemi taraması.
- Paket yakalama, trafik içeriği inceleme veya ziyaret edilen site takibi.
- Uzaktan yönetim, bulut hesabı veya uzaktaki analiz servisi.
- Fiziksel kablolama/L2 topolojisi hakkında kanıtsız iddialar.

Bu sınırlar yalnızca arayüz kararı değildir; mimari, bağımlılık, test ve paketleme kararlarını da belirler.

## Görsel ve etkileşim ilkeleri

- GTK4 + Libadwaita ile yerel Linux masaüstü deneyimi.
- Tek ana akış: **Açılış → Canlı İzle → Canlı ağ haritası**.
- Gateway merkezde; cihazlar deterministik, çakışmayı önleyen halkalarda.
- Durumlar renk yanında sembol ve metinle de anlatılır.
- Harita ile erişilebilir cihaz listesi aynı bilgiyi sunar.
- Cihaz ayrıntıları salt-okunurdur.
- Animasyonlar yalnızca gerçek olayları vurgular; sürekli dekoratif hareket kullanılmaz.
- Sistem azaltılmış hareket tercihine ve açık/koyu temaya saygı gösterilir.
- Bilinmeyen bilgiler tahmin edilmez; açıkça bilinmiyor olarak sunulur.

Haritadaki gateway bağlantı çizgileri, cihazların aynı yerel ağ/gateway çevresinde gözlemlendiğini anlatır. Fiziksel kablo bağlantısı veya doğrulanmış L2 topolojisi anlamına gelmez.

## Teknik yaklaşım

| Katman | Sorumluluk |
|---|---|
| GTK4 / Libadwaita | Açılış ekranı, canlı harita, cihaz listesi ve salt-okunur detay |
| Monitoring controller | Oturum başlatma/durdurma, olayları uzlaştırma ve snapshot üretimi |
| rtnetlink | Yerel link, adres, rota ve neighbor verileri |
| Presence / identity | Gözlem kanıtı, durum geçişi ve cihaz ilişkilendirme |
| Minimal local state | Yalnızca ürün için gerekli yerel durum; kalıcılık ihtiyacı doğrulanırsa |

Hedef çalışma modeli normal kullanıcı yetkileridir. Root, pkexec, host komutu veya raw-socket gerektiren aktif tarama temel işlevin şartı olmayacaktır. Flatpak sandbox sınırları içinde erişilemeyen bilgiler için uygulama izinlerini gelişigüzel genişletmek yerine belirsizliği dürüstçe göstermelidir.

## Geliştirme durumu

Proje ürün dönüşümünün aktif geliştirme aşamasındadır. Mevcut arayüzde tek eylemli açılış akışı ve gateway merkezli radyal harita başlangıcı vardır. Bununla birlikte eski runtime bağımlılıklarının tamamı henüz kaldırılmamıştır.

**Tamamlanan hazırlıklar**
- Yeni ürün kapsamı ve görsel yön tanımlandı.
- Mevcut runtime bağımlılıkları ve Flatpak engelleri denetlendi.
- Saf Python rtnetlink mesaj/attribute parser'ı eklendi.
- Parser için IPv4/IPv6, route, link ve neighbor testleri eklendi.

**Devam eden işler**
- Gerçek rtnetlink socket dump/event istemcisi.
- Eski ip komutu ve SQLAlchemy/DeviceManager bağımlılıklarının güvenli değiştirilmesi.
- Scapy/Nmap ve eski yönetim modüllerinin bağımlılık sırasıyla kaldırılması.
- UI'nin yeni monitoring controller snapshot'larına bağlanması.
- Flatpak manifest, desktop entry, AppStream metadata ve uygulama simgesi.
- Gerçek sandbox, Ethernet/Wi-Fi, IPv4/IPv6 ve ağ değişimi testleri.

**Önemli:** Flatpak paketi henüz hazır değildir. Rtnetlink parser'ının bulunması, canlı kernel socket erişiminin veya Flatpak sandbox uyumluluğunun doğrulandığı anlamına gelmez. Tamamlanmış kabul edilen her aşama test ve CI kanıtıyla desteklenmelidir.

## Geliştirme ortamı

Linux üzerinde Python 3.12+ ve GTK4/Libadwaita geliştirme bağımlılıkları gerekir. Debian/Ubuntu tabanlı sistemlerde örnek:

    sudo apt install python3 python3-venv python3-dev python3-gi python3-gi-cairo \
      gir1.2-gtk-4.0 gir1.2-adw-1 libcairo2-dev pkg-config

Sanal ortam ve test:

    python -m venv --system-site-packages .venv
    source .venv/bin/activate
    python -m pip install -e .
    python -m pip install -r requirements-dev.txt
    python -m pytest -q

Fish:

    source .venv/bin/activate.fish

Uygulamayı geliştirme ortamında başlatmak için:

    netfather

PyGObject sistem paketleriyle sağlanır; bu nedenle sanal ortam --system-site-packages ile oluşturulur.

## Proje belgeleri

- [ROADMAP.md](ROADMAP.md) — tek geçerli ürün yol haritası.
- [design.md](design.md) — görsel ve etkileşim standardı.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — hedef mimari ve geçiş durumu.
- [docs/DEPENDENCY-AUDIT.md](docs/DEPENDENCY-AUDIT.md) — mevcut runtime bağımlılık denetimi.
- [docs/FLATPAK-READINESS.md](docs/FLATPAK-READINESS.md) — sandbox engelleri ve kabul ölçütleri.
- [CHANGELOG.md](CHANGELOG.md) — sürüm değişiklikleri.
- [SECURITY.md](SECURITY.md) — güvenlik ve gizlilik yaklaşımı.

## Katkı ve hata bildirimi

Hata bildirimlerinde Linux dağıtımını, kernel sürümünü, NetFather commit'ini ve ilgili hata çıktısını paylaşın. Gerçek ağ envanteri, MAC/IP adresleri, hostname veya logları herkese açık issue'lara koymadan önce anonimleştirin.

## Lisans

GNU General Public License v3 or later. Ayrıntılar için [LICENSE](LICENSE).
