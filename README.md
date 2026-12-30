# Crosshair-Vibe

Create a pixel crosshair, preview it over a game and switch designs with a hotkey. CrosshairVibe runs on Windows and keeps your designs on your PC.

**Version 2.0.1** · [Changes](CHANGELOG.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

![CrosshairVibe editor with a 16×16 crosshair and live appearance controls](screenshots/crosshair-customizer.png)

## Safety and game compatibility

Before using Crosshair-Vibe with any game or application, personally check its current rules, terms of service and anti-cheat policies to confirm that external crosshairs are permitted. Permission for one game or another type of overlay does not imply permission for this tool. If the rules are unclear, contact the publisher or do not use the overlay. Compatibility and freedom from account penalties are not guaranteed. Use at your own risk; the maintainer cannot grant permission on behalf of game publishers.

## Start from source

1. Install 64-bit [Python 3.12](https://www.python.org/downloads/windows/) with Python on PATH and the [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/).
2. Download or clone this branch and extract the entire project.
3. Run **Start_CrosshairVibe.bat**. The first run may need an internet connection to install dependencies. The interface and overlay work offline after setup.

To start manually from the project directory, run the following in PowerShell.

```powershell
python -m pip install -r requirements.txt
python CrosshairVibe.py
```

## Set up the overlay

- Press **5** to show or hide the overlay. Click **Toggle** to assign another key.
- Open **Library** and click a preview to activate it. Choose **Edit** to load the design in the editor.
- Click **Set key** on a tile to assign a shortcut. Press Delete during assignment to clear it.
- Use borderless fullscreen or windowed mode. The overlay defaults to the primary monitor and follows a foreground fullscreen window that matches another monitor. Exclusive fullscreen and games that block external overlays may hide it.
- If the crosshair disappears, check **Overlay**, transparency and size. At 100% transparency the crosshair is invisible.

![CrosshairVibe library with grid filters, previews and key assignments](screenshots/crosshair-previews.png)

## Make a design

Choose a 4×4, 8×8, 16×16 or 32×32 grid. Draw with the left mouse button and erase with the right. **Apply to all** recolors the filled cells. Adjust outline, size, scale and transparency while watching the overlay. **Save as new crosshair** keeps the original and adds a number if the name is taken.

Use **Copy code** to share a CV1 code. **Import** accepts codes, JSON and PNG files. Select the destination grid before importing a PNG. **Rescan folder** checks for new PNGs and legacy JSON designs.

## Local data and upgrades

Crosshair-Vibe continues to use `%LOCALAPPDATA%\CrosshairVibe`. Back up this folder before switching versions.

| Path | Contents |
| --- | --- |
| `config.json` | Active design, visibility, shortcuts and display settings |
| `crosshairs.json` | Saved designs and deleted preset list |
| `crosshairs\` | PNGs used for previews and the overlay |
| `launcher.log` | Launcher and startup diagnostics |

## Build on Windows

Run Build_EXE.bat with 64-bit Python 3.12. The single EXE uses native Windows layered windows and the WebView2 editor. The Qt classic editor has been retired. Open Licenses in the footer for the collected notices.

Maintained by VibexC. Original MIT work by uzpj. See [LICENSE](LICENSE).
