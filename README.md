# NetFather

NetFather, yerel ağda görülebilen cihazları canlı olarak izlemek için geliştirilmiş, salt okunur bir Linux masaüstü uygulamasıdır. GTK4, Libadwaita ve Linux rtnetlink kullanır.

Ağ geçidi, basit ve animasyonlu bir ağ haritasının merkezinde; gözlemlenen cihazlar ise çevresinde gösterilir. NetFather bağlantı noktalarını taramaz, trafiği yakalamaz, cihazları engellemez veya ağ ayarlarını değiştirmez.

> **Cihaz keşfi:** Canlı İzleme başladığında NetFather, bağlı olduğun IPv4 alt ağındaki adresleri aktif olarak yoklar. Linux çekirdeği her hedefe paket gönderirken ARP çözümlemesi yapar; NetFather da aynı ağ arayüzündeki etkin komşu yanıtlarını okuyarak ICMP Echo yanıtı vermeyen cihazları da bulabilir. Böylece keşif, yalnızca sistemde önceden kayıtlı cihazları listelemekten ibaret değildir. Root, ham paket soketi veya port taraması kullanılmaz. IPv6 tarafında bağlantı-yerel NDP ve çok noktaya yayın gözlemi sürer. Ağ büyüklüğü ve tarama hızı sınırlandırılır; yanıtsız hedefler otomatik olarak çevrimdışı sayılmaz.

## Gereksinimler

- Linux
- Python 3.12 veya üzeri
- GTK4 ve Libadwaita
- PyGObject

Sistem bağımlılıklarını yükleyin:

**Arch Linux / CachyOS**
```bash
sudo pacman -S --needed python gtk4 libadwaita python-gobject
```

**Debian / Ubuntu**
```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
```

## Çalıştırma

Depoyu klonlayın, dizinine girin ve ardından çalıştırın:

```bash
python3 netfather.py
```

Sanal ortam veya ayrıca paket kurulumu gerekmez. Python, GTK4, Libadwaita ve PyGObject sistem tarafından sağlanır.

## Testler

Dağıtımınızın paket yöneticisini kullanarak pytest'i yükleyin ve ardından çalıştırın:

```bash
python3 -m pytest -q
```

## Proje durumu

NetFather aktif geliştirme aşamasındadır. GNOME 51 Flatpak manifesti ile CI derleme/kurulum/korumalı alan duman testi hazırdır; ancak henüz bir sürüm paketi yayımlanmamıştır. Ethernet/Wi-Fi, DHCP değişiklikleri, uykuya geçen cihazlar ve çift yığın davranışı dâhil gerçek CachyOS/Arch yerel ağ doğrulaması henüz tamamlanmamıştır.

Geliştirme ilerlemesi için [ROADMAP.md](ROADMAP.md) dosyasına, CachyOS/Arch yerel ağ testleri için [gerçek ağ doğrulama kılavuzuna](docs/REAL-NETWORK-VALIDATION.md) bakın.

## Lisans

[GNU Genel Kamu Lisansı sürüm 3 veya sonrası](LICENSE).
