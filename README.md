# NetFather

NetFather, yerel ağda görülebilen cihazları canlı olarak izlemek için geliştirilmiş, salt okunur bir Linux masaüstü uygulamasıdır. GTK4, Libadwaita ve Linux rtnetlink kullanır.

Ağ geçidi, basit ve animasyonlu bir ağ haritasının merkezinde; gözlemlenen cihazlar ise çevresinde gösterilir. NetFather bağlantı noktalarını taramaz, trafiği yakalamaz, cihazları engellemez veya ağ ayarlarını değiştirmez.

> **Cihaz keşfi notu:** Canlı İzleme başlatıldığında Linux rtnetlink ARP/NDP komşu gözlemi; sınırlandırılmış IPv4 ICMP yoklaması; bağlantı-yerel IPv6 ICMPv6 çok noktaya yayın; IPv4 ve IPv6 üzerinden mDNS/DNS-SD; ayrıca her iki IP sürümü üzerinden SSDP/UPnP ve WS-Discovery birlikte kullanılır. Ham soket kullanmaz, root yetkisi gerektirmez ve bağlantı noktası taraması yapmaz. mDNS A/AAAA kayıtları, benzersiz biçimde eşleştirilen bir cihaz için yerel ana bilgisayar adı da sağlayabilir. ICMP/çok noktaya yayını engelleyen veya hizmet duyurusu yapmayan cihazlar keşfedilemeyebilir; yalnızca zaman aşımı yaşanması bir cihazın çevrimdışı olduğu anlamına gelmez.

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
