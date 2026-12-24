# Lyra RGB 0.4.0 • ön sürüm
## Yeni ajanlar için devir notu

Bu klasör Windows'taki LyraLab projesinin bağımsız 0.4.0 kopyasıdır. Devam ederken bu klasörü çalışma dizini olarak kullanın. Eski klasörle otomatik eşitleme yok. Windows uygulamasını dist\0.4.0\LyraRGB.exe ile açın. Kaynakta yaptığınız değişiklikleri görmek için python lyra.pyw çalıştırın. EXE yeniden derlenene kadar aynı kalır.

### Mevcut durum

- [x] Windows'ta genel RGB ayarları, canlı görsel önizleme, geri alma ve yerel profil yönetimi. Sabit kırmızı ve eski ayara dönüş fiziksel olarak denendi. 62 RGB raporunda 46 farklı ayar gözlendi.
- [x] Türkçe Q tuş etiketleri, açık ve koyu tema, boyutlandırılabilir pencere.
- [x] Özel modda tuş boyama ve profilde saklama. Boyanan renkler henüz cihaza aktarılmıyor.
- [x] Makrolar sekmesinde hem elle adım düzenleme hem de `● Kayıt` ile pencere içi canlı tuş/süre kaydı (`↓ Basılı tut` / `↑ Bırak` / `⏱ ms`), yerel kayıt ve Windows üzerinde yerel oynatma (`SendInput`) ile tekil kısayol (`RegisterHotKey`) ataması. Cihaza makro yazma flash gerektirdiği için kapalı.
- [x] Windows 0.4.0 kaynak ve paket arayüz testleri geçti. Linux üzerinde fiziksel doğrulama bekliyor.

### Yapılacaklar ve öncelik sırası

1. [x] **Önce tuş başına RGB.** `test_colors.py` ile 62 TR-Q tuş konumu (`0..69` matris yuvaları), 15-bit RGB555 kodlaması ve 256 baytlık özel blok (`0x5A` XOR sağlama + `0xA5` sonlandırıcı) komşu tuş yalıtımıyla çevrimdışı doğrulandı. `0x00920006` (`32C2:0015`) protokolünde `SetCustomLE` yolunun yalnızca kalıcı `WriteFlash` (`0x0E00`) üzerinden çalıştığı ve RAM-üstü geçici tuş başına RGB komutu bulunmadığı doğrulandığından cihaz aktarımı kapalı tutuldu.
2. [x] **Makrolar.** Cihaz tarafında tuş/makro atamasının da (`SetKeyDefine`) yalnızca kalıcı `WriteFlash` (`0x0000`) kullandığı doğrulandı ve donanım yazımı kapalı bırakıldı. Arka plan/sistem geneli tuş dinleme (`SetWindowsHookEx`) olmadan yalnızca `Makrolar` sekmesi odaktayken `● Kayıt / ■ Kaydı durdur` ile tuş basma/bırakma ve gerçek bekleme sürelerini (`⏱ ms`) otomatik ölçen canlı kayıt, elle adım düzenleme + `Temizle`, Windows'ta yerel `▶ Oynat / ■ Durdur` (`SendInput`), tekil kısayol kaydı (`RegisterHotKey`) ve durdurmada basılı kalan tuşları otomatik bırakma eklendi.
3. [ ] **CachyOS.** Eski ~/Projects/lyra-linux prototipiyle karşılaştırın. Dinamik hidraw keşfini, kullanıcı izinlerini, uygulamanın açılışını ve doğrulanmış genel RGB ayarının geri alınmasını sınayın.
4. [ ] **Yayın hazırlığı.** Windows ve Linux test sonuçlarını, sınırlamaları ve paket içeriğini güncelleyin. GitHub'a yüklemeden önce kapsamı ve paketi Tarık ile doğrulayın.

### Kod ve çalışma sınırları

- lyra.pyw ana arayüz ve profilleri, keyboard_view.py klavye çizimini, macros.py taslakları yönetir. protocol.py rapor biçimini, device.py cihaz erişimini ve izin verilen ayarları içerir. build_windows.py Windows paketini üretir.
- Hedef düşük kaynak tüketen yerel uygulama. Electron, Chromium ve WebView kullanılmayacak. Platformdan bağımsız protokol ile arayüzü ayrı tutun.
- Lyra USB 32C2:0015, üretici arayüzü 1, kullanım sayfası 0xFF0F, rapor kimliği 0x0F ve 31 bayt veri. Aygıt numarasını sabitlemeyin.
- Doğrulanmamış HID paketi göndermeyin. Flash veya firmware yazmayın. Yalnızca ilgili RGB OUT verisini inceleyin. Ham USB trafiği ve IN raporlarını saklamayın. Üretici kodunu projeye kopyalamayın.
- Her teslimde değişen dosyaları, test sonuçlarını ve açık kalan işleri bu bölümde güncelleyin. Kişisel profiller ve makro taslakları bu klasöre dahil edilmedi.

### Son teslim özeti

- **Değişen dosyalar:** `test_colors.py`, `macros.py`, `lyra.pyw`, `README.md`, `.gitignore`, `.gitattributes`, `dist\0.4.0\LyraRGB.exe` (Git paketinde `dist/` ve derleme çıktıları hariç tutularak yalnızca kaynak ve test dosyaları yer alır; CachyOS üzerinde doğrudan klonlanıp `python3 lyra.pyw` ile sınanmaya hazırdır).
- **Doğrulama:** `python protocol.py` (62 rapor / 46 benzersiz), `python -m unittest test_colors -v` (6/6 test: RGB555, 62 tuş matrisi ve 256 baytlık özel blok komşu yalıtımı, `device.py` çıkış kapısı, makro şema/kısayol/tuş çevirisi doğrulama), `python lyra.pyw --test` (arayüz, yeniden boyutlandırma, canlı kayıt zamanlaması/sekme geçişi ve sahte host ile makro oynatma/bırakma), salt-okunur `python device.py` taraması ve paketlenmiş `dist\0.4.0\LyraRGB.exe --test` geçti.
- **Açık kalan işler:** 3. CachyOS fiziksel donanım doğrulaması (Linux üzerinde); 4. GitHub yayını öncesi kapsam ve paket kontrolü (Tarık ile).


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

USB 32c2:0015, LYRA RGB 60M, V0092.0006.0C22. GamePower 2.0.5 ile ölçülen rgb.txt ve rgb2.txt yalnızca eylem adı ve 32 baytlık RGB OUT raporlarını içerir. Windows'ta önceki sürümde Tarık sabit kırmızıyı ve eski ışığa dönüşü fiziksel olarak doğruladı. Linux donanım testi bekliyor. Erişim sorununda uygulamayı root çalıştırmayın.

HID SET_REPORT 21 09 0F 02 01 00 20 00, arayüz 1. Sıfırdan sayılan baytlar aşağıda.

- 0 ve 1 sabit 0F 20. Belirtilmeyen baytlar sıfır.
- 8 = 0xC0 | (sağ << 5) | mod. Mod 0–16, kapalı ve özel dahil.
- 10 = 0x88 | ((4 - hız) << 4) | parlaklık. İki değer de 0–4.
- 11 = 0x08 | palet. Kırmızı, yeşil, mavi, pembe, sarı, turkuaz, beyaz, gökkuşağı.

Üretici programının statik incelemesinde özel tuş renklerinin 5 bitlik kanallarla 256 baytlık bir blokta tutulduğu ve SetCustomLE yolunun WriteFlash çağırdığı görüldü. Bu sürüm flash yazmaz. test_colors.py içindeki konum ve renk modeli yalnızca çevrimdışı test içindir. Klavyenin kalıcı belleğine, makrolara veya donanım yazılımına müdahale edilmez.

## Test ve derleme

- python protocol.py ile 62 ölçümü kontrol edin.
- python -m unittest test_colors ile tuş konumlarını, renk kodlamasını ve çıktı kısıtını sınayın.
- python lyra.pyw --test ile kullanıcı ayarlarına yazmadan arayüzü sınayın.
- python device.py cihazı yazmadan kontrol eder.
- Windows'ta Python 3.14 sanal ortamında python -m pip install -r requirements-build.txt ve ardından python build_windows.py ile EXE oluşturulur. Test hem kaynak hem paketlenmiş uygulamada çalışır.



## Makrolar
Makrolar sekmesinde adımları iki yolla oluşturabilirsiniz:

- **Elle ekleme:** `Tuş`, `İşlem` (`Bas ve bırak`, `Basılı tut`, `Bırak`) ve `Bekleme (ms)` seçip `Ekle` veya `Güncelle` düğmesini kullanın; `Temizle` ile listeyi boşaltın.
- **Canlı tuş kaydı (`● Kayıt`):** `● Kayıt` düğmesine basıp klavyeden tuşlara doğrudan basın. Her tuş basımı (`↓ Basılı tut`), bırakımı (`↑ Bırak`) ve olaylar arası geçen süre (`⏱ ms`) otomatik kaydedilir; bitince `■ Kaydı durdur` tıklayın. Sekme değiştirildiğinde veya uygulama odağı kaybettiğinde kayıt otomatik durur ve basılı kalan tuşlar kapatılır.
- **Kısayol ve oynatma:** `Kaydet` ile taslak profil dosyasının yanındaki `macros.json` dosyasına yazılır. Windows'ta `Tek tuş` (`F1–F12`) veya `Ctrl/Alt/Shift` birleşimli tekil bir kısayol atayabilir, `Kısayol etkin` ile açıp kapatabilir ve `▶ Oynat` / `■ Durdur` ile (`SendInput`) yerel oynatma yapabilirsiniz. Oynatma durdurulduğunda basılı kalan tuşlar otomatik bırakılır. Linux'ta yalnızca yerel taslak düzenleme/kayıt etkindir.
- **Sınırlar:** Arka planda veya sistem genelinde tuş dinleme (`SetWindowsHookEx`) yoktur ve klavye kalıcı belleğine (flash) makro yazılmaz.

