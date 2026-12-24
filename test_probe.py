import unittest
from contextlib import nullcontext
from threading import Event
from unittest.mock import patch
import device
from protocol import encode


class TestProbe(unittest.TestCase):
    def probe(self,*reports):
        stop=Event()
        queue=list(reports)
        buffers=[]
        def read(fd, dst):
            data=queue.pop(0)
            dst[0][:len(data)]=data
            buffers.append(dst[0])
            if not queue:
                stop.set()
            return len(data)
        with patch.object(device,'_linux_node'), patch.object(device,'_verified_fd',return_value=nullcontext(42)), patch('select.select',return_value=([42],[],[])), patch('os.readv',side_effect=read), patch('os.write') as write:
            result=device.brightness_probe(1,stop)
            write.assert_not_called()
            self.assertTrue(buffers and all(not any(b) for b in buffers))
            return result

    def test_levels(self):
        self.assertIn('%50 → %75 → %50',self.probe(*(encode(9,0,b,2,7) for b in (2,2,3,2))))

    def test_invalid(self):
        self.assertIn('eşleşme yok',self.probe(b'\x0f',b'\x0f\x20'+bytes(30),encode(9,0,2,2,7)+b'x'))
        self.assertIn('gelmedi',self.probe(bytes(8)))

    def test_mixed(self):
        self.assertIn('Başka',self.probe(encode(9,0,2,2,7),encode(9,1,3,2,7)))


class PatternTest(unittest.TestCase):
    def simulate(self, values):
        data = iter(values)
        prompts = []
        def read(fd, buffers):
            buffers[0][0:2]=bytes([15,next(data)])
            return 32
        with patch.object(device,'_linux_node'), patch.object(device,'_verified_fd',return_value=nullcontext(42)), patch('select.select',return_value=([42],[],[])), patch('os.readv',side_effect=read), patch('os.write') as write:
            result=device.pattern_probe(1,Event(),prompts.append)
            write.assert_not_called()
            self.assertEqual(len(prompts),6)
            return result

    def test_directions(self):
        self.assertIn('Yön  1', self.simulate([9,8,8,9,9,8]))

    def test_level(self):
        result=self.simulate([3,2,1,2,3,2])
        self.assertIn('Seviye  1',result)
        self.assertIn('Yön  yok',result)

    def test_identical(self):
        self.assertIn('bildirim aynı',self.simulate([2]*6))

    def test_mixed(self):
        result=self.simulate([19,2,1,18,19,2])
        self.assertIn('Seviye  1',result)
        self.assertIn('Yön  1',result)


class LevelTest(unittest.TestCase):
    def test_live(self):
        tracker=device.FnLevels()
        for n in (3,4,3,2,1,0,1):
            self.assertIsNone(tracker.accept('a',0x98+n))
        self.assertEqual(tracker.accept('a',0x9a),2)
        self.assertEqual(tracker.accept('a',0x98),0)
        with self.assertRaises(ValueError):
            tracker.accept('a',0x9f)
        with self.assertRaises(ValueError):
            tracker.accept('b',0x98)

    def test_unstable(self):
        for seq in [(2,2),(2,3,4)]:
            with self.assertRaises(ValueError):
                tracker=device.FnLevels()
                for code in seq:
                    tracker.accept('a',code)
