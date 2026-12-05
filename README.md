# NetFather

**NetFather**, Linux masaüstü için geliştirilen, GTK4 + Libadwaita tabanlı, Flatpak olarak dağıtılması hedeflenen **salt-okunur canlı yerel ağ izleme uygulamasıdır**.

NetFather, Linux kernel üzerinden gözlemlenebilen yerel ağ cihazlarını takip eder ve durumlarını sade, gateway merkezli bir ağ haritasında gösterir.

> **NetFather ağı yönetmez; gözlemler.** Cihazları engellemez, bağlantılarını değiştirmez, firewall kuralı uygulamaz, port taramaz ve trafik içeriğini izlemez.

## Kullanıcı akışı

1. Uygulama açılır ve yerel ağ bağlantısının kısa özeti gösterilir.
2. Kullanıcı **Canlı İzle** düğmesine basar.
3. Kernel rtnetlink snapshot ve olay takibi başlar.
4. Gateway haritanın merkezinde, gözlemlenen cihazlar çevresinde görünür.
5. Cihaz seçilerek IP, MAC, arayüz, komşu durumu ve son görülme bilgileri incelenir.
6. Kullanıcı izlemeyi durdurabilir.

## Özellikler

- Linux NETLINK_ROUTE üzerinden link, IPv4/IPv6 adres, varsayılan rota ve neighbor verisi.
- Kernel link/address/route/neighbor multicast olaylarına abonelik.
- Periyodik snapshot ile olay uzlaştırma ve event queue overrun sonrası toparlanma.
- Gateway merkezli radyal harita ve erişilebilir cihaz listesi.
- Çevrimiçi, çevrimdışı ve belirsiz durumları.
- Çevrimdışı durumu yalnızca grace süresi sonrası açık NUD FAILED kanıtıyla verilir; neighbor kaydının kaybolması tek başına çevrimdışı sayılmaz.
- Neighbor-cache kayıtları MAC olmadan da IP gözlemi olarak tutulur.
- DHCP adres değişimlerinde aynı ağ bağlamında gözlem devamlılığı.
- Snapshot kaynağı hata verirse son bilinen durumun korunması.
- Normal kullanıcı yetkileri; root veya ayrıcalıklı yardımcı servis gerektirmez.
- Ağ envanteri yerel bellekte tutulur; bulut veya uzaktaki analiz servisi yoktur.

**Keşif sınırı:** Şu anki sürüm kernel neighbor tablosunu gözlemler. Bu, ağdaki her cihazın kendiliğinden bulunacağını garanti etmez; cihazın neighbor tablosunda görünmesi için yerel sistemin o cihazla daha önce iletişim kurmuş olması gerekebilir. Aktif ARP taraması bu temel sürümün parçası değildir.

## Bilinçli ürün sınırları

- Firewall, nftables, trafik engelleme veya erişim kontrolü yok.
- Cihaz engelleme/bağlantı kesme, profil, kural veya zamanlama yok.
- Ebeveyn kontrolü ve bant genişliği sınırlama yok.
- Port/servis/OS taraması, Nmap veya paket yakalama yok.
- Fiziksel kablolama ya da doğrulanmamış L2 topoloji iddiası yok.
- Uzaktan yönetim, bulut hesabı veya dışarı veri gönderimi yok.

## Teknik mimari

| Katman | Sorumluluk |
|---|---|
| GTK4 / Libadwaita | Açılış, canlı harita, cihaz listesi ve salt-okunur detay |
| network/rtnetlink.py | Netlink parser, dump socket ve event socket |
| network/interface.py | Yerel arayüz, adres ve gateway |
| network/monitoring.py | Yaşam döngüsü, uzlaştırma, presence grace period ve immutable snapshot |
| network/topology.py | Snapshot'tan harita görünüm modeli |
| core/ | Minimal config, localization, logging ve platform yolları |

Runtime bağımlılıkları yalnızca PyGObject ile sınırlandırılmıştır. Kernel iletişimi Python standart kütüphanesindeki Linux netlink socket desteğini kullanır. SQLAlchemy, Scapy, psutil, Nmap, NetworkManager ve iproute2 CLI aktif çalışma zamanı gereksinimi değildir.

## Geliştirme durumu

**Temel rtnetlink motoru eklendi.**

**Tamamlanan**
- Ürün kapsamı ve tasarım standardı canlı, salt-okunur izlemeye göre düzenlendi.
- Rtnetlink mesaj/attribute parser'ı ve kernel dump istemcisi eklendi.
- Link, adres, rota ve neighbor event socket'i eklendi.
- GTK'dan bağımsız MonitoringController oluşturuldu.
- Arayüz/gateway tespiti ve passive neighbor snapshot yolu rtnetlink'e geçirildi.
- GTK canlı haritası yeni controller snapshot'larına bağlandı.
- Eski firewall, policy, scheduler, ORM, derin tarama ve çok sayfalı yönetim kodu kaynak ağacından çıkarıldı.
- Runtime paket bağımlılıkları PyGObject'e indirildi.

**Devam eden**
- Güncel CI matrisinin tamamının başarılı olduğunun doğrulanması.
- CachyOS/Arch üzerinde gerçek Ethernet ve Wi-Fi testi.
- IPv4/IPv6 olayları, DHCP değişimi, Wi-Fi roaming ve uzun süreli izleme testi.
- Yeni cihaz/durum geçiş animasyonları ve harita düğümleri için doğrudan klavye etkileşimi.
- GNOME 51 Flatpak manifesti, desktop entry, AppStream metainfo ve SVG ikon eklendi; sandbox CI sonucu ve gerçek masaüstü doğrulaması bekleniyor.

Flatpak paketi henüz hazır değildir. Host üzerinde çalışan rtnetlink kodu, Flatpak sandbox içinde de çalıştığının kanıtı değildir.

## Geliştirme ortamı

Arch Linux / CachyOS:

    sudo pacman -S --needed python python-gobject gtk4 libadwaita python-cairo

Debian/Ubuntu tabanlı sistemlerde GTK/PyGObject bağımlılıkları:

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

Uygulamayı başlat:

    netfather

PyGObject sistem paketleriyle sağlanır; bu nedenle sanal ortam --system-site-packages ile oluşturulur.

## Belgeler

- [ROADMAP.md](ROADMAP.md) — güncel geliştirme sırası ve kabul ölçütleri.
- [design.md](design.md) — görsel/etkileşim standardı.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — runtime mimarisi.
- [docs/DEPENDENCY-AUDIT.md](docs/DEPENDENCY-AUDIT.md) — eski runtime'ın temizlenme durumu.
- [docs/FLATPAK-READINESS.md](docs/FLATPAK-READINESS.md) — Flatpak engelleri ve doğrulama listesi.
- [SECURITY.md](SECURITY.md) — güvenlik ve gizlilik yaklaşımı.
- [CHANGELOG.md](CHANGELOG.md) — değişiklik geçmişi.

## Lisans

GNU General Public License v3 or later. Ayrıntılar için [LICENSE](LICENSE).
