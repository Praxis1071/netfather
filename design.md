# NetFather — Visual & Interaction Design

Bu belge NetFather'ın tek ürün amacı için görsel standardıdır: **yerel ağ cihazlarını sade, anlaşılır ve canlı biçimde izlemek.**

## 1. Ürün deneyimi

Akış: uygulama açılır → kullanıcı **Canlı İzle** düğmesine basar → yerel ağ gözlemi başlar ve canlı harita açılır → cihaz seçilerek salt-okunur ayrıntı görüntülenir → izleme durdurulabilir.

Kenar çubuğu, çok sayfalı gezinme, ayarlar merkezi, profil/kural ekranları, dashboard kartları ve yönetim eylemleri yoktur.

## 2. Görsel yön
- GTK4 + Libadwaita; yerel Linux masaüstü davranışları.
- Sade, ferah ve yüksek okunabilirlik; sistem açık/koyu temasına uyum.
- Harita ana odak; sayaçlar ve durum bilgisi ikincil.
- Renk tek başına anlam taşımaz; ikon ve metin de kullanılır.
- Bilinmeyen cihaz bilgileri açıkça “Bilinmiyor” olarak gösterilir.
- Gereksiz kart, grafik, tablo ve dekoratif veri akışı yoktur.

## 3. Açılış ekranı
- NetFather adı ve uygulama simgesi.
- Tek cümlelik açıklama.
- Bağlantı durumu ve mümkünse yerel arayüz/IP.
- Büyük, ortalanmış **Canlı İzle** eylemi.
- Otomatik izleme başlatılmaz.

## 4. Canlı ağ haritası
### Merkez
Varsayılan gateway/router haritanın merkezindedir. Düğüm belirgin ama sade olmalı. Çok hafif ışık halesi ve yavaş nefes alan bir halka izleme etkinliğini ifade edebilir.

### Cihazlar
- Cihazlar router çevresinde eşit açılımlı halkalara yerleşir.
- Düğümde kısa hostname/cihaz etiketi, IP ve durum göstergesi bulunur.
- MAC ve diğer teknik ayrıntılar yalnızca cihaz detayında görünür.
- Cihaz sayısı arttıkça yeni halkalar açılır; düğümler çakışmaz.
- Pencere yeniden boyutlandırıldığında yerleşim tekrar hesaplanır.
- Bağlantı çizgileri aynı yerel ağ/gateway çevresinde gözlemlenmeyi temsil eder; fiziksel kablo veya doğrulanmış L2 topolojisi iddiası taşımaz.

### Durumlar
- Çevrimiçi: güncel pozitif gözlem.
- Çevrimdışı: grace period sonrası doğrulanmış yokluk.
- Belirsiz: gözlem verisi yetersiz veya çelişkili.
- Her durum renk, sembol ve metinle anlatılır. Durum geçişlerinde kısa, yumuşak vurgular kullanılır.

### Cihaz ayrıntısı
Bir düğüm seçilince sade bir popover/yan panel açılır: IP, MAC (varsa), hostname, IPv4/IPv6, üretici (kanıt varsa), ağ arayüzü, durum ve son görülme.

Cihaz üzerinde değişiklik, yeniden adlandırma, engelleme veya yönetim işlemi bulunmaz.

## 5. Animasyon standardı
- Gateway halo: düşük kontrastlı, yavaş opacity/scale döngüsü; yalnız izleme aktifken.
- Yeni cihaz: kısa fade + küçük scale-in.
- Durum değişimi: ilgili düğümde kısa renk/halo geçişi.
- Bağlantı çizgisi: yalnız yeni gözlemde kısa fade-in; sürekli akan parçacık yok.
- Cihazların konumu veri değişmedikçe sabit kalır; her yenilemede zıplama olmaz.
- Aynı snapshot tekrar geldiğinde gereksiz animasyon tetiklenmez.
- Animasyonlar GTK ana thread'ini veya discovery worker'ını bloke etmez.
- Sürekli CPU kullanan frame loop yerine GTK frame clock / CSS transition / kısa süreli tick kullanılır.
- Sistem azaltılmış hareket tercihi izlenir; tercih açıksa animasyonlar kapatılır veya sadeleştirilir.

## 6. Erişilebilirlik ve responsive davranış
- Harita ile eşdeğer cihaz listesi sunulur.
- Cihazlar klavye ile seçilebilir; durumlar erişilebilir isimlerle duyurulur.
- Dar pencerede harita kırpılmaz; detay paneli uygun overlay düzene geçebilir.
- En küçük desteklenen pencere boyutunda Canlı İzle ve durdur eylemleri görünür kalır.

## 7. Kesinlikle tasarlanmayacaklar
- Dashboard ve çoklu workspace navigasyonu
- Profil, grup, kural, zamanlama ve policy ekranları
- Firewall, cihaz engelleme veya erişim değiştirme
- Port/servis/OS taraması
- Trafik içeriği, ziyaret edilen site veya paket yakalama
- Bandwidth grafikleri ve karmaşık telemetri
- Karmaşık ayarlar ve yönetim panelleri