import time
import traceback


def check(window):
    import CrosshairVibe as cv
    js=window.run_js
    try:
        window.events.loaded.wait(12)
        for _ in range(30):
            if js("document.querySelectorAll('.tile').length")==36: break
            time.sleep(.2)
        assert js("document.querySelectorAll('.tile').length")==36, js("[document.body.innerText.slice(0,400),typeof window.pywebview,typeof window.pywebview?.api,document.getElementById('toast')?.innerText]")
        def action(code):
            js(code+';true')
            time.sleep(.5)
        action("$('library').click();document.querySelector('.tile .row button').click()")
        action("$('clear').click();$('undo').click();$('visible').click()")
        assert js("state.visible")
        action("$('visible').click();$('name').value='Test';$('name').dispatchEvent(new Event('input'));$('save').click()")
        assert js("state.active==='Test' && items.length===37 && !state.visible")
        assert (cv.PNG_DIR/'Test.png').is_file()
        (cv.BASE/'PASS.txt').write_text('WebView2, 36 presets, editor, undo, visibility, save and PNG passed')
    except Exception:
        (cv.BASE/'failed.txt').write_text(traceback.format_exc(),'utf8')
    finally:
        window.destroy()
