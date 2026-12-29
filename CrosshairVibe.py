import sys, os, json, base64, zlib, ctypes, time, re
from pathlib import Path
import struct

APP_NAME = 'CrosshairVibe'
BASE = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / APP_NAME
if '--self-test' in sys.argv:
    BASE = Path.cwd()/('cv-check-'+str(os.getpid()))
PNG_DIR = BASE / 'crosshairs'
JSON_DIR = BASE / 'json'  # legacy import folder
LIBRARY_FILE = BASE / 'crosshairs.json'
def resource_path(name):
    base = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
    return base / name

BUNDLED_LIBRARY = resource_path('preset_library.json')
APP_ICON = resource_path('crosshairvibe.ico')
CONFIG = BASE / 'config.json'
GRID_SIZES = (4, 8, 16, 32)
SCALES = (25, 50, 75, 100, 125, 150, 200, 300, 400, 500)

def encode_code(payload):
    raw=json.dumps(payload,separators=(',',':')).encode(); return 'CV1:'+base64.urlsafe_b64encode(zlib.compress(raw,9)).decode().rstrip('=')


def decode_code(code):
    code=code.strip()
    if not code.startswith('CV1:'): raise ValueError('Unknown crosshair code. Expected CV1: prefix.')
    token=code[4:]; token += '='*((4-len(token)%4)%4); stream=zlib.decompressobj(); raw=stream.decompress(base64.urlsafe_b64decode(token),500000)
    if not stream.eof: raise ValueError('Invalid or oversized code')
    obj=json.loads(raw)
    if obj.get('format')!='CrosshairVibe' or int(obj.get('version',0))!=1: raise ValueError('Unsupported crosshair JSON format.')
    return obj


if os.name == 'nt':
    from ctypes import wintypes as wt
    user32 = ctypes.WinDLL('user32', use_last_error=True)

    def win_function(name, result, *args):
        fn = getattr(user32, name)
        fn.restype, fn.argtypes = result, args
        return fn

    foreground = win_function('GetForegroundWindow', wt.HWND)
    window_rect = win_function('GetWindowRect', wt.BOOL, wt.HWND, ctypes.POINTER(wt.RECT))
    get_style = win_function('GetWindowLongW', wt.LONG, wt.HWND, ctypes.c_int)
    set_style = win_function('SetWindowLongW', wt.LONG, wt.HWND, ctypes.c_int, wt.LONG)
    position = win_function('SetWindowPos', wt.BOOL, wt.HWND, wt.HWND,
                            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT)
    next_window = win_function('GetWindow', wt.HWND, wt.HWND, wt.UINT)
    is_visible = win_function('IsWindowVisible', wt.BOOL, wt.HWND)


    class MonitorInfo(ctypes.Structure):
        _fields_ = [('size', wt.DWORD), ('monitor', wt.RECT), ('work', wt.RECT), ('flags', wt.DWORD)]

    primary_monitor = win_function('MonitorFromPoint', wt.HANDLE, wt.POINT, wt.DWORD)
    window_monitor = win_function('MonitorFromWindow', wt.HANDLE, wt.HWND, wt.DWORD)
    monitor_info = win_function('GetMonitorInfoW', wt.BOOL, wt.HANDLE, ctypes.POINTER(MonitorInfo))

    def monitor_bounds(monitor):
        info = MonitorInfo()
        info.size = ctypes.sizeof(info)
        if monitor_info(monitor, ctypes.byref(info)):
            return info.monitor


class Overlay:

    def __init__(self):
        user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
        create = win_function('CreateWindowExW', wt.HWND, wt.DWORD, wt.LPCWSTR, wt.LPCWSTR,
            wt.DWORD, *([ctypes.c_int]*4), wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID)
        self.hwnd = create(0x080800a8, 'STATIC', 'Crosshair-Vibe overlay', 0x80000000,
                           0,0,1,1,None,None,None,None)
        if not self.hwnd:
            raise ctypes.WinError(ctypes.get_last_error())
        self.last_target = None
        self.shown = False

    def sync_window(self):
        side = self.side
        hwnd, front = self.hwnd, foreground()
        rect = wt.RECT()
        # Use physical monitor bounds. Qt rounds logical widths at fractional DPI.
        monitor = primary_monitor(wt.POINT(0, 0), 1)
        if front and window_rect(front, ctypes.byref(rect)):
            candidate = window_monitor(front, 2)
            bounds = monitor_bounds(candidate)
            if bounds and all(abs(getattr(rect, k)-getattr(bounds, k)) <= 2
                              for k in ('left','top','right','bottom')):
                monitor = candidate
        bounds = monitor_bounds(monitor)
        if not bounds:
            return
        x, y = bounds.left, bounds.top
        width, height = bounds.right-x, bounds.bottom-y
        left, top = x+(width-side)//2, y+(height-side)//2
        target = (front, left, top, side)
        style = get_style(hwnd, -20)
        # WS_EX_LAYERED | TOOLWINDOW | NOACTIVATE | TRANSPARENT
        required = 0x80000 | 0x80 | 0x08000000 | 0x20
        if style & required != required:
            set_style(hwnd, -20, style | required)
        actual = wt.RECT()
        window_rect(hwnd, ctypes.byref(actual))
        moved = (actual.left, actual.top, actual.right, actual.bottom) != (
            left, top, left+side, top+side)
        # Only raise again if the foreground window overtook us.
        above = next_window(hwnd, 3)  # GW_HWNDPREV
        overtaken = False
        for _ in range(32):
            if not above:
                break
            if above == front and is_visible(above):
                overtaken = True
                break
            above = next_window(above, 3)
        if moved or target != self.last_target or not style & 8 or overtaken:
            # HWND_TOPMOST, SWP_NOACTIVATE | SWP_NOOWNERZORDER
            if position(hwnd, -1, left, top, side, side, 0x10 | 0x200):
                self.last_target = target

    def close(self):
        user32.DestroyWindow(wt.HWND(self.hwnd))

    def draw(self, m):
        d = m.draft or m.items.get(m.active)
        if not m.visible or not d:
            if self.shown:
                user32.ShowWindow(wt.HWND(self.hwnd),0)
                self.shown = False
            return
        now = time.monotonic()
        settings = (m.base_size,m.scale,m.transparency)
        if self.shown and self.previous is d and settings == self.settings:
            if now >= self.check:
                self.sync_window()
                self.check = now + .2
            return
        size, scale, alpha = (d['base_size'], d['scale'], d['transparency']) if m.draft else settings
        n = self.side = max(4, min(1280, int(size*scale/100)))
        self.sync_window()
        dib = struct.pack('<IiiHHIIiiII',40,n,-n,1,32,0,n*n*4,0,0,0,0)
        bits = ctypes.c_void_p()
        dc = gdi.CreateCompatibleDC(None)
        bmp = gdi.CreateDIBSection(dc,dib,0,ctypes.byref(bits),None,0)
        if not bmp:
            gdi.DeleteDC(dc)
            raise ctypes.WinError()
        old = gdi.SelectObject(dc,bmp)
        try:
            ctypes.memmove(bits, pixels(d,n), n*n*4)
            blend = (ctypes.c_ubyte*4)(0,0,round(255*(100-alpha)/100),1)
            if not update(self.hwnd,None,None,ctypes.byref(wt.SIZE(n,n)),dc,
                          ctypes.byref(wt.POINT()),0,blend,2):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            gdi.SelectObject(dc,old)
            gdi.DeleteObject(bmp)
            gdi.DeleteDC(dc)
        if not self.shown:
            user32.ShowWindow(wt.HWND(self.hwnd),4)
        self.shown,self.previous,self.settings,self.check=True,d,settings,now+.2


gdi=ctypes.WinDLL('gdi32')
P=ctypes.c_void_p
for name,restype,args in [('CreateCompatibleDC',P,[P]),('CreateDIBSection',P,[P,P,wt.UINT,P,P,wt.DWORD]),
                          ('SelectObject',P,[P,P]),('DeleteDC',wt.BOOL,[P]),('DeleteObject',wt.BOOL,[P])]:
    fn=getattr(gdi,name)
    fn.restype,fn.argtypes=restype,args
update=win_function('UpdateLayeredWindow',wt.BOOL,P,P,P,P,P,P,wt.DWORD,P,wt.DWORD)


def pixels(d,n,png=False):
    buf=bytearray(n*n*4)
    grid=d['grid']
    outline=round(d['outline_width']*n/256)
    for w in ([outline,0] if outline else [0]):
        for c in d['cells']:
            x,y=c['x'],c['y']
            rgb=bytes.fromhex((d['outline'] if w else c['color'])[1:])
            left=max(0,x*n//grid-w)
            right=min(n,(x+1)*n//grid+w)
            line=((rgb if png else rgb[::-1])+b'\xff')*(right-left)
            for row in range(max(0,y*n//grid-w),min(n,(y+1)*n//grid+w)):
                start=(row*n+left)*4
                buf[start:start+len(line)]=line
    return bytes(buf)


def png_bytes(d):
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    buf=pixels(d,256,True)
    rows=b''.join(b'\0'+buf[i:i+1024] for i in range(0,len(buf),1024))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',256,256,8,6,0,0,0))
            +chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))


def from_png(raw,n,name):
    from System import Array, Byte
    from System.IO import MemoryStream
    from System.Drawing import Bitmap
    if n not in GRID_SIZES or len(raw)>5000000 or raw[:8]!=b'\x89PNG\r\n\x1a\n' or max(struct.unpack('>II',raw[16:24]))>4096:
        raise ValueError('Expected a PNG up to 4096 pixels per side')
    stream=MemoryStream(Array[Byte](raw))
    try:
        image=Bitmap(stream)
        cells=[]
        try:
            for y in range(n):
                for x in range(n):
                    color=image.GetPixel(int((x+.5)*image.Width/n),int((y+.5)*image.Height/n))
                    if color.A>16:
                        cells.append(dict(x=x,y=y,color='#%02x%02x%02x'%(color.R,color.G,color.B)))
        finally:
            image.Dispose()
    finally:
        stream.Dispose()
    return normalize(dict(name=name,grid=n,cells=cells,outline_width=0))


def color(s):
    if not re.fullmatch('#[0-9a-fA-F]{6}',s):
        raise ValueError('Invalid pixel color')
    return s


def normalize(d):
    n=int(d['grid'])
    if n not in GRID_SIZES or len(d['cells'])>n*n:
        raise ValueError('Invalid grid')
    cells=[]
    for p in d['cells']:
        x,y=int(p['x']),int(p['y'])
        if not (0<=x<n and 0<=y<n):
            raise ValueError('Invalid pixel position')
        cells.append(dict(x=x,y=y,color=color(p['color'])))
    return dict(format=APP_NAME,version=1,name=str(d.get('name','Custom'))[:128],grid=n,cells=cells,
                outline=color(d.get('outline','#000000')),outline_width=min(12,max(0,float(d.get('outline_width',1)))),
                transparency=min(100,max(0,int(d.get('transparency',0)))),scale=min(500,max(25,int(d.get('scale',100)))),
                base_size=min(256,max(16,int(d.get('base_size',64)))),source='custom')


def write(path,data):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(data,indent=2),'utf8')
    tmp.replace(path)


def safe(name):
    return name and Path(name).name==name and not re.search(r'[<>:"/\\|?*\x00-\x1f]',name) and not Path(name).is_reserved() and name==name.rstrip('. ')


def clipboard(text,hwnd):
    kernel=ctypes.windll.kernel32
    kernel.GlobalAlloc.restype=kernel.GlobalLock.restype=P
    raw=(text+'\0').encode('utf-16le')
    if not user32.OpenClipboard(P(hwnd)):
        raise ValueError('Clipboard is busy')
    ptr=P(kernel.GlobalAlloc(2,len(raw)))
    try:
        dst=kernel.GlobalLock(ptr)
        if not dst: raise MemoryError()
        ctypes.memmove(dst,raw,len(raw))
        kernel.GlobalUnlock(ptr)
        user32.EmptyClipboard()
        if not user32.SetClipboardData(13,ptr):
            raise ValueError('Clipboard unavailable')
        ptr=None
    finally:
        if ptr: kernel.GlobalFree(ptr)
        user32.CloseClipboard()


class Manager:
    def __init__(self):
        PNG_DIR.mkdir(parents=True,exist_ok=True)
        self.items,self.edges,self.draft,self.typing={}, {},None,False
        cfg=json.loads(CONFIG.read_text('utf8')) if CONFIG.exists() else {}
        self.active=cfg.get('active','Classic_16x16')
        self.visible=bool(cfg.get('visible',True))
        self.scale=min(500,max(25,int(cfg.get('scale',100))))
        self.base_size=min(256,max(16,int(cfg.get('base_size',64))))
        self.transparency=min(100,max(0,int(cfg.get('transparency',0))))
        self.toggle_vk=int(cfg.get('toggle_vk',53))
        self.grid_brightness=int(cfg.get('grid_brightness',65))
        self.binds=cfg.get('binds',{})
        self.library=json.loads(LIBRARY_FILE.read_text('utf8')) if LIBRARY_FILE.exists() else dict(format='CrosshairVibeLibrary',version=1)
        self.deleted=self.library.setdefault('deleted_presets',[])
        for item in self.library.get('crosshairs',[])+json.loads(BUNDLED_LIBRARY.read_text('utf8'))['crosshairs']:
            name=item['name']
            if name in self.items or (name in self.deleted and item.get('source')=='preset'): continue
            if not safe(name): raise ValueError('Invalid saved crosshair name')
            d=normalize(item)
            d.update(name=name,source=item.get('source','custom'))
            self.items[name]=d
            path=PNG_DIR/(name+'.png')
            if not path.exists(): path.write_bytes(png_bytes(d))
        self.scan()
        if self.active not in self.items: self.active=next(iter(self.items),'')
        self.binds={k:int(v) for k,v in self.binds.items() if k in self.items and v}

    def scan(self):
        for path in [*JSON_DIR.glob('*.json'),*PNG_DIR.glob('*.png')]:
            if path.stem in self.items or path.stem in self.deleted: continue
            try:
                if path.suffix.lower()=='.json':
                    item=json.loads(path.read_text('utf8'))
                    item.setdefault('name',path.stem)
                    d=normalize(item)
                else:
                    if path.stat().st_size>5000000: continue
                    d=from_png(path.read_bytes(),32,path.stem)
                if safe(d['name']) and d['name'] not in self.deleted:
                    self.items.setdefault(d['name'],d)
            except Exception:
                continue
        self.persist()

    def persist(self):
        self.library['crosshairs']=list(self.items.values())
        write(LIBRARY_FILE,self.library)

    def config(self):
        write(CONFIG,{k:getattr(self,k) for k in ('active','visible','scale','base_size','transparency','toggle_vk','grid_brightness','binds')})

    def poll(self):
        for name,vk in [('',self.toggle_vk),*self.binds.items()]:
            down=bool(user32.GetAsyncKeyState(vk)&0x8000)
            if not self.typing and down and not self.edges.get(vk):
                if name:
                    self.active,self.draft,self.visible=name,None,True
                else:
                    self.visible=not self.visible
                self.config()
            self.edges[vk]=down

    def handle(self,op,data):
        m=self
        def state():
            return dict(active=m.active,visible=m.visible,toggle=m.toggle_vk,size=m.base_size,scale=m.scale,
                        transparency=m.transparency,brightness=m.grid_brightness,binds=dict(m.binds))
        if op=='status': return state()
        if op=='library':
            return dict(state=state(),items=sorted(m.items.values(),key=lambda d:(d['source']=='preset',d['name'].casefold())))
        if op=='typing':
            m.typing=bool(data)
            return True
        if op=='visible': m.visible=bool(data)
        elif op=='select':
            if data not in m.items: raise ValueError('Unknown crosshair')
            m.active,m.draft=data,None
        elif op in ('edit','save','copy'):
            d=normalize(data)
            if op=='copy':
                clipboard(encode_code(d),m.hwnd)
                return True
            m.draft=d
            if op=='edit': return True
            if not d['cells']: raise ValueError('Draw at least one pixel first')
            base=re.sub('[^A-Za-z0-9 _-]','',d['name']).strip().replace(' ','_')[:64] or 'Crosshair'
            if not safe(base): base='Design_'+base
            name,i=base,1
            used={k.casefold() for k in m.items}
            while name.casefold() in used or (PNG_DIR/(name+'.png')).exists():
                name=base+str(i)
                i+=1
            d['name']=name
            (PNG_DIR/(name+'.png')).write_bytes(png_bytes(d))
            m.items[name]=d
            m.active,m.draft=name,None
            m.scale,m.base_size,m.transparency=d['scale'],d['base_size'],d['transparency']
            m.persist()
        elif op=='import':
            return normalize(decode_code(data) if data.startswith('CV1:') else json.loads(data))
        elif op=='png':
            return from_png(base64.b64decode(data['image']),int(data['grid']),data['name'])
        elif op=='delete':
            if data not in m.items or not safe(data): raise ValueError('Invalid name')
            if m.items[data]['source']=='preset' and data not in m.deleted: m.deleted.append(data)
            m.items.pop(data)
            m.binds.pop(data,None)
            if m.active==data: m.active,m.draft=next(iter(m.items),''),None
            m.persist()
            (PNG_DIR/(data+'.png')).unlink(missing_ok=True)
            (JSON_DIR/(data+'.json')).unlink(missing_ok=True)
        elif op=='scan': m.scan()
        elif op=='brightness': m.grid_brightness=max(0,min(100,int(data)))
        elif op=='bind':
            key,name=int(data['key']),data['name']
            if not 0<=key<256: raise ValueError('Invalid key')
            if key and (any(k==key and n!=name for n,k in m.binds.items()) or (name and key==m.toggle_vk)):
                raise ValueError('This key is already assigned')
            if not name and key: m.toggle_vk=key
            elif name in m.items:
                if key: m.binds[name]=key
                else: m.binds.pop(name,None)
            m.edges[key]=True
        else: raise ValueError('Unknown action')
        m.config()
        return state()


if __name__=='__main__':
    from studio import launch
    try:
        if '--self-test' in sys.argv:
            from verify_app import check
            launch(check)
        else:
            launch()
    except Exception as exc:
        if '--self-test' in sys.argv:
            import traceback
            BASE.mkdir(exist_ok=True)
            (BASE/'failed.txt').write_text(traceback.format_exc(),'utf8')
        else:
            user32.MessageBoxW(None,str(exc),'Crosshair-Vibe',16)
        raise
