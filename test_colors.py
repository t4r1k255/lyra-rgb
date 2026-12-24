"""Offline model of the Lyra 62-key matrix and macro schema. No flash writer or USB transfers."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from device import PRESETS, access, windows, linux
from keyboard_view import KEY_IDS, RGB, ROWS
import macros
from protocol import encode

# Electrical columns run bottom to top. ISO Enter spans rows.
SLOTS = (
    *range(4, 70, 5),
    *range(3, 64, 5), 67,
    *range(2, 63, 5),
    *range(1, 57, 5), 66,
    0, 5, 10, 30, 45, 50, 60, 65,
)
CUSTOM_BLOCK_SIZE = 256
CHECKSUM_SEED = 0x5A
TRAILER_BYTE = 0xA5


def rgb555(color):
    r, g, b = bytes.fromhex(color.removeprefix('#'))
    return ((r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)).to_bytes(2, 'little')


def custom_checksum(prefix):
    if len(prefix) != CUSTOM_BLOCK_SIZE - 2:
        raise ValueError('Expected 254 bytes')
    value = CHECKSUM_SEED
    for byte in prefix:
        value ^= byte
    return value


def encode_custom_block(colors):
    if not isinstance(colors, dict):
        raise ValueError('Expected dict')
    key_slots = dict(zip(KEY_IDS, SLOTS))
    buf = bytearray(CUSTOM_BLOCK_SIZE)
    for key, hex_color in colors.items():
        if key not in key_slots or not isinstance(hex_color, str) or not RGB.fullmatch(hex_color):
            raise ValueError('Invalid key or color')
        offset = key_slots[key] * 2
        buf[offset:offset + 2] = rgb555(hex_color)
    buf[254] = custom_checksum(buf[:254])
    buf[255] = TRAILER_BYTE
    return bytes(buf)


def decode_custom_block(block):
    if type(block) is not bytes or len(block) != CUSTOM_BLOCK_SIZE:
        raise ValueError('Expected 256-byte block')
    if block[255] != TRAILER_BYTE or block[254] != custom_checksum(block[:254]):
        raise ValueError('Invalid custom block framing')
    slot_to_key = dict(zip(SLOTS, KEY_IDS))
    for slot in range(127):
        if slot not in slot_to_key and block[slot * 2:slot * 2 + 2] != b'\x00\x00':
            raise ValueError(f'Unexpected non-zero slot {slot}')
    decoded = {}
    for slot, key in slot_to_key.items():
        word = int.from_bytes(block[slot * 2:slot * 2 + 2], 'little')
        if word & 0x8000:
            raise ValueError('Unexpected high bit in RGB555')
        if word:
            r = (word & 0x1F) << 3
            g = ((word >> 5) & 0x1F) << 3
            b = ((word >> 10) & 0x1F) << 3
            decoded[key] = f'#{r:02x}{g:02x}{b:02x}'
    return decoded


class TestColors(unittest.TestCase):
    def test_primary(self):
        for hex_value, expected in (('#ff0000', '1f00'), ('#00ff00', 'e003'),
                                    ('#0000ff', '007c'), ('#ffffff', 'ff7f'),
                                    ('#070707', '0000')):
            self.assertEqual(rgb555(hex_value).hex(), expected)
        self.assertEqual(encode_custom_block({})[254:], bytes([CHECKSUM_SEED, TRAILER_BYTE]))

    def test_matrix(self):
        self.assertEqual(len(KEY_IDS), 62)
        self.assertEqual(len(set(KEY_IDS)), 62)
        self.assertEqual(len(set(SLOTS)), 62)
        self.assertTrue(all(0 <= s < 70 for s in SLOTS))
        keys = dict(zip(KEY_IDS, SLOTS))
        self.assertEqual([keys[k] for k in ('Q', 'A', 'Z', 'Ğ', 'Ş', 'Ö', 'Ç', '.')],
                         [8, 7, 11, 58, 52, 46, 51, 56])
        self.assertEqual([keys[k] for k in ('Esc', 'Tab', 'Caps', 'LShift', 'LCtrl')], [4, 3, 2, 1, 0])
        self.assertEqual([keys[k] for k in ('Backspace', 'Enter', 'RShift', '<')], [69, 67, 66, 6])
        self.assertEqual([keys[k] for k, _ in ROWS[-1]], [0, 5, 10, 30, 45, 50, 60, 65])
        expected_word = rgb555('#ff4652')
        for key in KEY_IDS:
            blk = encode_custom_block({key: '#ff4652'})
            self.assertEqual(len(blk), 256)
            self.assertEqual(blk[255], 0xA5)
            slot = keys[key]
            self.assertEqual(blk[slot * 2:slot * 2 + 2], expected_word)
            for other_slot in range(127):
                if other_slot != slot:
                    self.assertEqual(blk[other_slot * 2:other_slot * 2 + 2], b'\x00\x00')
            self.assertEqual(decode_custom_block(blk), {key: '#f84050'})
        valid = bytearray(encode_custom_block({'A': '#ff0000'}))
        bad_chk = bytearray(valid)
        bad_chk[254] ^= 1
        with self.assertRaises(ValueError):
            decode_custom_block(bytes(bad_chk))
        bad_end = bytearray(valid)
        bad_end[255] = 0x00
        with self.assertRaises(ValueError):
            decode_custom_block(bytes(bad_end))
        bad_slot = bytearray(valid)
        bad_slot[15 * 2:15 * 2 + 2] = b'\x1f\x00'
        bad_slot[254] = custom_checksum(bad_slot[:254])
        with self.assertRaises(ValueError):
            decode_custom_block(bytes(bad_slot))

    def test_output_gate(self):
        for backend in (windows, linux):
            for invalid in (bytes(256), bytes(32), bytes(0), encode(9, 1, 0, 0, 0), encode_custom_block({'A': '#ff0000'})):
                with self.assertRaises(ValueError):
                    backend(invalid)
        expected = {bytes.fromhex(row.split()[1]) for file in ('rgb.txt', 'rgb2.txt')
                    for row in Path(__file__).with_name(file).read_text().splitlines()}
        with patch('device.windows') as win, patch('device.linux') as lin:
            for preset in PRESETS:
                access(preset)
            actual = {c.args[0] for c in win.call_args_list + lin.call_args_list}
            self.assertEqual(expected, actual)
            self.assertEqual(len(actual), 46)


class TestMacros(unittest.TestCase):
    def test_win_keys_and_hotkeys(self):
        self.assertEqual(set(macros.PLAYABLE_KEYS), set(macros.WIN_KEYS))
        self.assertNotIn('Fn', macros.WIN_KEYS)
        self.assertEqual(macros.parse_hotkey(''), ('Yok', 'F9', 0, 0))
        self.assertEqual(macros.parse_hotkey('F9'), ('Tek tuş', 'F9', 0, 0x78))
        self.assertEqual(macros.parse_hotkey('Ctrl+Alt+A'), ('Ctrl+Alt', 'A', 0x0003, 0x41))
        for bad in ('A', 'Enter', 'Win+A', 'Ctrl+Fn', 'Ctrl+Alt+Ş'):
            with self.assertRaises(ValueError):
                macros.parse_hotkey(bad)

    def test_schema_roundtrip_and_duplicates(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / 'macros.json'
            legacy = {'Eski': [['A', 'Bas ve bırak', 50]]}
            p.write_text(json.dumps(legacy), encoding='utf8')
            loaded = macros.read(p)
            self.assertEqual(loaded, {'Eski': ([['A', 'Bas ve bırak', 50]], '')})
            loaded['Yeni'] = ([['B', 'Basılı tut', 0], ['B', 'Bırak', 10]], 'Ctrl+Alt+F9')
            p.write_text(json.dumps(macros.serialize(loaded)), encoding='utf8')
            self.assertEqual(macros.read(p), loaded)
            dup = {'M1': {'steps': [['A', 'Bas ve bırak', 10]], 'hotkey': 'F9'},
                   'M2': {'steps': [['B', 'Bas ve bırak', 10]], 'hotkey': 'F9'}}
            p.write_text(json.dumps(dup), encoding='utf8')
            with self.assertRaises(ValueError):
                macros.read(p)

    def test_event_translation_and_recording(self):
        cases = [
            (SimpleNamespace(keysym='Tab', keycode=9, char='\t'), 'Tab'),
            (SimpleNamespace(keysym='space', keycode=32, char=' '), 'Space'),
            (SimpleNamespace(keysym='Up', keycode=0x26, char=''), '↑'),
            (SimpleNamespace(keysym='Control_R', keycode=0x11, char=''), 'RCtrl'),
            (SimpleNamespace(keysym='Alt_R', keycode=0x12, char=''), 'AltGr'),
        ]
        if sys.platform == 'win32':
            cases.extend([
                (SimpleNamespace(keysym='??', keycode=0xDB, char=''), 'Ğ'),
                (SimpleNamespace(keysym='i', keycode=0xDE, char='i'), 'İ'),
                (SimpleNamespace(keysym='??', keycode=0x49, char=''), 'I'),
                (SimpleNamespace(keysym='*', keycode=0xDF, char='*'), '*'),
                (SimpleNamespace(keysym='<', keycode=0xE2, char='<'), '<'),
            ])
        for ev, expected in cases:
            self.assertEqual(macros.event_to_key(ev, True, ()), expected)


if __name__ == '__main__':
    unittest.main()
