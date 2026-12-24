"""Offline only. No USB access."""
from pathlib import Path

def encode(mode, right, brightness, speed, color):
    if not all(type(i) is int for i in (mode,right,brightness,speed,color)):
        raise ValueError("Expected integers")
    if not (0<=mode<=16 and right in (0,1) and 0<=brightness<=4
            and 0<=speed<=4 and 0<=color<=7):
        raise ValueError("Outside observed field ranges")
    data=bytearray(32)
    data[:2]=b"\x0f\x20"
    data[8]=0xc0 | right<<5 | mode
    data[10]=0x88 | (4-speed)<<4 | brightness
    data[11]=8 | color
    return bytes(data)

def decode(data):
    if len(data)!=32: raise ValueError("Expected 32 bytes")
    fields=(data[8]&31, data[8]>>5&1, data[10]&7, 4-(data[10]>>4&7), data[11]&7)
    if encode(*fields)!=data: raise ValueError("Unexpected report")
    return fields

if __name__=="__main__":
    samples=[line.split() for line in Path(__file__).with_name("rgb.txt").read_text().splitlines()]
    values=[decode(bytes.fromhex(raw)) for _,raw in samples]
    assert values[1]==values[-1]==(9,1,2,2,7)
    assert values[0]==(9,0,2,2,7)
    assert [v[4] for v in values[3:6]]==[0,2,0]
    assert [v[2] for v in values[6:14]]==[3,4,3,2,3,4,3,2]
    assert [v[3] for v in values[-5:-1]]==[0,4,0,2]
    print(len(values),"round trips OK")

    extra=[decode(bytes.fromhex(line.split()[1])) for line in
           Path(__file__).with_name("rgb2.txt").read_text().splitlines()]
    assert [p[4] for p in extra[:8]]==list(range(8))
    assert [p[0] for p in extra[8:25]]==list(range(10,17))+list(range(10))
    assert [p[2] for p in extra[25:30]]==[0,1,3,4,2]
    assert [p[3] for p in extra[30:]]==[0,1,3,4,2]
    from device import PRESETS
    assert set(values+extra)==set(PRESETS) and len(PRESETS)==46
    print(len(values+extra),"reports OK /",len(PRESETS),"unique")
