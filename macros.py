"""Local macro drafts and Windows-only shortcut playback. No keystroke logging or device access."""
import json
import sys
import time
try:
    import tkinter as tk
    from tkinter import ttk, messagebox, simpledialog
except ImportError:
    tk = ttk = messagebox = simpledialog = None
from keyboard_view import KEY_IDS

KEYS = KEY_IDS + tuple(f'F{i}' for i in range(1, 13)) + ('↑', '↓', '←', '→')
PLAYABLE_KEYS = tuple(k for k in KEYS if k != 'Fn')
ACTIONS = ('Bas ve bırak', 'Basılı tut', 'Bırak')
ACTION_LABELS = {
    'Basılı tut': '↓  Basılı tut',
    'Bırak': '↑  Bırak',
    'Bas ve bırak': '⇅  Bas ve bırak',
}

# PS/2 Set 1 scan codes, extended flag, and Windows TR-Q (0000041F) virtual keys.
WIN_KEYS = {
    'Esc': (0x01, False, 0x1B), '1': (0x02, False, 0x31), '2': (0x03, False, 0x32),
    '3': (0x04, False, 0x33), '4': (0x05, False, 0x34), '5': (0x06, False, 0x35),
    '6': (0x07, False, 0x36), '7': (0x08, False, 0x37), '8': (0x09, False, 0x38),
    '9': (0x0A, False, 0x39), '0': (0x0B, False, 0x30), '*': (0x0C, False, 0xDF),
    '-': (0x0D, False, 0xBD), 'Backspace': (0x0E, False, 0x08),
    'Tab': (0x0F, False, 0x09), 'Q': (0x10, False, 0x51), 'W': (0x11, False, 0x57),
    'E': (0x12, False, 0x45), 'R': (0x13, False, 0x52), 'T': (0x14, False, 0x54),
    'Y': (0x15, False, 0x59), 'U': (0x16, False, 0x55), 'I': (0x17, False, 0x49),
    'O': (0x18, False, 0x4F), 'P': (0x19, False, 0x50), 'Ğ': (0x1A, False, 0xDB),
    'Ü': (0x1B, False, 0xDD), 'Enter': (0x1C, False, 0x0D),
    'Caps': (0x3A, False, 0x14), 'A': (0x1E, False, 0x41), 'S': (0x1F, False, 0x53),
    'D': (0x20, False, 0x44), 'F': (0x21, False, 0x46), 'G': (0x22, False, 0x47),
    'H': (0x23, False, 0x48), 'J': (0x24, False, 0x4A), 'K': (0x25, False, 0x4B),
    'L': (0x26, False, 0x4C), 'Ş': (0x27, False, 0xBA), 'İ': (0x28, False, 0xDE),
    ',': (0x2B, False, 0xBC),
    'LShift': (0x2A, False, 0xA0), '<': (0x56, False, 0xE2), 'Z': (0x2C, False, 0x5A),
    'X': (0x2D, False, 0x58), 'C': (0x2E, False, 0x43), 'V': (0x2F, False, 0x56),
    'B': (0x30, False, 0x42), 'N': (0x31, False, 0x4E), 'M': (0x32, False, 0x4D),
    'Ö': (0x33, False, 0xBF), 'Ç': (0x34, False, 0xDC), '.': (0x35, False, 0xBE),
    'RShift': (0x36, False, 0xA1),
    'LCtrl': (0x1D, False, 0xA2), 'Win': (0x5B, True, 0x5B), 'Alt': (0x38, False, 0xA4),
    'Space': (0x39, False, 0x20), 'AltGr': (0x38, True, 0xA5), 'Menu': (0x5D, True, 0x5D),
    'RCtrl': (0x1D, True, 0xA3),
    'F1': (0x3B, False, 0x70), 'F2': (0x3C, False, 0x71), 'F3': (0x3D, False, 0x72),
    'F4': (0x3E, False, 0x73), 'F5': (0x3F, False, 0x74), 'F6': (0x40, False, 0x75),
    'F7': (0x41, False, 0x76), 'F8': (0x42, False, 0x77), 'F9': (0x43, False, 0x78),
    'F10': (0x44, False, 0x79), 'F11': (0x57, False, 0x7A), 'F12': (0x58, False, 0x7B),
    '↑': (0x48, True, 0x26), '↓': (0x50, True, 0x28), '←': (0x4B, True, 0x25), '→': (0x4D, True, 0x27),
}

F_KEYS = tuple(f'F{i}' for i in range(1, 13))
MOD_HOTKEY_KEYS = F_KEYS + tuple('1234567890QWERTYUIOPASDFGHJKLZXCVBNM') + ('Space', 'Tab', '↑', '↓', '←', '→')
HOTKEY_MODS = (
    ('Yok', 0),
    ('Tek tuş', 0),
    ('Ctrl+Alt', 0x0003),
    ('Ctrl+Shift', 0x0006),
    ('Alt+Shift', 0x0005),
    ('Ctrl+Alt+Shift', 0x0007),
)
_MOD_MASKS = {label: mask for label, mask in HOTKEY_MODS if mask}
_SC_TO_KEY = {sc: k for k, (sc, ext, _) in WIN_KEYS.items() if not ext}
_TR_VK_TO_KEY = {vk: k for k, (_, _, vk) in WIN_KEYS.items()}
_KEYSYM_MAP = {
    'Escape': 'Esc', 'BackSpace': 'Backspace', 'Tab': 'Tab', 'ISO_Left_Tab': 'Tab',
    'Return': 'Enter', 'KP_Enter': 'Enter', 'Caps_Lock': 'Caps', 'space': 'Space',
    'Control_L': 'LCtrl', 'Control_R': 'RCtrl',
    'Alt_L': 'Alt', 'Meta_L': 'Alt',
    'Alt_R': 'AltGr', 'ISO_Level3_Shift': 'AltGr', 'Meta_R': 'AltGr', 'Mode_switch': 'AltGr',
    'Shift_L': 'LShift', 'Shift_R': 'RShift',
    'Super_L': 'Win', 'Super_R': 'Win', 'Win_L': 'Win', 'Win_R': 'Win',
    'Menu': 'Menu', 'Apps': 'Menu',
    'Up': '↑', 'Down': '↓', 'Left': '←', 'Right': '→',
    **{f'F{i}': f'F{i}' for i in range(1, 13)},
    'gbreve': 'Ğ', 'Gbreve': 'Ğ', 'udiaeresis': 'Ü', 'Udiaeresis': 'Ü',
    'scedilla': 'Ş', 'Scedilla': 'Ş', 'idotless': 'I', 'Iabovedot': 'İ',
    'odiaeresis': 'Ö', 'Odiaeresis': 'Ö', 'ccedilla': 'Ç', 'Ccedilla': 'Ç',
    'asterisk': '*', 'minus': '-', 'comma': ',', 'period': '.',
    'less': '<', 'greater': '<',
}
_CHAR_MAP = {
    'ğ': 'Ğ', 'Ğ': 'Ğ', 'ü': 'Ü', 'Ü': 'Ü', 'ş': 'Ş', 'Ş': 'Ş',
    'ı': 'I', 'İ': 'İ', 'ö': 'Ö', 'Ö': 'Ö', 'ç': 'Ç', 'Ç': 'Ç',
    '*': '*', '-': '-', ',': ',', '.': '.', '<': '<', '>': '<',
}
# X11/XWayland evdev+8 hardware keycodes for Turkish-Q physical keys (fallback for shifted/AltGr symbols).
_X11_KC_MAP = {
    9: 'Esc', 10: '1', 11: '2', 12: '3', 13: '4', 14: '5', 15: '6', 16: '7', 17: '8', 18: '9', 19: '0',
    20: '*', 21: '-', 22: 'Backspace', 23: 'Tab',
    24: 'Q', 25: 'W', 26: 'E', 27: 'R', 28: 'T', 29: 'Y', 30: 'U', 31: 'I', 32: 'O', 33: 'P',
    34: 'Ğ', 35: 'Ü', 36: 'Enter', 37: 'LCtrl',
    38: 'A', 39: 'S', 40: 'D', 41: 'F', 42: 'G', 43: 'H', 44: 'J', 45: 'K', 46: 'L',
    47: 'Ş', 48: 'İ', 50: 'LShift', 51: ',',
    52: 'Z', 53: 'X', 54: 'C', 55: 'V', 56: 'B', 57: 'N', 58: 'M',
    59: 'Ö', 60: 'Ç', 61: '.', 62: 'RShift', 64: 'Alt', 65: 'Space', 66: 'Caps',
    **{67 + i: f'F{i + 1}' for i in range(10)},
    94: '<', 95: 'F11', 96: 'F12',
    105: 'RCtrl', 108: 'AltGr', 111: '↑', 113: '←', 114: '→', 116: '↓',
    133: 'Win', 134: 'Win', 135: 'Menu',
}
_HINT_IDLE = 'Yerel makro   ·   Tuşları listeden ekle veya ● Kayıt ile klavyeden basarak süreleriyle kaydet.'
_HINT_REC = '●  KAYIT AÇIK   ·   Klavyeden tuşlara bas (basım ve bekleme süreleri otomatik ölçülür). Bitince ■ Kaydı durdur.'


def event_to_key(event, is_down=True, active_down=()):
    ks = getattr(event, 'keysym', '') or ''
    kc = getattr(event, 'keycode', 0) or 0
    if sys.platform == 'win32' and kc > 0:
        import ctypes as c
        u32 = c.windll.user32
        if kc == 0x10:
            r_down = bool(u32.GetKeyState(0xA1) & 0x8000)
            if is_down:
                return 'RShift' if (ks == 'Shift_R' or r_down) else 'LShift'
            if 'RShift' in active_down and 'LShift' not in active_down:
                return 'RShift'
            if 'LShift' in active_down and 'RShift' not in active_down:
                return 'LShift'
            return 'RShift' if (not r_down and 'RShift' in active_down) else 'LShift'
        if kc == 0x11:
            return 'RCtrl' if ks == 'Control_R' else 'LCtrl'
        if kc == 0x12:
            return 'AltGr' if ks in ('Alt_R', 'ISO_Level3_Shift') else 'Alt'
        if kc in (0x5B, 0x5C):
            return 'Win'
        if kc == 0x5D:
            return 'Menu'
        if kc in (0x25, 0x26, 0x27, 0x28):
            return {0x25: '←', 0x26: '↑', 0x27: '→', 0x28: '↓'}[kc]
        if ks in _KEYSYM_MAP and ks not in ('i', 'I'):
            return _KEYSYM_MAP[ks]
        sc = u32.MapVirtualKeyW(kc, 0)
        if sc in _SC_TO_KEY:
            return _SC_TO_KEY[sc]
        if kc in _TR_VK_TO_KEY:
            return _TR_VK_TO_KEY[kc]
    if sys.platform != 'win32' and ks in ('i', 'I'):
        if kc in _X11_KC_MAP:
            return _X11_KC_MAP[kc]
        return 'I' if ks == 'I' else 'İ'
    if ks in _KEYSYM_MAP:
        return _KEYSYM_MAP[ks]
    if len(ks) == 1 and ('A' <= ks.upper() <= 'Z' or '0' <= ks <= '9') and ks.upper() in WIN_KEYS:
        return ks.upper()
    if sys.platform != 'win32' and kc in _X11_KC_MAP:
        return _X11_KC_MAP[kc]
    ch = getattr(event, 'char', '') or ''
    return _CHAR_MAP.get(ch)


def format_hotkey(mod_label, key):
    if mod_label == 'Yok':
        return ''
    if mod_label == 'Tek tuş':
        if key not in F_KEYS:
            raise ValueError('Tek tuş kısayolu yalnızca F1–F12 olabilir')
        return key
    if mod_label not in _MOD_MASKS or key not in MOD_HOTKEY_KEYS:
        raise ValueError('Geçersiz kısayol')
    return f'{mod_label}+{key}'


def parse_hotkey(spec):
    if not isinstance(spec, str):
        raise ValueError('Geçersiz kısayol')
    if not spec:
        return ('Yok', 'F9', 0, 0)
    if spec in F_KEYS:
        return ('Tek tuş', spec, 0, WIN_KEYS[spec][2])
    mod_label, sep, key = spec.rpartition('+')
    if not sep or mod_label not in _MOD_MASKS or key not in MOD_HOTKEY_KEYS:
        raise ValueError('Geçersiz kısayol')
    return (mod_label, key, _MOD_MASKS[mod_label], WIN_KEYS[key][2])


def _valid_steps(rows):
    return (isinstance(rows, list) and rows and all(
        isinstance(row, list) and len(row) == 3 and row[0] in KEYS and
        row[1] in ACTIONS and type(row[2]) is int and 0 <= row[2] <= 60000
        for row in rows))


def read(path):
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(raw, dict):
        raise ValueError()
    result = {}
    seen_hotkeys = set()
    for name, entry in raw.items():
        if not isinstance(name, str) or not name.strip() or name == 'Yeni taslak':
            raise ValueError()
        if isinstance(entry, list):
            rows, hotkey = entry, ''
        elif isinstance(entry, dict) and set(entry).issubset({'steps', 'hotkey'}):
            rows = entry.get('steps')
            hotkey = entry.get('hotkey', '')
        else:
            raise ValueError()
        if not _valid_steps(rows):
            raise ValueError()
        parse_hotkey(hotkey)
        if hotkey:
            if hotkey in seen_hotkeys:
                raise ValueError()
            seen_hotkeys.add(hotkey)
        result[name] = ([row[:] for row in rows], hotkey)
    return result


def serialize(data):
    return {
        name: ({'steps': steps, 'hotkey': hk} if hk else steps)
        for name, (steps, hk) in data.items()
    }


class NullMacroHost:
    supported = False

    def send(self, key, down):
        raise OSError('Bu sistemde yerel oynatma desteklenmiyor')

    def sync_hotkeys(self, bindings, callback):
        return []

    def close(self):
        pass


class WinMacroHost:
    """Windows RegisterHotKey (single registered shortcut only) + SendInput playback."""
    supported = True

    def __init__(self):
        import ctypes as c
        from ctypes import wintypes as wt
        self._c = c
        self._wt = wt
        u32 = c.WinDLL('user32', use_last_error=True)
        k32 = c.WinDLL('kernel32', use_last_error=True)

        ulong_ptr = c.c_size_t

        class MOUSEINPUT(c.Structure):
            _fields_ = [('dx', wt.LONG), ('dy', wt.LONG), ('mouseData', wt.DWORD),
                        ('dwFlags', wt.DWORD), ('time', wt.DWORD), ('dwExtraInfo', ulong_ptr)]

        class KEYBDINPUT(c.Structure):
            _fields_ = [('wVk', wt.WORD), ('wScan', wt.WORD), ('dwFlags', wt.DWORD),
                        ('time', wt.DWORD), ('dwExtraInfo', ulong_ptr)]

        class HARDWAREINPUT(c.Structure):
            _fields_ = [('uMsg', wt.DWORD), ('wParamL', wt.WORD), ('wParamH', wt.WORD)]

        class _INPUT_U(c.Union):
            _fields_ = [('mi', MOUSEINPUT), ('ki', KEYBDINPUT), ('hi', HARDWAREINPUT)]

        class INPUT(c.Structure):
            _anonymous_ = ('u',)
            _fields_ = [('type', wt.DWORD), ('u', _INPUT_U)]

        WNDPROC = c.WINFUNCTYPE(c.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

        class WNDCLASSW(c.Structure):
            _fields_ = [('style', wt.UINT), ('lpfnWndProc', WNDPROC), ('cbClsExtra', c.c_int),
                        ('cbWndExtra', c.c_int), ('hInstance', wt.HINSTANCE), ('hIcon', wt.HICON),
                        ('hCursor', wt.HANDLE), ('hbrBackground', wt.HBRUSH),
                        ('lpszMenuName', wt.LPCWSTR), ('lpszClassName', wt.LPCWSTR)]

        u32.DefWindowProcW.argtypes = (wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
        u32.DefWindowProcW.restype = c.c_ssize_t
        u32.RegisterClassW.argtypes = (c.POINTER(WNDCLASSW),)
        u32.RegisterClassW.restype = wt.ATOM
        u32.UnregisterClassW.argtypes = (wt.LPCWSTR, wt.HINSTANCE)
        u32.UnregisterClassW.restype = wt.BOOL
        u32.CreateWindowExW.argtypes = (
            wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
            c.c_int, c.c_int, c.c_int, c.c_int,
            wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID,
        )
        u32.CreateWindowExW.restype = wt.HWND
        u32.DestroyWindow.argtypes = (wt.HWND,)
        u32.DestroyWindow.restype = wt.BOOL
        u32.RegisterHotKey.argtypes = (wt.HWND, c.c_int, wt.UINT, wt.UINT)
        u32.RegisterHotKey.restype = wt.BOOL
        u32.UnregisterHotKey.argtypes = (wt.HWND, c.c_int)
        u32.UnregisterHotKey.restype = wt.BOOL
        u32.MapVirtualKeyW.argtypes = (c.c_uint, c.c_uint)
        u32.MapVirtualKeyW.restype = c.c_uint
        u32.SendInput.argtypes = (c.c_uint, c.POINTER(INPUT), c.c_int)
        u32.SendInput.restype = c.c_uint
        k32.GetModuleHandleW.argtypes = (wt.LPCWSTR,)
        k32.GetModuleHandleW.restype = wt.HMODULE

        self._u32, self._k32 = u32, k32
        self._INPUT, self._KEYBDINPUT = INPUT, KEYBDINPUT
        self._WNDPROC, self._WNDCLASSW = WNDPROC, WNDCLASSW
        self._hwnd = None
        self._cls_name = f'LyraMacroMsg_{id(self)}'
        self._hinst = None
        self._proc = None
        self._id_to_name = {}
        self._callback = None

    def _ensure_window(self):
        if self._hwnd is not None:
            return True
        c, wt = self._c, self._wt

        @self._WNDPROC
        def wnd_proc(hwnd, msg, wp, lp):
            if msg == 0x0312:
                name = self._id_to_name.get(int(wp))
                if name and self._callback is not None:
                    self._callback(name)
                return 0
            return self._u32.DefWindowProcW(hwnd, msg, wp, lp)

        self._proc = wnd_proc
        self._hinst = self._k32.GetModuleHandleW(None)
        wc = self._WNDCLASSW(0, self._proc, 0, 0, self._hinst, None, None, None, None, self._cls_name)
        if not self._u32.RegisterClassW(c.byref(wc)):
            return False
        hwnd = self._u32.CreateWindowExW(
            0, self._cls_name, '', 0, 0, 0, 0, 0,
            wt.HWND(-3), None, self._hinst, None,
        )
        if not hwnd:
            self._u32.UnregisterClassW(self._cls_name, self._hinst)
            return False
        self._hwnd = hwnd
        return True

    def _vk(self, key):
        sc, ext, fallback = WIN_KEYS[key]
        return self._u32.MapVirtualKeyW((0xE000 | sc) if ext else sc, 3) or fallback

    def send(self, key, down):
        if key not in WIN_KEYS:
            raise OSError(f'{key} tuşu işletim sistemine gönderilemez')
        sc, ext, fallback = WIN_KEYS[key]
        vk = self._u32.MapVirtualKeyW((0xE000 | sc) if ext else sc, 3) or fallback
        flags = (0x0001 if ext else 0) | (0 if down else 0x0002)
        inp = self._INPUT(type=1, ki=self._KEYBDINPUT(wVk=vk, wScan=sc, dwFlags=flags, time=0, dwExtraInfo=0))
        if self._u32.SendInput(1, self._c.byref(inp), self._c.sizeof(self._INPUT)) != 1:
            raise OSError('Tuş gönderilemedi')

    def _unregister_all(self):
        if self._hwnd is not None:
            for hk_id in list(self._id_to_name):
                self._u32.UnregisterHotKey(self._hwnd, hk_id)
        self._id_to_name.clear()

    def sync_hotkeys(self, bindings, callback):
        self._unregister_all()
        self._callback = callback
        if not bindings:
            return []
        if not self._ensure_window():
            return [f'{name} ({hk})' for name, hk in bindings.items()]
        failed = []
        for idx, (name, hk) in enumerate(bindings.items(), 1):
            _, key, mask, _ = parse_hotkey(hk)
            if self._u32.RegisterHotKey(self._hwnd, idx, mask | 0x4000, self._vk(key)):
                self._id_to_name[idx] = name
            else:
                failed.append(f'{name} ({hk})')
        return failed

    def close(self):
        self._unregister_all()
        if self._hwnd is not None:
            self._u32.DestroyWindow(self._hwnd)
            self._u32.UnregisterClassW(self._cls_name, self._hinst)
            self._hwnd = None


_FrameBase = ttk.Frame if ttk is not None else object


class MacroEditor(_FrameBase):
    def __init__(self, parent, path, persist, boxes, host=None, lead_ms=1200, clock=time.monotonic):
        if ttk is None:
            raise RuntimeError('Tkinter is required for MacroEditor')
        super().__init__(parent, padding=(20, 12))
        self.path, self.persist = path, persist
        self.host = (WinMacroHost() if sys.platform == 'win32' else NullMacroHost()) if host is None else host
        self.lead_ms = lead_ms
        self._clock = clock
        self.current, self.steps, self.hotkey = '', [], ''
        self.saved = {}
        self.locked = False
        self._timer = None
        self._playing = None
        self._held = []
        self._last_inject = 0.0
        self._recording = False
        self._rec_last_t = None
        self._rec_last_idx = None
        self._rec_down = []
        try:
            self.saved = read(path)
        except (ValueError, OSError, RecursionError):
            self.locked = True

        self._capture = tk.Frame(self, width=0, height=0, highlightthickness=0, bd=0, takefocus=1)
        self._capture.place(x=-10, y=-10, width=1, height=1)
        rec_tag = f'LyraRec_{id(self)}'
        self.bind_class(rec_tag, '<KeyPress>', self._on_key_press)
        self.bind_class(rec_tag, '<KeyRelease>', self._on_key_release)
        self._capture.bindtags((rec_tag, str(self._capture), 'Frame', 'all'))

        def bar():
            frame = ttk.Frame(self)
            frame.pack(fill='x', pady=4)
            return frame

        def combo(frame, values, width, expand=True):
            w = ttk.Combobox(frame, values=values, state='readonly', width=width, exportselection=False)
            w.pack(side='left', padx=(0, 8), fill='x' if expand else 'none', expand=expand)
            boxes.append(w)
            if values:
                w.current(0)
            return w

        def button(frame, text, cmd, style='TButton'):
            w = ttk.Button(frame, text=text, command=cmd, style=style)
            w.pack(side='left', padx=(5, 0))
            return w

        head = bar()
        self.library = combo(head, list(self.saved), 14)
        self.library.set('Yeni taslak')
        self.library.bind('<<ComboboxSelected>>', lambda e: self.open(self.library.get()))
        button(head, '+ Yeni', lambda: self.open(''))
        button(head, 'Taslağı sil', self.delete)
        button(head, 'Kaydet', self.save, 'Go.TButton')
        self.hint_label = ttk.Label(self, text=_HINT_IDLE, style='Dim.TLabel')
        self.hint_label.pack(anchor='w', pady=4)
        table = bar()
        table.pack_configure(fill='both', expand=True)
        self.tree = t = ttk.Treeview(table, columns=('n', 'key', 'action', 'delay'), show='headings', height=5, selectmode='browse')
        for col, label, width in zip(t['columns'], ('Adım', 'Tuş', 'İşlem', 'Sonraki bekleme'), (60, 110, 175, 145)):
            t.heading(col, text=label, anchor='w')
            t.column(col, width=width, anchor='w')
        scroll = ttk.Scrollbar(table, command=t.yview)
        t.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        t.pack(fill='both', expand=True)
        t.bind('<<TreeviewSelect>>', self.select)

        controls = bar()
        self.key = combo(controls, PLAYABLE_KEYS, 8)
        self.key.set('A')
        self.action = combo(controls, ACTIONS, 12)
        ttk.Label(controls, text='Bekleme (ms)  ').pack(side='left')
        self.delay = ttk.Entry(controls, width=7)
        self.delay.insert(0, '50')
        self.delay.pack(side='left')
        self.delay.bind('<Button-1>', lambda e: self.stop_record())
        button(controls, 'Ekle', self.add, 'Go.TButton')
        button(controls, 'Güncelle', lambda: self.add(True))

        assign = bar()
        ttk.Label(assign, text='Kısayol  ').pack(side='left')
        self.mod_box = combo(assign, [m for m, _ in HOTKEY_MODS], 13, expand=False)
        self.hk_box = combo(assign, F_KEYS, 6, expand=False)
        self.hk_box.set('F9')
        self.mod_box.bind('<<ComboboxSelected>>', lambda e: self._mod_changed())
        self.hk_box.bind('<<ComboboxSelected>>', lambda e: self._hk_changed())
        self.hk_active = tk.BooleanVar(self, value=bool(self.host.supported))
        self.hk_toggle = ttk.Checkbutton(assign, text='Kısayol etkin', variable=self.hk_active, command=self._toggle_hotkeys)
        self.hk_toggle.pack(side='left', padx=(4, 0))
        self.play_btn = button(assign, '▶ Oynat', self.toggle_play, 'Go.TButton')
        self.play_btn.pack_configure(side='right')
        self.rec_btn = ttk.Button(assign, text='● Kayıt', command=self.toggle_record, takefocus=False)
        self.rec_btn.pack(side='right', padx=(5, 0))
        if not self.host.supported:
            self.hk_toggle['state'] = 'disabled'
            self.play_btn['state'] = 'disabled'

        edit = bar()
        button(edit, '↑ Yukarı', lambda: self.move(-1))
        button(edit, '↓ Aşağı', lambda: self.move(1))
        button(edit, 'Adımı sil', lambda: self.move(0))
        button(edit, 'Temizle', self.clear_steps)
        self.note = ttk.Label(edit, style='Status.TLabel')
        self.note.pack(side='right')

        self._set_hotkey_ui('')
        self.draw()
        failed = self._sync_hotkeys()
        if failed:
            self.note['text'] = 'Kısayol kaydedilemedi: ' + ', '.join(failed)
        self.bind('<Unmap>', lambda e: self.stop_record() if e.widget is self else None)
        self.winfo_toplevel().bind('<FocusOut>', lambda e: self.after_idle(self._check_app_focus), add='+')
        self.bind('<Destroy>', lambda e: self.shutdown() if e.widget is self else None)

    def _set_hotkey_ui(self, spec):
        mod_label, key, _, _ = parse_hotkey(spec)
        self.mod_box.set(mod_label)
        if mod_label == 'Yok':
            self.hk_box['values'] = F_KEYS
            self.hk_box.set('F9')
            self.hk_box['state'] = 'disabled'
        elif mod_label == 'Tek tuş':
            self.hk_box['values'] = F_KEYS
            self.hk_box['state'] = 'readonly'
            self.hk_box.set(key)
        else:
            self.hk_box['values'] = MOD_HOTKEY_KEYS
            self.hk_box['state'] = 'readonly'
            self.hk_box.set(key)
        self.hotkey = spec

    def _get_hotkey_ui(self):
        return format_hotkey(self.mod_box.get(), self.hk_box.get())

    def _mod_changed(self):
        self.stop_record()
        mod = self.mod_box.get()
        cur = self.hk_box.get()
        if mod == 'Yok':
            self.hk_box['state'] = 'disabled'
        elif mod == 'Tek tuş':
            self.hk_box['values'] = F_KEYS
            self.hk_box['state'] = 'readonly'
            self.hk_box.set(cur if cur in F_KEYS else 'F9')
        else:
            self.hk_box['values'] = MOD_HOTKEY_KEYS
            self.hk_box['state'] = 'readonly'
            self.hk_box.set(cur if cur in MOD_HOTKEY_KEYS else 'F9')
        self.hotkey = self._get_hotkey_ui()
        self.draw()

    def _hk_changed(self):
        self.stop_record()
        self.hotkey = self._get_hotkey_ui()
        self.draw()

    def _sync_hotkeys(self):
        if not self.host.supported or not self.hk_active.get():
            return self.host.sync_hotkeys({}, self._on_hotkey)
        bindings = {name: hk for name, (_, hk) in self.saved.items() if hk}
        return self.host.sync_hotkeys(bindings, self._on_hotkey)

    def _toggle_hotkeys(self):
        failed = self._sync_hotkeys()
        if failed:
            self.note['text'] = 'Kısayol kaydedilemedi: ' + ', '.join(failed)
        else:
            self.draw()

    def dirty(self):
        return (self.steps, self._get_hotkey_ui()) != self.saved.get(self.current, ([], ''))

    def discard(self):
        return not self.dirty() or messagebox.askyesno('Makrolar', 'Kaydedilmeyen değişiklikler silinsin mi?', parent=self)

    def open(self, name):
        self.stop_record()
        if self.discard():
            self.current = name
            steps, hk = self.saved.get(name, ([], ''))
            self.steps = [row[:] for row in steps]
            self._set_hotkey_ui(hk)
            self.draw()
        self.library.set(self.current or 'Yeni taslak')

    def draw(self, index=None):
        t = self.tree
        t.delete(*t.get_children())
        for i, (key, action, ms) in enumerate(self.steps):
            t.insert('', 'end', iid=str(i), values=(i + 1, key, ACTION_LABELS.get(action, action), f'⏱ {ms} ms'))
        if self.steps and index is not None:
            item = str(min(index, len(self.steps) - 1))
            t.selection_set(item)
            t.see(item)
        hk = self._get_hotkey_ui()
        hk_text = f'  ·  {hk}' if hk else ''
        self.note['text'] = (
            'Dosya okunamadı · Kayıt kapalı' if self.locked else
            f'{len(self.steps)} adım  ·  {sum(x[2] for x in self.steps)} ms{hk_text}' +
            ('  ·  Kaydedilmedi' if self.dirty() else '')
        )

    def index(self):
        return int(self.tree.selection()[0]) if self.tree.selection() else None

    def select(self, event):
        i = self.index()
        if i is not None:
            key, action, delay = self.steps[i]
            self.key.set(key)
            self.action.set(action)
            self.delay.delete(0, 'end')
            self.delay.insert(0, str(delay))

    def add(self, update=False):
        self.stop_record()
        value = self.delay.get().strip()
        if not value.isdecimal() or len(value) > 5 or int(value) > 60000:
            self.note['text'] = '0–60000 ms gir'
            return
        i = self.index() if update else len(self.steps)
        if i is None:
            self.note['text'] = 'Bir adım seç'
            return
        self.steps[i:i + 1] = [[self.key.get(), self.action.get(), int(value)]]
        self.draw(i)

    def move(self, delta):
        self.stop_record()
        i = self.index()
        if i is None or not 0 <= i + delta < len(self.steps):
            return
        row = self.steps.pop(i)
        if delta:
            self.steps.insert(i + delta, row)
        self.draw(i + delta)

    def commit(self, data, name):
        if self.locked:
            return
        try:
            if read(self.path) != self.saved:
                raise ValueError()
            self.persist(self.path, json.dumps(serialize(data), ensure_ascii=False, indent=2))
        except (OSError, ValueError, RecursionError):
            self.note['text'] = 'Dosya değişti veya yazılamadı'
            return
        self.saved, self.current = data, name
        self.library['values'] = list(data)
        self.library.set(name or 'Yeni taslak')
        steps, hk = data.get(name, ([], ''))
        self.steps = [row[:] for row in steps]
        self._set_hotkey_ui(hk)
        self.draw()
        failed = self._sync_hotkeys()
        msg = 'Kaydedildi' if name else 'Taslak silindi'
        if failed:
            msg += ' · Kısayol kaydedilemedi: ' + ', '.join(failed)
        self.note['text'] = msg

    def clear_steps(self):
        self.stop_record(silent=True)
        self.stop_play(silent=True)
        if self.steps:
            self.steps.clear()
            self.draw()

    def save(self):
        self.stop_record()
        if not self.steps:
            self.note['text'] = 'Önce bir adım ekle'
            return
        hk = self._get_hotkey_ui()
        name = self.current or (simpledialog.askstring('Makrolar', 'Makro adı', parent=self) or '').strip()
        if not name:
            return
        if not self.current and (name in self.saved or name == 'Yeni taslak'):
            self.note['text'] = 'Başka bir ad seç'
            return
        if hk and any(k != name and v[1] == hk for k, v in self.saved.items()):
            self.note['text'] = f'{hk} başka taslakta kayıtlı'
            return
        self.commit({**self.saved, name: ([row[:] for row in self.steps], hk)}, name)

    def delete(self):
        self.stop_record()
        if self.current and messagebox.askyesno('Makrolar', f'{self.current} taslağı ve değişiklikleri silinsin mi?', parent=self):
            self.stop_play(silent=True)
            self.commit({k: v for k, v in self.saved.items() if k != self.current}, '')

    def _check_app_focus(self):
        if self._recording and self.winfo_exists() and self.focus_displayof() is None:
            self.stop_record()

    def toggle_record(self):
        if self._recording:
            self.stop_record()
        else:
            self.start_record()

    def start_record(self):
        self.stop_play(silent=True)
        self._recording = True
        self._rec_last_t = None
        self._rec_last_idx = None
        self._rec_down.clear()
        self.host.sync_hotkeys({}, self._on_hotkey)
        self.rec_btn['text'] = '■ Kaydı durdur'
        self.hint_label.configure(text=_HINT_REC, style='Status.TLabel')
        self.note['text'] = 'Kayıt açık · Klavyeden tuşlara bas…'
        self._capture.focus_set()

    def _record_transition(self, key, is_down):
        if not self._recording or key is None:
            return 'break'
        if is_down:
            if key in self._rec_down:
                return 'break'
            now = self._clock()
            if self._rec_last_idx is not None and 0 <= self._rec_last_idx < len(self.steps):
                dt = min(60000, max(0, round((now - self._rec_last_t) * 1000)))
                self.steps[self._rec_last_idx][2] = dt
            self.steps.append([key, 'Basılı tut', 0])
            self._rec_down.append(key)
            self._rec_last_t = now
            self._rec_last_idx = len(self.steps) - 1
            self.key.set(key)
            self.action.set('Basılı tut')
            self.draw(self._rec_last_idx)
            self.note['text'] = f'Kaydediliyor · ↓ {key} ({len(self.steps)} adım)'
        else:
            if key not in self._rec_down:
                return 'break'
            now = self._clock()
            if self._rec_last_idx is not None and 0 <= self._rec_last_idx < len(self.steps):
                dt = min(60000, max(0, round((now - self._rec_last_t) * 1000)))
                self.steps[self._rec_last_idx][2] = dt
            self._rec_down.remove(key)
            self.steps.append([key, 'Bırak', 0])
            self._rec_last_t = now
            self._rec_last_idx = len(self.steps) - 1
            self.key.set(key)
            self.action.set('Bırak')
            self.draw(self._rec_last_idx)
            self.note['text'] = f'Kaydediliyor · ↑ {key} ({len(self.steps)} adım)'
        return 'break'

    def _on_key_press(self, event):
        if not self._recording:
            return None
        key = event_to_key(event, is_down=True, active_down=self._rec_down)
        return self._record_transition(key, True)

    def _on_key_release(self, event):
        if not self._recording:
            return None
        key = event_to_key(event, is_down=False, active_down=self._rec_down)
        return self._record_transition(key, False)

    def stop_record(self, silent=False):
        if not self._recording:
            return
        if self._rec_down:
            now = self._clock()
            if self._rec_last_idx is not None and 0 <= self._rec_last_idx < len(self.steps):
                dt = min(60000, max(0, round((now - self._rec_last_t) * 1000)))
                self.steps[self._rec_last_idx][2] = dt
            for k in reversed(self._rec_down):
                self.steps.append([k, 'Bırak', 0])
            self._rec_down.clear()
        self._recording = False
        self._rec_last_t = None
        self._rec_last_idx = None
        try:
            if self.rec_btn.winfo_exists():
                self.rec_btn['text'] = '● Kayıt'
            if self.hint_label.winfo_exists():
                self.hint_label.configure(text=_HINT_IDLE, style='Dim.TLabel')
        except tk.TclError:
            pass
        self._sync_hotkeys()
        if not silent:
            self.draw(len(self.steps) - 1 if self.steps else None)

    def toggle_play(self):
        self.stop_record()
        if self._playing is not None:
            self.stop_play()
        else:
            self.start_play(self.steps, self.current or 'Taslak', self.lead_ms)

    def start_play(self, steps, label_name, wait_ms):
        self.stop_record()
        if not self.host.supported:
            self.note['text'] = 'Bu sistemde yerel oynatma desteklenmiyor'
            return
        if not steps:
            self.note['text'] = 'Önce bir adım ekle'
            return
        for row in steps:
            if row[0] not in WIN_KEYS:
                self.note['text'] = f'{row[0]} tuşu işletim sistemine gönderilemez'
                return
        self.play_btn.focus_set()
        self.stop_play(silent=True)
        run_steps = [row[:] for row in steps]
        self._playing = label_name
        self.play_btn['text'] = '■ Durdur'
        if wait_ms > 0:
            self.note['text'] = f'{label_name} · Hedef pencereye geç…'
            self._timer = self.after(wait_ms, lambda: self._step(run_steps, 0))
        else:
            self._step(run_steps, 0)

    def _step(self, steps, i):
        self._timer = None
        if self._playing is None:
            return
        if i >= len(steps):
            self.stop_play(done=True)
            return
        key, action, delay = steps[i]
        try:
            self._last_inject = time.monotonic()
            if action == 'Bas ve bırak':
                self.host.send(key, True)
                self.host.send(key, False)
                if key in self._held:
                    self._held.remove(key)
            elif action == 'Basılı tut':
                self.host.send(key, True)
                if key not in self._held:
                    self._held.append(key)
            else:
                self.host.send(key, False)
                if key in self._held:
                    self._held.remove(key)
        except OSError as exc:
            self.stop_play(silent=True)
            self.note['text'] = str(exc)
            return
        self.note['text'] = f'Oynatılıyor: {self._playing} ({i + 1}/{len(steps)})'
        self._timer = self.after(delay, lambda: self._step(steps, i + 1))

    def stop_play(self, done=False, silent=False):
        if self._timer is not None:
            self.after_cancel(self._timer)
            self._timer = None
        while self._held:
            k = self._held.pop()
            try:
                self.host.send(k, False)
            except OSError:
                pass
        was_playing = self._playing is not None
        self._playing = None
        if self.host.supported:
            try:
                if self.play_btn.winfo_exists():
                    self.play_btn['text'] = '▶ Oynat'
            except tk.TclError:
                pass
        if not silent and was_playing:
            self.note['text'] = 'Oynatma tamamlandı' if done else 'Oynatma durduruldu'

    def _on_hotkey(self, name):
        if time.monotonic() - self._last_inject < 0.06:
            return
        if self._playing is not None:
            self.stop_play()
            return
        steps, _ = self.saved.get(name, ([], ''))
        if steps:
            self.start_play(steps, name, 0 if self.lead_ms == 0 else 150)

    def shutdown(self):
        self.stop_record(silent=True)
        self.stop_play(silent=True)
        self.host.close()
