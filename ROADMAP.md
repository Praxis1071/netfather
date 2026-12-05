# NetFather — Canlı Yerel Ağ İzleme Yol Haritası

**Ürün:** Linux masaüstü için salt-okunur, canlı yerel ağ cihaz izleme uygulaması  
**Arayüz:** GTK4 + Libadwaita  
**Dağıtım hedefi:** Flatpak  
**Temel akış:** Açılış → Canlı İzle → Gateway merkezli canlı ağ haritası

Bu belge projenin tek geçerli yol haritasıdır. Eski ağ yönetimi, firewall/enforcement, ebeveyn kontrolü, profil/kural, bant genişliği ve derin tarama hedefleri iptal edilmiştir.

## 1. Ürün sınırları

NetFather yalnızca yerel ağda kernel tarafından gözlemlenen cihazları ve durumlarını gösterir.

Yapacakları:
- Etkin yerel arayüz, IP adresi ve varsayılan gateway bilgisini göstermek.
- IPv4/IPv6 link, address, route ve neighbor verilerini rtnetlink ile okumak.
- Kernel olaylarını izleyip snapshot'larla uzlaştırmak.
- Cihaz durumunu çevrimiçi / çevrimdışı / belirsiz olarak göstermek.
- Gateway merkezli radyal harita ve eşdeğer cihaz listesi sunmak.
- IP, varsa MAC, arayüz, neighbor durumu ve son görülme bilgisini salt-okunur sunmak.
- İzlemeyi kullanıcı başlatınca çalıştırmak ve durdurunca tüm kaynakları kapatmak.

Yapmayacakları:
- Firewall, cihaz engelleme, trafik yönetimi veya erişim kontrolü.
- Port/servis/OS taraması, Nmap, paket yakalama veya trafik içeriği analizi.
- Ebeveyn kontrolü, profil, grup, kural, zamanlama ve bandwidth yönetimi.
- Bulut hesabı, uzak analiz servisi veya dışarı veri gönderimi.
- Kanıtlanmamış fiziksel kablolama/L2 topoloji iddiası.

**Keşif sınırı:** Mevcut motor kernel neighbor tablosunu izler. Neighbor tablosunda henüz görünmeyen her LAN cihazının otomatik bulunması garanti değildir. Aktif ARP keşfi ayrı bir tasarım ve sandbox doğrulaması gerektirir; şu an temel çalışma yolunda yoktur.

## 2. Uygulanan mimari

    GTK4 / Libadwaita
           |
           v
    NetFatherApplication
           |
           v
    MonitoringController (GTK bağımsız)
           |
           +---- RtnetlinkClient: link/address/route/neighbor dumps
           +---- RtnetlinkEventSocket: kernel multicast events
           +---- Presence grace + network-context reconciliation
           |
           v
    Immutable MonitoringSnapshot
           |
           v
    NetworkTopology projection
           |
           v
    Radial map + accessible device list

Runtime paket bağımlılığı PyGObject ile sınırlandırıldı. Ağ iletişimi Python standart kütüphanesi ve Linux NETLINK_ROUTE üzerinden yapılır. SQLAlchemy, Scapy, psutil, NetworkManager, iproute2 CLI, Nmap veya root yetkisi aktif runtime gereksinimi değildir.

## 3. Aşama durumu

### Aşama A — Ürün kapsamı ve mimari sadeleştirme

- [x] Ürün kapsamını salt-okunur canlı yerel ağ izleme olarak sabitle.
- [x] README, tasarım standardı, güvenlik ve ürün tanımını güncelle.
- [x] Bağımlılık ve Flatpak engelleri denetimini belgele.
- [x] Eski çok sayfalı yönetim arayüzünü kaldır.
- [x] Firewall, policy, manager, ORM, scheduler ve derin tarama modüllerini aktif kaynak ağacından kaldır.
- [x] Runtime paket bağımlılıklarını PyGObject'e indir.
- [x] Eski ayar dosyalarındaki izleme aralığı ve offline grace değerleri için config migration ekle.
- [x] Eski PyInstaller release akışını kaldır.
- [x] Eski çeviri dosyalarındaki kullanılmayan anahtarları temizle; yalnızca canlı izleme UI anahtarları bırakıldı.
- [ ] Tarihsel dokümanları ve backup klasörlerini son kez gözden geçir.

### Aşama B — Rtnetlink ve canlı izleme motoru

- [x] Netlink header/attribute parser'ı.
- [x] Link, IPv4/IPv6 address, default route ve neighbor parser'ları.
- [x] Sequence numaralı NETLINK_ROUTE dump istemcisi.
- [x] Kernel hata kodu, dump completion ve interrupted dump kontrolü.
- [x] Link/address/route/neighbor multicast event socket'i.
- [x] Kernel sender doğrulaması.
- [x] Event queue overrun sonrası snapshot reconciliation.
- [x] Arayüz/IP/gateway bilgisini rtnetlink snapshot'ından türet.
- [x] GTK'dan bağımsız MonitoringController.
- [x] Start/stop, event socket kapatma ve worker lifecycle.
- [x] Immutable snapshot ve GTK main-context aktarımı.
- [x] REACHABLE pozitif kanıt; cache-only state için unknown semantiği.
- [x] Offline grace period ve başarısız snapshot'ta state koruma.
- [x] Aynı subnet içindeki DHCP adres değişiminde kayıt devamlılığı.
- [x] Ağ bağlamı değiştiğinde önceki ağ kayıtlarını temizleme.
- [ ] Gerçek Ethernet ve Wi-Fi bağlantılarında kernel event doğrulaması.
- [ ] IPv4 ve IPv6 neighbor event'lerini gerçek cihazlarla doğrula.
- [ ] Uzun süreli izleme, event overrun ve kapanış testlerini gerçek hostta tamamla.
- [ ] Çoklu adres/MAC randomization ve interface değişimi için kimlik modelini güçlendir.

### Aşama C — GTK canlı harita

- [x] Açılış ekranını tek eylemli akışa indir.
- [x] Otomatik izleme başlatılmasını kaldır.
- [x] Canlı haritayı MonitoringController snapshot'larına bağla.
- [x] Gateway merkezli radyal yerleşim.
- [x] Eşdeğer erişilebilir cihaz listesi.
- [x] Salt-okunur cihaz detay popover'ı.
- [x] Online/offline/unknown durumlarını ayrı sun.
- [x] Controller subscription cleanup.
- [ ] Yeni cihaz için kısa ve ölçülü giriş animasyonu.
- [ ] Gerçek durum değişiminde kısa geçiş animasyonu.
- [x] Gateway canlılık halkası; düşük CPU kullanımı (80 ms düşük maliyetli pulse).
- [x] GTK reduced-motion tercihi (`gtk-enable-animations`) izleniyor.
- [x] Erişilebilir cihaz listesinde klavye ile seçim ve açık durum metinleri; harita düğümlerinin doğrudan klavye etkileşimi sonraki iyileştirme.
- [x] 360 px dar pencere ve büyük cihaz sayısı için kaydırılabilir, büyüyen harita alanı; GTK entegrasyon testi eklendi.
- [ ] Harita/listede sıralama ve filtrelerin kullanıcı deneyimini gerçekten iyileştirip iyileştirmediğine karar ver.
- [ ] Açık/koyu/yüksek kontrast ve farklı ölçeklerde gerçek masaüstü QA.

### Aşama D — CI ve gerçek host doğrulaması

- [ ] Güncel Python 3.12/3.13/3.14 CI matrisinin tamamını başarılı hale getir.
- [ ] GTK Xvfb testlerini güncel iki ekranlı akışta başarılı hale getir.
- [ ] CachyOS/Arch üzerinde gerçek host testi yap.
- [ ] Ethernet, Wi-Fi, DHCP yenileme, Wi-Fi roaming ve ağ geçidi değişimini test et.
- [ ] IPv4/IPv6, cache aging ve cihaz uyku/uyanma senaryolarını test et.
- [ ] CPU/RAM kullanımını en az 30 dakika ve büyük cihaz listesinde ölç.
- [ ] Uygulama kapatıldığında thread/socket/callback sızıntısı olmadığını doğrula.

### Aşama E — Flatpak

- [x] GNOME Platform/SDK sürümünü 51 olarak seç ve sabitle.
- [x] GNOME 51 Flatpak manifestini oluştur.
- [x] Desktop entry, AppStream metainfo ve SVG uygulama simgesi ekle.
- [ ] Runtime Python/GTK bağımlılıklarını tekrarlanabilir biçimde paketle.
- [x] Başlangıç izinlerini minimumda tut: display/IPC, yalnızca uygulamanın kendi D-Bus adı ve gerekli ağ paylaşımı.
- [ ] NETLINK_ROUTE dump ve multicast erişimini sandbox içinde doğrula.
- [ ] Sandbox'ta Ethernet/Wi-Fi ve IPv4/IPv6 testleri.
- [ ] Flatpak build/install/run/uninstall CI adımı (build/install/run smoke testleri eklendi; CI doğrulaması bekleniyor).
- [ ] Gerçek masaüstünde temiz kurulum ve güncelleme testi.
- [ ] Bütün kabul ölçütleri geçmeden Flatpak hazır veya yayınlandı deme.

## 4. Presence doğruluğu

- **Online:** Son pozitif NUD REACHABLE kanıtı grace süresi içinde.
- **Offline:** Grace süresi sonrasında açık NUD FAILED kanıtı mevcut.
- **Unknown:** Yalnızca cache kaydı var veya veri yeterli değil.
- STALE, DELAY, PROBE, PERMANENT, NOARP ve NONE tek başına online kanıtı değildir.
- FAILED, INCOMPLETE veya DELNEIGH anında offline demek değildir.
- Snapshot başarısızsa cihazları topluca offline yapma.
- Yalnızca STALE veya silinmiş cache kaydı grace süresi sonunda offline kanıtı değildir; unknown göster.
- Network/interface bağlamı değiştiğinde eski ağ kayıtlarını yeni ağa taşıma.
- DHCP IP değişikliği aynı interface/subnet/gateway bağlamında cihaz kaydını sıfırlamamalı.
- IP kalıcı cihaz kimliği değildir; MAC de randomization nedeniyle kesin kimlik garantisi vermez.
- Neighbor table'da görünmeyen cihazların otomatik tespit edildiği iddia edilmemelidir.

## 5. Güvenlik ve gizlilik

- Uygulama normal kullanıcı yetkisiyle çalışır.
- Raw packet socket, root, pkexec veya ayrıcalıklı servis yoktur.
- Paket payload'ı veya ziyaret edilen siteler yakalanmaz.
- Envanter uzak servislere gönderilmez.
- Log ve issue içeriklerinde gerçek IP/MAC/hostname değerleri anonimleştirilir.
- Flatpak izinleri yalnızca gerçek sandbox testiyle kanıtlanan ihtiyaçlar için genişletilir.

## 6. Çalışma disiplini

Her aşamada:
1. İlgili kod ve import zincirini incele.
2. Küçük ve geri alınabilir değişiklik yap.
3. Değişiklikten etkilenen testleri güncelle.
4. CI tamamlanmadan aşamayı bitmiş sayma.
5. Gerçek ağ veya GTK davranışı gerekiyorsa host testi olmadan başarı iddia etme.
6. Dokümantasyonu kodla aynı commit serisinde güncel tut.

## 7. İlerleme kaydı\n\n- **2026-12-05 devam:** IPv6-only ağlarda aktif arayüz/yerel adres/default gateway seçimi eklendi; dual-stack ağlarda IPv4 önceliği korundu ve iki regresyon testi yazıldı. Canlı harita sistem açık/koyu temasına uyumlu hale getirildi; gateway halo animasyonu yalnızca izleme açıkken çalışıyor ve GTK animasyon tercihi kapatıldığında duruyor. GNOME 51 Flatpak manifesti, minimum izin tanımı, launcher, desktop entry, AppStream metainfo ve SVG simge eklendi. Flatpak build ve sandbox içinde GTK/rtnetlink smoke testi CI'a eklendi; gerçek sandbox sonucu bekleniyor.\n

**2026-12-05**
- Ürün kapsamı canlı yerel ağ izlemeye sabitlendi.
- README, mimari, güvenlik, Flatpak readiness ve release belgeleri güncellendi.
- Rtnetlink parser, dump socket ve event socket eklendi.
- MonitoringController ve in-memory presence modeli eklendi.
- Arayüz/gateway tespiti ve GTK haritası yeni snapshot akışına bağlandı.
- Eski firewall/policy/ORM/discovery/manager/gui modülleri kaldırıldı.
- Runtime bağımlılıkları PyGObject'e indirildi.
- Eski testler yeni ürün sınırlarına göre temizlendi; CI doğrulaması sürüyor.

**Bir sonraki öncelik:** Güncel CI sonuçlarını temizlemek, controller ve GUI lifecycle hatalarını düzeltmek, ardından gerçek CachyOS/Arch Ethernet-Wi-Fi testi. Sonrasında animasyon/erişilebilirlik ve Flatpak sandbox doğrulaması.
