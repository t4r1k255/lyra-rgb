"""CachyOS diagnostic. No device writes or input payload reads."""
from device import vendor_notice

if __name__ == '__main__':
    try:
        print('5 saniye bekle. Işık ayarını değiştirme.', flush=True)
        idle = vendor_notice(5)
        print('Şimdi Fn ile parlaklığı değiştir ve önceki seviyeye döndür. Süre 30 saniye.', flush=True)
        active = vendor_notice()
        if idle:
            print('Boştayken de bildirim var. Fn ile ilişkisi belirsiz.')
        elif active:
            print('Üretici bildirimi görüldü. RGB içeriği doğrulanmadı.')
        else:
            print('Test süresinde üretici bildirimi görülmedi.')
    except OSError as error:
        raise SystemExit(str(error))
