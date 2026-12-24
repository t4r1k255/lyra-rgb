# Lyra RGB 0.5.0

GamePower Lyra RGB 60M için bağımsız Windows ve Linux uygulaması. Türkçe Q klavye üzerinde efektleri önizleyebilir, ışık profilleri oluşturabilir ve Fn ile değiştirdiğiniz parlaklığı takip edebilirsiniz.

Python ve Tk ile çalışır. Electron, Chromium veya WebView kullanmaz. GamePower ile resmî bir bağlantısı yoktur.

## Hızlı başlangıç

Python 3 ve Tk gereklidir. Windows 11 ve CachyOS üzerinde denendi. USB cihaz kimliği `32C2:0015` olan Lyra RGB 60M hedeflenir.

```sh
git clone https://github.com/t4r1k255/lyra-rgb.git
cd lyra-rgb
```

### Windows

Python kurulumunda Tcl/Tk desteğini etkinleştirin. PowerShell'de proje klasöründen çalıştırın.

```powershell
python lyra.pyw
```

Bağımsız EXE oluşturmak için Python 3.14 ile aşağıdaki komutları çalıştırın. Derleme betiği hem kaynak kodunu hem de paketi sanal cihazla sınar.

```powershell
python -m venv .build-env
.\.build-env\Scripts\python.exe -m pip install -r requirements-build.txt
.\.build-env\Scripts\python.exe build_windows.py
.\dist\0.5.0\LyraRGB.exe
```

EXE yerelde üretilir ve imzasızdır. Uygulamayı kullanmak için üretici yazılımı veya USBPcap gerekmez.

### CachyOS ve Arch Linux

```sh
sudo pacman -S --needed python tk
sudo install -m 644 69-lyra-rgb.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
```

Klavyeyi çıkarıp yeniden takın. Uygulamayı normal kullanıcı olarak başlatın.

```sh
python3 device.py
python3 lyra.pyw
```

Kural, etkin masaüstü oturumuna Lyra'nın ikinci HID arayüzü için erişim verir. Bağlantı sorunu yaşarsanız cihaz kimliğini ve oturum izinlerini kontrol edin.

## İlk ışık profiliniz

1. **Aydınlatma** sekmesinde klavyenin bağlı olduğunu kontrol edin.
2. **Geri dönüş** listesinden klavyedeki mevcut ışığı seçin. Uygulama açılışta tüm ayarları okuyamaz. Eşleşen ayar yoksa yalnızca önizleme kullanın.
3. Efekt, yön, parlaklık, hız ve renk seçin. **Yeni profil** ile seçiminizi bilgisayara kaydedin.
4. **Uygula** ile gönderimi onaylayın. **Uygula…** görünüyorsa o birleşim için doğrulanmış USB paketi yoktur. Aynı efektin desteklenen seçeneklerinden birini seçebilir veya iptal edebilirsiniz.
5. Önceden seçtiğiniz ışığa dönmek için **Geri al** düğmesini kullanın.

| Kısayol | İşlev |
| --- | --- |
| Fn + Tab | Tek renkler ve gökkuşağı arasında geçiş |
| Fn + Backspace | Işık efektini değiştirir |
| Fn + ↓ | Yazı ve yön tuşları arasında geçiş |

### Fn parlaklık takibi

Windows ve Linux'ta **Fn takibi** düğmesini açın. Klavyenin fiziksel parlaklığını en yükseğe getirip iki kademe azaltın. **Başlat** düğmesine basın ve ekrandaki sekiz adımı birer kez uygulayın. Beş kademe eşleştiğinde küçük pencereyi kapatın.

Ana pencerede son Fn parlaklığı görünür. Kapalı ve Özel dışındaki efektlerde önizleme de güncellenir. Yüzdeler beş kademeyi temsil eder. Kalibrasyon oturuma özeldir. Yeniden tarama, ayar gönderme, bağlantının kesilmesi veya tanınmayan bildirim takibi durdurur.

## Özellikler ve sınırlar

| Özellik | Durum |
| --- | --- |
| Genel RGB | 17 mod ve 46 doğrulanmış ayar birleşimi. Dalgalanma yönü fiziksel akışa göre gösterilir. |
| Parlaklık | Fn ile yapılan değişiklikler izlenebilir. USB üzerinden gönderilen parlaklık hemen uygulanmayabilir. |
| Önizleme | Efekt, hız, yön ve renk seçimi simüle edilir. Bunlar klavyeden canlı okunmaz. |
| Tuş başına RGB | Özel modda sol tıkla boyayın, sağ tıkla silin. Yerel profilde saklanır. Klavyeye özel renk tablosu yazılmaz. |
| Makrolar | Yerel düzenleme ve kaydetme. Windows'ta yazılımla oynatma ve kısayollar. Klavye belleğine aktarım yoktur. |

Makroları önce boş bir metin düzenleyicisinde deneyin. Oynatma etkin pencereye tuş gönderir. Kişisel bilgi ve parolaları makrolara eklemeyin.

Profiller, makrolar ve tema Windows'ta `%LOCALAPPDATA%\LyraRGB`, Linux'ta `$XDG_CONFIG_HOME/LyraRGB` veya `~/.config/LyraRGB` altında tutulur. Eski sürümler yeni önizleme birleşimlerini okuyamayabilir.

## Protokol ve testler

`device.py` cihaz kimliğini ve üretici arayüzünü doğrular. Fn takibi `0xFF0F` kullanım sayfasındaki 32 baytlık `0x0F` raporunun sıfır tabanlı 10. baytını değerlendirir. Ham bildirimler diske kaydedilmez. RGB aktarımı yalnızca ölçülmüş `0F 20` çıkış raporlarıyla sınırlıdır. Firmware güncellemesi veya flash yazımı yapılmaz.

`protocol.py`, `rgb.txt` ve `rgb2.txt` içindeki 62 ölçümü kontrol eder. Aşağıdaki testler fiziksel klavyeye komut göndermez.

```sh
python protocol.py
python lyra.pyw --test
```

| Platform | Ek testler |
| --- | --- |
| Windows | `python -m unittest test_windows test_colors test_probe.LevelTest test_linux.TestWaveDirection` |
| Linux | `python3 -m unittest test_linux test_colors test_probe` |

## Planlanan çalışmalar

- USB ile gönderilen parlaklığın neden hemen uygulanmadığını araştırmak.
- Kalıcı belleğe yazmadan tuş başına RGB aktarımını doğrulamak.
- Makro desteğini ve platformlar arası uyumluluğu geliştirmek.

Sorun bildirirken işletim sisteminizi, uygulama sürümünü, seçtiğiniz efekti ve klavyede gözlediğiniz sonucu ekleyin. [Sorun bildir](https://github.com/t4r1k255/lyra-rgb/issues)
