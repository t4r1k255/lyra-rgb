"""Local Windows transport tests. No USB hardware needed."""
import sys
import unittest
from unittest.mock import patch
import device
from keyboard_view import KeyboardView


@unittest.skipUnless(sys.platform == "win32", "Windows HID transport")
class WindowsTests(unittest.TestCase):
    def test_async_transport(self):
        import _winapi
        import time
        from asyncio.windows_utils import pipe
        r,w=pipe(overlapped=(True,False))
        reader=device.WindowsReader(r)
        def send(code,tag=15):
            _winapi.WriteFile(w,bytes([tag])+bytes(9)+bytes([code])+bytes(21))
            if reader.pending:
                self.assertEqual(_winapi.WaitForSingleObject(reader.pending.event,500),0)
            return device.fn_sample(reader)
        try:
            self.assertIsNone(device.fn_sample(reader))
            self.assertIsNone(send(2,1))
            levels=device.FnLevels()
            for n in (3,4,3,2,1,0,1,2,4,0,2):
                self.assertIsNone(device.fn_sample(reader))
                value=levels.accept(*send(0x98+n))
                if levels.ready:
                    self.assertEqual(value,n)
            self.assertTrue(levels.ready)
            self.assertIsNone(device.fn_sample(reader))
        finally:
            reader.close()
            _winapi.CloseHandle(w)
            _winapi.CloseHandle(r)
        self.assertIsNone(reader.pending)

    def test_removed(self):
        from asyncio.windows_utils import pipe
        import _winapi
        r,w=pipe(overlapped=(True,False))
        reader=device.WindowsReader(r)
        try:
            self.assertIsNone(device.fn_sample(reader))
            _winapi.CloseHandle(w)
            self.assertEqual(_winapi.WaitForSingleObject(reader.pending.event,500),0)
            with self.assertRaises(OSError):
                device.fn_sample(reader)
        finally:
            reader.close()
            _winapi.CloseHandle(r)

    def test_preview_speed(self):
        from types import SimpleNamespace
        for direction in (0,1):
            for speed in range(5):
                view=SimpleNamespace(_p=(9,direction,2,speed,7),_last=10.,_t=0.,
                                     _animated=False,_caps={})
                with patch('keyboard_view.time.monotonic',return_value=10.1):
                    KeyboardView._draw(view)
                self.assertAlmostEqual(view._t,.1*(.13+.09*speed)*.9)
