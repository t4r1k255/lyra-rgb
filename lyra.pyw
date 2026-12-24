#!/usr/bin/env python3
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile

_APP_DIR = str(Path(__file__).resolve().parent)
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

from keyboard_view import KeyboardView, KEY_IDS, DIRECTIONS
from device import PRESETS, access

try:
    import tkinter as tk
    from tkinter import ttk, messagebox, simpledialog, font as tkfont
except ImportError as _tk_err:
    tk = None
    ttk = messagebox = simpledialog = tkfont = None
    _TK_IMPORT_ERROR = _tk_err
    MacroEditor = None
else:
    from macros import MacroEditor


def _config_root():
    if sys.platform == 'win32':
        base = os.getenv('LOCALAPPDATA') or os.getenv('XDG_CONFIG_HOME')
    else:
        base = os.getenv('XDG_CONFIG_HOME')
    return Path(base).expanduser() if base else Path.home()/'.config'


ROOT = _config_root()
FILE = ROOT/'LyraRGB'/'profiles.json'


MODES = ('Kapalı','Sabit','Nefes','Süzülen Parlaklık','Neon','İzleme',
         'Akışkan Işık','Türbülans','Kayan Yıldızlar','Dalgalanma','Kanat Çırpma',
         'Yağmur Damlası','Nefes II','Kristal Su','Ok','Merkez','Özel')
COLORS = ('Kırmızı','Yeşil','Mavi','Pembe','Sarı','Turkuaz','Beyaz','Gökkuşağı')
SWATCHES = ('#ff434e','#44ef83','#418aff','#ff61e1','#ffe167','#4aeef9','#ffffff')
FIELDS = (MODES, DIRECTIONS, ('%0','%25','%50','%75','%100'),
          ('1','2','3','4','5'), COLORS)


# Local brightness variations never extend the device write allowlist.
PREVIEWS = tuple(dict.fromkeys(
    (*p[:2],b,*p[3:]) for p in PRESETS
    for b in ((p[2],) if p[0] in (0,16) else range(5))
))


def label(p):
    mode, direction_bit, b, s, c = p
    if mode in (0,16):
        return MODES[mode]
    return f'{MODES[mode]} · {COLORS[c]} · %{25*b} · Hız {s+1} · {FIELDS[1][direction_bit]}'



def read_profiles():
    if not FILE.exists():
        return {}
    data=json.loads(FILE.read_text(encoding='utf-8-sig'))
    if not isinstance(data,dict):
        raise ValueError('Profil dosyası geçersiz.')
    result={}
    for name,item in data.items():
        preset,paint=(item.get('preset'),item.get('colors',{})) if isinstance(item,dict) else (item,{})
        if not (isinstance(preset,list) and all(type(x) is int for x in preset)
                and tuple(preset) in PREVIEWS and isinstance(paint,dict)
                and (not paint or preset[0]==16) and all(k in KEY_IDS for k in paint)
                and all(isinstance(v,str) and re.fullmatch('#[a-fA-F0-9]{6}',v) for v in paint.values())):
            raise ValueError('Profil okunamadı. Dosya değiştirilmedi.')
        result[name]=(tuple(preset),paint)
    return result


def persist(path,content):
    path.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(mode='w',encoding='utf8',dir=path.parent,delete=False) as f:
        f.write(content)
    try:
        Path(f.name).replace(path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def _ui_font(root):
    if sys.platform=='win32':
        return 'Segoe UI'
    try:
        available=set(tkfont.families(root))
    except Exception:
        available=set()
    for name in ('DejaVu Sans','Noto Sans','Liberation Sans','Cantarell','Ubuntu','Adwaita Sans'):
        if name in available:
            return name
    return 'DejaVu Sans'


class App:
    def __init__(self, root, io=access, macro_host=None, macro_lead_ms=1200):
        self.root=root
        self.io=io
        self.fn_fd=None
        self.fn_poll=None
        self._font_family=_ui_font(root)
        self.theme_path=FILE.with_name('theme.txt')
        self.dark=True
        try:
            self.dark=self.theme_path.read_text(encoding='utf8').strip()!='light'
        except (OSError,UnicodeError):
            pass
        self.style=ttk.Style(root)
        self.style.theme_use('clam')
        self.online=False
        self.applied=False
        self.brush=0
        self.p=PRESETS[0]
        root.title('Lyra RGB 0.5.0')
        root.resizable(True,True)
        self.boxes=[]
        self.body=root
        def row(pad=4):
            bar=ttk.Frame(self.body)
            bar.pack(fill='x',padx=20,pady=pad)
            return bar
        def button(parent,title,command,style='TButton',**kw):
            w=ttk.Button(parent,text=title,style=style,command=command,**kw)
            w.pack(side='right',padx=(6,0))
            return w
        def box(parent,values=()):
            w=ttk.Combobox(parent,state='readonly',width=1,values=values,exportselection=False)
            self.boxes.append(w)
            return w
        top=row((14,6))
        ttk.Label(top,text='LYRA',style='Title.TLabel').pack(side='left')
        self.status=ttk.Label(top,style='Status.TLabel')
        self.status.pack(side='left',padx=16)
        self.theme_button=button(top,'',lambda:self.theme(not self.dark,True))
        button(top,'Yeniden tara',self.scan)
        self.animated=tk.BooleanVar(root,True)
        ttk.Checkbutton(top,text='Animasyon',variable=self.animated,
            command=lambda:self.canvas.set_animated(self.animated.get())).pack(side='right',padx=7)
        self.tabs=ttk.Notebook(root)
        self.tabs.pack(fill='both',expand=True)
        self.body=ttk.Frame(self.tabs)
        self.macros=MacroEditor(self.tabs,FILE.with_name('macros.json'),persist,self.boxes,
                                host=macro_host,lead_ms=macro_lead_ms)
        self.tabs.add(self.body,text='Aydınlatma')
        self.tabs.add(self.macros,text='Makrolar')
        def on_close():
            if self.macros.discard():
                self.stop_fn()
                self.macros.shutdown()
                root.destroy()
        root.protocol('WM_DELETE_WINDOW',on_close)
        summary=row((4,0))
        ttk.Label(summary,text='Seçim önizlemesi',style='Status.TLabel').pack(side='left')
        self.readback=ttk.Label(summary,style='Dim.TLabel')
        self.readback.pack(side='right')
        history=row((0,2))
        if sys.platform in ('linux','win32'):
            self.fn_button=button(history,'Fn takibi',self.check_fn)
        self.last_sent=ttk.Label(history,style='Dim.TLabel',text='Bu oturumda henüz ayar gönderilmedi.')
        self.last_sent.pack(side='left')
        self.canvas=KeyboardView(self.body,width=740,height=220)
        self.canvas.pack(padx=20,pady=8,fill='both',expand=True)
        self.canvas.bind('<<ColorsChanged>>',self.painted,add='+')
        self.canvas.set_brush(SWATCHES[0])
        controls=row()
        self.controls=[]
        for n,title in enumerate(('Efekt','Yön','Parlaklık','Hız','Renk')):
            controls.columnconfigure(n,weight=(25,14,15,11,22)[n])
            ttk.Label(controls,text=title,style='Dim.TLabel').grid(row=0,column=n,sticky='w',pady=(0,3))
            w=box(controls)
            w.grid(row=1,column=n,sticky='ew',padx=(0,9 if n<4 else 0))
            w.bind('<<ComboboxSelected>>',lambda e,n=n:self.change(n))
            self.controls.append(w)
        self.palette=row()
        self.swatches=[]
        for i,color in enumerate(SWATCHES):
            w=tk.Button(self.palette,bg=color,activebackground=color,width=2,bd=0,
                        highlightthickness=0,command=lambda i=i:self.set_brush(i))
            w.pack(side='left',padx=(0,4))
            self.swatches.append(w)
        self.hint=ttk.Label(self.palette,style='Dim.TLabel')
        self.hint.pack(side='left',padx=6)
        self.clear=button(self.palette,'Temizle',self.clear_paint)
        self.separator=ttk.Separator(self.body)
        self.separator.pack(fill='x',padx=20,pady=8)
        self.palette.pack_forget()
        library=row()
        ttk.Label(library,text='Profil',width=13).pack(side='left')
        self.delete=button(library,'Sil',lambda:self.edit('delete'))
        self.rename=button(library,'Ad değiştir',lambda:self.edit('rename'))
        self.update=button(library,'Güncelle',lambda:self.edit('update'))
        button(library,'+ Yeni profil',lambda:self.edit('new'))
        self.profile=box(library)
        self.profile.pack(side='left',fill='x',expand=True)
        self.profile.bind('<<ComboboxSelected>>',self.load)
        restore=row()
        ttk.Label(restore,text='Geri dönüş',width=13).pack(side='left')
        self.undo=button(restore,'Geri al',lambda:self.send(True))
        self.base=box(restore,[label(p) for p in PRESETS])
        self.base.set('Klavyedeki mevcut ayarı seç')
        self.base.pack(side='left',fill='x',expand=True)
        footer=row((8,4))
        self.apply=button(footer,'Uygula',lambda:self.send(False),'Go.TButton',width=15)
        self.info=ttk.Label(footer,wraplength=550)
        self.info.pack(side='left')
        footer.bind('<Configure>',lambda e:self.info.configure(wraplength=max(200,e.width-self.apply.winfo_reqwidth()-20)))
        ttk.Label(row((0,12)),text='Fn + ↓   Yön modu       Fn + Tab   Renk       Fn + Backspace   Efekt',
                  style='Dim.TLabel').pack(side='left')
        self.theme(self.dark)
        self.preview(self.p)
        self.scan()
        self.saved={}
        try:
            self.saved=read_profiles()
        except (ValueError,OSError) as exc:
            self.info['text']=str(exc)
        self.refresh()
        # Reserve room for the paint toolbar even at the smallest size.
        self.grip=ttk.Sizegrip(root)
        self.grip.place(relx=1,rely=1,anchor='se')
        root.update_idletasks()
        start_w, start_h = root.winfo_reqwidth(), root.winfo_reqheight()
        self.canvas.configure(width=620,height=144)
        self.palette.pack(before=self.separator,fill='x',padx=20,pady=4)
        root.update_idletasks()
        min_w=max(680,root.winfo_reqwidth())
        min_h=root.winfo_reqheight()+4
        self.palette.pack_forget()
        root.minsize(min_w,min_h)
        root.geometry(f'{max(start_w,min_w)}x{max(start_h,min_h)}')

    def theme(self,dark,save=False):
        self.dark=dark
        bg,panel,fg,dim,edge,hover,accent=(
            ('#10151e','#1c2736','#edf5ff','#adbed1','#35465c','#293b52','#61e0c5')
            if dark else
            ('#dce5f1','#f9fbff','#10233e','#344967','#8296b1','#c3d6ec','#085c61'))
        ink='#0b2324' if dark else '#ffffff'
        self.root.configure(bg=bg)
        self.theme_button['text']='Açık tema' if dark else 'Koyu tema'
        s=self.style
        font=(self._font_family,10)
        s.configure('.',background=bg,foreground=fg,font=font)
        s.configure('Title.TLabel',font=(font[0],19,'bold'))
        s.configure('Dim.TLabel',foreground=dim,font=(font[0],9))
        s.configure('Status.TLabel',foreground=accent)
        s.configure('TNotebook',background=bg,borderwidth=0,tabmargins=(20,3,0,6))
        s.configure('TNotebook.Tab',padding=(20,7),bordercolor=edge,font=(font[0],10,'bold'))
        for style in ('TNotebook.Tab','Treeview'):
            s.configure(style,background=panel,fieldbackground=panel,foreground=fg,bordercolor=edge)
            s.map(style,background=[('selected',accent),('active',hover),('!selected',panel)],
                  foreground=[('selected',ink),('!selected',fg)])
        s.configure('Treeview',rowheight=30)
        s.configure('Treeview.Heading',background=hover,foreground=fg,padding=6,bordercolor=edge)
        s.configure('TEntry',fieldbackground=panel,foreground=fg,insertcolor=fg,padding=6,bordercolor=edge)
        s.configure('TSeparator',background=edge)
        s.configure('TCheckbutton',indicatorbackground=panel,indicatorforeground=accent)
        s.map('TCheckbutton',background=[('active',bg)],indicatorbackground=[('selected',panel)])
        for key,color,text,active in [('TButton',panel,fg,hover),
                               ('Go.TButton',accent,ink,'#94f4dd' if dark else '#06564d')]:
            s.configure(key,padding=(12,7),width=0,borderwidth=1,bordercolor=edge,lightcolor=color,darkcolor=color,background=color,foreground=text)
            s.map(key,background=[('disabled',bg),('active',active)],
                  foreground=[('disabled',dim),('!disabled',text)])
        s.configure('TCombobox',padding=6,arrowsize=13,bordercolor=edge,arrowcolor=fg)
        s.map('TCombobox',**{key:[('disabled',off),('!disabled',on)] for key,off,on in (
            ('fieldbackground',bg,panel),('background',bg,panel),('foreground',dim,fg),
            ('selectbackground',bg,panel),('selectforeground',dim,fg),
            ('arrowcolor',dim,fg),('lightcolor',bg,panel),('darkcolor',bg,panel))},
            bordercolor=[('focus',accent),('!focus',edge)])
        for w in self.boxes:
            # clam builds the popdown lazily. Recolor existing lists on every theme switch.
            try:
                popup=w.tk.call('ttk::combobox::PopdownWindow',str(w))
                w.tk.call(str(popup)+'.f.l','configure','-background',panel,'-foreground',fg,
                          '-selectbackground',accent,'-selectforeground',ink,'-font',font,
                          '-highlightthickness',0)
            except tk.TclError:
                for key,value in [('background',panel),('foreground',fg),
                                  ('selectBackground',accent),('selectForeground',ink)]:
                    self.root.option_add('*TCombobox*Listbox.'+key,value)
        self.canvas.set_theme(dark)
        if save:
            try:
                persist(self.theme_path,'dark' if dark else 'light')
            except OSError:
                self.info['text']='Tema bu oturum için değişti. Tercih kaydedilemedi.'

    def set_brush(self,i):
        self.brush=i
        self.canvas.set_brush(SWATCHES[i])
        for j,w in enumerate(self.swatches):
            w.configure(text='✓' if i==j else '',fg='#0a1220')

    def clear_paint(self):
        if self.canvas.get_colors() and messagebox.askyesno('Önizleme','Yerel tuş boyaması temizlensin mi?',parent=self.root):
            self.canvas.set_colors({})
            self.painted()

    def painted(self,event=None):
        draft=self.p[0]==16 and bool(self.canvas.get_colors())
        self.apply['state']='normal' if self.online and not draft else 'disabled'
        self.apply['text']='Uygula…' if self.p not in PRESETS else 'Uygula'
        if self.p[0]==16:
            self.info['text']='Tuş renkleri yalnızca yerel profile kaydedilir.' if draft else 'Özel mod klavyedeki mevcut tuş renklerini kullanır.'

    def preview(self,p):
        self.p=p
        for i,w in enumerate(self.controls):
            choices=sorted({q[i] for q in PREVIEWS if not i or q[0]==p[0]})
            w['values']=[FIELDS[i][j] for j in choices]
            w.current(choices.index(p[i]))
            w['state']='readonly' if len(choices)>1 else 'disabled'
        if p[0]==16:
            self.palette.pack(before=self.separator,fill='x',padx=20,pady=4)
            self.set_brush(self.brush)
            self.hint['text']='Sol tıkla boya, sağ tıkla sil. Yalnızca önizleme.'
        else:
            self.palette.pack_forget()
        self.canvas.show(p)
        self.info['text']='Önizleme  ·  '+label(p)
        if p not in PRESETS:
            self.info['text']+='  ·  Uygula… ile doğrulanmış bir seçenek seç.'
        self.painted()

    def change(self,n):
        v=FIELDS[n].index(self.controls[n].get())
        desired=list(self.p)
        desired[n]=v
        options=[p for p in PREVIEWS if p[0]==desired[0] and p[n]==v]
        p=min(options,key=lambda p:sum(a!=b for a,b in zip(p,desired)))
        self.preview(p)
        if tuple(desired)!=p and p[0]!=16 and p in PRESETS:
            self.info['text']='Ölçülen en yakın ayar seçildi. Değerleri kontrol et.'

    def refresh(self,name=None):
        self.profile['values']=list(self.saved)
        self.profile.set(name or '')
        if name is None:
            self.profile.set('Yerel profil seç' if self.saved else 'Kayıtlı profil yok')
        self.active=name
        self.actions()

    def actions(self):
        for w in (self.delete,self.rename,self.update):
            w['state']='normal' if self.active in self.saved else 'disabled'

    def load(self,event=None):
        self.active=self.profile.get()
        p,colors=self.saved[self.active]
        self.canvas.set_colors(dict(colors))
        self.preview(p)
        self.actions()

    def edit(self,op):
        old=self.active
        name=old
        try:
            data=read_profiles()
            if self.saved!=data:
                self.saved=data
                self.refresh()
                self.info['text']='Profiller başka bir pencerede değişti. Yeniden seç.'
                return
            if op in ('new','rename'):
                name=simpledialog.askstring('Yerel profil','Profil adı',parent=self.root,
                        initialvalue=old if op=='rename' else '')
                if name is None:
                    return
                name=name.strip()
                if not 0<len(name)<=30 or not name.isprintable():
                    raise ValueError('Profil adı 1–30 karakter olmalı.')
                if any(n.casefold()==name.casefold() and not (n==old and op=='rename') for n in data):
                    raise ValueError('Bu ad zaten kullanılıyor.')
            else:
                msg='silinsin mi?' if op=='delete' else 'seçili ayarlarla güncellensin mi?'
                if not messagebox.askyesno('Yerel profil',f'“{old}” profili {msg}',parent=self.root):
                    return
            if op=='delete':
                del data[old]
                name=None
            elif op=='rename':
                data[name]=data.pop(old)
            else:
                data[name]=(self.p,dict(self.canvas.get_colors()) if self.p[0]==16 else {})
            payload={k:dict(preset=p,colors=c) if c else p for k,(p,c) in data.items()}
            if self.saved!=read_profiles():
                raise ValueError('Profiller değişti. Tekrar dene.')
            persist(FILE,json.dumps(payload,ensure_ascii=False,indent=2))
            self.saved=data
            self.refresh(name)
            self.info['text']='Profil silindi.' if op=='delete' else 'Yerel profil kaydedildi.'
        except (ValueError,OSError) as exc:
            messagebox.showerror('Profil',str(exc),parent=self.root)

    def stop_fn(self, reason='Fn takibi kapalı'):
        if self.fn_fd is not None:
            if sys.platform=='win32':
                if self.fn_poll is not None:
                    self.root.after_cancel(self.fn_poll)
                    self.fn_poll=None
            else:
                self.root.tk.deletefilehandler(self.fn_fd)
            self.fn_fd=None
            self.fn_context.__exit__(None,None,None)
        self.readback['text']=reason
        if sys.platform in ('linux','win32'):
            self.fn_button['text']='Fn takibi'

    def display_level(self,level):
        self.readback['text']=f'Son Fn parlaklığı  %{25*level}  ·  Diğer alanlar önizleme'
        candidate=(*self.p[:2],level,*self.p[3:])
        if self.p[0] not in (0,16):
            self.preview(candidate)
        else:
            self.info['text']=f'Fn parlaklığı %{25*level} · {MODES[self.p[0]]} modunda çizim değişmez.'

    def check_fn(self):
        from device import FnLevels, fn_stream, fn_sample
        if self.fn_fd is not None:
            self.stop_fn()
            return
        win=tk.Toplevel(self.root)
        win.title('Fn takibi · Parlaklık')
        win.transient(self.root)
        msg=ttk.Label(win,text='Klavyeyi Fn ile en yüksek parlaklığa getir.\nİki kademe azalt, sonra Başlat’a bas.',wraplength=430)
        msg.pack(padx=25,pady=18)
        ttk.Label(win,text='Her adımda bir kez bas. Ham veri kaydedilmez.',style='Dim.TLabel').pack(padx=20)
        levels=FnLevels()
        timer=None

        def close():
            if timer is not None:
                win.after_cancel(timer)
            if not levels.ready:
                self.stop_fn()
            win.destroy()

        def failed(reason):
            self.stop_fn()
            if win.winfo_exists():
                if timer is not None:
                    win.after_cancel(timer)
                msg['text']=reason
                done['text']='Kapat'
            else:
                self.readback['text']=reason

        def receive(fd,mask):
            try:
                sample=fn_sample(fd)
                if sample is None:
                    return
                was_ready=levels.ready
                level=levels.accept(*sample)
                if level is None:
                    msg['text']=levels.prompt()
                else:
                    if not was_ready:
                        win.after_cancel(timer)
                        msg['text']='Beş kademe eşleşti. Fn takibi açık.\nPencereyi kapatıp parlaklığı tekrar değiştir.'
                        done['text']='Kapat'
                        self.fn_button['text']='Takibi durdur'
                    self.display_level(level)
            except (OSError,ValueError) as exc:
                failed(str(exc))

        def poll_windows():
            self.fn_poll=None
            receive(self.fn_fd,None)
            if self.fn_fd is not None:
                self.fn_poll=self.root.after(25,poll_windows)

        def start():
            nonlocal timer
            begin.destroy()
            try:
                self.fn_context=fn_stream()
                self.fn_fd=self.fn_context.__enter__()
                if sys.platform=='win32':
                    self.fn_poll=self.root.after(0,poll_windows)
                else:
                    self.root.tk.createfilehandler(self.fn_fd,tk.READABLE,receive)
            except (OSError,tk.TclError) as exc:
                failed(str(exc))
                return
            msg['text']=levels.prompt()
            timer=win.after(90000,lambda:failed(f'{levels.index}/8 bildirim. Süre doldu.'))

        begin=ttk.Button(win,text='Başlat',command=start,style='Go.TButton')
        begin.pack(pady=(14,0))
        done=ttk.Button(win,text='İptal',command=close)
        done.pack(pady=14)
        win.protocol('WM_DELETE_WINDOW',close)
        win.grab_set()

    def scan(self):
        if self.fn_fd is not None:
            self.stop_fn()
        try:
            self.io()
            self.online=True
            self.status['text']='●   RGB 60M   /   Bağlı'
        except (OSError,subprocess.SubprocessError) as exc:
            self.online=False
            self.status['text']='○   Çevrimdışı'
            self.info['text']=str(exc)[:75]
        self.readback['text']='Cihaz ayarları okunamıyor · Fn değişiklikleri görünmez' if self.online else 'Cihaz bağlı değil'
        self.undo['state']='normal' if self.online and self.applied else 'disabled'
        self.painted()

    def choose_transfer(self,requested):
        def rank(q):
            return (sum(a!=b for a,b in zip(q,requested)),
                    abs(q[2]-requested[2]),abs(q[3]-requested[3]))
        options=sorted((q for q in PRESETS if q[0]==requested[0]),key=rank)
        closest=[q for q in options if rank(q)[0]==rank(options[0])[0]][:4]
        dialog=tk.Toplevel(self.root)
        dialog.title('Uygulama seçenekleri')
        dialog.transient(self.root)
        body=ttk.Frame(dialog,padding=18)
        body.pack(fill='both',expand=True)
        ttk.Label(body,text='Seçimin  ·  '+label(requested),style='Status.TLabel').pack(anchor='w')
        ttk.Label(body,text='Bu birleşim için USB aktarımı doğrulanmadı. Bir seçenek seçip sonraki adımda onayla.',
                  wraplength=440).pack(anchor='w',pady=10)
        selected=[]
        def select(q):
            selected.append(q)
            dialog.destroy()
        for q in closest:
            ttk.Button(body,text=label(q),command=lambda q=q:select(q)).pack(fill='x',pady=3)
        ttk.Button(body,text='İptal',command=dialog.destroy).pack(anchor='e',pady=(12,0))
        dialog.bind('<Escape>',lambda e:dialog.destroy())
        dialog.grab_set()
        self.root.wait_window(dialog)
        return selected[0] if selected else None

    def send(self,undo):
        if not self.online or (undo and not self.applied):
            return
        if not undo and self.p[0]==16 and self.canvas.get_colors():
            return
        if self.base.current()<0:
            return messagebox.showinfo('Geri dönüş','Önce mevcut ışığı seç. Listede yoksa gönderme.',parent=self.root)
        p=PRESETS[self.base.current()] if undo else self.p
        if not undo and p not in PRESETS:
            p=self.choose_transfer(p)
            if p is None or p not in PRESETS:
                return
        desc=label(p) if p[0]!=16 else 'Özel mod · Klavyede kayıtlı renkler. Yerel boyama gönderilmez.'
        if p not in PRESETS or not messagebox.askokcancel('Lyra RGB',desc+'\n\nBu ayar klavyeye gönderilsin mi?',parent=self.root):
            return
        try:
            if self.fn_fd is not None:
                self.stop_fn()
            self.io(p)
            self.last_sent['text']='Son gönderilen  ·  '+label(p)
            self.applied=not undo
            self.base['state']='readonly' if undo else 'disabled'
            self.undo['state']='disabled' if undo else 'normal'
            self.preview(p)
            self.info['text']='Gönderildi. Klavyedeki parlaklığı gözle kontrol et.'
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            messagebox.showerror('Aktarım',str(exc),parent=self.root)


def test(root):
    global FILE
    from unittest.mock import patch
    from tempfile import TemporaryDirectory
    root.withdraw()
    with TemporaryDirectory() as tmp:
        FILE=Path(tmp)/'profiles.json'
        FILE.write_text(json.dumps({'Eski':PRESETS[0]}))
        calls=[]
        class FakeHost:
            supported=True
            def __init__(self):
                self.sent=[]
                self.bindings={}
                self.callback=None
                self.closed=False
            def send(self,key,down):
                self.sent.append((key,down))
            def sync_hotkeys(self,bindings,callback):
                self.bindings=dict(bindings)
                self.callback=callback
                return []
            def close(self):
                self.closed=True
        fake_host=FakeHost()
        app=App(root,lambda p=None:calls.append(p),macro_host=fake_host,macro_lead_ms=0)
        try:
            root.attributes('-alpha',0)
        except tk.TclError:
            pass
        root.deiconify()
        root.update()
        assert all(root.resizable())
        small=root.minsize()
        root.geometry(f'{small[0]}x{small[1]}')
        app.theme(False)
        app.tabs.select(1)
        root.update()
        m=app.macros
        before=calls[:]
        assert m.tree.winfo_viewable() and m.note.winfo_viewable() and m.play_btn.winfo_viewable() and m.rec_btn.winfo_viewable()
        now=[10.0]
        m._clock=lambda:now[0]
        m.start_record()
        assert m._recording and fake_host.bindings=={}
        m._record_transition('LShift',True)
        now[0]=10.040
        m._record_transition('A',True)
        now[0]=10.070
        m._record_transition('A',True)
        now[0]=10.125
        m._record_transition('A',False)
        now[0]=10.160
        m._record_transition('LShift',False)
        now[0]=10.300
        m._record_transition('W',True)
        now[0]=10.390
        m.stop_record()
        assert not m._recording
        assert m.steps==[
            ['LShift','Basılı tut',40],
            ['A','Basılı tut',85],
            ['A','Bırak',35],
            ['LShift','Bırak',140],
            ['W','Basılı tut',90],
            ['W','Bırak',0],
        ]
        m.start_record()
        assert m._recording
        app.tabs.select(0)
        root.update()
        assert not m._recording
        app.tabs.select(1)
        root.update()
        m.clear_steps()
        assert m.steps==[]
        m.key.set('A')
        m.action.set('Bas ve bırak')
        m.add()
        m.key.set('B')
        m.add()
        m.move(-1)
        assert m.steps[0][0]=='B'
        m.key.set('C')
        m.add(True)
        with patch.object(simpledialog,'askstring',return_value='Demo'):
            m.save()
        m.open('')
        m.open('Demo')
        assert json.loads(m.path.read_text(encoding='utf8'))['Demo']==m.steps and m.steps[0][0]=='C'
        m.mod_box.set('Ctrl+Alt')
        m._mod_changed()
        m.hk_box.set('F9')
        m._hk_changed()
        m.save()
        saved_json=json.loads(m.path.read_text(encoding='utf8'))
        assert saved_json['Demo']=={'steps':m.steps,'hotkey':'Ctrl+Alt+F9'}
        assert fake_host.bindings=={'Demo':'Ctrl+Alt+F9'}
        fake_host.callback('Demo')
        for _ in range(8):
            root.update()
            if m._playing is None:
                break
            import time as _time; _time.sleep(0.02)
        assert fake_host.sent[:4]==[('C',True),('C',False),('A',True),('A',False)]
        fake_host.sent.clear()
        m.start_play([['A','Basılı tut',200],['B','Bas ve bırak',0]],'HoldTest',0)
        assert m._held==['A'] and ('A',True) in fake_host.sent
        m.stop_play()
        assert m._held==[] and fake_host.sent[-1]==('A',False)
        m.hk_active.set(False)
        m._toggle_hotkeys()
        assert fake_host.bindings=={}
        m.hk_active.set(True)
        m._toggle_hotkeys()
        assert fake_host.bindings=={'Demo':'Ctrl+Alt+F9'}
        with patch.object(messagebox,'askyesno',return_value=True):
            m.delete()
        assert not m.saved and fake_host.bindings=={} and calls==before
        app.tabs.select(0)
        root.update()
        if sys.platform in ('linux','win32'):
            from contextlib import nullcontext
            if sys.platform=='win32':
                from collections import deque
                class FakeReader:
                    def __init__(self):
                        self.queue=deque()
                    def read_into(self,buf):
                        if not self.queue:
                            return None
                        buf[:32]=self.queue.popleft()
                        return 32
                r=FakeReader()
            else:
                r,w=os.pipe()
            def feed(level):
                report=bytes([15])+bytes(9)+bytes([level])+bytes(21)
                if sys.platform=='win32':
                    r.queue.append(report)
                    root.after(35)
                else:
                    os.write(w,report)
            try:
                with patch('device.fn_stream',return_value=nullcontext(r)):
                    app.preview((9,0,2,2,7))
                    app.check_fn()
                    dialog=root.grab_current()
                    def click(title):
                        next(x for x in dialog.winfo_children() if x.cget('text')==title).invoke()
                    click('Başlat')
                    for level in (3,4,3,2,1,0,1,2):
                        feed(level)
                        root.update()
                    click('Kapat')
                    feed(3)
                    root.update()
                    assert app.p==(9,0,3,2,7) and '%75' in app.readback['text']
                    for level in (0,1,2,3,4):
                        app.preview((9,1,2,2,7))
                        feed(level)
                        root.update()
                        assert app.p==app.canvas._p==(9,1,level,2,7)
                        assert app.controls[2].get()==f'%{25*level}'
                        assert label(app.p) in app.info['text']
                        assert app.apply.instate(['!disabled'])
                        assert app.apply['text']==('Uygula' if level==2 else 'Uygula…')
                    app.stop_fn()
                    assert calls==before
            finally:
                if sys.platform=='linux':
                    os.close(r)
                    os.close(w)
        app.preview((9,1,4,2,7))
        app.base.current(0)
        def choose(text):
            dialog=root.grab_current()
            buttons=dialog.winfo_children()[0].winfo_children()
            next(w for w in buttons if w.cget('text')==text).invoke()
        root.after(60,lambda:choose('İptal'))
        app.apply.invoke()
        assert calls==before and app.p==(9,1,4,2,7)
        with patch.object(messagebox,'askokcancel',return_value=False):
            root.after(60,lambda:choose(label((9,1,2,2,7))))
            app.apply.invoke()
            assert calls==before and app.p==(9,1,4,2,7)
        with patch.object(messagebox,'askokcancel',return_value=True):
            root.after(60,lambda:choose(label((9,0,4,2,7))))
            app.apply.invoke()
            assert calls==before+[(9,0,4,2,7)] and app.p==(9,0,4,2,7)
            app.undo.invoke()
            assert calls.pop()==PRESETS[0]
            assert calls.pop()==(9,0,4,2,7)
        for bit, name in ((0,'Sağ'),(1,'Sol')):
            app.controls[1].set(name)
            app.change(1)
            assert app.p[1]==bit and app.canvas._p[1]==bit
            assert label(app.p).endswith(name)
        print('Apply options and direction OK')
        print('Macros OK')
        for preset in (PRESETS[0],next(p for p in PRESETS if p[0]==16)):
            app.preview(preset)
            widths=[]
            for w,h in (small,(small[0]+300,small[1]+180),small):
                root.geometry(f'{w}x{h}')
                root.update()
                widths.append(app.canvas.winfo_width())
                assert app.canvas._size==(app.canvas.winfo_width(),app.canvas.winfo_height())
                assert app.apply.winfo_viewable() and app.grip.winfo_viewable()
                assert app.canvas.winfo_height()>=144
                assert app.apply.winfo_rooty()+app.apply.winfo_height()<=root.winfo_rooty()+root.winfo_height()
            assert widths[0]==widths[2]<widths[1]
        print('Resize OK', small, widths)
        root.withdraw()
        with patch.object(messagebox,'askokcancel',return_value=True), \
             patch.object(messagebox,'askyesno',return_value=True) as yes, \
             patch.object(messagebox,'showerror',side_effect=AssertionError), \
             patch.object(simpledialog,'askstring',side_effect=['Örnek','Tuşlar']):
            app.theme(False,True)
            assert app.theme_path.read_text()=='light'
            app.theme(True,True)
            app.base.current(0)
            for p in PRESETS:
                app.preview(p)
                app.apply.invoke()
                assert calls[-1]==p
                assert app.last_sent['text'].endswith(label(p))
            app.preview(PRESETS[0])
            assert app.last_sent['text'].endswith(label(PRESETS[-1]))
            assert app.fn_fd is None and '%75' not in app.readback['text']
            app.edit('new')
            app.edit('rename')
            app.controls[0].set(MODES[16])
            app.change(0)
            app.canvas.set_colors({'A':'#123abc'})
            app.painted()
            app.send(False)
            app.edit('update')
            app.canvas.set_colors({})
            app.load()
            assert app.canvas.get_colors()['A']=='#123abc'
            assert read_profiles()['Eski'][0]==PRESETS[0]
            yes.return_value=False
            app.edit('delete')
            assert 'Tuşlar' in read_profiles()
            yes.return_value=True
            app.edit('delete')
            assert list(read_profiles())==['Eski']
            assert len(calls)==len(PRESETS)+1
            app.undo.invoke()
            assert calls[-1]==PRESETS[0] and len(calls)==len(PRESETS)+2
            print('GUI OK',root.winfo_reqwidth(),root.winfo_reqheight())
        root.destroy()


if __name__=='__main__':
    if tk is None:
        sys.stderr.write(
            'Hata: tkinter (libtk8.6.so) bulunamadı.\n'
            'Kurulum için: Arch/CachyOS: sudo pacman -S tk  |  '
            'Debian/Ubuntu: sudo apt install python3-tk  |  '
            'Fedora: sudo dnf install python3-tkinter\n'
            f'Ayrıntı: {_TK_IMPORT_ERROR}\n'
        )
        raise SystemExit(1)
    try:
        root=tk.Tk()
    except tk.TclError as exc:
        sys.stderr.write(f'Hata: Grafik penceresi açılamadı ({exc}).\n')
        raise SystemExit(1)
    if '--test' in sys.argv:
        test(root)
    else:
        App(root)
        root.mainloop()


