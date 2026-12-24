"""Output only. Scan does not request write access."""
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


def windows(report):
    _validate_report(report)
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
    h = c.c_void_p(k.CreateFileW(paths[0], 0x40000000 if report else 0,
                                3, None, 3, 0, None))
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
        if report and not hid.HidD_SetOutputReport(h, c.create_string_buffer(report,32), 32):
            raise c.WinError()
    finally:
        k.CloseHandle(h)


def linux(report):
    _validate_report(report)
    import fcntl
    import stat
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
    if report:
        dev_path = _DEV_ROOT / nodes[0].name
        flags = os.O_WRONLY | os.O_NOFOLLOW | getattr(os, 'O_CLOEXEC', 0)
        try:
            fd = os.open(dev_path, flags)
        except PermissionError as exc:
            raise PermissionError(
                f"{dev_path} erişim izni yok (root olmadan çalıştırın). "
                "69-lyra-rgb.rules udev kuralını /etc/udev/rules.d/ içine kurup "
                "'sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=hidraw' çalıştırın."
            ) from exc
        try:
            major, minor = map(int, (nodes[0] / 'dev').read_text().strip().split(':'))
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
            if os.write(fd, report) != 32:
                raise OSError("Eksik aktarım")
        finally:
            os.close(fd)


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

