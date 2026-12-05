# NetFather — Yeni Ürün Yol Haritası

> **Yeni ürün tanımı:** NetFather, Linux masaüstünde yerel ağdaki cihazları keşfeden ve çevrimiçi/çevrimdışı durumlarını canlı gösteren, sade ve yalnızca izleme amaçlı bir ağ tarayıcısıdır.
>
> **Bu belge tek ürün yol haritasıdır.** Eski ağ yönetimi, ebeveyn kontrolü ve trafik denetimi hedefleri iptal edilmiştir.

**Durum:** Yeni kapsam kabul edildi — uygulama ve mimari dönüşümü henüz tamamlanmadı  
**Platform:** Linux  
**Arayüz:** GTK4 + Libadwaita  
**Çalışma modeli:** Kullanıcının başlattığı canlı izleme oturumu  
**Temel ilke:** Önce basitlik, doğruluk ve kararlılık

---

## 1. Ürünün amacı

NetFather açıldığında kullanıcıyı karmaşık bir kontrol paneli, ayar sayfaları veya teknik seçenekler karşılamamalıdır.

Kullanıcı tek bir ana ekran görür:

- NetFather adı ve kısa açıklama
- Ağ bağlantısı hakkında kısa ve anlaşılır bilgi
- Ortada belirgin bir **Canlı İzle** düğmesi

Kullanıcı **Canlı İzle** düğmesine bastığında uygulama yerel ağı keşfetmeye başlar. İlk keşif tamamlandığında canlı izleme ekranı açılır ve cihazların durumu sürekli güncellenir.

NetFather'ın tek işi şudur:

**Yerel ağı keşfet → cihazları listele → çevrimiçi/çevrimdışı durumlarını canlı takip et.**

Uygulama ağ üzerinde herhangi bir değişiklik yapmaz. Cihazları engellemez, bağlantılarını yönetmez, trafiklerini değiştirmez. Kullanıcıya yalnızca gözlem ve anlaşılır durum bilgisi sunar.

## 2. Kesin kapsam

### Üründe bulunacaklar

- Basit açılış ekranı ve tek ana eylem: **Canlı İzle**
- Etkin yerel ağ arayüzünün otomatik belirlenmesi
- Kullanıcının bağlı olduğu yerel ağın keşfi
- IPv4 ve mümkün olduğu ölçüde IPv6 cihaz keşfi
- Cihazların çevrimiçi/çevrimdışı/belirsiz durumları
- Yeni görülen cihazların canlı listeye eklenmesi
- Ağdan ayrılan cihazların durumunun güncellenmesi
- Cihazın IP adresi, bilinen adı/hostname bilgisi ve son görülme zamanı
- Basit toplam cihaz / çevrimiçi / çevrimdışı sayaçları
- İzlemeyi başlatma ve durdurma
- Açık ve anlaşılır tarama, bağlantı ve hata durumları
- GTK ana iş parçacığını kilitlemeyen arka plan izleme
- Yalnızca gerekli asgari yerel cihaz bilgisinin saklanması

### Üründe kesinlikle bulunmayacaklar

Aşağıdaki özellikler yeni ürün hedefinin dışındadır. Yeni sürümde bunlara yönelik ekran, menü, servis, ayar veya kullanıcı akışı bulunmamalıdır:

- Ebeveyn kontrolü ve internet erişim yönetimi
- Firewall, nftables ve trafik engelleme
- Cihaz engelleme, izin verme veya bağlantı kesme
- Profiller, gruplar, kurallar ve zamanlama
- Bant genişliği sınırlama, trafik şekillendirme ve trafik muhasebesi
- Paket içeriği yakalama veya bağlantı içeriği inceleme
- Port taraması, servis sürümü tespiti ve işletim sistemi parmak izi
- Nmap tabanlı derin envanter
- Ağ geçidi/inline enforcement ve yönlendirici yönetimi
- Karmaşık ağ topolojisi editörü veya yönetim paneli
- Gelişmiş olay/audit geçmişi ve politika raporları
- Kullanıcı/cihaz yönetim formları, manuel profil atama
- Canlı izleme amacıyla gerekmeyen gelişmiş ayar sayfaları
- CLI/TUI veya başka platformlar için ayrı ürün akışları

Bir özellik yalnızca teknik olarak yapılabildiği için ürüne eklenmeyecektir. Kullanıcının cihazların canlı durumunu görmesine doğrudan katkı sağlamıyorsa kapsam dışıdır.

---

## 3. Kullanıcı deneyimi ve ekran tasarımı

### 3.1 Açılış ekranı

Açılış ekranı uygulamanın ana ve varsayılan ekranıdır.

İçerik:

1. NetFather simgesi ve adı
2. Kısa açıklama: yerel ağdaki cihazları canlı takip et
3. Bağlantı durumu: bağlı ağ / uygun ağ bulunamadı
4. Büyük, belirgin **Canlı İzle** düğmesi

Kurallar:

- Kenar çubuğu ve çok sayfalı gezinme olmayacak.
- Kullanıcıya ilk açılışta tarama modu, IP aralığı, port veya teknik parametre sorulmayacak.
- Ağ arayüzü ve yerel ağ aralığı mümkün olduğunca otomatik seçilecek.
- İzleme kendiliğinden başlamayacak; kullanıcı **Canlı İzle** ile başlatacak.
- Ağ bağlantısı yoksa sebep sade bir dille açıklanacak.

### 3.2 Canlı izleme ekranı

Canlı izleme başladıktan sonra tek bir ana ekran gösterilecek.

Üst bölüm:

- **Canlı İzleme** başlığı
- İzlemenin çalıştığını belirten metin ve sade durum göstergesi
- Son güncelleme zamanı
- İzlemeyi durdur eylemi

Özet:

- Toplam cihaz
- Çevrimiçi cihaz
- Çevrimdışı cihaz

Canlı ağ haritası:

- Merkezde varsayılan ağ geçidi/router
- Router çevresinde radyal yerleşimli cihaz düğümleri
- Her cihaz için isim/hostname, IP ve açık durum göstergesi
- Cihaza tıklanınca salt-okunur ayrıntı paneli
- Harita ile eşdeğer erişilebilir cihaz listesi

Liste davranışı:

- Yeni cihaz bulunduğunda listeye otomatik eklenir.
- Cihaz çevrimdışı olduğunda satırın durumu güncellenir; cihaz listeden aniden kaybolmaz.
- Tekrar görülen cihaz çevrimiçi durumuna döner.
- Liste değişiklikleri gözü yormayan kısa geçişlerle gösterilir.
- Cihaz adı bilinmiyorsa anlaşılır bir varsayılan ad kullanılır.
- MAC adresi ve teknik kanıtlar ana listede ön plana çıkarılmaz; gerekiyorsa yalnızca ikincil cihaz ayrıntısında gösterilir.
- İlk sürümde gelişmiş grafikler, trafik istatistikleri ve karmaşık detay panelleri bulunmaz.

Basit filtreler:

- Tümü
- Çevrimiçi
- Çevrimdışı

Arama yalnızca cihaz listesinde hızlıca cihaz bulmayı kolaylaştırıyorsa eklenir. Ayrı bir gelişmiş filtre sistemi yapılmaz.

#### Canlı ağ haritası — görsel ana odak

Canlı izleme ekranı klasik tablo veya yönetim paneli yerine etkileşimli, radyal bir ağ haritası kullanır.

- Yerel ağın varsayılan ağ geçidi/router'ı haritanın tam merkezinde, güneş gibi belirgin ama sade bir düğüm olarak gösterilir.
- Yerel ağda keşfedilen cihazlar router'ın çevresine radyal biçimde yerleştirilir; her cihaz router'a ince bir bağlantı çizgisiyle bağlanır.
- Harita yalnızca keşif kanıtının desteklediği ilişkiyi gösterir: istemcilerin router'a bağlı olduğu varsayımsal bir L2 kablolama/topoloji iddiası yapılmaz. Çizgiler görsel olarak "aynı yerel ağ/gateway çevresinde gözlemlenen cihaz" ilişkisini ifade eder.
- Cihaz düğümleri çevrimiçi, çevrimdışı ve belirsiz durumlarını yalnızca renkle değil, ikon/işaret ve metinle de belirtir.
- Cihaz adı/hostname ve IP, düğümün yanında kısa ve okunaklı biçimde görünür. MAC adresi haritayı kalabalıklaştırmaz; cihaz detayında gösterilir.
- Bir cihaza tıklanınca sade bir detay paneli veya yan çekmece açılır. IP, MAC (varsa), hostname, IPv4/IPv6 adresleri, üretici (kanıt varsa), arayüz, durum, son görülme ve bilginin kaynağı gösterilir. Bilinmeyen alanlar açıkça "Bilinmiyor" olarak sunulur.
- Router düğümüne tıklanırsa varsayılan ağ geçidi, yerel arayüz ve yerel IP gibi yerel bağlantı bilgileri gösterilir; router'ın model/üretici bilgisi tahmin edilmez.
- Düğüm konumları deterministik ve çakışma önleyici olmalı; cihaz sayısı arttığında düğümler eşit açısal aralıklarla dış halkalara taşınmalıdır.
- Pencere boyutu değiştiğinde harita yeniden ölçeklenmeli; küçük pencerelerde yatay taşma oluşturmamalıdır.
- Harita arka planı sade olmalı; düşük kontrastlı halkalar/ızgara, ince bağlantılar ve ölçülü durum vurguları kullanılmalıdır. Aşırı neon, sürekli animasyon ve dekoratif veri akışı kullanılmaz.
- Hareket yalnızca gerçek durum değişimini nazikçe vurgulamak için kullanılır; azaltılmış hareket tercihine saygı gösterilir.
- Harita erişilebilirlik için eşdeğer cihaz listesi/klavye ile gezinme sunmalıdır. Harita tek başına bilgiye erişim yolu olmamalıdır.
- Harita ile cihaz detayları salt-okunurdur. Cihaz engelleme, yeniden adlandırma, ağ yönetimi veya bağlantı değiştirme eylemi bulunmaz.

### 3.3 Durum dili

Durumlar birbirinden net ayrılmalıdır:

- **Çevrimiçi:** Güncel ve yeterli pozitif ağ kanıtı var.
- **Çevrimdışı:** Belirlenen bekleme süresi boyunca yeterli pozitif kanıt alınmadı ve doğrulama bunu destekliyor.
- **Belirsiz:** Ağ verisi yetersiz, çelişkili veya geçici olarak alınamıyor.

Tek bir kayıp komşu tablosu olayı cihazı hemen çevrimdışı yapmamalıdır. Durum değişimleri debounce ve grace-period mantığıyla doğrulanmalıdır. Renk tek başına kullanılmamalı; her durum metinle de belirtilmelidir.

### 3.4 Görsel yön

- GTK4 + Libadwaita ile yerel Linux uygulaması hissi.
- Sade, modern, ferah ve kolay okunur tasarım.
- Radyal canlı ağ haritası ana görsel odak olmalı; cihaz listesi ikincil ve erişilebilir alternatif olmalı.
- Gereksiz kartlar, büyük grafikler, karmaşık navigasyon ve dekoratif efektler kullanılmamalı.
- Açık/koyu sistem teması ve erişilebilirlik desteklenmeli.
- Dar pencere boyutlarında da ana eylem ve cihaz listesi kullanılabilir kalmalı.
- Emoji yerine tutarlı sembolik ikonlar ve metin etiketleri kullanılmalı.

---

## 4. Teknik yaklaşım

### 4.1 Keşif

İlk keşif hızlı, sınırlı ve yalnızca kullanıcının bağlı olduğu yerel ağla ilgili olmalıdır.

Öncelik sırası:

1. Linux kernel neighbor table / rtnetlink verileri
2. NetworkManager üzerinden etkin bağlantı ve arayüz bilgisi
3. Gerektiğinde yalnızca yerel alt ağla sınırlı hafif ARP keşfi
4. IPv6 için neighbor discovery/NDP verileri

Kurallar:

- Etkin arayüz ve varsayılan rota otomatik belirlenir.
- Başka ağlara veya internet üzerindeki hedeflere tarama yapılmaz.
- Port taraması, servis keşfi ve OS fingerprinting yapılmaz.
- Nmap bu ürünün çalışma zamanı bağımlılığı olmayacaktır.
- Ham soket veya ek yetki gerektiren keşif kullanılamıyorsa uygulama root olarak yeniden başlatılmaya zorlanmaz; desteklenen pasif kaynaklarla devam edilir ve sınırlama anlaşılır şekilde belirtilir.
- Tarama işlemi sınırlı süreli, iptal edilebilir ve arayüzü kilitlemeyecek şekilde yürütülür.

### 4.2 Canlı durum takibi

İlk keşiften sonra sürekli tam ağ taraması yapmak yerine olay odaklı izleme kullanılmalıdır.

- Kernel neighbor değişiklikleri mümkün olduğunca gerçek zamanlı izlenir.
- NetworkManager bağlantı/arayıüz değişiklikleri takip edilir.
- Hafif periyodik doğrulama, kaçırılan olayları uzlaştırmak için kullanılır.
- Flatpak sandbox içinde host `ip`/`nmap`/`pkexec` komutlarının varlığı varsayılmamalıdır. Tercih edilen uygulama içi rtnetlink çözümü araştırılmalı ve doğrulanmalıdır.
- Raw socket/capability isteyen ARP taraması zorunlu bağımlılık olamaz; pasif gözlem çalışmaya devam etmelidir.
- Aynı cihaz için tekrarlanan olaylar birleştirilir.
- Kısa süreli Wi-Fi kopmaları ve neighbor-cache yaşlanması yanlış çevrimdışı durumuna yol açmamalıdır.
- Arayüz veya ağ değişirse eski ağın cihazları yeni ağın cihazları gibi gösterilmemelidir.
- İzleme durdurulduğunda worker, timer, subscription ve callback kaynakları temizlenmelidir.

### 4.3 Cihaz kimliği ve veri

- IP adresi tek başına kalıcı cihaz kimliği olarak kullanılmamalıdır.
- MAC adresi mevcut olduğunda yardımcı kimlik kanıtı olarak kullanılabilir; rastgele MAC kullanımı nedeniyle kesin kimlik garantisi verilmemelidir.
- Aynı cihazın DHCP nedeniyle IP değiştirmesi mümkün olduğunca doğru ele alınmalıdır.
- Hostname veya üretici bilgisi yalnızca güvenilir kaynaklardan alınabiliyorsa gösterilmelidir; bilinmeyen veri uydurulmamalıdır.
- Veriler yerel cihazda tutulmalıdır; bulut hesabı veya uzaktaki bir servise gönderim yapılmamalıdır.
- Yalnızca canlı izleme ve temel cihaz devamlılığı için gerekli asgari bilgiler saklanmalıdır.
- Paket içerikleri, ziyaret edilen siteler ve kullanıcı trafiği kaydedilmemelidir.

### 4.4 Mimari hedef

Yeni mimari gereksiz katmanlardan arındırılmalıdır:

```
GTK4 / Libadwaita
       │
       ▼
Application State
       │
       ▼
Live Monitoring Controller
       │
       ├── Initial Local Discovery
       ├── Neighbor Event Monitor
       ├── NetworkManager Signals
       └── Periodic Reconciliation
       │
       ▼
Device Presence State
       │
       ▼
Minimal Local Device Store (only if needed)
```

- UI yalnızca izleme durumunu ve cihaz snapshot'larını sunar.
- Ağ izleme motoru GTK widget'larına doğrudan bağımlı olmaz.
- Ağ olayları arka plan iş parçacığında alınır; UI güncellemeleri GTK ana iş parçacığına güvenli aktarılır.
- Uygulama root olarak çalıştırılmaz.
- Firewall veya privileged enforcement servisi bulunmaz.
- Mevcut koddan yeniden kullanılabilen keşif ve presence bileşenleri korunur; gereksiz yönetim/politika katmanları kontrollü biçimde kaldırılır.

---

## 5. Uygulama yol haritası

### Aşama 0 — Kapsamı sabitle ve mevcut kodu denetle

- [x] Bu belgede tanımlanan izleme-odaklı ürün kapsamını tek geçerli hedef kabul et.
- [x] Mevcut GUI, servis, manager, discovery, presence, database ve test bağımlılık haritasını çıkar (`docs/DEPENDENCY-AUDIT.md`).
- [x] Canlı keşif ve presence için gerçekten gerekli modülleri belirle (`docs/DEPENDENCY-AUDIT.md`).
- [x] Profil, kural, firewall, policy, scheduler, bandwidth ve parental-control bağımlılıklarını belirle (`docs/DEPENDENCY-AUDIT.md`).
- [x] Her gereksiz modül için kaldırma sırasını ve etkilediği testleri çıkar (`docs/DEPENDENCY-AUDIT.md`).
- [x] Mevcut cihaz keşif/presence davranışının korunması gereken parçalarını işaretle (`docs/DEPENDENCY-AUDIT.md`).
- [ ] Kod silmeden önce ilgili dosyaların yedeğini al.
- [x] README, dokümantasyon ve paket metadata'sında eski ürün tanımlarını tespit et.
- [x] Flatpak uyumluluk denetimi yap ve engelleri `docs/FLATPAK-READINESS.md` içinde kaydet.
- [ ] Flatpak manifest, desktop entry, AppStream metainfo ve uygulama simgesi oluştur.
- [ ] Flatpak runtime içinde GTK/PyGObject ve Python bağımlılıklarını tekrarlanabilir biçimde paketle.
- [ ] Minimum sandbox izinlerini belirle; `--share=network` dışında geniş host erişimi verme.
- [ ] `ip`/`nmap`/`pkexec`/raw socket varsayımlarını koddan kaldır veya desteklenmeyen isteğe bağlı yollar olarak ayır.
- [ ] Flatpak içinden rtnetlink/neighbor event erişimini gerçek sandbox testinde doğrula.

**Çıkış ölçütü:** Yeni ürünün çalışması için gereken en küçük modül kümesi ve güvenli sadeleştirme sırası belgelenmiş olmalı.

### Aşama 1 — Canlı izleme motoru

- [ ] Otomatik etkin arayüz ve yerel ağ belirleme.
- [ ] İlk yerel ağ keşfi.
- [ ] IPv4 neighbor/ARP tabanlı keşif.
- [ ] Desteklenebilen IPv6/NDP keşfi.
- [ ] Kernel neighbor olaylarını izleme.
- [ ] NetworkManager bağlantı değişikliklerini izleme.
- [ ] Çevrimiçi/çevrimdışı/belirsiz durum modeli.
- [ ] Debounce ve offline grace-period.
- [ ] Periyodik hafif reconciliation.
- [ ] Yeni cihaz ve IP değişikliği takibi.
- [ ] Ağ/arayüz değişiminde izlemeyi güvenli yenileme.
- [ ] İptal, hata ve temiz kapanış davranışı.
- [ ] GTK'dan bağımsız, test edilebilir monitoring controller.

**Çıkış ölçütü:** Motor, gerçek yerel ağda cihazları bulmalı; cihazların katılma/ayrılma durumunu makul gecikmeyle ve yanlış durum değişimlerini sınırlayarak güncellemelidir.

### Aşama 2 — Yeni sade GTK arayüzü

- [ ] Açılış ekranını tek eylemli hale getir.
- [ ] Ortada belirgin **Canlı İzle** düğmesi göster.
- [ ] Oturum başlatma ve ilk keşif ilerleme durumunu ekle.
- [ ] Canlı izleme ekranını oluştur; ana görsel odak radyal ağ haritası olsun.
- [ ] Router/gateway merkez düğümünü ve çevresindeki cihaz düğümlerini göster.
- [ ] Radyal yerleşimi deterministik, çakışmasız ve pencereye duyarlı yap.
- [ ] Toplam/çevrimiçi/çevrimdışı sayaçlarını haritanın üstünde sade göster.
- [ ] Haritaya ek olarak erişilebilir cihaz listesi/klavye gezinmesi sağla.
- [ ] Cihaz düğümüne tıklanınca salt-okunur sade detay paneli aç.
- [ ] IP, MAC (varsa), hostname, adres ailesi, üretici kanıtı, arayüz, durum ve son görülmeyi göster.
- [ ] Bilinmeyen verileri tahmin etme; açıkça bilinmiyor olarak göster.
- [ ] Yeni cihaz/çevrimdışı/yeniden çevrimiçi güncellemelerini listeye yansıt.
- [ ] Gerçek durum değişiminde kısa, yumuşak ve performanslı animasyon uygula.
- [ ] Gateway merkezinde düşük yoğunluklu canlılık vurgusu; cihaz düğümlerinde durum geçiş animasyonu uygula.
- [ ] Azaltılmış hareket tercihinde animasyonları devre dışı bırak veya sadeleştir.
- [ ] Animasyonların düşük cihaz yüküyle çalıştığını doğrula.
- [ ] Tümü/Çevrimiçi/Çevrimdışı filtrelerini ekle.
- [ ] İzlemeyi durdur eylemini ekle.
- [ ] Ağ yok, keşif başarısız, izin yok ve veri yok durumlarını tasarla.
- [ ] Klavye, erişilebilirlik, açık/koyu tema ve dar pencere kontrollerini tamamla.
- [ ] Eski çok sayfalı yönetim navigasyonunu kaldır.

**Çıkış ölçütü:** Uygulama açıldığında kullanıcı ne yapacağını düşünmeden **Canlı İzle** düğmesine basabilmeli; ardından cihazların canlı durumunu tek ekranda anlayabilmelidir.

### Aşama 3 — Eski özellikleri kaldır ve mimariyi sadeleştir

- [ ] Profil ve grup yönetimini kaldır.
- [ ] Kural ve zamanlama sistemini kaldır.
- [ ] Policy engine ve policy service katmanlarını kaldır.
- [ ] Firewall/nftables enforcement kodunu ürün çalışma yolundan çıkar.
- [ ] Bandwidth/tc yönetimini kaldır.
- [ ] Ebeveyn kontrolü ve erişim yönetimi akışlarını kaldır.
- [ ] Nmap, port/servis taraması ve derin envanter özelliklerini kaldır.
- [ ] Gereksiz topology, dashboard, events, monitoring-metrics ve settings ekranlarını kaldır veya tek canlı izleme akışına indir.
- [ ] Artık kullanılmayan veri modellerini, tabloları, bağımlılıkları ve testleri temizle.
- [ ] Gereksiz Python paketlerini ve sistem bağımlılıklarını kaldır.
- [ ] README, kurulum belgeleri, mimari belgeler ve çevirileri yeni ürünle eşleştir.
- [ ] Kullanıcı verisini bozabilecek veritabanı değişikliklerini güvenli migration ile yap.

**Önemli:** Bu aşamada dosyalar yalnızca bağımlılık analizi ve test güncellemesi sonrasında kaldırılmalıdır. Canlı keşif/presence için gerekli kod, sırf eski modüllerle aynı pakette bulunduğu için silinmemelidir.

**Çıkış ölçütü:** Uygulamada yalnızca canlı ağ izleme akışını destekleyen kod, bağımlılık, ekran ve dokümantasyon kalmalıdır.

### Aşama 4 — Kararlılık ve doğrulama

- [ ] Farklı Linux ağ arayüzlerinde test et.
- [ ] Ethernet ve Wi-Fi geçişlerini test et.
- [ ] DHCP ile IP değişimini test et.
- [ ] Cihazın uyku/uyanma ve Wi-Fi roaming davranışlarını test et.
- [ ] Neighbor-cache aging ve geçici paket kaybını test et.
- [ ] IPv4 ve desteklenen IPv6 senaryolarını test et.
- [ ] Ağ bağlantısının kesilmesi ve geri gelmesini test et.
- [ ] Çok sayıda cihazda CPU/RAM kullanımını ölç.
- [ ] Uzun süreli izleme ve temiz kapatma testlerini yap.
- [ ] UI donması, stale callback ve worker sızıntısı olmadığını doğrula.
- [ ] Yanlış çevrimdışı/çevrimiçi geçişlerini azalt.
- [ ] Test suite ve CI'ı yeni ürün kapsamına göre güncelle.
- [ ] CachyOS/Arch üzerinde gerçek masaüstü testi yap.

**Çıkış ölçütü:** Canlı izleme uzun süre açık kalabilmeli, ağ değişikliklerini doğru ele almalı ve kaynak tüketimi düşük olmalıdır.

### Aşama 5 — Flatpak sürümleme ve dağıtım

- [ ] Uygulama adını/açıklamasını ve sürüm metadata'sını yeni amaca göre düzenle.
- [ ] Kurulum bağımlılıklarını yalnızca gerekli paketlere indir.
- [ ] Flatpak manifestini ve GNOME runtime hedefini sabitle.
- [ ] Flatpak/dağıtım paketlerinin izinlerini en aza indir.
- [ ] Flatpak sandbox içinde Wi-Fi/Ethernet, IPv4/IPv6 ve ağ değişimi senaryolarını doğrula.
- [ ] Flatpak build, install, run ve uninstall akışını CI'da doğrula.
- [ ] Temiz kurulum ve kaldırma testlerini yap.
- [ ] Kullanıcı dokümantasyonunu tek akışa göre yaz.
- [ ] Son GUI ve gerçek ağ testi onaylanmadan sürüm yayımlama.

---

## 6. Test ve kalite ilkeleri

Her değişiklikte:

1. Önce mevcut kod ve bağımlılıkları incele.
2. Yalnızca yeni ürün kapsamına katkı sağlayan değişiklik yap.
3. Her dosyayı değiştirmeden önce güncel halinin yedeğini al.
4. Küçük, geri alınabilir ve anlamlı commitler oluştur.
5. Birim testlerini ve ilgili entegrasyon testlerini çalıştır.
6. UI değişikliklerini gerçek GTK ortamında doğrula.
7. Ağ izleme davranışını gerçek Linux ağ olaylarıyla test et.
8. CI sonucunu kontrol etmeden işi tamamlandı sayma.

### Zorunlu kalite ölçütleri

- Uygulama normal kullanıcı yetkileriyle çalışmalı.
- Tarama yalnızca kullanıcının bağlı olduğu yerel ağla sınırlı olmalı.
- Ağ trafiğinin içeriği yakalanmamalı.
- Port taraması ve enforcement bulunmamalı.
- Tek bir geçici neighbor olayı cihazı hemen çevrimdışı yapmamalı.
- Ağ arayüzü değişince eski ağın cihazları yanlışlıkla aktif gösterilmemeli.
- İzleme durdurulunca tüm arka plan kaynakları temizlenmeli.
- GUI hiçbir zaman ağ taraması nedeniyle donmamalı.
- Bilinmeyen cihaz bilgileri tahmin edilerek gerçekmiş gibi gösterilmemeli.

---

## 7. Bu yol haritasında yapılmayacak işler

Aşağıdaki başlıklar eski ürün vizyonundan kalmıştır ve yeni geliştirme planında **iptal edilmiştir**:

- Enforcement / nftables / firewall
- D-Bus üzerinden ayrıcalıklı ağ yönetimi
- Profiles / Rules / Schedules / Policy
- Parental control
- Bandwidth control / tc
- Deep scan / Nmap / port and service inventory
- Traffic accounting / packet capture
- Complex topology visualization
- Advanced event audit system
- Çok sayfalı control-center navigasyonu

Bu özellikler gelecekte yeniden eklenmeyecek varsayımıyla mimari sadeleştirilmelidir. Yeni bir kapsam değişikliği yalnızca kullanıcının açık kararıyla yapılabilir.

---

## 8. İlerleme kaydı

- **2026-12-05:** Ürün kapsamı canlı yerel ağ izleme ile sınırlandırıldı. Eski ağ yönetimi ve ebeveyn kontrolü vizyonu iptal edildi. Bu belge yeni tek yol haritası olarak kabul edildi.
- **2026-12-05:** Ürün tanımı Flatpak dağıtımı hedefiyle yeniden netleştirildi. README eski ağ yönetimi/ebeveyn kontrolü iddialarından arındırıldı. Flatpak sandbox uyumluluğu ve animasyon kalitesi zorunlu ürün gereksinimi oldu.
- **Şu anki durum:** Tek eylemli açılış akışı ve gateway merkezli radyal harita başlangıcı mevcut. Son ilgili CI çalışması başarılı; Flatpak paketleme, gerçek sandbox keşfi, kod sadeleştirmesi ve gerçek masaüstü görsel testi henüz tamamlanmadı.
- **Son ilerleme (2026-12-05):** `docs/DEPENDENCY-AUDIT.md` oluşturuldu. Aktif GUI → live-presence → discovery/presence → SQLAlchemy/DeviceManager zinciri, host komutu/raw-socket/NetworkManager bağımlılıkları, eski yönetim modülleri, test/CI bağlantıları ve güvenli kaldırma sırası belgelendi. Henüz runtime kodu silinmedi.
- **Son ilerleme (2026-12-05):** `network/rtnetlink.py` eklendi: netlink mesaj/attribute doğrulaması, link adı/durumu, IPv4/IPv6 adresi, varsayılan rota ve MAC bulunmayan komşu kayıtları için salt-parser katmanı hazırlandı. `tests/test_rtnetlink.py` ile parser testleri eklendi. GitHub Actions CI çalışıyor; sonuç alınmadan bu aşama doğrulanmış sayılmayacak.
- **Dokümantasyon/dağıtım temizliği (2026-12-05):** README, mimari, Flatpak readiness, güvenlik/gizlilik, GUI tercihleri, katkı planı, changelog ve release rehberi yeni salt-okunur canlı izleme ürünüyle eşleştirildi. Eski ürünün cross-platform PyInstaller release workflow'u ve arşiv paketleyicisi kaldırıldı; geliştirme bağımlılıklarından PyInstaller çıkarıldı. Eski runtime paketleri/Scapy/SQLAlchemy henüz kaldırılmadı; aktif import zinciri yeni motorla değiştirilmeden silinmeyecek.
- **İlk sonraki iş:** CI sonucunu değerlendir; ardından gerçek NETLINK_ROUTE socket dump/event istemcisini ekle ve parser'ı gerçek kernel mesajlarıyla doğrula. Sonrasında `network/interface.py` ve neighbor snapshot/event kaynaklarını kademeli değiştir. Eski modüller, yeni canlı izleme yolu testlerle doğrulanmadan kaldırılmayacak.
