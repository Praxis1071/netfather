# NetFather — Nihai Ürün Yol Haritası

**Ürün:** Linux için salt-okunur, canlı yerel ağ izleme uygulaması  
**Teknoloji:** Python, GTK4, Libadwaita, Linux NETLINK_ROUTE ve kontrollü ayrıcalıksız aktif keşif  
**Arayüz dilleri:** Türkçe ve İngilizce  
**Dağıtım:** Önce doğrudan sistem Python'ı ile çalıştırma, ardından Flatpak  
**Temel deneyim:** Uygulamayı aç → Canlı İzle'yi başlat → Gateway merkezli canlı ağ haritasını takip et.

Bu dosya projenin tek geçerli yol haritasıdır. Geliştirme yalnızca bu ürün hedefine hizmet eder. Firewall, ebeveyn kontrolü, port/servis/işletim sistemi taraması, paket yakalama, trafik içeriği analizi ve bulut özellikleri kapsam dışıdır. Kullanıcının 2026-12-08 tarihli açık ürün kararıyla, salt pasif neighbor gözlemine ek olarak kendi bağlı olduğu yerel alt ağda kontrollü, hız sınırlandırılmış ve sürekli yenilenen cihaz keşfi ürün kapsamına alınmıştır.

---

## 1. Ürün hedefi ve değişmez sınırlar

NetFather, kullanıcının kendi yerel ağındaki cihazların gözlemlenebilir durumunu sade ve anlaşılır biçimde gösterir.

- Router/gateway haritanın merkezinde yer alır; gözlemlenen cihazlar çevresinde gösterilir.
- Harita ve cihaz listesi aynı canlı veriyi sunar.
- Cihazlar çevrimiçi, çevrimdışı veya belirsiz olarak gösterilir.
- IP, varsa MAC, arayüz, neighbor durumu ve son görülme bilgisi salt-okunur sunulur.
- İzleme kullanıcı tarafından başlatılır ve durdurulur.
- Yalnızca Türkçe ve İngilizce desteklenir.
- Arayüz sade, tutarlı, akıcı ve düşük kaynak tüketimli olur.
- Uygulama normal kullanıcı yetkisiyle çalışır; root/pkexec/raw packet socket gerektirmez. Aktif keşif, işletim sistemi izin veriyorsa ayrıcalıksız ICMP datagram/ping socket kullanır; izin yoksa pasif izlemeye düşer.
- Ağ envanteri yerel kalır; uzaktaki servislere gönderilmez.
- Harita fiziksel kablolama veya kesin L2 topolojisi iddiasında bulunmaz.


**Keşif gerçeği:** IPv4 için NetFather yalnızca seçili arayüzün doğrudan bağlı alt ağındaki adresleri aktif olarak yoklar. ICMP datagramı gönderimi Linux çekirdeğinde ARP çözümlemesini tetikler; taranan hedefler arasındaki NUD_REACHABLE komşular IP/MAC bilgileriyle envantere eklenir. Bu sayede ICMP Echo yanıtı vermeyen ama ARP yanıtı veren cihazlar da bulunabilir. Raw socket, CAP_NET_RAW veya root gerekmez. IPv6 tarafında yalnızca NDP gözlemi ve link-local all-nodes multicast kullanılır; prefix taraması yapılmaz. Ping socket izni yoksa uygulama pasif gözleme düşer.

## 2. Mevcut temel

Aşağıdaki altyapı zaten mevcut; gerekmedikçe yeniden yazılmayacak:

- GTK4 + Libadwaita arayüzü ve iki ekranlı açılış/canlı izleme akışı.
- Rtnetlink link, address, route ve neighbor parser/dump/event altyapısı.
- GTK'dan bağımsız MonitoringController, snapshot ve presence modeli.
- Gateway merkezli radyal harita, cihaz listesi ve salt-okunur detaylar.
- Online/offline/unknown ayrımı ve muhafazakâr presence kuralları.
- Türkçe/İngilizce metinler, tema desteği ve temel animasyonlar.
- GNOME 51 Flatpak manifesti ve sandbox CI smoke testi.
- Doğrudan sistem Python'ı ile çalıştırma ve çoklu Python CI testleri.

Mevcut pasif keşif motorunun eksiksiz LAN envanteri sunduğu varsayılmayacak. Aktif keşif ayrı bir bileşen olarak tasarlanacak; UI thread'inden bağımsız çalışacak, mevcut rtnetlink controller ile kontrollü biçimde birleştirilecek ve gerçek yanıt/neighbor kanıtını kaynağıyla birlikte taşıyacak.

## 3. Geliştirme sırası

### Aşama 1 — Mevcut sistemi sağlamlaştırma

**Amaç:** Yeni özellik eklemeden mevcut uygulama ve test altyapısını güvenilir hale getirmek.

- [x] GTK entegrasyon testindeki tekrarlanan D-Bus application ID çakışmasını gider.
- [x] CI'ın bütün Python, GTK ve Flatpak işlerini başarılı hale getir.
- [x] MonitoringController start/stop/restart ve hata toparlama davranışlarını doğrula.
- [x] Event socket kopması, queue overrun, eksik/başarısız dump ve yeniden senkronizasyon senaryolarını test et.
- [x] Pencere kapatma ve izlemeyi durdurma sırasında thread, socket, GLib kaynağı ve callback temizliğini doğrula.
- [x] Testlerin birbirinden bağımsız ve tekrarlanabilir olmasını sağla.

**Tamamlanma ölçütü:** CI tamamen yeşil; lifecycle ve hata senaryoları regresyon testleriyle kapsanmış.

### Aşama 2 — Cihaz keşfi ve durum doğruluğu

**Amaç:** Gerçek ağdaki gözlemlerin doğru, tutarlı ve dürüst olması.

- [ ] CachyOS/Arch üzerinde Ethernet ve Wi-Fi ile gerçek host testleri yap.
- [ ] IPv4, IPv6 ve dual-stack neighbor olaylarını doğrula.
- [ ] DHCP yenileme, IP değişimi, Wi-Fi roaming, arayüz değişimi ve gateway değişimini test et.
- [ ] Uyku/uyanma, cache aging, cihaz kapanması ve yeniden bağlanma senaryolarını doğrula.
- [ ] MAC randomization ve çoklu IP durumlarında cihaz kimliği modelini değerlendir.
- [ ] Online/offline/unknown geçişlerinde yanlış pozitifleri önle.
- [ ] Neighbor kaydının yokluğunu tek başına offline kanıtı sayma.
- [x] **Aktif IPv4 hedef planlayıcısı:** bağlı arayüzün on-link subnet'ini hesaplar; network/broadcast/gateway/local adreslerini atlar; 4096 hedef sınırı aşılırsa kısmi tarama yerine turu reddeder.
- [x] **Ayrıcalıksız ICMP probe:** Linux `SOCK_DGRAM/IPPROTO_ICMP` ping socket'i runtime'da açıp aktif local IPv4 adresine bind eder; raw socket/root/pkexec kullanmaz. Socket izni yoksa pasif gözlem sürer ve UI uyarı gösterir.
- [x] **Sürekli dual-stack keşif işçisi:** GTK ve rtnetlink event döngüsünden ayrı thread'de çalışır; 30 saniyelik turlarla tekrarlar; IPv4/IPv6 adresi veya arayüz bağlamı değişince aktif turu iptal eder.
- [x] **Yanıt korelasyonu:** ICMP Echo Reply tipi/kodu, sıra numarası, kaynak IP ve mevcut ağ bağlamı doğrulanır; eski ağdan gelen sonuçlar atılır.
- [x] **Yük sınırları:** tur başına en fazla 4096 hedef, 64 probe/saniye, 64 eşzamanlı istek ve 0.8 saniye yanıt süresi kullanılır; probe döngüsü iptal edilebilir.
- [x] **Presence semantiği:** pozitif ICMP/neighbor kanıtı online yapar; timeout tek başına offline yapmaz; kanıt eskidiğinde unknown'a döner. Mevcut NUD_FAILED açık negatif kanıtı korunur.
- [x] **IPv6 aktif keşif:** NDP cache/event gözlemiyle birlikte link-local ICMPv6 Echo all-nodes multicast (ff02::1) uygulanır; yanıt sıra numarası ve ingress interface index ile doğrulanır. IPv6 prefix brute-force yapılmaz.
- [x] **ARP tabanlı IPv4 cihaz keşfi:** aktif IPv4 sweep sırasında Linux kernel'in ARP çözümlemesiyle öğrendiği, seçili arayüzdeki NUD_REACHABLE komşuları tarama hedefleriyle eşleştir; ICMP Echo yanıtı vermeyen ama ARP yanıtı veren cihazları MAC adresleriyle envantere ekle. AF_PACKET/CAP_NET_RAW/root gerekmez; normal ping datagram soketi ARP çözümlemesini tetikler.
- [ ] **Gerçek ağ doğrulaması:** ping kapalı fakat ARP açık cihaz, ICMP filtreleyen cihaz, uyuyan cihaz, DHCP değişimi, Wi-Fi roaming ve Flatpak sandbox senaryolarını gerçek hostta dene.

**Henüz doğrulanmayanlar:** Gerçek CachyOS/Arch Wi-Fi ve Ethernet ağında cihaz keşfi; ICMP yanıtı kapalı cihazların ARP üzerinden bulunması; DHCP, Wi-Fi roaming ve Flatpak içindeki gerçek ağ davranışı.

**Tamamlanma ölçütü:** Gerçek ağ senaryoları belgelenmiş ve test edilmiş; durum semantiği yanlış kesinlik üretmiyor; keşif sınırları kullanıcıya açık.

### Aşama 3 — Canlı harita ve kullanıcı deneyimi

**Amaç:** Haritayı nihai ürünün sade, anlaşılır ve akıcı ana deneyimi haline getirmek.

- [ ] Yeni cihazların haritaya ölçülü giriş animasyonunu tamamla.
- [ ] Durum değişikliklerinde kısa, anlamlı geçiş animasyonları ekle.
- [ ] Cihaz konumlarını kararlı tut; her snapshot'ta gereksiz yeniden yerleşim yapma.
- [ ] Cihaz sayısı arttığında düğüm çakışmasını ve okunabilirlik sorunlarını gider.
- [ ] Router, cihaz düğümü, bağlantı çizgisi ve durum göstergelerinin görsel hiyerarşisini tamamla.
- [ ] Harita ve liste seçimlerini, odak durumunu ve detay görünümünü eşzamanlı tut.
- [ ] Harita düğümleri ve kontroller için klavye erişilebilirliğini tamamla.
- [ ] Türkçe/İngilizce metin taşmalarını ve dar pencere düzenini düzelt.
- [ ] Açık/koyu tema, yüksek kontrast ve ölçeklendirme testlerini tamamla.
- [ ] Sistem reduced-motion tercihini her animasyonda uygula.
- [ ] Büyük cihaz sayısında çizim ve animasyon performansını ölç; gereksiz yeniden çizimleri azalt.

**Tamamlanma ölçütü:** Harita ve liste tutarlı; erişilebilir; 360 px dar görünümden büyük pencereye kadar düzenli; animasyonlar akıcı ve düşük maliyetli.

### Aşama 4 — Gerçek sistem ve performans doğrulaması

**Amaç:** Geliştirici testlerinin ötesinde günlük kullanım güvenilirliğini kanıtlamak.

- [ ] CachyOS/Arch gerçek masaüstünde uçtan uca kullanım testi.
- [ ] Ethernet, Wi-Fi, IPv4/IPv6, DHCP ve ağ geçidi değişimi senaryoları.
- [ ] En az 30 dakika kesintisiz izleme.
- [ ] Az, orta ve yüksek cihaz sayısında CPU/RAM ölçümü.
- [ ] Uzun çalışmada event kaybı, bellek artışı ve UI takılmasını incele.
- [ ] Durdurma, yeniden başlatma ve uygulamadan çıkışta kaynak sızıntısı olmadığını doğrula.
- [ ] Hata mesajlarının kullanıcıya anlaşılır ve eyleme dönük sunulmasını kontrol et.

**Tamamlanma ölçütü:** Gerçek host testleri ve performans sonuçları kaydedilmiş; bilinen sınırlamalar açıkça belgelenmiş.

### Aşama 5 — Flatpak paketini tamamlamak

**Amaç:** Uygulamayı güvenli ve tekrarlanabilir biçimde dağıtılabilir hale getirmek.

- [x] GNOME 51 runtime/SDK tabanlı manifest.
- [x] Desktop entry, AppStream metainfo ve SVG simge.
- [x] Başlangıçta minimum sandbox izinleri.
- [x] CI içinde Flatpak build/install/run smoke testi.
- [ ] Gerçek Flatpak kurulumunda GTK ve NETLINK_ROUTE dump/event davranışını doğrula.
- [ ] Ethernet, Wi-Fi, IPv4 ve IPv6 sandbox testleri.
- [ ] Manifestte runtime bağımlılıklarını tekrarlanabilir biçimde sabitle.
- [ ] Temiz kurulum, uygulama başlatma, güncelleme ve kaldırma testleri.
- [ ] İzinlerin yalnızca kanıtlanmış ihtiyaçlar kadar olduğundan emin ol.
- [ ] Yayın öncesi Flatpak paketini temiz kullanıcı ortamında doğrula.

**Tamamlanma ölçütü:** Sandbox içinde gerçek ağ izlemesi çalışıyor; izinler minimum; kurulum/güncelleme/kaldırma doğrulanmış. Sadece CI smoke testi Flatpak yayın hazırlığı için yeterli sayılmaz.

### Aşama 6 — Yayın

- [ ] Sürüm numarası, changelog ve yayın notlarını hazırla.
- [ ] README kurulum/çalıştırma yönergelerini son sürümle eşleştir.
- [ ] Uygulama simgesi, ekran görüntüleri ve AppStream bilgilerini son kez kontrol et.
- [ ] Bilinen keşif sınırlamalarını ve gizlilik yaklaşımını açıkça belirt.
- [ ] Son CI ve Flatpak doğrulaması başarılı olmadan yayın yapma.

## 4. Presence kuralları

- **Online:** Yakın zamanda alınmış pozitif NUD REACHABLE kanıtı.
- **Offline:** Grace süresi sonrasında açık ve yeterli negatif kanıt.
- **Unknown:** Yalnızca cache kaydı var veya kanıt yetersiz.
- STALE, DELAY, PROBE, PERMANENT, NOARP ve NONE tek başına online kanıtı değildir.
- FAILED/INCOMPLETE veya neighbor kaydının silinmesi tek başına anında offline demek değildir.
- Snapshot başarısızsa tüm cihazları topluca offline yapma.
- Ağ/interface bağlamı değiştiğinde önceki ağ kayıtlarını yeni ağa taşıma.
- IP kalıcı cihaz kimliği değildir; MAC randomization kesin kimlik garantisi vermez.
- Kernel neighbor tablosunda bulunmayan cihazın bulunmuş olduğu iddia edilmez.

## 5. Güvenlik ve gizlilik

- Normal kullanıcı yetkisi; root, pkexec, raw packet socket veya ayrıcalıklı servis yok.
- Aktif keşif yalnızca kullanıcının doğrudan bağlı olduğu yerel subnet ile sınırlı; port/servis taraması, kimlik bilgisi denemesi, exploit veya payload yok.
- Probe hızı ve eşzamanlılık sınırlandırılır; keşif durdurulduğunda bekleyen işler ve socket'ler kapatılır.
- Paket payload'ı, ziyaret edilen siteler veya trafik içeriği toplanmaz.
- Envanter yerel ve geçicidir; uzaktaki servislere gönderilmez.
- Log ve issue kayıtlarında gerçek IP/MAC/hostname bilgileri anonimleştirilir.
- Flatpak izinleri varsayımla genişletilmez; her izin gerçek ihtiyaçla gerekçelendirilir.

## 6. Zorunlu araştırma ve geliştirme çalışma yöntemi

**Bu kural her geliştirme için zorunludur; yalnızca ilk aşama için değildir.**

1. Geliştirmeye başlamadan önce ilgili kaynak kodu, çağrı zinciri, mevcut testler ve mimari sınırlar incelenir.
2. O geliştirmeyle ilgili güncel teknik dokümantasyon ve gerektiğinde upstream kaynak kodu/web araştırması yapılır. Araştırma, kullanılan GTK/GLib/PyGObject/Linux kernel/Flatpak sürümleriyle uyumlu olmalıdır.
3. Öncelik sırası: resmi GNOME/GTK/GIO/PyGObject belgeleri, Linux kernel belgeleri ve UAPI, freedesktop/Flatpak belgeleri, ilgili upstream issue/commit kayıtları; topluluk kaynakları yalnızca destekleyici kanıt olarak.
4. Teknik kararın dayanağı, önemli bulgular, sürüm/uyumluluk notları ve kaynak bağlantıları kısa biçimde kaydedilir. Tahmin, doğrulanmış bilgi gibi sunulmaz.
5. Araştırma sonrasında en küçük ve geri alınabilir değişiklik yapılır; kapsam dışı refactor veya özellik eklenmez.
6. İlgili birim/entegrasyon testleri güncellenir ve çalıştırılır. Sonra mümkünse tüm CI çalıştırılır.
7. Gerçek host veya sandbox davranışı gerektiren iş, yalnızca mock/CI başarısıyla tamamlanmış sayılmaz.
8. Test başarısızsa log incelenir, kök neden bulunur ve düzeltme doğrulanır; testleri gevşeterek veya atlayarak yeşile çevirmek kabul edilmez.
9. İlgili dokümantasyon ve bu roadmap aynı geliştirme serisinde güncellenir.
10. Her aşama sonunda değişen dosyalar, test sonuçları, bilinen riskler ve sıradaki tek öncelik kısa raporlanır.

**Değişiklik disiplini:** Kullanıcı açıkça istemedikçe ürün kapsamı, dil sayısı veya teknoloji mimarisi değiştirilmez. Çalışma main üzerinde yürütülür; mevcut çalışan davranış korunur.

## 7. Güncel durum — 2026-12-08

- Keşif kodunun doğrulanan commit'i: 2349230faf979d4a28bc10268fc1ca1a7e243643.
- Aşama 1 tamamlandı; son tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48072250453.
- Python 3.12, 3.13 ve 3.14: her birinde 153 passed, 4 skipped.
- Sistem Python entry-point, GTK4 canlı harita/lifecycle ve GNOME 51 Flatpak build + sandbox smoke testleri başarılı. README keşif kapsamı ve gerçek ağ sınırlamalarıyla güncellendi.
- Rtnetlink link/address/route/neighbor gözlemi ve mevcut cihaz kimliği/presence düzeltmeleri korunuyor.
- IPv4 aktif keşif: on-link subnet planlayıcısı, 4096 hedef sınırı, 64 probe/saniye, 64 eşzamanlı istek ve 0.8 saniye yanıt süresi.
- ICMPv4 ve ICMPv6 için ayrıcalıksız Linux ping datagram socket'leri runtime'da deneniyor; raw socket, root veya pkexec gerekmiyor. Yetki/socket yoksa aktif probe başarısızlığı uyarı olarak raporlanıyor ve pasif gözlem sürüyor.
- IPv6 aktif keşif link-local kaynak adresiyle ff02::1 all-nodes multicast üzerinden yapılıyor; /64 adres taraması yok. Yanıtlar sıra numarası ve gelen arayüz indeksiyle doğrulanıyor.
- Keşif worker'ı GTK ve rtnetlink event döngüsünden ayrı çalışıyor; 30 saniyelik periyodik turları var. DHCP/IP değişimi, interface değişimi ve eski keşif bağlamından gelen sonuçlar için iptal ve token doğrulaması mevcut.
- Worker kapatma/wakeup yarış durumu ve aynı subnet içinde DHCP adresi değiştiğinde eski sonuçların sızması için regresyon testleri eklendi.
- Online durumu yalnızca pozitif ICMP/neighbor kanıtıyla güçlenir. Tek timeout cihazı offline yapmaz; kanıt eskidiğinde unknown'a döner.
- **Gerçek CachyOS/Arch LAN testi henüz yapılmadı.** Uygulanabilir test adımları docs/REAL-NETWORK-VALIDATION.md dosyasına eklendi; CI testleri ve sandbox smoke testi gerçek router/telefon/IoT cihazlarının keşfedildiğini kanıtlamaz. Bu nedenle gerçek host doğrulaması Aşama 2'nin açık kalan zorunlu maddesidir.

**Sıradaki öncelik:** CachyOS/Arch üzerinde Ethernet ve Wi-Fi ile gerçek ağ doğrulaması; özellikle ICMP engelleyen/uyuyan cihazlar, DHCP yenileme, dual-stack, multicast davranışı ve Flatpak sandbox. Gerçek host testi olmadan "her cihaz kesin bulunur" iddiası yapılmayacak.

### İlk geliştirme kaydı — GTK test kimliği

- İlk inceleme: GApplication, kayıt sırasında uygulama kimliğinden türetilen D-Bus nesne yolunu dışa aktarır. Bu nedenle NON_UNIQUE kullanılsa bile aynı test sürecindeki ayrı uygulama nesneleri aynı nesne yolunu kullanırsa çakışabilir.
- İlk deneme cbee3cd696b269cab0b60ed1d9abfd00c9ab9de7 benzersiz ID üretti; ancak son bileşen olan pencere genişliği (1120/620/360) rakamla başladığı için GIO ID'yi reddetti. CI logunda g_application_id_is_valid assertion hatası ve bunun sonucunda ortak /org/gtk/Application/anonymous nesne yolu çakışması görüldü. Büyük harfler geçerlidir; ilk teşhiste bu nokta yanlış yorumlanmıştı.
- İkinci araştırma: GIO application ID kuralları doğrulandı. ID en az iki nokta ile ayrılmış bileşen içermeli; her bileşen ASCII harf/rakam/alt çizgi/tire karakterlerinden oluşabilir ancak rakamla başlayamaz. Büyük harfler geçerlidir. Hyphen yeni kimliklerde önerilmez.
- Son çözüm: org.praxis1071.netfather.flowtest.{language}.{theme}.w{width}. Pencere genişliği bileşeni w önekiyle başlar; tüm kimlikler geçerli ve parametre kombinasyonları benzersizdir.
- Resmî kaynaklar:
  - https://docs.gtk.org/gio/method.Application.register.html
  - https://docs.gtk.org/gio/class.Application.html
  - https://docs.gtk.org/gio/method.Application.get_dbus_object_path.html
  - https://developer.gnome.org/documentation/tutorials/application-id.html
  - https://docs.gtk.org/gio/type_func.Application.id_is_valid.html
  - https://developer.gnome.org/documentation/tutorials/application-id.html
  - https://pygobject.gnome.org/tutorials/gtk4/application.html
- Kod değişikliği: tests/integration/test_gtk_live_monitor.py
- Başarılı düzeltme commit'i: 3017b360584f5fd6a8dd2fb9a64c3b74e8dd93b6.
- Başarılı tam CI: https://github.com/Praxis1071/netfather/actions/runs/48016232330 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak işlerinin tamamı başarılı.
- Yalnızca test fixture'ı değiştirildi; uygulama runtime koduna dokunulmadı.


### İkinci geliştirme kaydı — event socket receive/close yarışı

- Kod incelemesi: MonitoringController worker thread'i RtnetlinkEventSocket.receive() içindeyken stop() başka thread'den close() çağırabilir. receive() önce self._socket değerini kontrol edip sonraki satırlarda yeniden okuduğu için close() araya girerse ikinci erişim None.recvfrom biçiminde AttributeError üretebilir. _run() yalnızca OSError/ValueError yakaladığı için bu beklenmeyen istisna worker thread'inden dışarı sızabilir.
- Araştırma: Python socket belgeleri close() sonrasında socket nesnesi üzerindeki işlemlerin başarısız olacağını belirtir; Linux close(2) belgesi başka bir thread'in aynı descriptor üzerinde bloklu I/O yaparken kapatmanın platforma göre farklı davranabileceğini, Linux'ta bloklu sistem çağrısının close sonrasında tamamlanabileceğini açıklar. Bu nedenle kod, aynı socket nesnesini yerel değişkende tutmalı ve beklenen kapatma yarışını OSError olarak üst lifecycle katmanına bırakmalıdır.
- Çözüm: receive() socket referansını bir kez yerel değişkene alır; timeout ayarı ve recvfrom aynı nesne üzerinde yapılır. close() nesne alanını temizlese bile Python seviyesinde None üzerinden ikinci erişim oluşmaz.
- Regresyon testi: settimeout sırasında close() çağıran deterministik fake socket, receive() metodunun AttributeError yerine beklenen OSError üretmesini doğrular.
- Resmî kaynaklar:
  - https://docs.python.org/3/library/socket.html
  - https://man7.org/linux/man-pages/man2/close.2.html
- Değişen dosyalar: network/rtnetlink.py, tests/test_rtnetlink_socket.py
- Commit: d87c3393aa0fa1bd2be7c079d9dcc9b9afa74002.
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48016795355 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak işleri başarılı.
- Sınır: Bu değişiklik yalnızca event socket referansının kapanma yarışını giderir; MonitoringController'ın tüm lifecycle ve hata toparlama kapsamı henüz tamamlanmış sayılmaz.


### Üçüncü geliştirme kaydı — worker thread içinden stop ve restart temizliği

- Kod incelemesi: MonitoringController.stop(), çağrı worker thread'inin kendisinden gelirse deadlock önlemek için join yapmadan dönüyordu. Ancak oturum kayıtlarını temizleyen kod join sonrasında olduğundan bu dalda snapshot ve cihaz kayıtları temizlenmiyordu. Sonraki start() eski kayıtları yeni oturuma taşıyabiliyordu.
- Araştırma: Python threading belgeleri bir thread'in kendi kendisine join() çağırmasının deadlock oluşturacağını ve RuntimeError ile reddedildiğini doğrular. Dolayısıyla self-stop dalında join'i atlamak doğru; eksik olan, thread sonlanırken oturum temizliğinin garanti edilmesiydi.
- Çözüm: Oturum temizliği tek bir _clear_session_state() metoduna alındı. Normal stop() thread'i bekledikten sonra bu metodu çağırır; _run() finally bloğu da stop isteği varsa aynı temizliği yapar. Böylece worker kendi içinden stop çağırdığında da thread sonlanırken eski snapshot, cihaz kayıtları, interface bağlamı ve uyarılar silinir.
- Regresyon testi: Snapshot listener'ı worker thread içinden stop çağırır; test thread'in tamamlanmasını bekler, session state'in temizlendiğini doğrular ve ardından yeniden başlatıp eski cihazların taşınmadığını kontrol eder.
- Resmî kaynak:
  - https://docs.python.org/3/library/threading.html
- Değişen dosyalar: network/monitoring.py, tests/test_monitoring_controller.py
- Commit: 084295bfe45e0f393b5cbab8b0dfe9c19970f56a.
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48017323217 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak işleri başarılı.
- Sınır: Self-stop ve restart temizliği doğrulandı; tüm hata toparlama, queue overrun ve pencere kapanışı senaryoları hâlâ Aşama 1 kapsamındadır.


### Dördüncü geliştirme kaydı — Netlink overflow ve dump toparlama testleri

- Araştırma: Netlink güvenilir bir mesaj taşıma protokolü değildir. Kernel socket receive kuyruğu dolarsa mesajlar düşebilir; userspace ENOBUFS hatasını algılayıp kernel durumunu yeniden dump ederek senkronize olmalıdır. Kernel Netlink belgeleri NLMSG_OVERRUN kontrol mesajını tanımlar, ancak güncel giriş dokümanı bunun pratikte bugüne kadar kullanılmadığını da not eder. Bu nedenle ENOBUFS ana gerçekçi yol, NLMSG_OVERRUN ise savunmacı uyumluluk yoludur.
- Dump doğruluğu: Kernel NLM_F_DUMP_INTR ile multipart dump'ın kesildiğini bildirebilir. RtnetlinkClient bu durumu başarısız dump olarak reddetmeli; eksik veriyi tam snapshot gibi sunmamalıdır.
- Eklenen testler:
  - tests/test_rtnetlink_socket.py: NLM_F_DUMP_INTR içeren dump'ın reddedilmesi ve socket'in kapatılması.
  - tests/test_rtnetlink_socket.py: NLMSG_OVERRUN mesajının event socket tarafından controller'a aktarılması.
  - tests/test_monitoring_controller.py: NLMSG_OVERRUN geldiğinde tam reconciliation isteği oluşturulması.
  - tests/test_monitoring_controller.py: ENOBUFS durumunda event socket'in kapatılması, anında snapshot reconciliation ve periyodik polling fallback.
- Resmî kaynaklar:
  - https://docs.kernel.org/userspace-api/netlink/intro.html
  - https://man7.org/linux/man-pages/man7/netlink.7.html
- Değişen dosyalar: tests/test_rtnetlink_socket.py, tests/test_monitoring_controller.py
- Commit: 4d9902f5fd4a679ea39abc98b977ea0b0da27712.
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48017762843 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak işleri başarılı.
- Python 3.12 test özeti: 85 passed, 3 skipped.
- Sınır: Bu kayıt overflow, interrupted dump ve resync testlerini kapsar; gerçek host üzerinde uzun süreli yoğun event yükü testi henüz yapılmadı.


### Beşinci geliştirme kaydı — normal start/stop/restart lifecycle testi

- Kod incelemesi: Normal start/stop yolu ile worker içinden self-stop yolu artık ayrı regresyon testleriyle kapsanıyor. Tekrarlanan start çağrısının ikinci worker/socket oluşturmaması, stop işleminin tekrar çağrılabilir olması ve stop sonrasında yeni bir socket ile yeniden başlatma doğrulanmalı.
- Eklenen test: tests/test_monitoring_controller.py içinde start → tekrar start → stop → tekrar stop → restart → stop akışı; worker kimliği, socket açma/kapama sayısı, running durumu ve snapshot temizliği kontrol edilir.
- Değişen dosya: tests/test_monitoring_controller.py
- Commit: 9f3e7b41c88cdc217f7c847813fce1632adf0cf3.
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48018339117.
- Python 3.12 test özeti: 86 passed, 3 skipped; Python 3.13/3.14, sistem Python, GTK4 ve Flatpak işleri başarılı.
- Araştırma notu düzeltmesi: GIO application ID içinde büyük harfler geçerlidir; ilk testteki hata sayısal son bileşenin rakamla başlamasından kaynaklanmıştır. Uygulamanın mevcut org.praxis1071.NetFather kimliği geçerlidir ve değiştirilmemelidir.


### Altıncı geliştirme kaydı — uygulama shutdown kaynak temizliği testi

- Kod incelemesi: NetFatherApplication, GApplication::shutdown sinyaline bağlanarak MonitoringController'ı durduruyor, BackgroundTaskRunner iş havuzunu kapatıyor ve ThemeController kaynaklarını temizliyor. Bu yolun tekrarlı çağrıda idempotent kalması ve bütün sahip olunan kaynakları bırakması test edilmeli.
- Araştırma: GApplication::shutdown, kayıtlı primary instance'ta ana döngü sona erdikten hemen sonra yayımlanır. ThreadPoolExecutor.shutdown(wait=True, cancel_futures=True), çalışan görevlerin bitmesini bekler ve henüz başlamamış bekleyen görevleri iptal eder.
- Eklenen GTK entegrasyon testi: NetFatherApplication shutdown temizliği gerçek uygulama sınıfı üzerinde, izleme/görev/tema bağımlılıkları kontrollü fake'lerle çalıştırılır. İzleme stop, task shutdown ve theme cleanup sırası ile ikinci çağrının ek temizlik yapmaması doğrulanır.
- Değişen dosya: tests/integration/test_gtk_live_monitor.py
- Commit: a5ccb8f893ddafa5d18c9f8941f1c4e8729b71de.
- Resmî kaynaklar:
  - https://docs.gtk.org/gio/signal.Application.shutdown.html
  - https://docs.python.org/3/library/concurrent.futures.html
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48018858354 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak işleri başarılı.
- Python 3.12 test özeti: 86 passed, 4 skipped.
- Sınır: Uygulama shutdown cleanup yolu test edildi; gerçek masaüstünde pencerenin kapatılmasından sonra uzun süreli gerçek host socket/thread temizliği ayrıca doğrulanacak.


### Yedinci geliştirme kaydı — pencere kapanırken aktif GTK kaynaklarının temizliği

- Kod incelemesi: TopologyPage.cleanup(), sayfaya ait animasyon timeout'unu kaldırmalı, controller snapshot aboneliğini çözmeli ve tema/GTK sinyallerini ayırmalıdır. NetFatherWindow close-request yolu bu temizliği çağırır; uygulama shutdown yolu ise MonitoringController'ı durdurur.
- Eklenen entegrasyon doğrulaması: Test, sayfa aktifken GLib animasyon kaynağı ve controller aboneliği bulunduğunu doğrular; pencere cleanup/close yolunu çalıştırdıktan sonra sayfanın cleaned olduğunu, timeout kaynağının kaldırıldığını ve controller aboneliğinin çözüldüğünü kontrol eder. Ardından controller stop edilir.
- Bu test, önceki uygulama shutdown testiyle birlikte pencere/page cleanup ve uygulama kaynak temizliği zincirini kapsar.
- Değişen dosya: tests/integration/test_gtk_live_monitor.py
- Commit: 9045627de6ac73a15b467e5e29d7dc9f6af6fa50.
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48019257074 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak işleri başarılı.
- Python 3.12 test özeti: 86 passed, 4 skipped.
- Sıradaki Aşama 1 işi: testlerin birbirinden bağımsız ve tekrarlanabilir olduğunu doğrulamak; ardından gerçek host testlerine geçmek.


### Sekizinci geliştirme kaydı — GTK entegrasyon testlerinde global durum izolasyonu

- Kod incelemesi: GTK entegrasyon testleri set_language() ile process-global locale değerini, ThemeController.apply() ile Adw.StyleManager default color scheme değerini değiştiriyordu. Animasyon ayarı zaten geri yükleniyordu; locale ve color scheme ise test sonrasında önceki değerlerine dönmüyordu. Bu durum test sırasına bağımlılık yaratabilirdi.
- Araştırma: Adw.StyleManager default instance uygulama genelindeki renk şemasını yönetir; get_color_scheme()/set_color_scheme() ile istenen şema okunup geri yüklenebilir. core.i18n.get_language() da mevcut dil durumunu verir.
- Çözüm: GTK entegrasyon testlerine autouse fixture eklenerek önceki dil test sonunda geri yüklenir. Her tema senaryosunda önceki Adw color scheme saklanıp finally içinde geri yüklenir. Mevcut Gtk.Settings animasyon geri yüklemesi korunur.
- Değişen dosya: tests/integration/test_gtk_live_monitor.py
- Commit: d872fca0acfdf76ba31a7ebcb43fb16614f11bc4.
- Resmî kaynaklar:
  - https://gnome.pages.gitlab.gnome.org/libadwaita/doc/main/class.StyleManager.html
  - https://gnome.pages.gitlab.gnome.org/libadwaita/doc/main/method.StyleManager.get_color_scheme.html
  - https://gnome.pages.gitlab.gnome.org/libadwaita/doc/main/method.StyleManager.set_color_scheme.html
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48020125144 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak işleri başarılı.
- Python 3.12 test özeti: 86 passed, 4 skipped.
- Sonuç: Aşama 1'in test izolasyonu ve CI tamamlanma ölçütleri karşılandı. Aşama 2 gerçek host doğrulaması bekliyor.


### Dokuzuncu geliştirme kaydı — rtnetlink adres bayrakları ve IPv6 adres seçimi

- Kod incelemesi: AddressInfo yalnızca ifaddrmsg içindeki 8 bitlik ifa_flags alanını saklıyordu; IFA_FLAGS (u32) rtattr'ı okunmuyordu. Linux UAPI, IFA_FLAGS mevcutsa sabit başlıktaki ifa_flags değerinin yok sayılacağını belirtir. Böylece TENTATIVE, DADFAILED ve DEPRECATED gibi durumlar parser tarafından kaybedilebilirdi.
- Araştırma: Linux kernel UAPI if_addr.h, IFA_FLAGS genişletilmiş alanını ve IFA_F_DADFAILED/IFA_F_DEPRECATED/IFA_F_TENTATIVE bitlerini tanımlar. ip-address(8) bu durumların semantiğini açıklar. RFC 6724 Rule 3 deprecated IPv6 kaynak adreslerinden kaçınılmasını önerir; RFC 10076 (Kasım 2026) RFC 6724'ü günceller ve deprecated adres tercihine ilişkin bu temel ilkeyi değiştirmez.
- Çözüm: AddressInfo.flags eklendi; parser IFA_FLAGS varsa onu, yoksa eski ifa_flags alanını kullanır. TENTATIVE ve DADFAILED adresler kullanılabilir adreslerden çıkarılır. Rota preferred_source deprecated ise ve tercih edilebilir alternatif varsa deprecated olmayan adres seçilir; rota yoksa da deprecated olmayan adreslere öncelik verilir.
- Regresyon testleri: Genişletilmiş IFA_FLAGS değerinin eski byte'ı geçersiz kılması; TENTATIVE/DADFAILED adreslerin seçilmemesi; deprecated olmayan adresin hem route-source fallback hem routesuz seçimde öncelik kazanması.
- Değişen dosyalar: network/rtnetlink.py, network/interface.py, tests/test_rtnetlink.py, tests/test_network_interface.py.
- Kod commit'leri: a60a9e3a890e5cc86b3b66ea709718076689f425, 7cbbca609d192555b64cb0ed672641788eb8a6d0, 797407241c7011810dd80c8e5f11cfc456504a87, 98a9c0fe3d494aee7ff508f2db67949b4e3aa51f, 02d2cf19729c2e74f105b5c4063d56b8d7f070a2, 62d01d0992ca13835739913ec47031e1939dac9c.
- Resmî kaynaklar:
  - https://github.com/torvalds/linux/blob/master/include/uapi/linux/if_addr.h
  - https://man7.org/linux/man-pages/man8/ip-address.8.html
  - https://www.rfc-editor.org/rfc/rfc6724.html
  - https://www.rfc-editor.org/rfc/rfc10076.html
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48022213332 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak işleri başarılı.
- Her Python sürümünde test özeti: 91 passed, 4 skipped.
- Sınır: Bu değişiklik adres bayraklarının doğru yorumlanmasını sağlar; gerçek CachyOS host üzerinde DHCP, Wi-Fi roaming ve interface değişimi doğrulaması henüz yapılmadı.


### Onuncu geliştirme kaydı — neighbor cihaz kimliğinin MAC geçişlerinde korunması

- Kod incelemesi: MonitoringController neighbor kayıt anahtarını MAC mevcutsa MAC, değilse interface index + IP üzerinden üretiyordu. Bir cihaz ilk bildirildiğinde NDA_LLADDR yoksa IP tabanlı kayıt oluşuyor; sonraki RTM_NEWNEIGH mesajında MAC gelince farklı anahtar üretilip aynı cihaz ikinci kez eklenebiliyordu. Tersi durumda, MAC bilinen cihaz için sonraki mesajda lladdr yoksa IP tabanlı ikinci kayıt oluşabiliyordu.
- Araştırma: ip-neighbour(8), neighbor girdilerinde lladdr bilgisinin bulunmayabileceğini ve neighbor kayıtlarının güncellenebildiğini açıklar. rtnetlink(7) RTM_NEWNEIGH/DELNEIGH olaylarının ve NDA_LLADDR niteliğinin rolünü tanımlar. Kernel neighbor subsystem kaynak kodu neighbor değişikliklerinin userspace'e RTM_NEWNEIGH bildirimleriyle iletilebildiğini gösterir.
- Çözüm: Aynı interface index + IP için tekil mevcut kayıt varsa lladdr'siz güncelleme bu kimliği korur. MAC sonradan geldiğinde IP tabanlı kayıt MAC anahtarına yükseltilir; hedef MAC kaydı zaten varsa adresler birleştirilir ve en güncel görülme bilgisi korunur.
- Regresyon testleri: MAC sonradan geldiğinde kimliğin yükseltilmesi; mevcut MAC kaydıyla birleştirme; sonraki güncellemede lladdr eksik olsa da bilinen MAC kimliğinin korunması.
- Değişen dosyalar: network/monitoring.py, tests/test_monitoring_controller.py.
- Kod commit'i: ce9a34527a05bda56a818a9a6d72b0ffc7f43010.
- Test commit'i: 1636c12c44f2337e6734d5540ddf47c9f804a868.
- Resmî/teknik kaynaklar:
  - https://www.man7.org/linux/man-pages/man8/ip-neighbour.8.html
  - https://man7.org/linux/man-pages/man7/rtnetlink.7.html
  - https://github.com/torvalds/linux/blob/master/net/core/neighbour.c
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48022788537 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak build/sandbox işleri başarılı.
- Her Python sürümünde test özeti: 94 passed, 4 skipped.
- Sınır: Bu eşleştirme yalnızca aynı interface + IP için tekil aday bulunduğunda güvenlidir. MAC randomization, aynı IP'nin birden fazla neighbor kimliğinde görünmesi ve gerçek Ethernet/Wi-Fi geçişleri için host doğrulaması hâlâ gereklidir.


### On birinci geliştirme kaydı — değişen MAC eşlemesinde eski IP sahipliğinin ayrılması

- Kod incelemesi: Önceki düzeltme IP-only kaydın MAC kimliğine yükseltilmesini ve lladdr eksik güncellemelerin tekil mevcut kimliğe bağlanmasını sağlıyordu. Ancak aynı interface + IP daha sonra farklı bir MAC ile bildirilirse eski MAC kaydı aynı IP'yi tutmaya devam edebiliyordu. Bu, canlı listede aynı IP'yi iki cihaz kaydına bağlayabilir. Bir IP için birden fazla olası geçmiş kayıt varsa lladdr eksik event'in hangisine ait olduğu güvenle çıkarılamaz.
- Araştırma: Linux IPv4 ARP ve IPv6 NDP neighbor tabloları ağ adresi anahtarı ve arayüz bağlamında neighbor eşlemesi tutar; MAC değişimi fiziksel cihazın kalıcı kimliğinin kanıtı değildir. RFC 9724, MAC adreslerinin per-device, per-boot, per-network, per-period veya per-session değişebildiğini açıklar. RFC 9797, MAC randomization'ın ağ durumu ve cihaz tanımlama üzerinde etkilerini inceler. Bu nedenle NetFather farklı MAC adreslerini otomatik olarak aynı fiziksel cihaz saymamalıdır.
- Çözüm: Aynı interface + IP yeni bir MAC ile görülürse IP önceki MAC kaydından ayrılır; eski kaydın başka adresleri varsa korunur, adresi kalmadıysa boş cihaz kaydı kaldırılır. MAC'siz olay bir IP için birden fazla kayıtla eşleşirse event kimlik ataması yapılmadan bırakılır.
- Regresyon testleri: IP'nin yeni MAC'e taşınması sırasında iki MAC kimliğinin birleştirilmemesi ve önceki cihazın diğer IP adresinin korunması; çakışan geçmiş kimliklerde MAC'siz event'in yeni/yanlış cihaz kaydı üretmemesi.
- Değişen dosyalar: network/monitoring.py, tests/test_monitoring_controller.py.
- Kod commit'i: 4b1445860042a4d55846437d9d69ff3d7940101e.
- Test commit'i: 6f87a3d3e0aee7d275a4a7d9d6dc96d5e9f950fb.
- Araştırma kaynakları:
  - https://www.rfc-editor.org/rfc/rfc9724.html
  - https://www.rfc-editor.org/rfc/rfc9797.html
  - https://github.com/torvalds/linux/blob/master/net/ipv4/arp.c
  - https://github.com/torvalds/linux/blob/master/net/ipv6/ndisc.c
  - https://github.com/torvalds/linux/blob/master/net/core/neighbour.c
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48023751364 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak build/sandbox işleri başarılı.
- Her Python sürümünde test özeti: 96 passed, 4 skipped.
- Sınır: MAC değişiminin aynı fiziksel cihazdan mı yoksa IP'yi devralan başka cihazdan mı kaynaklandığı yalnızca neighbor tablosundan belirlenemez. Uygulama bu iki MAC kimliğini birleştirmez; gerçek Wi-Fi roaming, DHCP ve host geçiş testleri hâlâ gereklidir.


### On ikinci geliştirme kaydı — RTM_DELNEIGH adres ilişkisinin temizlenmesi

- Kod incelemesi: _apply_neighbor() deleted olaylarında da neighbor.address değerini kayda ekliyordu. Mevcut cihaz için RTM_DELNEIGH geldiğinde status unknown olabilse de silinmiş IP, cihazın addresses kümesinde kalıyordu. Ayrıca FAILED/INCOMPLETE bir olay, daha önce başka MAC'e ait olan IP'yi yeni MAC kaydına taşıma akışına girebiliyordu.
- Araştırma: rtnetlink(7), RTM_DELNEIGH mesajını neighbor girdisinin kaldırılması olarak tanımlar. ip-neighbour(8), neighbor nesnesini protokol adresi ile link-layer adresi arasındaki binding olarak açıklar ve delete işleminin bu girdiyi kaldırdığını belirtir. DELNEIGH, cihazın fiziksel olarak kapandığının kanıtı değildir; yalnızca mevcut kernel neighbor eşlemesi kaldırılmıştır.
- Çözüm: Silme olayında interface + protocol address ile tekil mevcut sahip bulunursa yalnızca IP adresi cihaz kaydından çıkarılır. Cihaz kaydı, son görülme zamanı ve presence grace semantiği korunur; belirsiz sahiplikte hiçbir kayıt değiştirilmez. FAILED/INCOMPLETE olayları MAC değişiminde eski IP sahipliğini taşımaz ve yeni adres eklemez.
- Regresyon testleri: MAC bilgisi mevcut ve eksik RTM_DELNEIGH durumlarında adres ilişkisinin kaldırılması; son görülme grace süresi içinde status'un online kalması ve sonrasında unknown olması; FAILED farklı-MAC olayının mevcut IP eşlemesini çalmaması.
- Değişen dosyalar: network/monitoring.py, tests/test_monitoring_controller.py.
- Kod commit'i: 142549e03465a09cb235dcf715a43d2e3b5cb0b4.
- Test commit'i: d4ba19866da62c7cdce8f9df2bc8594fb7305a3b.
- Resmî kaynaklar:
  - https://man7.org/linux/man-pages/man7/rtnetlink.7.html
  - https://www.man7.org/linux/man-pages/man8/ip-neighbour.8.html
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48024226845 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak build/sandbox işleri başarılı.
- Her Python sürümünde test özeti: 98 passed, 4 skipped.
- Sınır: Neighbor girdisinin silinmesi cihazın offline olduğunu kanıtlamaz. Uygulama yalnızca o IP eşlemesini kaldırır; cihazı online/offline/unknown olarak sınıflandırma kuralları ayrı kalır. Gerçek host üzerinde event sıralaması ve yeniden öğrenilme davranışı ayrıca doğrulanmalıdır.


### On üçüncü geliştirme kaydı — arayüz indeksi değişiminde ağ bağlamının yenilenmesi

- Kod incelemesi: MonitoringController ağ bağlamını interface adı, subnet ve gateway ile karşılaştırıyordu. Aynı isimle yeniden oluşturulan bir netdevice aynı subnet/gateway değerlerini alırsa bağlam değişikliği fark edilmiyor; cihaz kayıtları ise interface_index ile anahtarlanıyor. Bu durumda önceki netdevice kayıtları yeni arayüz kayıtlarıyla birlikte kalabilir. Ayrıca neighbor event filtresi yalnızca interface adına bakıyordu.
- Araştırma: rtnetlink(7), RTM_NEWLINK/RTM_DELLINK bildirimlerinin netdevice oluşturma/silme ve arayüz bilgisini taşıdığını, ifinfomsg.ifi_index alanının arayüz indeksi olduğunu açıklar. Linux kernel networking API de netdevice bulma işlemlerinin ifindex üzerinden yapıldığını belgeliyor. Bu nedenle canlı kernel event'lerini ve cihaz kayıtlarını yalnızca insan tarafından görülen interface adına göre bağlamak yeterli değil.
- Çözüm: Seçilen local IP'nin AddressInfo kaydından aktif interface_index çıkarılır ve ağ bağlamına eklenir. İndeks değişirse eski cihaz kayıtları temizlenir. Snapshot neighbor kayıtları ve canlı neighbor event'leri aktif ifindex ile filtrelenir; aynı isimli başka bir indeksin event'i kabul edilmez.
- Regresyon testleri: Aynı wlan0 adı, aynı IP/subnet ve gateway ile interface index 3'ten 7'ye geçtiğinde eski kayıtların temizlenmesi ve yeni indekse ait tek kaydın kalması; aktif indeks değiştiğinde aynı isimli eski indeks event'inin reddedilmesi.
- Değişen dosyalar: network/monitoring.py, tests/test_monitoring_controller.py.
- Kod commit'i: a5683878b383e225bc98439de3c0ae9d3bef715c.
- Test commit'i: fe36e5b00f54f182fa84d7eea8b9c1edc822fb10.
- Resmî kaynaklar:
  - https://man7.org/linux/man-pages/man7/rtnetlink.7.html
  - https://www.kernel.org/doc/html/v7.3/networking/kapi.html
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48025232592 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak build/sandbox işleri başarılı.
- Her Python sürümünde test özeti: 99 passed, 4 skipped.
- Sınır: CI, arayüzün gerçek cihazda silinip yeniden oluşturulması veya aynı isimle geri gelmesi senaryosunun gerçek host doğrulaması değildir. CachyOS/Arch üzerinde Wi-Fi yeniden bağlanması, USB/Ethernet aygıt çıkarıp takma ve gerçek DHCP geçişi ayrıca test edilmelidir.


### On dördüncü geliştirme kaydı — DHCP adres yenilemesinde gerçek controller reconciliation testi

- Önceki test yalnızca _context_for() çıktılarının aynı kaldığını karşılaştırıyordu; controller'ın gerçek snapshot akışında cihaz kaydını koruduğunu doğrulamıyordu.
- Test, iki ardışık NetlinkSnapshot üzerinden gerçek _reconcile() akışını çalıştıracak şekilde güçlendirildi. İlk snapshot'ta wlan0/ifindex 3, 192.168.1.10/24, gateway 192.168.1.1 ve REACHABLE komşu bulunur. İkinci snapshot aynı interface/subnet/gateway bağlamında yerel IP'yi 192.168.1.99 yapar ve komşu kaydını içermez.
- Doğrulamalar: yeni local IP snapshot'a yansır; cihaz kaydı aynı nesne olarak korunur; komşunun adresi kayıtta kalır; status online kalır.
- Teknik dayanak: RTM_NEWADDR/RTM_DELADDR, arayüze bağlı IP adresinin eklenmesi/kaldırılması bildirimleridir. DHCP yenilemesinin her zaman aynı IP'yi vereceği varsayılmaz; test aynı alt ağdaki yerel IP değişimini simüle eder.
- Kaynaklar:
  - https://man7.org/linux/man-pages/man7/rtnetlink.7.html
  - https://networkmanager.pages.freedesktop.org/NetworkManager/NetworkManager/NetworkManager-dispatcher.html
- Değişen dosya: tests/test_monitoring_controller.py.
- Test commit'i: 1f9f653c39e37af466c4353e996b7eb1cf7ddb28.
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48025677991.
- Python 3.12/3.13/3.14 testlerinin her birinde 99 passed, 4 skipped; sistem Python entry-point, GTK4 ve Flatpak build/sandbox işleri de başarılı.
- Sınır: Bu, fake client ile iki snapshot arasındaki controller reconciliation regresyon testidir; gerçek DHCP lease renewal veya gerçek ağ üzerinde test değildir.


### On beşinci geliştirme kaydı — rtnetlink adres değişimi bildirimleri

- Controller'ın RTM_NEWADDR ve RTM_DELADDR olaylarında yeniden ağ uzlaştırması istemesi için regresyon testi eklendi.
- Test, olayın kendisini çözümlemek yerine event türünün controller'ın refresh bayrağını tetiklediğini doğrular; böylece yeni DHCP adresi veya kaldırılan adresin bir sonraki kernel snapshot'ında yeniden değerlendirilmesi sağlanır.
- Teknik dayanak: Linux rtnetlink RTM_NEWADDR/RTM_DELADDR mesajları arayüze bağlı IP adreslerinin eklenmesi/kaldırılması için tanımlıdır.
- Kaynaklar:
  - https://man7.org/linux/man-pages/man7/rtnetlink.7.html
  - https://github.com/torvalds/linux/blob/master/include/uapi/linux/rtnetlink.h
- Değişen dosya: tests/test_monitoring_controller.py.
- Test commit'i: d28e44bed7312b1b8876160ceebd272dff93e382.
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48027411302.
- Python 3.12/3.13/3.14 testlerinin her birinde 100 passed, 4 skipped; sistem Python entry-point, GTK4 ve Flatpak build/sandbox işleri de başarılı.
- Sınır: Bu, simüle edilmiş NetlinkMessage üzerinde event-dispatch regresyon testidir; gerçek DHCP veya Wi-Fi roaming testi değildir.

### On yedinci geliştirme kaydı — link, address ve route olaylarının tamamı

- Önceki RTM_NEWADDR/RTM_DELADDR testi genişletildi. Controller'ın RTM_NEWLINK, RTM_DELLINK, RTM_NEWADDR, RTM_DELADDR, RTM_NEWROUTE ve RTM_DELROUTE olaylarının her birinde yeniden snapshot isteği üretmesi doğrulandı.
- Böylece interface kaldırma/ekleme, IP adresi değişimi ve varsayılan route değişimi aynı güvenli reconciliation yoluna yönlendirilir.
- Kaynak: https://github.com/torvalds/linux/blob/master/include/uapi/linux/rtnetlink.h
- Değişen dosya: tests/test_monitoring_controller.py.
- Test commit'i: 566629d14db425c0df8748e9418b5267eb05c013.
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48027840555.
- Python 3.12/3.13/3.14 testlerinin her birinde 101 passed, 4 skipped; sistem Python entry-point, GTK4 ve Flatpak build/sandbox işleri de başarılı.
- Sınır: Event dispatch testleri simüle edilmiş mesajlarla çalışır; gerçek cihaz çıkarma/ekleme veya Wi-Fi roaming testi değildir.

### On sekizinci geliştirme kaydı — gerçek kernel üzerinde controller lifecycle smoke testi

- Flatpak CI'da mevcut gerçek NETLINK_ROUTE dump ve multicast soket kontrollerinin ardından MonitoringController doğrudan sandbox kernel'ine bağlanarak başlatılır.
- Test, controller'ın gerçek kernel snapshot'ı yayımlamasını, event subscription'ı aktif tutmasını, ardından temiz biçimde stop olmasını ve worker thread/snapshot kaynaklarını bırakmasını doğrular.
- Değişen dosya: .github/workflows/ci.yml.
- Commit: 03c8ad07c9c461cea71902f70d302e05ccd9ab03.
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48028203245 — Python 3.12/3.13/3.14, sistem Python, GTK4 ve Flatpak build/sandbox işleri başarılı.
- Sınır: Bu, GitHub Actions Ubuntu 24.04 Flatpak sandbox'ında gerçek kernel testi. Kullanıcının CachyOS makinesinde Ethernet/Wi-Fi, DHCP lease yenileme veya AP roaming testi yerine geçmez.

### On dokuzuncu geliştirme kaydı — event socket oluşturma ve kapatma hatalarında lifecycle dayanıklılığı

- Kod incelemesi: MonitoringController._run(), event_socket_factory() çağrısını try/finally bloğunun dışında yapıyordu. Soket nesnesinin oluşturulması OSError üretirse worker thread beklenmedik biçimde sonlanıyor, ilk snapshot yayımlanmıyor ve periyodik snapshot fallback'i devreye giremiyordu. Ayrıca stop(), receive hata yolu ve worker finally temizliği sırasında close() çağrısının OSError üretmesi sonraki cleanup adımlarını kesebiliyordu.
- Araştırma: Python threading belgeleri, worker target'ından kaçan istisnaların thread'i sonlandırdığını ve threading.excepthook tarafından işlendiğini açıklar. Python socket belgeleri socket oluşturma ve işletim sistemi kaynaklarına erişimin OSError üretebildiğini belirtir. Bu nedenle socket construction/open/close hata yolları controller lifecycle'ında ele alınmalıdır.
- Çözüm: Event socket factory çağrısı, open işlemiyle aynı hata yakalama sınırına alındı. Factory veya open OSError üretirse controller uyarı yayımlayıp periyodik snapshot modunda çalışmaya devam eder. Kısmen oluşturulmuş socket güvenli biçimde kapatılır. Ortak close helper'ı OSError'ı loglayıp stop/final cleanup akışının devam etmesini sağlar.
- Regresyon testleri: event socket factory EMFILE/OSError ürettiğinde iki ardışık snapshot'ın yayımlanması ve controller'ın çalışır kalması; close() EBADF/OSError ürettiğinde stop işleminin tamamlanması, worker'ın sonlanması ve snapshot kaynaklarının temizlenmesi.
- Değişen dosyalar: network/monitoring.py, tests/test_monitoring_controller.py.
- Kod commit'leri: c36c669d2509a59a0a57953d068e5c303e7dd63f, c3775702900d0b2f4c47329ca3c6d3166059d682.
- Test commit'leri: 41a5cf5aaf5a520423e9596f42d5ecd93cb779d1, bbef2b804f1c6583f5400108ad7f5a33d2f1ca83.
- Araştırma kaynakları:
  - https://docs.python.org/3/library/threading.html
  - https://docs.python.org/3/library/socket.html
  - https://man7.org/linux/man-pages/man7/rtnetlink.7.html
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48029112294.
- Python 3.12/3.13/3.14 testlerinin her birinde 102 passed, 4 skipped; sistem Python entry-point, GTK4, Flatpak build ve gerçek kernel sandbox lifecycle smoke testleri başarılı.
- Sınır: Bu testler soket oluşturma/kapatma hata yollarını kontrollü OSError ile simüle eder. CachyOS host üzerinde gerçek descriptor exhaustion veya gerçek ağ arayüzü geçişi testi değildir.

### Ürün kararı ve keşif mimarisi güncellemesi — 2026-12-08

Kullanıcı talebi: NetFather'ın gerçek bir ağ izleme uygulaması olması için ağdaki cihazları arka planda sürekli keşfetmesi; geliştirme odağının aktif cihaz keşfi olması.

Önceki pasif-only sınır bu açık kararla güncellendi. Yeni kapsam:
- Kullanıcının bağlı olduğu yerel ağdaki cihazları aktif ve periyodik olarak keşfet.
- Var olan rtnetlink neighbor/event gözlemini koru; aktif probe sonuçlarıyla tek bir cihaz envanterinde birleştir.
- Root, pkexec, CAP_NET_RAW veya AF_PACKET gerektiren tasarıma geçme.
- Port/servis/OS taraması, trafik yakalama, uzak subnet veya internet taraması yapma.
- Tek bir ICMP timeout'unu offline kanıtı sayma; ICMP filtreleme ve uyku durumlarını hesaba kat.

Araştırma bulguları:
1. Linux kernel'in `ping_group_range` sysctl ayarı, ICMP datagram socket oluşturabilen group ID aralığını belirler. Varsayılan `1 0` aralığı hiçbir gruba izin vermez; bu nedenle unprivileged ping socket tüm Linux kurulumlarında garanti değildir. Uygulama bu yeteneği çalışma anında sınamalı, başarısızsa ayrıcalık istemeden pasif moda dönmelidir.
   - https://docs.kernel.org/networking/ip-sysctl.html
   - https://man7.org/linux/man-pages/man7/icmp.7.html
2. `ping`, ICMP Echo Request/Reply ile host erişilebilirliğini sınar; ICMP yanıt vermemek hostun kapalı olduğunu kanıtlamaz.
   - https://man7.org/linux/man-pages/man8/ping.8.html
   - https://www.rfc-editor.org/rfc/rfc792
3. IPv6 NDP, hedefe özgü solicited-node multicast Neighbor Solicitation kullanır. IPv6 prefix'i körlemesine adres adres taramak ölçeklenebilir değildir; NDP cache/event ve multicast tabanlı yöntemler ayrı tasarlanmalıdır.
   - https://www.rfc-editor.org/rfc/rfc4861
4. Flatpak `--share=network` sandbox ağ erişimi sağlar; fakat bu izin tek başına host raw socket/AF_PACKET yetkisi vermez. Gerçek keşif socket türü sandbox içinde ayrıca doğrulanmalıdır.
   - https://docs.flatpak.org/en/latest/sandbox-permissions.html
   - https://docs.flatpak.org/en/latest/manifests.html

Mimari kararı:
- İlk aktif keşif dilimi yalnızca seçili arayüzün doğrudan bağlı IPv4 subnet'ini kapsayacak.
- Subnet hedefleri deterministik üretilecek; network/broadcast/local/gateway adresleri atlanacak ve büyük prefix'ler için sabit üst sınır olacak.
- Probe planlayıcı, socket transport ve MonitoringController entegrasyonu ayrı sorumluluklar olacak.
- Tekrarlı tarama kontrollü hız, eşzamanlılık, timeout, tur aralığı ve iptal desteğiyle yapılacak.
- Aktif probe yanıtı ile NUD cache kanıtı ayrı kaynaklar olarak tutulacak; presence kuralları bu kaynakları yanlış kesinliğe dönüştürmeyecek.
- IPv6 aktif keşif, IPv4 probe diliminden sonra ayrı tasarım/gerçek ağ doğrulamasıyla ele alınacak.

Bu kayıt yalnızca kapsam ve mimari kararını belgeler; henüz aktif probe runtime kodu eklenmiş değildir.

### Aktif keşif geliştirme kaydı 1 — sınırlı IPv4 hedef planlayıcısı

- Kullanıcı 2026-12-08 tarihinde NetFather'ın yerel ağdaki cihazları arka planda sürekli keşfetmesini istedi. Ürün kapsamı pasif neighbor izlemesinden kontrollü aktif LAN keşfine genişletildi.
- Araştırma: Linux ping socket yetkisi `ping_group_range` sysctl ayarına bağlıdır; tüm dağıtımlarda ayrıcalıksız ICMP garantisi yoktur. Bu nedenle root/raw socket varsayımı yapılmayacak ve socket yeteneği runtime'da sınanacaktır.
- IPv4 keşif hedefleri yalnızca aktif arayüzün on-link subnet'inden üretilecek. Network/broadcast, yerel IP ve aynı subnet içindeki gateway atlanacak.
- Güvenlik: subnet büyüklüğü varsayılan 4096 adresle sınırlandı. Daha büyük ağlar kısmi taramayla yanlış envanter sunmamak için tamamen reddedilir. Bu modül henüz paket göndermez.
- Değişen dosyalar: `network/discovery.py`, `tests/test_discovery.py`.
- Kod commit'leri: `854929f5776c519471756dd28fad321349f7b4ad`, `6a84c3475223057d8847b5696ba93024ef43d96c`.
- CI: https://github.com/Praxis1071/netfather/actions/runs/48032410347 — bu kayıt sırasında devam ediyor; tam sonuç alınmadan başarılı sayılmayacak.
- Sınır: Bu adım yalnızca güvenli IPv4 hedef planlamasını kapsar. ICMP probe transport, sürekli arka plan döngüsü, presence entegrasyonu, IPv6 stratejisi ve gerçek CachyOS/Flatpak testleri henüz uygulanmadı.
- Kaynaklar:
  - https://docs.kernel.org/networking/ip-sysctl.html
  - https://man7.org/linux/man-pages/man7/icmp.7.html
  - https://github.com/torvalds/linux/blob/master/net/ipv4/ping.c
  - https://man7.org/linux/man-pages/man8/ping.8.html
  - https://www.rfc-editor.org/rfc/rfc4861
  - https://docs.flatpak.org/en/latest/sandbox-permissions.html

### Aktif keşif geliştirme kaydı 2 — IPv4 ICMP motoru ve sürekli envanter entegrasyonu

- Linux kernel kaynak kodu incelendi. Ping datagram soketi Echo Request başlığını kullanıcı alanından alır; kernel socket identifier ve checksum alanlarını üretir. Echo Reply, socket identifier/sequence eşleşmesiyle doğru sokete yönlendirilir.
  - https://github.com/torvalds/linux/blob/master/net/ipv4/ping.c
  - https://man7.org/linux/man-pages/man7/icmp.7.html
- `network/discovery.py` içinde ICMP Echo Request oluşturma, Echo Reply doğrulama, ayrıcalıksız ping socket açma ve seçici tabanlı eşzamanlı probe döngüsü eklendi. Raw socket kullanılmaz. Socket açılamazsa `ProbeUnavailable` ile kontrollü fallback sağlanır.
- IPv4 taraması seçili arayüzün local IP'sine bind edilir; yalnızca doğrudan bağlı subnet hedeflerini kullanır. Kernel'in hedefe paket gönderirken ARP komşu çözümlemesi yapması, mevcut rtnetlink neighbor event gözlemiyle birlikte değerlendirilir. Böylece ICMP Echo yanıtı vermeyen ancak ARP'ye yanıt veren cihazlar da neighbor tablosu üzerinden görülebilir.
- Probe motoru 4096 hedef, 64 paket/saniye, 64 eşzamanlı istek ve 0.8 saniye yanıt süresi ile sınırlandırıldı. Yanıt kaynak IP'si ve ICMP sequence eşleşmesi doğrulanır; timeout negatif cihaz kanıtı sayılmaz.
- `IPv4DiscoveryWorker` bağımsız thread'de periyodik tarama yapar. Arayüz/IP/subnet/gateway bağlamı değiştiğinde eski tarama iptal edilir. Sonuçlar thread-safe queue ile MonitoringController'a aktarılır; cihaz kayıtlarını yalnızca controller thread'i değiştirir.
- Pozitif probe sonucu IP tabanlı geçici cihaz kaydı oluşturabilir; daha sonra MAC içeren rtnetlink neighbor olayı aynı kaydı MAC kimliğine yükseltir. Önceki ağ bağlamına ait geç gelen sonuçlar reddedilir.
- UI, aktif keşif socket'i kullanılamadığında veya subnet güvenli hedef sınırını aştığında uyarıyı gösterir.
- Regresyon testleri: paket başlığı, Echo Reply kaynak/sequence korelasyonu, sahte socket ile probe motoru, worker thread, context değişiminde iptal, stop/cleanup, envanter entegrasyonu, MAC kimliğine yükseltme ve timeout sonrası unknown durumu.
- Değişen dosyalar: `network/discovery.py`, `network/monitoring.py`, `gui/topology_page.py`, `tests/test_discovery.py`, `tests/test_monitoring_controller.py`, `core/locales/en.json`, `core/locales/tr.json`.
- Ana commit: `1e7413c9f1744844791e2a65b7f9b69b6b49e067`.
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48034387837 — Python 3.12/3.13/3.14 her birinde 124 passed, 4 skipped; sistem Python, GTK4 ve Flatpak build/sandbox işleri başarılı.
- Sonraki adım: Kullanıcının CachyOS/Arch sisteminde gerçek ağ doğrulaması; ardından harita/listenin okunabilirliği, animasyon ve performans iyileştirmeleri.



### Aktif keşif geliştirme kaydı — IPv4 taramasından ARP yanıtlarını envantere alma

- IPv4 ICMP sweep'i yalnızca Echo Reply bekleyen bir ping listesi olmaktan çıkarıldı. Her hedefe gönderilen ICMP datagramı Linux kernel'inde önce ARP komşu çözümlemesini tetikler.
- Sweep tamamlandıktan sonra yalnızca seçili arayüzün ve taranan on-link hedef kümesinin neighbor kayıtları okunur. Proxy kayıtları, silinmiş kayıtlar ve NUD_REACHABLE olmayan kayıtlar kabul edilmez.
- ARP yanıtı bulunan cihaz, Echo Reply vermese bile controller'a MAC/IP bilgisiyle aktarılır.
- AF_PACKET, CAP_NET_RAW, root, pkexec veya port taraması eklenmedi. Normal ağ sandbox'ı korunur.
- Sınır: Bu raw ARP frame gönderen bir arp-scan klonu değildir; Linux'un normal ICMP datagram gönderim yolunun tetiklediği ARP çözümlemelerini toplar. Kernel ping socket izni yoksa aktif sweep yapılamaz. Gerçek CachyOS/Arch ağı ve ping engelleyen cihaz testi ayrıca gereklidir.


### Aktif keşif sadeleştirmesi ve CI doğrulaması — 2026-12-10

- Ürün odağı aktif IPv4 alt ağ taraması, ARP üzerinden cihaz bulma, rtnetlink gözlemi ve sade canlı haritaya daraltıldı.
- Kullanılmayan mDNS/DNS-SD, SSDP/UPnP ve WS-Discovery katmanları; hostname/vendor zenginleştirme alanları, testleri ve UI metinleri kaldırıldı.
- IPv4 tarama, ICMP Echo yanıtı olmasa bile ARP yanıtı veren cihazları seçili arayüz ve hedef listesiyle eşleştirir. Ham ARP frame veya CAP_NET_RAW gerekmez.
- Gerçek ağ doğrulama kılavuzu bu davranışa göre yenilendi.
- Kod commit'leri: `b90202e488afb7dbee28e1291e526e8618d8cc33`, `3c286291d1320191230a5a385f61d84c3278f5f2`, `2b662f7a22bf54722a7bbc76e4142ab57eedd9de`, `621a3f0d84b8f216e38bbbd3c3c1c9e6ce04b0bb`, `e7ec2c16d206d378a972daa642f2faea317be09a`, `2a76f37b8868d2228a6dc53f287c7abf62a16118`, `5933ab4d2cf0fa3fe0d103c72ca5019ea2c5a10e`, `7f9b09b88996c43c71b2980ac4733d61fa72f108`.
- Tam CI başarılı: https://github.com/Praxis1071/netfather/actions/runs/48507946666 — Python 3.12/3.13/3.14 her birinde 135 passed, 4 skipped; sistem Python, GTK4 ve GNOME 51 Flatpak build/sandbox smoke testleri başarılı.
- Sınır: CI gerçek ev ağını taramaz. CachyOS/Arch Ethernet ve Wi-Fi üzerinde gerçek cihaz doğrulaması hâlâ yapılmalıdır.

### Canlı izleme envanteri ve kullanıcı deneyimi düzeltmesi — 2026-12-10

- Canlı izleme yalnızca aktif taramayla doğrulanan cihazları gösterir; başlangıç neighbor-cache kayıtları ve tarama dışı event'ler yeni cihaz ekleyemez.
- Aktif sweep'te eşleşen NUD_REACHABLE ARP komşuları ve doğrulanmış ICMP Echo yanıtları görünür envantere girer. Cihaz ayrıntılarında keşif yöntemi gösterilir.
- Canlı haritaya pencere tam ekranı, üst uygulama çubuğunu ve ikincil alanları gizleyen harita-odaklı düzen, tam ekrandan çıkış ve Escape desteği eklendi.
- Bağlantılar üzerinde hareket eden paket noktaları ve çevrimiçi cihaz pulse animasyonları eklendi; sistem animasyon tercihi korunur.
- CI gerçek LAN doğrulamasının yerine geçmez; CachyOS/Arch ve Flatpak host testleri hâlâ gereklidir.

- ARP keşfinde aktif sweep öncesi ve sonrası reachable neighbor kümesi karşılaştırılır. Önceden kernel cache'inde reachable olan cihazlar, bu tarama tarafından yeni doğrulanmış gibi gösterilmez; sweep sırasında yeni reachable hale gelen hedefler ARP keşfi olarak eklenir.
