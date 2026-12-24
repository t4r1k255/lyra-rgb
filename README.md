# Lyra RGB 0.4.0 • ön sürüm
## Yeni ajanlar için devir notu

Bu klasör Windows'taki LyraLab projesinin bağımsız 0.4.0 kopyasıdır. Devam ederken bu klasörü çalışma dizini olarak kullanın. Eski klasörle otomatik eşitleme yok. Windows uygulamasını dist\0.4.0\LyraRGB.exe ile açın. Kaynakta yaptığınız değişiklikleri görmek için python lyra.pyw çalıştırın. EXE yeniden derlenene kadar aynı kalır.

### Mevcut durum

- [x] Windows'ta genel RGB ayarları, canlı görsel önizleme, geri alma ve yerel profil yönetimi. Sabit kırmızı ve eski ayara dönüş fiziksel olarak denendi. 62 RGB raporunda 46 farklı ayar gözlendi.
- [x] Türkçe Q tuş etiketleri, açık ve koyu tema, boyutlandırılabilir pencere.
- [x] Özel modda tuş boyama ve profilde saklama. Boyanan renkler henüz cihaza aktarılmıyor.
- [x] Makrolar sekmesinde hem elle adım düzenleme hem de `● Kayıt` ile pencere içi canlı tuş/süre kaydı (`↓ Basılı tut` / `↑ Bırak` / `⏱ ms`), yerel kayıt ve Windows üzerinde yerel oynatma (`SendInput`) ile tekil kısayol (`RegisterHotKey`) ataması. Cihaza makro yazma flash gerektirdiği için kapalı.
- [x] Windows 0.4.0 kaynak ve paket arayüz testleri geçti. CachyOS/Linux üzerinde `hidraw`, `69-lyra-rgb.rules` (`uaccess` ACL), `tk` arayüzü ve canlı RGB yazma/geri alma doğrulandı.

### Yapılacaklar ve öncelik sırası

1. [x] **Önce tuş başına RGB.** `test_colors.py` ile 62 TR-Q tuş konumu (`0..69` matris yuvaları), 15-bit RGB555 kodlaması ve 256 baytlık özel blok (`0x5A` XOR sağlama + `0xA5` sonlandırıcı) komşu tuş yalıtımıyla çevrimdışı doğrulandı. `0x00920006` (`32C2:0015`) protokolünde `SetCustomLE` yolunun yalnızca kalıcı `WriteFlash` (`0x0E00`) üzerinden çalıştığı ve RAM-üstü geçici tuş başına RGB komutu bulunmadığı doğrulandığından cihaz aktarımı kapalı tutuldu.
2. [x] **Makrolar.** Cihaz tarafında tuş/makro atamasının da (`SetKeyDefine`) yalnızca kalıcı `WriteFlash` (`0x0000`) kullandığı doğrulandı ve donanım yazımı kapalı bırakıldı. Arka plan/sistem geneli tuş dinleme (`SetWindowsHookEx`) olmadan yalnızca `Makrolar` sekmesi odaktayken `● Kayıt / ■ Kaydı durdur` ile tuş basma/bırakma ve gerçek bekleme sürelerini (`⏱ ms`) otomatik ölçen canlı kayıt, elle adım düzenleme + `Temizle`, Windows'ta yerel `▶ Oynat / ■ Durdur` (`SendInput`), tekil kısayol kaydı (`RegisterHotKey`) ve durdurmada basılı kalan tuşları otomatik bırakma eklendi.
3. [x] **CachyOS.** Eski `~/Projects/lyra-linux` prototipiyle karşılaştırıldı. Dinamik `hidraw` keşfi, `69-lyra-rgb.rules` (`70-uaccess.rules` öncesi) ile root olmayan kullanıcı izni, `lyra.pyw` (`#!/usr/bin/env python3` + `+x`), `tk 8.6.16` arayüz açılışı ve canlı genel RGB uygulaması fiziksel olarak sınandı. USB `0x20` komutunda parlaklık için `%0` kapalı, `%25–%100` aynı seviye (resmi Windows uygulamasıyla birebir aynı firmware davranışı) doğrulandı.
4. [ ] **Yayın hazırlığı.** Windows ve Linux test sonuçlarını, sınırlamaları ve paket içeriğini güncelleyin. GitHub'a yüklemeden önce kapsamı ve paketi Tarık ile doğrulayın.

### Kod ve çalışma sınırları

- lyra.pyw ana arayüz ve profilleri, keyboard_view.py klavye çizimini, macros.py taslakları yönetir. protocol.py rapor biçimini, device.py cihaz erişimini ve izin verilen ayarları içerir. build_windows.py Windows paketini üretir.
- Hedef düşük kaynak tüketen yerel uygulama. Electron, Chromium ve WebView kullanılmayacak. Platformdan bağımsız protokol ile arayüzü ayrı tutun.
- Lyra USB 32C2:0015, üretici arayüzü 1, kullanım sayfası 0xFF0F, rapor kimliği 0x0F ve 31 bayt veri. Aygıt numarasını sabitlemeyin.
- Doğrulanmamış HID paketi göndermeyin. Flash veya firmware yazmayın. Yalnızca ilgili RGB OUT verisini inceleyin. Ham USB trafiği ve IN raporlarını saklamayın. Üretici kodunu projeye kopyalamayın.
- Her teslimde değişen dosyaları, test sonuçlarını ve açık kalan işleri bu bölümde güncelleyin. Kişisel profiller ve makro taslakları bu klasöre dahil edilmedi.

### Son teslim özeti

- **Değişen dosyalar:** `device.py`, `69-lyra-rgb.rules`, `macros.py`, `keyboard_view.py`, `lyra.pyw`, `test_linux.py`, `README.md`.
- **Doğrulama (CachyOS / Python 3.14.10 / tk 8.6.16):**
  - `python3 protocol.py`: `27 round trips OK`, `62 reports OK / 46 unique`.
  - `python3 -m unittest discover -v`: `17/17` test geçti (`test_colors.py` 6/6 + `test_linux.py` 11/11 — sysfs/hidraw/ioctl/izin/udev sıralama sahtelemesi, Linux Türkçe Q keysym/keycode çevirisi, `XDG_CONFIG_HOME`, `tk` olmadan içe aktarma korumaları ve `lyra.pyw` shebang/`+x`).
  - `python3 device.py`: `Lyra 32c2:0015 / ff0f / 32 OK` (canlı donanım algılandı; `69-lyra-rgb.rules` ile root olmadan `uaccess` ACL yazma izni doğrulandı).
  - `/home/tariky2/Desktop/lyra-rgb/lyra.pyw --test`: `Macros OK`, `Resize OK`, `GUI OK` (Tk arayüz ve yeniden boyutlandırma testi geçti).
- **Bilinen firmware sınırı:** USB `0x20` aydınlatma komutunda `%0` ışığı kapatır, `%25–%100` değerleri resmi Windows uygulamasıyla aynı şekilde tek parlaklık seviyesinde yanar. Donanım testi bu değerin MCU RAM'inde güncellendiğini (ör. `%25` gönderildikten sonra fiziksel `Fn + artır` → `%50`, `Fn + azalt` → `%0`), ancak `Kapalı → Dalgalanma` efekt sıfırlamasında bile `1..4` için LED PWM çıkışının tazelenmediğini doğruladı. Kademeli kısma yalnızca klavyedeki fiziksel `Fn` kısayoluyla kontrolcü içinde uygulanır.
- **Açık kalan işler:** GitHub yayını öncesi Tarık ile kapsam ve paket kontrolü.


Windows'ta dist\0.4.0\LyraRGB.exe dosyasını çalıştırın. Bu yerel derleme imzasızdır. Python, GamePower uygulaması, USBPcap ve yönetici yetkisi gerektirmez. Linux ve Windows kaynak sürümü Python 3 ve Tk ile çalışır. Linux için python3 lyra.pyw komutunu kullanın. Arayüz Tk tabanlıdır. Electron, Chromium ve WebView kullanılmaz.

## Kullanım

Pencereyi kenarlardan veya sağ alt köşeden sürükleyerek boyutlandırabilirsiniz. Başlık çubuğuna çift tıklamak pencereyi büyütür veya önceki boyutuna döndürür.

- 62 tuşlu Türkçe Q klavye üzerindeki canlı ışıklar temsili bir önizlemedir. Tuş basışları okunmaz. Canlı önizleme kapatılabilir. Pencere gizlendiğinde animasyon zamanlayıcısı durur.
- Açık tema veya Koyu tema ile tercih değiştirilebilir. Yerel tema tercihi bir sonraki açılışta kullanılır.
- Efekt, yön, parlaklık, hız ve rengi seçin. Sadece ölçülmüş 46 birleşim desteklenir. Tek değeri olan alanlar kilitlidir. Bir seçim başka alanları etkilerse göndermeden önce sonuçları kontrol edin.
- Geri dönüş listesinden klavyedeki başlangıç durumunu elle seçin. Ayar okunmaz. Eşleşme yoksa yalnız önizlemeyi kullanın. Uygula ve Geri al onay ister. Geri dönüş oturumluk, program kapanınca otomatik geri alma yoktur.
- Özel modda fırça rengini seçip tuşlara sol tıklayın veya sürükleyin. Sağ tıklamak rengi siler. + Yeni profil ile taslağı yerel olarak saklayın. Tuş boyandığında Uygula devre dışıdır. Boş taslakta Özel, cihazın önceden kayıtlı özel aydınlatmasını seçer.
- Profil listesinden kayıt seçin. Güncelle seçili kayda mevcut ayarları yazar. Ad değiştir ve Sil bu listeye uygulanır. Eski düz profil kayıtları da okunur. Yerel veriler Windows'ta %LOCALAPPDATA%\LyraRGB, Linux'ta XDG_CONFIG_HOME/LyraRGB veya ~/.config/LyraRGB içindedir.
- Test edilen klavyede Fn + ↓ (Menü) yön kilidini, Fn + Tab renk paletini, Fn + Backspace efekti değiştirir.

## Protokol ve sınırlar

USB 32c2:0015, LYRA RGB 60M, V0092.0006.0C22. GamePower 2.0.5 ile ölçülen rgb.txt ve rgb2.txt yalnızca eylem adı ve 32 baytlık RGB OUT raporlarını içerir. Windows'ta önceki sürümde Tarık sabit kırmızıyı ve eski ışığa dönüşü fiziksel olarak doğruladı. CachyOS/Linux'ta da canlı cihaz erişimi ve genel RGB aktarımı doğrulandı; USB `0x20` komutu parlaklık değerini MCU RAM'inde güncellese de (`%25` sonrası `Fn + artır` → `%50`, `Fn + azalt` → `%0`) `1..4` aralığında LED PWM çıkışını tazelemez ve `Kapalı → Dalgalanma` geçişinde dahi resmi Windows uygulamasında olduğu gibi aynı parlaklıkta yanar (kademeli kısma klavye üzerindeki fiziksel `Fn` kısayolunda kalır). Erişim sorununda uygulamayı root çalıştırmayın.

HID SET_REPORT 21 09 0F 02 01 00 20 00, arayüz 1. Sıfırdan sayılan baytlar aşağıda.

- 0 ve 1 sabit 0F 20. Belirtilmeyen baytlar sıfır.
- 8 = 0xC0 | (sağ << 5) | mod. Mod 0–16, kapalı ve özel dahil.
- 10 = 0x88 | ((4 - hız) << 4) | parlaklık. İki değer de 0–4.
- 11 = 0x08 | palet. Kırmızı, yeşil, mavi, pembe, sarı, turkuaz, beyaz, gökkuşağı.

Üretici programının statik incelemesinde özel tuş renklerinin 5 bitlik kanallarla 256 baytlık bir blokta tutulduğu ve SetCustomLE yolunun WriteFlash çağırdığı görüldü. Bu sürüm flash yazmaz. test_colors.py içindeki konum ve renk modeli yalnızca çevrimdışı test içindir. Klavyenin kalıcı belleğine, makrolara veya donanım yazılımına müdahale edilmez.

## Test ve derleme

- `python3 protocol.py` ile 62 ölçümü kontrol edin.
- `python3 -m unittest discover -v` ile hem `test_colors.py` (tuş konumları, RGB555 ve çıktı kısıtı) hem de `test_linux.py` (Linux sysfs/hidraw/udev, Türkçe Q keysym ve `XDG_CONFIG_HOME` testleri) paketlerini çalıştırın.
- `python3 lyra.pyw --test` ile kullanıcı ayarlarına yazmadan arayüzü sınayın.
- `python3 device.py` cihazı yazmadan kontrol eder.
- **Linux kurulumu (Tk ve udev):**
  - Tk paketi kurulu değilse arayüz `libtk8.6.so` hatası yerine kurulum komutunu gösterir: Arch/CachyOS `sudo pacman -S tk`, Debian/Ubuntu `sudo apt install python3-tk`, Fedora `sudo dnf install python3-tkinter`.
  - Root olmadan RGB yazabilmek için yalnızca `if01` arayüzüne erişim veren ve `70-uaccess.rules` dosyasından önce çalışan `69-lyra-rgb.rules` dosyasını kurun:
    `sudo cp 69-lyra-rgb.rules /etc/udev/rules.d/ && sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=hidraw`
- Windows'ta Python 3.14 sanal ortamında `python -m pip install -r requirements-build.txt` ve ardından `python build_windows.py` ile EXE oluşturulur. Test hem kaynak hem paketlenmiş uygulamada çalışır.



## Makrolar
Makrolar sekmesinde adımları iki yolla oluşturabilirsiniz:

- **Elle ekleme:** `Tuş`, `İşlem` (`Bas ve bırak`, `Basılı tut`, `Bırak`) ve `Bekleme (ms)` seçip `Ekle` veya `Güncelle` düğmesini kullanın; `Temizle` ile listeyi boşaltın.
- **Canlı tuş kaydı (`● Kayıt`):** `● Kayıt` düğmesine basıp klavyeden tuşlara doğrudan basın. Her tuş basımı (`↓ Basılı tut`), bırakımı (`↑ Bırak`) ve olaylar arası geçen süre (`⏱ ms`) otomatik kaydedilir; bitince `■ Kaydı durdur` tıklayın. Sekme değiştirildiğinde veya uygulama odağı kaybettiğinde kayıt otomatik durur ve basılı kalan tuşlar kapatılır.
- **Kısayol ve oynatma:** `Kaydet` ile taslak profil dosyasının yanındaki `macros.json` dosyasına yazılır. Windows'ta `Tek tuş` (`F1–F12`) veya `Ctrl/Alt/Shift` birleşimli tekil bir kısayol atayabilir, `Kısayol etkin` ile açıp kapatabilir ve `▶ Oynat` / `■ Durdur` ile (`SendInput`) yerel oynatma yapabilirsiniz. Oynatma durdurulduğunda basılı kalan tuşlar otomatik bırakılır. Linux'ta yalnızca yerel taslak düzenleme/kayıt etkindir.
- **Sınırlar:** Arka planda veya sistem genelinde tuş dinleme (`SetWindowsHookEx`) yoktur ve klavye kalıcı belleğine (flash) makro yazılmaz.


## CachyOS üzerinde Fn bildirimi ve RGB durumu

Önizleme düzenlenen seçimi gösterir. Son gönderilen satırı yalnızca bu oturumda USB aktarımı başarıyla tamamlandığında değişir. İki gösterge de fiziksel parlaklığı doğrulamaz. Üretici uygulamasında da bildirilen parlaklık sorununun nedeni kesinleşmedi.

Tarık ilk Fn denemesinde 5 saniyelik sessiz dönemden sonra 0x0F bildirimi gördü. Bildirimin RGB taşıdığı henüz doğrulanmadı.

Aydınlatma sekmesindeki **Fn testi 2** ile beş saniye bekleyin. İkinci mesaj göründüğünde 20 saniye içinde Fn ile parlaklığı bir kademe değiştirip geri alın ve tekrarlayın. Yalnızca Lyra arayüzü 1 salt okunur açılır. İlk aşama rapor kimliğini kontrol eder. İkinci aşama gelen raporları geçici bellekte süzer, yalnız 32 baytlık 0F 20 adaylarını protocol.decode ile doğrular ve her okumada tamponu temizler. Ham rapor ve tuş kaydı yoktur. Gösterilen yüzdeler çıkış biçimine dayalı aday değerlerdir. Otomatik eşitleme yapılmaz. Alternatif terminal testi python3 check_rgb.py yalnız kimlik kontrolü yapar.

Yerel değişiklikler device.py, lyra.pyw, check_rgb.py, test_probe.py ve test_linux.py içinde. 22 test geçti. Windows paketi yeniden derlenmedi.

### Fn testi 3 — güncel Linux arayüzü

Fn testi 2 sırasında dört üretici bildirimi geldi. Hiçbiri bilinen RGB çıkış biçimiyle eşleşmedi. Güncel düğme Fn testi 3'tür. Başlamadan önce fiziksel parlaklığı orta seviyeye getirin. Beş saniyelik beklemenin ardından her komutu bir kez uygulayın. Artır, azalt, azalt, artır, artır, azalt sırası başlangıca döner. Toplam süre 60 saniyedir. Ara seviyelerin gerçekten değiştiğini gözle kontrol edin.

device.pattern_probe yalnızca altı adet 32 baytlık 0x0F bildiriminin gruplar içindeki bit değişimlerini karşılaştırır. Test her adım için bir bildirim geldiğini varsayar. Sonuçlarda aday bayt konumları gösterilir. Tek deneme gerçek seviyeyi veya anlamı doğrulamaz. Otomatik senkronizasyon kapalı. python3 -m unittest test_linux test_colors test_probe ile 26 test geçti.

### Fn testi 4 — deneysel parlaklık takibi

Fiziksel Fn testi 3 sonucunda yalnızca 10. bayt (0 tabanlı) değişti. Seviye adayı 10, yön adayı yok. Güncel düğme Fn testi 4. Klavyeyi en parlak seviyeye getirip iki kademe azaltın. Başlat'a tıklayın. Ekrandaki sekiz adımı izleyin. Başlangıç seviyesine geri döner.

Linux'ta device.FnLevels yalnızca açık oturum için beş farklı kodun tekrarlı geçişlerini denetler. Diğer alanların parmak izi aynı kalmalıdır. Yüzde gösterimi beş kademenin 0/25/50/75/100 olarak etiketlenmesidir. Kalibrasyondan sonra son Fn parlaklığı gösterilir. Seçim PRESETS içinde destekleniyorsa parlaklık alanı ve çizim güncellenir. Başka alanlar otomatik okunmaz. Farklı bildirim, tarama, ayar gönderme veya kapatma takibi durdurur. Takip cihazı salt okunur açar. Fiziksel kalibrasyon sonucu bekleniyor.

### Canlı parlaklık — Fn takibi

Fiziksel kalibrasyon tamamlandı. Sol dalgalanmada sadece %50 gönderimi ölçülmüş olduğundan eski ekran diğer seviyelerde çizimi güncellemiyordu. Artık lyra.pyw içindeki PREVIEWS yerel profilde ve çizimde tüm normal efektlerin beş parlaklık seviyesine izin verir. Kapalı ve Özel modda yalnızca Fn göstergesi değişir. USB gönderimi ve geri dönüş hâlâ device.PRESETS ile sınırlı. Eski sürümler yeni yerel kombinasyonları içeren profil dosyasını okuyamayabilir.

Fn takibi düğmesi önceki Fn testi 4 adımlarını kullanır. Kalibrasyon oturuma özeldir. Efekt, yön, renk ve hız cihazdan okunmaz. 28 test, 62 rapor kontrolü ve sanal cihazla sol dalgalanmanın beş kademesinde arayüz testi geçti. Yeni görsel davranışın fiziksel kontrolü bekliyor.

### Uygulama seçenekleri

Tarık Fn değişikliklerinin önizlemeye yansıdığını doğruladı. lyra.pyw içinde Uygula… artık yalnızca yerel parlaklık birleşimlerinde aynı efektin en yakın doğrulanmış seçeneklerini sunar. Seçenek ve son onay olmadan veri gönderilmez. Sol dalga %100 için sağ %100 ve sol %50 seçenekleri var. Gönderim Fn takibini durdurur. İptal, onay ve geri alma sanal cihazla sınandı. Fiziksel sol dalga %100 paketi hâlâ doğrulanmadı.

### Dalgalanma yönü
Fiziksel gözleme göre yön biti 0 Sağ (soldan sağa), 1 Sol (sağdan sola). lyra.pyw ve keyboard_view.py bu eşlemeyi etiketlerde ve çizimde kullanır. USB paketleri ve profillerin sayısal değerleri korunur. test_linux.py iki yönde de hareketi sınar.
