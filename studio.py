import threading
from pathlib import Path

def launch(test=None):
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VibexC.CrosshairVibe")
    import sys
    if hasattr(sys,'_MEIPASS'):
        # pywebview probes all three architectures, even for a 64-bit process.
        for arch in ('win-arm64','win-x86'):
            (Path(sys._MEIPASS)/'webview/lib/runtimes'/arch/'native').mkdir(parents=True,exist_ok=True)
    if test:
        import logging
        logging.basicConfig(filename='cv-test.log',level=logging.DEBUG,force=True)
        sys.stderr=open('cv-stderr.log','w')
    import webview
    if test:
        logging.getLogger('pywebview').setLevel(logging.DEBUG)
        logging.getLogger('pywebview').addHandler(logging.FileHandler('cv-detail.log'))
    from CrosshairVibe import resource_path, Overlay, Manager
    import clr
    clr.AddReference("System.Drawing")
    manager = Manager()
    if test: manager.visible=False
    lock = threading.Lock()
    stop,ready=threading.Event(),threading.Event()
    errors=[]
    def loop():
        import CrosshairVibe as cv
        try:
            overlay=cv.Overlay()
            manager.hwnd=overlay.hwnd
            msg=cv.wt.MSG()
            try:
                while not stop.is_set():
                    while cv.user32.PeekMessageW(ctypes.byref(msg),None,0,0,1):
                        cv.user32.TranslateMessage(ctypes.byref(msg))
                        cv.user32.DispatchMessageW(ctypes.byref(msg))
                    with lock:
                        manager.poll()
                        overlay.draw(manager)
                    ready.set()
                    stop.wait(.012)
            finally:
                overlay.close()
        except Exception as exc:
            errors.append(exc)
            ready.set()
    worker=threading.Thread(target=loop,daemon=True)
    worker.start()
    ready.wait(8)
    if errors: raise errors[0]
    if not ready.is_set(): raise RuntimeError('Overlay startup timed out')
    class Api:
        def request(self, op, data=None):
            if op == 'github':
                import os
                os.startfile('https://github.com/VibexC/Crosshair-Vibe')
                return {}
            if op == 'licenses':
                import os
                os.startfile(str(resource_path('THIRD_PARTY_LICENSES.txt')))
                return {}
            if op == 'minimize':
                window.minimize()
                return {}
            if op == 'close':
                window.destroy()
                return {}
            with lock:
                try:
                    if errors: raise errors[0]
                    return {'value': manager.handle(op,data)}
                except Exception as exc:
                    return {'error': str(exc)}

    ui = resource_path('ui')
    html = (ui/'index.html').read_text('utf8')
    for file in ('studio.css','studio.js'):
        html = html.replace('@@'+file+'@@', (ui/file).read_text('utf8'))
    window = webview.create_window('Crosshair-Vibe 2.0.1',html=html,js_api=Api(),
        width=1120,height=770,min_size=(875,650),frameless=True,easy_drag=False,
        shadow=True,background_color='#101315',hidden=bool(test))
    try:
        webview.start(test, (window,) if test else (), gui='edgechromium',
                      storage_path=str(__import__('CrosshairVibe').BASE/'webview') if test else None,
                      icon=str(resource_path('crosshairvibe.ico')))
    finally:
        stop.set()
        worker.join(2)
