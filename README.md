<p align="center">
  <img src="assets/logo.png" alt="PyPhoto Editor logo" width="140">
</p>

<h1 align="center">PyPhoto Editor</h1>

<p align="center"><b>A free, open-source desktop photo editor for Windows, macOS and Linux.</b></p>

<p align="center">
  <a href="https://github.com/CosmicViraj/pyphoto-editor/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/CosmicViraj/pyphoto-editor?color=7c5cff&label=release"></a>
  <a href="https://github.com/CosmicViraj/pyphoto-editor/releases"><img alt="Downloads" src="https://img.shields.io/github/downloads/CosmicViraj/pyphoto-editor/total?color=00c2ff"></a>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-4f46e5">
  <img alt="Platforms" src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-262938">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-34c759"></a>
</p>

<p align="center">
  <a href="#-download">Download</a> ·
  <a href="#-features">Features</a> ·
  <a href="#-run-from-source">Run from source</a> ·
  <a href="#-keyboard-shortcuts">Shortcuts</a> ·
  <a href="#-contributing">Contribute</a>
</p>

---

**PyPhoto Editor** is a fast, dark-themed desktop photo editor. Open a photo, tune it with 16 live sliders, try 19 one-click filters, draw on it, hide faces, stamp your logo, and save. It is free, it works offline, and your photos never leave your computer.

Built with Python, Tkinter and [Pillow](https://python-pillow.org). No account, no subscription, no ads.

## 📥 Download

### Windows

1. Download **`PyPhotoEditor-v2.0-windows.zip`** from the [**Releases page**](https://github.com/CosmicViraj/pyphoto-editor/releases/latest).
2. Right-click the zip and choose **Extract All**.
3. Open the extracted folder and double-click **`PyPhotoEditor.exe`**.

> [!NOTE]
> **Blue "Windows protected your PC" screen?** Click **More info**, then **Run anyway**.
> Windows shows this for new apps that are not yet code-signed. The complete source code is in this repository, so you can read exactly what the app does.
> Keep the `_internal` folder next to the exe. The app needs it to run.

### macOS and Linux

Run it from source (it takes about a minute). See [Run from source](#-run-from-source).

## ✨ Features

### Adjust
- **16 adjustments** in three groups:
  - **Light:** exposure, brightness, contrast, highlights, shadows, fade
  - **Color:** temperature, tint, hue, saturation, vibrance
  - **Detail:** clarity, sharpness, blur, grain, vignette
- **Live preview** while you drag, and a **live histogram** (RGB plus luminance)
- **Auto enhance** for one-click contrast, colour and sharpness

### Filters
- **19 one-click filters:** B&W, Noir, Sepia, Vintage, Cool, Warm, Cinematic, Dramatic, Fade, Vivid, Duotone, Glow, Sketch, Emboss, Solarize, Posterize, Invert, Pixelate and Sharpen
- Thumbnails built from **your own photo**, plus a **strength slider** to blend any filter in or out
- Combine a filter with adjustments and apply both in one step

### Tools
- **Crop** with presets (Free, Original, 1:1, 4:3, 3:4, 3:2, 2:3, 16:9, 9:16) and a thirds grid
- **Draw:** pen, line, arrow, rectangle and ellipse, with anti-aliased edges, a colour palette, adjustable size and optional fill
- **Redact:** drag a box to **blur** or **pixelate** faces, plates or anything private
- **Rotate** by 90° or any angle, **flip**, and **resize**
- **Frames:** solid or Polaroid-style borders

### Logo, text and overlays
- **Logo / watermark stamping:** use the built-in logo, your own image or text. Place it in any corner, the centre, or tile it across the photo, with size, opacity, margin and rotation controls
- **Text** with font, size, colour, outline, shadow, opacity and rotation
- **Image overlays** with opacity, rotation and circle crop

### Workflow
- **History panel:** every step has a name, and you can click any one to jump back to it
- Undo and redo (30 steps), a **compare with original** button, and **zoom toward the cursor**
- Pixel colour readout (X, Y, RGB and hex) under the mouse
- **Paste** an image straight from the clipboard
- Save as PNG, JPEG, WebP, BMP or TIFF, with a quality setting for JPEG and WebP

## 🐍 Run from source

Requires **Python 3.9 or newer**. Tkinter ships with Python on Windows and macOS. On Linux, install it first: `sudo apt install python3-tk`.

```bash
git clone https://github.com/CosmicViraj/pyphoto-editor.git
cd pyphoto-editor
pip install pillow
python photo_editor.py
```

Open a photo straight from the command line:

```bash
python photo_editor.py path/to/photo.jpg
```

## 🔨 Build the .exe yourself

```bash
pip install pillow pyinstaller
pyinstaller --noconfirm --windowed --onedir --noupx --name PyPhotoEditor --icon assets/icon.ico photo_editor.py
```

The app is created in `dist/PyPhotoEditor/`. On Windows you can also double-click `build_exe.bat`.

The logo and icon are drawn by the app itself. To regenerate them, run `python photo_editor.py --export-logo assets`.

## ⌨️ Keyboard shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl` + `O` / `Ctrl` + `V` | Open / paste an image |
| `Ctrl` + `S` | Save or export |
| `Ctrl` + `Z` / `Ctrl` + `Y` | Undo / redo |
| `Ctrl` + `0` / `Ctrl` + `1` | Fit to window / 100% zoom |
| Mouse wheel | Zoom toward the cursor |
| Middle-drag | Pan |
| Hold right mouse button | Compare with the original |
| `Enter` / `Esc` | Apply crop / cancel the current tool |
| `F1` | About and shortcuts |
| Double-click a slider | Reset that slider |

## 🗂 Project structure

```
pyphoto-editor/
├── photo_editor.py        # the whole app: image engine + Tkinter UI
├── requirements.txt
├── PyPhotoEditor.spec     # PyInstaller build settings
├── build_exe.bat          # one-click Windows build
└── assets/
    ├── logo.png
    └── icon.ico
```

## 🧠 Under the hood

- Adjustments and filters preview on a **downscaled proxy** of your photo, so sliders stay smooth even on large images. **Apply** re-runs the same pipeline on the full-resolution image.
- Effect sizes (blur, clarity, pixelate, vignette) scale with the image dimensions, so the preview matches the saved result.
- Only the **visible part** of the image is resampled while you zoom and pan.
- Drawing and shapes are rendered **supersampled** for smooth edges.

## 🛣 Ideas for the future

- [ ] Curves and levels
- [ ] Layers
- [ ] Batch resize and watermark a whole folder
- [ ] Drag-and-drop to open files
- [ ] Healing / clone tool

Have an idea? [Open an issue](https://github.com/CosmicViraj/pyphoto-editor/issues).

## 🤝 Contributing

Contributions are welcome. Fork the repo, make your change, and open a pull request. For bugs, please include your operating system, Python version and the steps to reproduce.

## 📄 License

Released under the [MIT License](LICENSE). Free to use, modify and share.

## 🙏 Built with

[Python](https://www.python.org) · [Tkinter](https://docs.python.org/3/library/tkinter.html) · [Pillow](https://python-pillow.org) · [PyInstaller](https://pyinstaller.org)
