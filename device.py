"""Validated RGB output and optional Linux notification ID check."""
from contextlib import contextmanager
from pathlib import Path
import sys, os, hashlib, struct
from protocol import encode

PRESETS = (
    [(9, d, 2, 2, 7) for d in (1, 0)]
    + [(1, 1, 2, 2, c) for c in (7, 2)]
    + [(1, 1, b, 2, 0) for b in (2, 3, 4)]
    + [(2, 1, 2, s, 0) for s in range(5)]
    + [(2, 1, 2, s, 7) for s in (0, 2, 4)]
)
# Only combinations observed in OEM SET_REPORT transfers.
PRESETS += [(m,0,2,2,7) for m in range(17) if m!=9]
PRESETS += [(9,0,2,2,c) for c in range(7)]
PRESETS += [(9,0,b,2,7) for b in (0,1,3,4)]
PRESETS += [(9,0,2,s,7) for s in (0,1,3,4)]
DIGEST = '89339bcde10604d21548c9413132d9401029e7f87b9a04e1fc3d8dc5fff1d103'


def _validate_report(report):
    if report is not None and (type(report) is not bytes or report not in _ALLOWED):
        raise ValueError("Unsupported RGB report")


_ALLOWED = frozenset(encode(*p) for p in PRESETS)
_SYSFS_HIDRAW = Path('/sys/class/hidraw')
_DEV_ROOT = Path('/dev')


@contextmanager
def _windows_handle(access, flags=0):
    import ctypes as c
    import subprocess
    k, hid = c.windll.kernel32, c.windll.hid
    hid.HidD_GetProductString.restype = c.c_ubyte
    hid.HidD_GetPreparsedData.restype = c.c_ubyte
    hid.HidD_SetOutputReport.restype = c.c_ubyte
    k.CreateFileW.restype = c.c_void_p
    output = subprocess.check_output(
        [str(Path(os.environ['SystemRoot']) / 'System32' / 'pnputil.exe'), '/enum-interfaces', '/enabled', '/class',
         '{4d1e55b2-f16f-11cf-88cb-001111000030}'],
        creationflags=subprocess.CREATE_NO_WINDOW, timeout=4).decode(errors='ignore')
    prefix = r'\\?\hid#vid_32c2&pid_0015&mi_01&col04#'
    paths = [line[line.lower().index(prefix):].strip()
             for line in output.splitlines() if prefix in line.lower()]
    if len(paths) != 1:
        raise OSError("Tek bir Lyra bulunamadı")
    h = c.c_void_p(k.CreateFileW(paths[0], c.c_uint32(access),
                                3, None, 3, flags, None))
    if h.value == c.c_void_p(-1).value:
        raise c.WinError()
    try:
        product = c.create_unicode_buffer(128)
        if not hid.HidD_GetProductString(h, product, c.sizeof(product)):
            raise c.WinError()
        if product.value != 'LYRA RGB 60M':
            raise OSError("Beklenmeyen klavye modeli")
        pp = c.c_void_p()
        if not hid.HidD_GetPreparsedData(h, c.byref(pp)):
            raise c.WinError()
        try:
            caps = (c.c_ushort * 32)()
            if hid.HidP_GetCaps(pp, caps) != 0x110000 or caps[:4] != [1, 0xff0f, 32, 32]:
                raise OSError(f"HID uyuşmazlığı {caps[:4]}")
        finally:
            hid.HidD_FreePreparsedData(pp)
        yield h
    finally:
        k.CloseHandle(h)


def windows(report):
    _validate_report(report)
    import ctypes as c
    with _windows_handle(0x40000000 if report else 0) as h:
        if report and not c.windll.hid.HidD_SetOutputReport(h, c.create_string_buffer(report,32), 32):
            raise c.WinError()


class WindowsReader:
    """One outstanding vendor read, polled without blocking Tk."""
    def __init__(self, handle):
        self.handle = handle
        self.pending = None

    def read_into(self, buf):
        import _winapi as api
        if self.pending is None:
            self.pending, status = api.ReadFile(self.handle, 32, True)
            if status not in (0, api.ERROR_IO_PENDING):
                raise OSError(f'HID ReadFile {status}')
        op = self.pending
        if api.WaitForSingleObject(op.event, 0) == api.WAIT_TIMEOUT:
            return None
        count, status = op.GetOverlappedResult(True)
        self.pending = None
        if status:
            raise OSError(f'HID read {status}')
        buf[:count] = op.getbuffer()
        return count

    def close(self):
        if self.pending is not None:
            op, self.pending = self.pending, None
            try:
                op.cancel()
            except OSError:
                pass
            try:
                op.GetOverlappedResult(True)
            except OSError:
                pass


@contextmanager
def _windows_reader():
    # GENERIC_READ, FILE_FLAG_OVERLAPPED. No output or keyboard collection.
    with _windows_handle(0x80000000, 0x40000000) as handle:
        reader = WindowsReader(handle.value)
        try:
            yield reader
        finally:
            reader.close()


def _linux_node():
    nodes = []
    candidates = sorted(_SYSFS_HIDRAW.glob('hidraw[0-9]*')) if _SYSFS_HIDRAW.is_dir() else []
    for node in candidates:
        d = node / 'device'
        try:
            props = dict(
                line.split('=', 1)
                for line in (d / 'uevent').read_text(errors='ignore').splitlines()
                if '=' in line
            )
            if (props.get('HID_ID', '').upper() != '0003:000032C2:00000015'
                    or props.get('HID_NAME', '') != 'BYCX LYRA RGB 60M'):
                continue
            if (d / '..' / 'bInterfaceNumber').read_text(errors='ignore').strip() != '01':
                continue
            if hashlib.sha256((d / 'report_descriptor').read_bytes()).hexdigest() != DIGEST:
                continue
        except OSError:
            continue
        nodes.append(node)
    if len(nodes) != 1:
        raise OSError("Tek bir Lyra bulunamadı")
    return nodes[0]


@contextmanager
def _verified_fd(node, flags):
    import fcntl
    import stat
    dev_path = _DEV_ROOT / node.name
    flags = flags | os.O_NOFOLLOW | getattr(os, 'O_CLOEXEC', 0)
    try:
        fd = os.open(dev_path, flags)
    except PermissionError as exc:
        raise PermissionError(
            f"{dev_path} erişim izni yok (root olmadan çalıştırın). "
            "69-lyra-rgb.rules udev kuralını /etc/udev/rules.d/ içine kurup "
            "'sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=hidraw' çalıştırın."
        ) from exc
    try:
        major, minor = map(int, (node / 'dev').read_text().strip().split(':'))
        st = os.fstat(fd)
        if not stat.S_ISCHR(st.st_mode) or st.st_rdev != os.makedev(major, minor):
            raise OSError("Cihaz değişti")
        info = fcntl.ioctl(fd, 0x80084803, bytes(8))
        size, = struct.unpack('I', fcntl.ioctl(fd, 0x80044801, bytes(4)))
        if struct.unpack('IHH', info) != (3, 0x32c2, 0x15) or not 0 < size <= 4096:
            raise OSError("USB kimliği uyuşmuyor")
        desc = bytearray(struct.pack('I', size) + bytes(4096))
        fcntl.ioctl(fd, 0x90044802, desc, True)
        if hashlib.sha256(desc[4:4 + size]).hexdigest() != DIGEST:
            raise OSError("HID uyuşmazlığı")
        yield fd
    finally:
        os.close(fd)


def linux(report):
    _validate_report(report)
    node = _linux_node()
    if report:
        with _verified_fd(node, os.O_WRONLY) as fd:
            if os.write(fd, report) != 32:
                raise OSError("Eksik aktarım")


def vendor_notice(seconds=30, stop=None):
    """Check only the report ID. hidraw discards the unread payload."""
    import select
    import time
    with _verified_fd(_linux_node(), os.O_RDONLY | os.O_NONBLOCK) as fd:
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            if stop is not None and stop.is_set():
                break
            if not select.select([fd], [], [], min(left,0.2))[0]:
                continue
            try:
                tag = os.read(fd, 1)
            except BlockingIOError:
                continue
            if not tag:
                raise OSError("Lyra bağlantısı kesildi")
            if tag == b'\x0f':
                return True
    return False


def access(fields=None):
    report = None
    if fields is not None:
        if fields not in PRESETS:
            raise ValueError("Ölçülmemiş ayar")
        report = encode(*fields)
    if sys.platform == 'win32':
        windows(report)
    elif sys.platform == 'linux':
        linux(report)
    else:
        raise OSError("Desteklenmeyen sistem")


if __name__ == '__main__':
    access()
    print("Lyra 32c2:0015 / ff0f / 32 OK")



def brightness_probe(seconds, stop):
    """Bounded opt-in Linux test. Keep only validated brightness transitions."""
    import select
    import time
    from protocol import decode

    seen = 0
    levels = []
    mixed = False
    signature = None
    buf = bytearray(33)
    with _verified_fd(_linux_node(), os.O_RDONLY | os.O_NONBLOCK) as fd:
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0 and not stop.is_set():
            if not select.select([fd], [], [], min(left, .2))[0]:
                continue
            try:
                size = os.readv(fd, [buf])
                if not size:
                    raise OSError('Lyra bağlantısı kesildi')
                if buf[0] != 15:
                    continue
                seen += 1
                if size != 32 or buf[1] != 32:
                    continue
                try:
                    mode, direction, brightness, speed, color = decode(memoryview(buf)[:size])
                except ValueError:
                    continue
                current = mode, direction, speed, color
                if signature is None:
                    signature = current
                if current != signature:
                    mixed = True
                if not levels or levels[-1] != brightness:
                    levels.append(brightness)
                if len(levels) >= 10:
                    break
            except BlockingIOError:
                continue
            finally:
                buf[:] = bytes(len(buf))
    if not seen:
        return 'Üretici bildirimi gelmedi.'
    if not levels:
        return f'{seen} üretici bildirimi geldi. Bilinen RGB biçimiyle eşleşme yok.'
    seq = ' → '.join(f'%{n*25}' for n in levels)
    if mixed:
        return 'Başka RGB alanları da değişti. Parlaklık tek başına doğrulanamadı.'
    return 'RGB biçimi eşleşti. Olası parlaklık sırası  ' + seq


def pattern_probe(seconds, stop, prompt):
    """Compare six vendor notifications in memory. Never export report data."""
    import select
    import time
    steps = (1, -1, -1, 1, 1, -1)
    # Three groups for relative levels, two for up/down. Keep only bit
    # intersections and unions to reject bits varying within a group.
    groups = [[255] * 31 + [0] * 31 for _ in range(5)]
    buf = bytearray(33)
    count = level = 0
    try:
        with _verified_fd(_linux_node(), os.O_RDONLY | os.O_NONBLOCK) as fd:
            end = time.monotonic() + seconds
            while count < len(steps):
                if stop.is_set():
                    return 'İptal edildi.'
                delta = steps[count]
                prompt(f'{count+1}/6   ·   Fn ile parlaklığı bir kademe ' +
                       ('ARTIR' if delta > 0 else 'AZALT') + '. Sonraki mesajı bekle.')
                while True:
                    left = end - time.monotonic()
                    if left <= 0:
                        return f'{count}/6 bildirim. Süre doldu. Sonuç belirsiz.'
                    if stop.is_set():
                        return 'İptal edildi.'
                    if not select.select([fd], [], [], min(left, .2))[0]:
                        continue
                    try:
                        n = os.readv(fd, [buf])
                        if not n:
                            raise OSError('Lyra bağlantısı kesildi')
                        if buf[0] != 15:
                            continue
                        if n != 32:
                            return 'Beklenmeyen bildirim uzunluğu. Test durdu.'
                        level += delta
                        for group in (groups[level+1], groups[3+int(delta>0)]):
                            for j in range(31):
                                group[j] &= buf[j+1]
                                group[j+31] |= buf[j+1]
                        count += 1
                        break
                    except BlockingIOError:
                        continue
                    finally:
                        buf[:] = bytes(33)
        return _pattern_summary(groups)
    finally:
        for group in groups:
            group[:] = [0] * 62


def _pattern_summary(groups):
    levels, directions, different = [], [], []
    for j in range(31):
        lo, mid, hi, down, up = (g[j] for g in groups)
        stable = 255
        for g in groups[:3]:
            stable &= ~(g[j] ^ g[j+31])
        if len({x & stable for x in (lo, mid, hi)}) == 3:
            levels.append(str(j+1))
        if (down ^ up) & ~(down ^ groups[3][j+31]) & ~(up ^ groups[4][j+31]):
            directions.append(str(j+1))
        if any(g[j] != lo or g[j+31] != lo for g in groups):
            different.append(str(j+1))
    if not different:
        return '6 bildirim aynı. Seviye veya yön ayrımı görülmedi.'
    def positions(items):
        return ', '.join(items[:6]) + (' …' if len(items)>6 else '') or 'yok'
    return ('6 bildirim karşılaştırıldı. Aday bayt konumları (0 tabanlı)\n'
            f'Seviye  {positions(levels)}\nYön  {positions(directions)}\n'
            f'Değişen  {positions(different)}')


def fn_stream():
    if sys.platform == "win32":
        return _windows_reader()
    return _verified_fd(_linux_node(), os.O_RDONLY | os.O_NONBLOCK)


def fn_sample(fd):
    """Return only the candidate byte and a fingerprint of the fixed fields."""
    buf = bytearray(33)
    try:
        n = fd.read_into(buf) if sys.platform == "win32" else os.readv(fd, [buf])
        if n is None:
            return None
        if not n:
            raise OSError('Lyra bağlantısı kesildi')
        if buf[0] != 15:
            return None
        if n != 32:
            raise ValueError('Bildirim uzunluğu değişti.')
        code = buf[10]
        buf[10] = 0
        return hashlib.sha256(buf[:32]).digest(), code
    except BlockingIOError:
        return None
    finally:
        buf[:] = bytes(33)


class FnLevels:
    # From the middle to max, down to off, back to the middle.
    sequence = (3,4,3,2,1,0,1,2)
    def __init__(self):
        self.index = 0
        self.codes = {}
        self.signature = None

    @property
    def ready(self):
        return self.index == len(self.sequence)

    def prompt(self):
        change = 'ARTIR' if self.index in (0,1,6,7) else 'AZALT'
        return f'{self.index+1}/8   ·   Parlaklığı bir kademe {change}'

    def accept(self, signature, code):
        if self.signature is None:
            self.signature = signature
        if self.signature != signature:
            raise ValueError('Başka bir ayar değişti. Takip durdu.')
        if self.ready:
            if code not in self.codes:
                raise ValueError('Bilinmeyen kademe. Takip durdu.')
            return self.codes[code]
        level = self.sequence[self.index]
        if self.codes.get(code,level)!=level or (code not in self.codes and level in self.codes.values()):
            raise ValueError(f'{self.index+1}. adım eşleşmedi. Orta seviyeden tekrar dene.')
        self.codes[code] = level
        self.index += 1
        return level if self.ready else None
