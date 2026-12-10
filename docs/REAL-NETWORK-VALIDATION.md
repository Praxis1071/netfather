# Gerçek ağ doğrulama kılavuzu

Bu kılavuz NetFather'ı gerçek bir CachyOS/Arch Linux yerel ağında doğrulamak içindir. CI ve sahte soket testleri, evindeki telefonun, bilgisayarın veya IoT cihazının ARP yanıtı vereceğini kanıtlamaz.

## Güvenlik ve kapsam

- NetFather'ı normal masaüstü kullanıcısıyla çalıştır; sudo, pkexec veya capability verme.
- Yalnızca sahibi olduğun veya izleme iznin bulunan yerel ağı test et.
- Port taraması, paket yakalama, firewall değişikliği veya uzak ağ taraması yapma.
- Tek bir yanıt alamamak cihazın çevrimdışı olduğunu kanıtlamaz.
- Paylaşacağın çıktılarda gerçek IP ve MAC adreslerini maskele.

## 1. Ağ bilgilerini kaydet

```bash
ip -br link
ip -4 address
ip -4 route show default
ip neigh
cat /proc/sys/net/ipv4/ping_group_range
```

Ethernet veya Wi-Fi arayüzünün adını, IPv4 adres/prefix bilgisini ve ağ geçidini not et. Ham çıktıyı herkese açık paylaşma.

## 2. Gerçek aktif tarama

Depo kök dizininden çalıştır:

```bash
python3 netfather.py
```

1. Canlı İzle'yi başlat ve ilk tarama turunun tamamlanmasını bekle.
2. NetFather, seçili arayüzün doğrudan bağlı IPv4 alt ağındaki hedef adresleri sırayla yoklar.
3. Her hedefe gönderilen ICMP datagramı Linux çekirdeğinde ARP çözümlemesini tetikler.
4. ARP yanıtı veren cihazlar, ICMP Echo yanıtı vermeseler bile MAC/IP bilgileriyle bulunabilmelidir.
5. Bulunan cihazları router'ın bağlı istemci listesi ve tanıdığın cihazlarla karşılaştır.
6. İzlemeyi durdurup yeniden başlat; eski ağ bağlamından kalan sonuçların taşınmadığını doğrula.

## 3. Cihaz davranış testleri

| Senaryo | Beklenen davranış |
|---|---|
| Cihaz ICMP Echo ve ARP yanıtı veriyor | Aktif taramada IP/MAC ile bulunur |
| Cihaz ICMP Echo'yu engelliyor ama ARP yanıtı veriyor | Echo yanıtı olmasa da ARP üzerinden bulunur |
| Cihaz ARP'yi de engelliyor veya AP istemci izolasyonu kullanıyor | Keşfedilemeyebilir; otomatik çevrimdışı sayılmaz |
| Cihaz uykuya geçiyor veya kapanıyor | Tek timeout çevrimdışı kararı üretmez |
| Cihaz yeniden bağlanıyor | Yeni ARP kanıtıyla tekrar görünür |
| DHCP adresi değişiyor | Eski ağ bağlamının sonuçları yeni ağa karışmaz |
| Wi-Fi/Ethernet arayüzü değişiyor | Tarama yeni aktif arayüzü izler |

## 4. Flatpak doğrulaması

Flatpak manifestiyle kurup normal kullanıcı olarak çalıştır. 2. ve 3. bölümlerdeki testleri tekrarla. CI, Flatpak build/install ve NETLINK_ROUTE erişimini doğrular; gerçek ev ağı cihazlarının keşfedildiğini kanıtlamaz.

Ping socket izni kullanılamıyorsa NetFather uyarı vermeli ve pasif gözleme düşmelidir. Sorunu çözmek için geniş sandbox izinleri veya root yetkisi ekleme.

## 5. Sonuç kaydı

| Alan | Sonuç |
|---|---|
| Dağıtım / kernel | |
| Arayüz türü / adı | |
| IPv4 subnet / gateway | |
| Doğrudan çalıştırma veya Flatpak | |
| Bilinen LAN cihaz sayısı | |
| NetFather'ın bulduğu cihaz sayısı | |
| ICMP yanıtı kapalı cihaz ARP ile bulundu mu? | |
| DHCP / arayüz geçişi sonucu | |
| CPU / RAM (30 dakika) | |
| Uyarılar | |

Başarı ölçütü her cihazı bulmak değil; bulunan cihazların tekrarlanabilir biçimde doğru gösterilmesi ve yanıtsız cihazların yanlışlıkla çevrimdışı ilan edilmemesidir.
