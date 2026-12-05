# NetFather Architecture

NetFather, Linux masaüstünde Flatpak olarak dağıtılması hedeflenen GTK4/Libadwaita canlı yerel ağ izleme uygulamasıdır.

## Ürün sınırı
Tek iş: kullanıcının bağlı olduğu yerel ağda gözlemlenebilen cihazları keşfetmek ve çevrimiçi/çevrimdışı/belirsiz durumlarını göstermek.

Uygulama firewall, enforcement, profil, kural, zamanlama, parental control, port taraması, servis envanteri veya trafik analizi yapmaz.

## Hedef mimari
```text
GTK4 / Libadwaita
       |
       v
Application State + Live Monitoring Controller
       |
       +---- Initial local neighbor snapshot
       +---- rtnetlink neighbor notifications
       +---- Active network/interface changes
       +---- Bounded reconciliation timer
       |
       v
Device Presence + Identity
       |
       v
Minimal local device store
```

## Katmanlar
- **gui/**: açılış ekranı, radyal canlı harita, cihaz ayrıntısı ve erişilebilir ikincil liste.
- **network/**: yerel arayüz/gateway tespiti, neighbor snapshot/event kaynağı, discovery ve presence.
- **core/**: yapılandırma, yerel veri yolu, log ve uygulama yaşam döngüsü.
- **models/**: yalnızca canlı izleme için gerekli minimum yerel cihaz kayıtları (kalıcılık gereksinimi doğrulanırsa).

Eski `firewall/`, `scheduler/`, policy/profile/rule manager ve bunlara bağlı veri modelleri hedef mimarinin parçası değildir; bağımlılıkları temizlenip testleri taşındıktan sonra kaldırılacaktır.

## Flatpak sınırı
- GNOME Platform/SDK üzerinde GTK4 + Libadwaita.
- Yalnızca gerekli display socket'leri, IPC ve ağ paylaşımı.
- Host filesystem erişimi, host command araması, root, pkexec ve geniş system-bus izinleri yok.
- Ağ gözlemi sandbox içinde kullanılabilir rtnetlink/neighbor verileriyle yapılmalı.
- Raw socket/ARP aktif taraması temel işlev için zorunlu olmamalı.
- Flatpak runtime içinde bulunacağı garanti olmayan `ip`, `getent`, `nmap` gibi host komutlarına bağımlılık bırakılmamalı.
- Sandbox sınırları nedeniyle erişilemeyen veri açıkça “Bilinmiyor” olarak gösterilmeli; izinleri gereksiz yere genişletmek yerine pasif çalışma tercih edilmeli.

## Durum modeli
- Çevrimiçi: yeterli güncel pozitif gözlem.
- Çevrimdışı: grace period ve doğrulama sonrası yokluk.
- Belirsiz: veri alınamadı, kaynak başarısız veya kanıt çelişkili.
- Tek bir neighbor-cache silinmesi cihazı hemen çevrimdışı yapmaz. Ağ/arayüz değişiminde önceki ağın kayıtları yeni ağın canlı cihazları gibi gösterilmez.

## İş parçacığı ve yaşam döngüsü
- Network I/O ve reconciliation GTK ana thread'inin dışında çalışır.
- GTK state güncellemeleri ana thread'e aktarılır.
- Başlatma/durdurma idempotent olmalıdır.
- İzleme durunca timer, event subscription ve worker kaynakları temizlenir.
- Pencere kapanınca veritabanı/servis kapatılmadan önce çalışan reconciliation tamamlanır.

## Veri ilkeleri
- Bilgi yerel cihazda kalır.
- IP/MAC/hostname/üretici yalnızca kaynak kanıtı varsa gösterilir.
- Bilinmeyen değerler tahmin edilmez.
- Trafik payload'ı, ziyaret edilen siteler veya paket içerikleri tutulmaz.
- Kalıcı veri yalnız ürün için gerekli asgari cihaz bilgisiyle sınırlandırılır.

## Temizlik sırası
1. Canlı izleme runtime import zincirini sabitle.
2. Flatpak uyumsuz host command/raw socket varsayımlarını kaldır.
3. Eski GUI workspace'lerini ve bunlara ait state/config alanlarını kaldır.
4. Firewall, policy, profile, rule, scheduler ve bandwidth modüllerini bağımlılık sırasıyla kaldır.
5. Gereksiz SQL tablolarını ve migration'ları kaldır; mevcut kullanıcı verisini bozma.
6. Bağımlılıkları, testleri, dokümantasyonu ve paket metadata'sını yeni mimariye göre daralt.