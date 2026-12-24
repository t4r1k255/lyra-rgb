"""Linux-specific unit and integration tests for Lyra RGB (offline/mocked)."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import device
import keyboard_view
import macros
from protocol import encode


REPO = Path(__file__).resolve().parent


def _load_lyra_module():
    path = REPO / 'lyra.pyw'
    loader = importlib.machinery.SourceFileLoader('lyra_pyw_test', str(path))
    spec = importlib.util.spec_from_loader('lyra_pyw_test', loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def _make_hidraw_node(sysfs_root, name, *, hid_id='0003:000032C2:00000015',
                      hid_name='BYCX LYRA RGB 60M', iface='01',
                      desc=b'lyra-desc', dev_num='242:1'):
    node = sysfs_root / name
    usb_iface = node / 'usb_iface'
    dev_dir = usb_iface / 'hid_dev'
    dev_dir.mkdir(parents=True)
    if iface is not None:
        (usb_iface / 'bInterfaceNumber').write_text(f'{iface}\n', encoding='utf8')
    if hid_id is not None or hid_name is not None:
        lines = []
        if hid_id is not None:
            lines.append(f'HID_ID={hid_id}')
        if hid_name is not None:
            lines.append(f'HID_NAME={hid_name}')
        (dev_dir / 'uevent').write_text('\n'.join(lines) + '\n', encoding='utf8')
    if desc is not None:
        (dev_dir / 'report_descriptor').write_bytes(desc)
    (node / 'device').symlink_to(dev_dir)
    if dev_num is not None:
        (node / 'dev').write_text(f'{dev_num}\n', encoding='utf8')
    return node


class TestDeviceLinux(unittest.TestCase):
    def test_sysfs_discovery_filters_non_lyra_and_if00(self):
        fake_desc = b'\x06\x0f\xff\x09\x01\xa1\x01\x85\x0f'
        import hashlib
        fake_digest = hashlib.sha256(fake_desc).hexdigest()
        with TemporaryDirectory() as tmp:
            sysfs = Path(tmp) / 'hidraw'
            sysfs.mkdir()
            # if00 keyboard interface (should be skipped)
            _make_hidraw_node(sysfs, 'hidraw0', iface='00', desc=fake_desc)
            # matching if01 with lowercase HID_ID
            _make_hidraw_node(sysfs, 'hidraw1', hid_id='0003:000032c2:00000015',
                              iface='01', desc=fake_desc)
            # unrelated device missing bInterfaceNumber (should not crash)
            _make_hidraw_node(sysfs, 'hidraw2', hid_id='0003:000030FA:00001040',
                              hid_name='Mouse', iface=None, desc=b'other')
            with patch.object(device, '_SYSFS_HIDRAW', sysfs), \
                 patch.object(device, 'DIGEST', fake_digest):
                device.linux(None)

    def test_sysfs_discovery_requires_exactly_one_match(self):
        fake_desc = b'lyra-rgb-if01'
        import hashlib
        fake_digest = hashlib.sha256(fake_desc).hexdigest()
        with TemporaryDirectory() as tmp:
            sysfs = Path(tmp) / 'hidraw'
            sysfs.mkdir()
            with patch.object(device, '_SYSFS_HIDRAW', sysfs), \
                 patch.object(device, 'DIGEST', fake_digest):
                with self.assertRaises(OSError):
                    device.linux(None)
            _make_hidraw_node(sysfs, 'hidraw1', iface='01', desc=fake_desc)
            _make_hidraw_node(sysfs, 'hidraw3', iface='01', desc=fake_desc)
            with patch.object(device, '_SYSFS_HIDRAW', sysfs), \
                 patch.object(device, 'DIGEST', fake_digest):
                with self.assertRaises(OSError):
                    device.linux(None)

    def test_permission_error_gives_udev_guidance(self):
        fake_desc = b'lyra-rgb-if01'
        import hashlib
        fake_digest = hashlib.sha256(fake_desc).hexdigest()
        report = encode(*device.PRESETS[0])
        with TemporaryDirectory() as tmp:
            sysfs = Path(tmp) / 'hidraw'
            dev_root = Path(tmp) / 'dev'
            sysfs.mkdir()
            dev_root.mkdir()
            _make_hidraw_node(sysfs, 'hidraw1', iface='01', desc=fake_desc)
            with patch.object(device, '_SYSFS_HIDRAW', sysfs), \
                 patch.object(device, '_DEV_ROOT', dev_root), \
                 patch.object(device, 'DIGEST', fake_digest), \
                 patch('os.open', side_effect=PermissionError(13, 'Permission denied')):
                with self.assertRaises(PermissionError) as ctx:
                    device.linux(report)
            msg = str(ctx.exception)
            self.assertIn('69-lyra-rgb.rules', msg)
            self.assertIn('/etc/udev/rules.d/', msg)
            self.assertIn('udevadm', msg)

    def test_linux_write_ioctl_and_error_guards(self):
        fake_desc = b'lyra-rgb-if01-descriptor'
        import hashlib
        fake_digest = hashlib.sha256(fake_desc).hexdigest()
        report = encode(*device.PRESETS[0])

        def make_ioctl(bus=3, vid=0x32c2, pid=0x15, desc_bytes=fake_desc):
            def _ioctl(fd, req, arg, mutate=False):
                if req == 0x80084803:  # HIDIOCGRAWINFO
                    return struct.pack('IHH', bus, vid, pid)
                if req == 0x80044801:  # HIDIOCGRDESCSIZE
                    return struct.pack('I', len(desc_bytes))
                if req == 0x90044802:  # HIDIOCGRDESC
                    arg[4:4 + len(desc_bytes)] = desc_bytes
                    return 0
                raise AssertionError(f'Unexpected ioctl {req:#x}')
            return _ioctl

        with TemporaryDirectory() as tmp:
            sysfs = Path(tmp) / 'hidraw'
            dev_root = Path(tmp) / 'dev'
            sysfs.mkdir()
            dev_root.mkdir()
            _make_hidraw_node(sysfs, 'hidraw1', iface='01', desc=fake_desc, dev_num='242:1')
            good_stat = SimpleNamespace(st_mode=stat.S_IFCHR | 0o600,
                                        st_rdev=os.makedev(242, 1))

            with patch.object(device, '_SYSFS_HIDRAW', sysfs), \
                 patch.object(device, '_DEV_ROOT', dev_root), \
                 patch.object(device, 'DIGEST', fake_digest), \
                 patch('os.open', return_value=42) as m_open, \
                 patch('os.fstat', return_value=good_stat), \
                 patch('fcntl.ioctl', side_effect=make_ioctl()), \
                 patch('os.write', return_value=32) as m_write, \
                 patch('os.close') as m_close:
                device.linux(report)
            m_open.assert_called_once()
            m_write.assert_called_once_with(42, report)
            m_close.assert_called_once_with(42)

            # Device node changed (st_rdev mismatch)
            bad_stat = SimpleNamespace(st_mode=stat.S_IFCHR | 0o600,
                                       st_rdev=os.makedev(242, 9))
            with patch.object(device, '_SYSFS_HIDRAW', sysfs), \
                 patch.object(device, '_DEV_ROOT', dev_root), \
                 patch.object(device, 'DIGEST', fake_digest), \
                 patch('os.open', return_value=42), \
                 patch('os.fstat', return_value=bad_stat), \
                 patch('os.close') as m_close:
                with self.assertRaises(OSError):
                    device.linux(report)
            m_close.assert_called_once_with(42)

            # USB ID mismatch in HIDIOCGRAWINFO
            with patch.object(device, '_SYSFS_HIDRAW', sysfs), \
                 patch.object(device, '_DEV_ROOT', dev_root), \
                 patch.object(device, 'DIGEST', fake_digest), \
                 patch('os.open', return_value=42), \
                 patch('os.fstat', return_value=good_stat), \
                 patch('fcntl.ioctl', side_effect=make_ioctl(vid=0x1234)), \
                 patch('os.close') as m_close:
                with self.assertRaises(OSError):
                    device.linux(report)
            m_close.assert_called_once_with(42)

            # Descriptor SHA256 mismatch in HIDIOCGRDESC
            with patch.object(device, '_SYSFS_HIDRAW', sysfs), \
                 patch.object(device, '_DEV_ROOT', dev_root), \
                 patch.object(device, 'DIGEST', fake_digest), \
                 patch('os.open', return_value=42), \
                 patch('os.fstat', return_value=good_stat), \
                 patch('fcntl.ioctl', side_effect=make_ioctl(desc_bytes=b'tampered')), \
                 patch('os.close') as m_close:
                with self.assertRaises(OSError):
                    device.linux(report)
            m_close.assert_called_once_with(42)

            # Short write
            with patch.object(device, '_SYSFS_HIDRAW', sysfs), \
                 patch.object(device, '_DEV_ROOT', dev_root), \
                 patch.object(device, 'DIGEST', fake_digest), \
                 patch('os.open', return_value=42), \
                 patch('os.fstat', return_value=good_stat), \
                 patch('fcntl.ioctl', side_effect=make_ioctl()), \
                 patch('os.write', return_value=16), \
                 patch('os.close') as m_close:
                with self.assertRaises(OSError):
                    device.linux(report)
            m_close.assert_called_once_with(42)

    def test_access_linux_dispatch_and_udev_rules(self):
        with patch.object(sys, 'platform', 'linux'), patch('device.linux') as m_lin:
            device.access(device.PRESETS[0])
            m_lin.assert_called_once_with(encode(*device.PRESETS[0]))
            with self.assertRaises(ValueError):
                device.access((9, 0, 2, 2, 99))

        rules_path = REPO / '69-lyra-rgb.rules'
        self.assertTrue(rules_path.is_file())
        self.assertFalse((REPO / '99-lyra-rgb.rules').exists())
        self.assertLess(int(rules_path.name.split('-', 1)[0]), 70)
        active_lines = [
            line.strip() for line in rules_path.read_text(encoding='utf8').splitlines()
            if line.strip() and not line.lstrip().startswith('#')
        ]
        required_tokens = (
            'SUBSYSTEM=="hidraw"',
            'ENV{ID_VENDOR_ID}=="32c2"',
            'ENV{ID_MODEL_ID}=="0015"',
            'ENV{ID_USB_INTERFACE_NUM}=="01"',
            'TAG+="uaccess"',
        )
        self.assertTrue(any(all(token in line for token in required_tokens) for line in active_lines))


class TestWaveDirection(unittest.TestCase):
    def test_wave_motion(self):
        for bit,name,dx in ((0,'Sağ',.25),(1,'Sol',-.25)):
            self.assertEqual(keyboard_view.DIRECTIONS[bit],name)
            def wave(x,t):
                return keyboard_view.effect(9,keyboard_view.flow_x(x,bit),.5,t,0)
            hue,level=wave(.5,0)
            shifted,brightness=wave(.5+dx,.2)
            self.assertEqual(hue,shifted)
            self.assertAlmostEqual(level,brightness)
            self.assertNotEqual(hue,wave(.5-dx,.2)[0])


class TestVendorNotice(unittest.TestCase):
    def test_id_only(self):
        from contextlib import nullcontext
        with patch.object(device,'_linux_node',return_value='node'), \
             patch.object(device,'_verified_fd',return_value=nullcontext(42)) as access, \
             patch('select.select',return_value=([42],[],[])), \
             patch('os.read',side_effect=[b'\x01',b'\x0f']) as read, patch('os.write') as write:
            self.assertTrue(device.vendor_notice(1))
            access.assert_called_once_with('node',os.O_RDONLY | os.O_NONBLOCK)
            self.assertEqual(read.call_count,2)
            self.assertTrue(all(c.args==(42,1) for c in read.call_args_list))
            write.assert_not_called()

    def test_cancel_and_timeout(self):
        from threading import Event
        from contextlib import nullcontext
        stop=Event()
        stop.set()
        with patch.object(device,'_linux_node'), patch.object(device,'_verified_fd',side_effect=lambda *a:nullcontext(42)), patch('os.read') as read:
            self.assertFalse(device.vendor_notice(1,stop))
            self.assertFalse(device.vendor_notice(0))
            read.assert_not_called()


class TestMacrosLinux(unittest.TestCase):
    def test_linux_turkish_q_keysyms_and_keycodes(self):
        cases = [
            (SimpleNamespace(keysym='gbreve', keycode=34, char='ğ'), 'Ğ'),
            (SimpleNamespace(keysym='Gbreve', keycode=34, char='Ğ'), 'Ğ'),
            (SimpleNamespace(keysym='udiaeresis', keycode=35, char='ü'), 'Ü'),
            (SimpleNamespace(keysym='scedilla', keycode=47, char='ş'), 'Ş'),
            (SimpleNamespace(keysym='idotless', keycode=31, char='ı'), 'I'),
            (SimpleNamespace(keysym='Iabovedot', keycode=48, char='İ'), 'İ'),
            (SimpleNamespace(keysym='i', keycode=48, char='i'), 'İ'),
            (SimpleNamespace(keysym='i', keycode=31, char='ı'), 'I'),
            (SimpleNamespace(keysym='i', keycode=0, char='i'), 'İ'),
            (SimpleNamespace(keysym='I', keycode=0, char='I'), 'I'),
            (SimpleNamespace(keysym='odiaeresis', keycode=59, char='ö'), 'Ö'),
            (SimpleNamespace(keysym='ccedilla', keycode=60, char='ç'), 'Ç'),
            (SimpleNamespace(keysym='asterisk', keycode=20, char='*'), '*'),
            (SimpleNamespace(keysym='minus', keycode=21, char='-'), '-'),
            (SimpleNamespace(keysym='comma', keycode=51, char=','), ','),
            (SimpleNamespace(keysym='period', keycode=61, char='.'), '.'),
            (SimpleNamespace(keysym='less', keycode=94, char='<'), '<'),
            (SimpleNamespace(keysym='greater', keycode=94, char='>'), '<'),
            # Shifted/AltGr fallback via _X11_KC_MAP
            (SimpleNamespace(keysym='question', keycode=20, char='?'), '*'),
            (SimpleNamespace(keysym='underscore', keycode=21, char='_'), '-'),
            (SimpleNamespace(keysym='semicolon', keycode=51, char=';'), ','),
            (SimpleNamespace(keysym='colon', keycode=61, char=':'), '.'),
            (SimpleNamespace(keysym='exclam', keycode=10, char='!'), '1'),
            # Modifier aliases
            (SimpleNamespace(keysym='Meta_L', keycode=64, char=''), 'Alt'),
            (SimpleNamespace(keysym='Meta_R', keycode=108, char=''), 'AltGr'),
            (SimpleNamespace(keysym='Mode_switch', keycode=108, char=''), 'AltGr'),
        ]
        with patch.object(sys, 'platform', 'linux'):
            for ev, expected in cases:
                self.assertEqual(macros.event_to_key(ev, True, ()), expected, msg=repr(ev))

    def test_null_macro_host(self):
        host = macros.NullMacroHost()
        self.assertFalse(host.supported)
        self.assertEqual(host.sync_hotkeys([('F9', 0, 0x78)], lambda *_: None), [])
        with self.assertRaises(OSError):
            host.send('A', True)
        host.close()


class TestGuiAndConfigLinux(unittest.TestCase):
    def test_xdg_config_home_resolution(self):
        lyra_mod = _load_lyra_module()
        with patch.object(sys, 'platform', 'linux'):
            with patch.dict(os.environ, {'XDG_CONFIG_HOME': '/tmp/lyra-xdg-test'}, clear=False):
                self.assertEqual(lyra_mod._config_root(), Path('/tmp/lyra-xdg-test'))
            with patch.dict(os.environ, {'XDG_CONFIG_HOME': '~/my-xdg'}, clear=False):
                self.assertEqual(lyra_mod._config_root(), Path('~/my-xdg').expanduser())
            env_without_xdg = {k: v for k, v in os.environ.items() if k != 'XDG_CONFIG_HOME'}
            with patch.dict(os.environ, env_without_xdg, clear=True):
                self.assertEqual(lyra_mod._config_root(), Path.home() / '.config')

    def test_tk_guards_without_tkinter(self):
        self.assertEqual(len(keyboard_view.KEY_IDS), 62)
        with patch.object(keyboard_view, 'tk', None):
            with self.assertRaises(ImportError):
                keyboard_view.KeyboardView(None, lambda *_: None, lambda *_: None)
        with patch.object(macros, 'ttk', None):
            with self.assertRaises(RuntimeError):
                macros.MacroEditor(None, Path('/tmp/m.json'), lambda: None, {})

        script = (
            "import importlib.machinery, importlib.util, sys\n"
            "for name in ('tkinter', '_tkinter', 'tkinter.ttk', 'tkinter.font', "
            "'tkinter.messagebox', 'tkinter.simpledialog'):\n"
            "    sys.modules[name] = None\n"
            "import keyboard_view, macros\n"
            "assert len(keyboard_view.KEY_IDS) == 62\n"
            "try:\n"
            "    keyboard_view.KeyboardView(None)\n"
            "except ImportError:\n"
            "    pass\n"
            "else:\n"
            "    raise AssertionError('Expected ImportError for KeyboardView')\n"
            "try:\n"
            "    macros.MacroEditor(None, None, lambda: None, {})\n"
            "except RuntimeError:\n"
            "    pass\n"
            "else:\n"
            "    raise AssertionError('Expected RuntimeError for MacroEditor')\n"
            "loader = importlib.machinery.SourceFileLoader('lyra_no_tk', 'lyra.pyw')\n"
            "spec = importlib.util.spec_from_loader('lyra_no_tk', loader)\n"
            "mod = importlib.util.module_from_spec(spec)\n"
            "loader.exec_module(mod)\n"
            "assert hasattr(mod, '_config_root')\n"
        )
        proc = subprocess.run(
            [sys.executable, '-c', script],
            cwd=REPO, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)

    def test_lyra_pyw_test_without_tk_exits_cleanly(self):
        script = (
            "import runpy, sys\n"
            "sys.modules['tkinter'] = None\n"
            "sys.modules['_tkinter'] = None\n"
            "sys.argv = ['lyra.pyw', '--test']\n"
            "runpy.run_path('lyra.pyw', run_name='__main__')\n"
        )
        proc = subprocess.run(
            [sys.executable, '-c', script],
            cwd=REPO, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn('libtk8.6.so', proc.stderr)
        self.assertNotIn('Traceback', proc.stderr)

    def test_lyra_pyw_shebang_and_direct_exec(self):
        lyra_path = REPO / 'lyra.pyw'
        first_line = lyra_path.read_bytes().splitlines(keepends=True)[0]
        self.assertEqual(first_line, b'#!/usr/bin/env python3\n')
        self.assertTrue(os.access(lyra_path, os.X_OK))


if __name__ == '__main__':
    unittest.main()
