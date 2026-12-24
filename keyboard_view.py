"""Lyra TR-Q keycaps and an illustrative animation. No device or system input access."""
import colorsys
import math
import re
import time
try:
    import tkinter as tk
    from tkinter import font as tkfont
except ImportError as _tk_err:
    tk = None
    tkfont = None
    _TK_IMPORT_ERROR = _tk_err
from functools import lru_cache

# Layout names identify physical positions in local profiles, not firmware IDs.
ROWS = (
    (("Esc", 1), *((k, 1) for k in "1234567890*-"), ("Backspace", 2)),
    (("Tab", 1.5), *((k, 1) for k in "QWERTYUIOPĞÜ"), ("Enter", 1.5)),
    (("Caps", 1.75), *((k, 1) for k in "ASDFGHJKLŞİ,")),
    (("LShift", 1.25), ("<", 1), *((k, 1) for k in "ZXCVBNMÖÇ."), ("RShift", 2.75)),
    (("LCtrl", 1.25), ("Win", 1.25), ("Alt", 1.25), ("Space", 6.25),
     ("AltGr", 1.25), ("Menu", 1.25), ("RCtrl", 1.25), ("Fn", 1.25)),
)
KEY_IDS = tuple(key for row in ROWS for key, _ in row)
LABELS = {"LShift":"Shift", "RShift":"Shift", "LCtrl":"Ctrl", "RCtrl":"Ctrl",
          "Menu":"Menü", "Space":"Boşluk", "Backspace":"Sil  ←", "<":"< >"}
ARROWS = {".":"↑", "Menu":"↓", "AltGr":"←", "RCtrl":"→"}
SWATCHES = ("#ff4652", "#38dd7c", "#418aff", "#f565db", "#ffe167", "#4aeef9", "#ffffff")
SPECTRUM = tuple("#%02x%02x%02x" % tuple(round(ch*255) for ch in
                 colorsys.hsv_to_rgb(i/90, .79, 1)) for i in range(90))
RGB = re.compile(r"#[0-9a-fA-F]{6}")


@lru_cache(maxsize=2048)
def blend(start, end, weight):
    return "#%02x%02x%02x" % tuple(
        round((1-weight)*int(start[i:i+2], 16) + weight*int(end[i:i+2], 16))
        for i in (1, 3, 5))


# Lyra direction bit 0 travels to the right, 1 to the left.
DIRECTIONS = ('Sağ', 'Sol')


def flow_x(x, direction_bit):
    return 1-x if direction_bit else x


def effect(mode, x, y, t, seed):
    """Hue and intensity at one position. Reactive effects use synthetic triggers."""
    r = math.hypot(x-.5, (y-.5)*.45)
    hue = x*.80 + y*.13
    level = 1.
    if mode == 2:
        level = .10 + .90*math.sin(math.pi*t)**2
    elif mode == 3:
        path = (round(y*4) + (x if round(y*4)%2 == 0 else 1-x))/5
        hue, level = path-t, .08 + .92*max(0, 1-((t-path)%1)*3)
    elif mode == 4:
        hue = t
    elif mode == 5:
        level = .08 + .92*max(0, 1 - 7*abs(x-(1.35*t%1.4-.2)))
    elif mode == 6:
        hue = x-y*.28-t
        level = .26 + .74*math.cos(math.pi*hue*2)**2
    elif mode == 7:
        hue = r + math.atan2(y-.5, x-.5)/math.tau - t
        level = .34 + .66*math.sin(hue*math.tau)**2
    elif mode == 8:
        hue = seed
        level = .08 + .92*max(0, math.sin(math.tau*(seed+t*.6)))**8
    elif mode == 9:
        hue -= t
        level = .5 + .5*math.cos(math.pi*hue)**2
    elif mode == 10:
        hue = abs(x-.5)*2-t
        level = .18 + .82*math.cos(hue*math.pi)**2
    elif mode == 11:
        hue = y*.6 + (round(x*15)*.618)%1 - t
        level = .10 + .90*max(0, 1-((1-hue)%1)*3)
    elif mode == 12:
        hue, level = t*.25, .12 + .88*math.cos(math.pi*(t+x*.25))**2
    elif mode == 13:
        hue = r*3-t
        level = .18 + .82*math.cos(hue*math.pi)**4
    elif mode == 14:
        hue = x+abs(y-.5)*.32-t
        level = .08 + .92*max(0, 1-((1-hue)%1)*5)
    elif mode == 15:
        hue = abs(x-.5)*2+t
        level = .14 + .86*math.cos(math.pi*hue)**2
    return SPECTRUM[int((hue%1)*90)%90], level


if tk is not None:
    class KeyboardView(tk.Canvas):
        def __init__(self, parent, width=740, height=220):
            if tk is None:
                raise ImportError("tkinter (libtk8.6.so) is required for KeyboardView")
            super().__init__(parent, width=width, height=height, bd=0,
                             highlightthickness=0, takefocus=False)
            self._p = (9, 0, 2, 2, 7)
            self._caps = {}
            self._paint = {}
            self._brush = "#ff4652"
            self._timer = None
            self._t = 0.
            self._last = time.monotonic()
            self._animated = True
            self._size = (width, height)
            self._family = self._pick_font_family()
            self.bind("<Configure>", self._resize)
            self.bind("<Map>", lambda e: self._redraw())
            self.bind("<Unmap>", lambda e: self._pause())
            self.bind("<Destroy>", lambda e: self._pause())
            for button in (1, 3):
                for action in (f"<Button-{button}>", f"<B{button}-Motion>"):
                    self.bind(action, lambda e, erase=button==3: self._edit(e, erase))
            self.set_theme(True)

        def _pick_font_family(self):
            if self.tk.call("tk", "windowingsystem") == "win32":
                return "Segoe UI"
            try:
                available = set(tkfont.families(self))
            except Exception:
                available = set()
            for name in ("DejaVu Sans", "Noto Sans", "Liberation Sans",
                         "Cantarell", "Ubuntu", "Adwaita Sans"):
                if name in available:
                    return name
            return "DejaVu Sans"

        def _pause(self):
            if self._timer is not None:
                self.after_cancel(self._timer)
                self._timer = None

        def set_animated(self, enabled):
            self._animated = bool(enabled)
            self._redraw()

        def set_theme(self, dark):
            self._dark = bool(dark)
            if dark:
                self._bg, self._face, self._ink, self._muted = "#10151e", "#222e40", "#f3f7ff", "#b9c8df"
            else:
                self._bg, self._face, self._ink, self._muted = "#a3b4cb", "#f8fbff", "#102340", "#344860"
            self.configure(bg=self._bg)
            self._layout()

        def set_brush(self, hex_color):
            if not isinstance(hex_color, str) or not RGB.fullmatch(hex_color):
                raise ValueError("Geçersiz renk")
            self._brush = hex_color.lower()

        def get_colors(self):
            return dict(self._paint)

        def set_colors(self, colors):
            if not isinstance(colors, dict) or any(k not in KEY_IDS or not isinstance(v, str)
                    or not RGB.fullmatch(v) for k, v in colors.items()):
                raise ValueError("Geçersiz tuş veya renk")
            self._paint = {k:v.lower() for k, v in colors.items()}
            self._redraw()

        def show(self, p):
            self._p = tuple(p)
            self.configure(cursor="crosshair" if p[0] == 16 else "")
            self._redraw()

        def _edit(self, event, erase):
            if self._p[0] != 16:
                return
            for item in reversed(self.find_overlapping(event.x,event.y,event.x,event.y)):
                tags = self.gettags(item)
                if not tags or tags[0] not in self._caps:
                    continue
                key = tags[0]
                if erase:
                    if not self._paint.pop(key, None):
                        return
                else:
                    if self._paint.get(key) == self._brush:
                        return
                    self._paint[key] = self._brush
                self._redraw()
                self.event_generate("<<ColorsChanged>>", when="tail")
                return

        def _resize(self, e):
            if self._size != (e.width, e.height):
                self._size = (e.width, e.height)
                self._layout()

        def _layout(self):
            self.delete("all")
            self._caps.clear()
            width, height = self._size
            dx, dy = (width-16)/15, (height-16)/5
            font = max(9, min(16, round(min(dx,dy)*.38)))
            family = self._family
            for row, entries in enumerate(ROWS):
                pos = 0
                for key, span in entries:
                    l, r = round(10+pos*dx), round(6+(pos+span)*dx)
                    top, bottom = round(10+row*dy), round(6+(row+1)*dy)
                    points = [l+4,top, r-4,top, r,top+4]
                    if key == "Enter":
                        notch = round(l+dx*.25)
                        mid = bottom
                        bottom = round(6+3*dy)
                        points += [r,bottom-4,r-4,bottom,notch+4,bottom,notch,bottom-4,
                                   notch,mid,l+4,mid,l,mid-4,l,top+4]
                        l = notch
                    else:
                        points += [r,bottom-4,r-4,bottom,l+4,bottom,l,bottom-4,l,top+4]
                    cap = self.create_polygon(points, fill=self._face, outline='' if self._dark else '#607793', tags=(key,))
                    cx, cy = (l+r)/2, (top+bottom)/2
                    name = LABELS.get(key,key)
                    fs = font if len(name)==1 else max(8,round(font*.80))
                    self.create_text(cx-(fs*.45 if key in ARROWS else 0), cy-2, text=name,
                                     fill=self._ink, font=(family,-fs,"bold"), tags=(key,))
                    if key in ARROWS:
                        self.create_text(r-8,cy-2,text=ARROWS[key],fill=self._muted,
                                         font=(family,-max(9,fs-1)),tags=(key,))
                    strip = self.create_line(l+7,bottom-4,r-7,bottom-4,capstyle="round",
                                             width=3,tags=(key,))
                    self._caps[key] = (cap,strip,(pos+span/2)/15,row/4,len(self._caps)*.618%1)
                    pos += span
            self._redraw()

        def _redraw(self):
            self._pause()
            self._last = time.monotonic()
            self._draw()

        def _draw(self):
            self._timer = None
            mode, direction_bit, bright, speed, color = self._p
            now = time.monotonic()
            rate = (.13 + .09 * speed) * (.90 if mode == 9 else 1.0)
            self._t += (now - self._last) * rate
            self._last = now
            for key,(cap,strip,x,y,seed) in self._caps.items():
                hue, level = effect(mode,flow_x(x, direction_bit),y,self._t,seed)
                if mode == 16:
                    hue = self._paint.get(key)
                elif color != 7:
                    hue = SWATCHES[color]
                if mode == 0 or not hue or (not bright and mode!=16):
                    color_hex = self._bg
                else:
                    amount = 1 if mode==16 else round(level*(.36+.16*bright)*12)/12
                    color_hex = blend(self._bg,hue,amount) if self._dark or mode==16 else blend(self._bg,blend('#132848',hue,.83),amount)
                self.itemconfigure(cap,fill=blend(self._face,color_hex,.18 if self._dark else .13))
                self.itemconfigure(strip,fill=color_hex)
            if self._animated and 2<=mode<=15 and bright and self.winfo_viewable():
                self._timer = self.after(80,self._draw)
else:
    class KeyboardView:
        """Placeholder when tkinter is unavailable so non-GUI modules can still import keyboard_view."""
        def __init__(self, *args, **kwargs):
            raise ImportError(f"tkinter is required for KeyboardView: {_TK_IMPORT_ERROR}")

