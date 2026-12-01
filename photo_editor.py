"""PyPhoto Editor 2.0 - advanced desktop photo editor (Tkinter + Pillow), dark studio UI.

Install:  pip install pillow
Run:      python photo_editor.py [image]
Logo:     python photo_editor.py --export-logo [folder]   (writes logo.png + icon.ico)
"""
import math
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, colorchooser
from PIL import (Image, ImageTk, ImageEnhance, ImageFilter, ImageOps, ImageDraw, ImageFont,
                 ImageChops, ImageColor)

RS = getattr(Image, "Resampling", Image)  # resampling enum (works on old and new Pillow)

APP_NAME, APP_VERSION = "PyPhoto Editor", "2.0"
BG, PANEL, CARD, HOVER = "#12131a", "#1c1e28", "#262938", "#323650"
ACCENT, ACCENT_H = "#7c5cff", "#9a80ff"
TEXT, MUTED, LINE = "#eceef7", "#8b8fa8", "#2e3144"
FONT = "Segoe UI"
MAX_HISTORY, PROXY_SIZE, SIDEBAR_W = 30, 1100, 330
THUMB_W, THUMB_H = 88, 62
IMG_TYPES = [("Images", "*.jpg *.jpeg *.png *.bmp *.gif *.tif *.tiff *.webp"), ("All", "*.*")]
PALETTE = ["#ff3b30", "#ff9500", "#ffd60a", "#34c759", "#0a84ff", "#bf5af2", "#ffffff", "#000000"]
HINT = [None]  # status-bar hint callback, set by the app


# =====================================================================================
#  Logo
# =====================================================================================
def draw_logo(size=256):
    """The PyPhoto mark: gradient tile, camera-aperture iris and a sparkle (drawn 4x, downsampled)."""
    n = size * 4
    gx = Image.linear_gradient("L").rotate(90).resize((n, n))
    gy = Image.linear_gradient("L").resize((n, n))
    diag = Image.blend(gx, gy, 0.5)
    stops = [(124, 92, 255), (79, 70, 229), (0, 194, 255)]
    luts = [[], [], []]
    for v in range(256):
        t = v / 255
        a, b, u = (stops[0], stops[1], t / .5) if t < .5 else (stops[1], stops[2], (t - .5) / .5)
        for c in range(3):
            luts[c].append(int(a[c] + (b[c] - a[c]) * u))
    tile = Image.merge("RGB", [diag.point(luts[c]) for c in range(3)])
    mask = Image.new("L", (n, n), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, n - 1, n - 1), radius=int(n * .225), fill=255)
    out = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    out.paste(tile, (0, 0), mask)

    gloss = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(gloss).ellipse((-n * .2, -n * .75, n * 1.2, n * .42), fill=(255, 255, 255, 36))
    gloss = gloss.filter(ImageFilter.GaussianBlur(n * .004))
    gloss.putalpha(ImageChops.multiply(gloss.getchannel("A"), mask))
    out = Image.alpha_composite(out, gloss)

    c, R = n / 2, n * .335
    shadow = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((c - R, c - R + n * .02, c + R, c + R + n * .02), fill=(20, 10, 80, 110))
    out = Image.alpha_composite(out, shadow.filter(ImageFilter.GaussianBlur(n * .02)))

    iris = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(iris)
    d.ellipse((c - R, c - R, c + R, c + R), fill=(255, 255, 255, 255))
    r_in = R * .30
    for i in range(6):
        a = math.radians(i * 60 - 90)
        a2 = a + math.radians(62)
        d.line(((c + r_in * math.cos(a), c + r_in * math.sin(a)),
                (c + R * .98 * math.cos(a2), c + R * .98 * math.sin(a2))), fill=(58, 52, 190, 255), width=int(n * .018))
    d.polygon([(c + r_in * 1.02 * math.cos(math.radians(60 * i - 90)),
                c + r_in * 1.02 * math.sin(math.radians(60 * i - 90))) for i in range(6)], fill=(30, 27, 90, 255))
    out = Image.alpha_composite(out, iris)

    sx, sy, sr = n * .745, n * .255, n * .115
    star = [(sx + (sr if i % 2 == 0 else sr * .28) * math.cos(math.radians(i * 45 - 90)),
             sy + (sr if i % 2 == 0 else sr * .28) * math.sin(math.radians(i * 45 - 90))) for i in range(8)]
    sp = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(sp).polygon(star, fill=(255, 241, 150, 255))
    return Image.alpha_composite(out, sp).resize((size, size), RS.LANCZOS)


def export_logo(folder="assets"):
    os.makedirs(folder, exist_ok=True)
    big = draw_logo(512)
    big.save(os.path.join(folder, "logo.png"))
    draw_logo(256).save(os.path.join(folder, "icon.ico"),
                        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return folder


# =====================================================================================
#  Image processing
# =====================================================================================
def lut(fn):
    return [max(0, min(255, int(fn(i) + 0.5))) for i in range(256)]


def curve(img, fn):
    return img.point(lut(fn) * len(img.getbands()))


def vignette(img, amount=0.6):
    """amount > 0 darkens the edges, < 0 lightens them."""
    if not amount:
        return img
    w, h = img.size
    a = min(1.0, abs(amount))
    grad = Image.radial_gradient("L").resize((w, h), RS.BILINEAR)
    mask = grad.point(lut(lambda x: 235 * a * (max(0.0, x - 70) / 185) ** 1.6))
    target = Image.new("RGB", img.size, (0, 0, 0) if amount > 0 else (255, 255, 255))
    return Image.composite(target, img, mask)


# name: (label, min, max, default, step)  -- grouped for the Adjust panel
ADJUST_GROUPS = {
    "Light": [("exposure", "Exposure", -2, 2, 0, 0.05), ("brightness", "Brightness", -100, 100, 0, 1),
              ("contrast", "Contrast", -100, 100, 0, 1), ("highlights", "Highlights", -100, 100, 0, 1),
              ("shadows", "Shadows", -100, 100, 0, 1), ("fade", "Fade", 0, 100, 0, 1)],
    "Color": [("warmth", "Temperature", -100, 100, 0, 1), ("tint", "Tint", -100, 100, 0, 1),
              ("hue", "Hue", -180, 180, 0, 1), ("saturation", "Saturation", -100, 100, 0, 1),
              ("vibrance", "Vibrance", -100, 100, 0, 1)],
    "Detail": [("clarity", "Clarity", 0, 100, 0, 1), ("sharpness", "Sharpness", 0, 100, 0, 1),
               ("blur", "Blur", 0, 100, 0, 1), ("grain", "Grain", 0, 100, 0, 1),
               ("vignette", "Vignette", -100, 100, 0, 1)],
}
SLIDER_DEFAULTS = {k: d for g in ADJUST_GROUPS.values() for k, _, _, _, d, _ in g}
SLIDER_LABELS = {k: l for g in ADJUST_GROUPS.values() for k, l, _, _, _, _ in g}


def adjust(img, v):
    """Non-destructive adjustment pipeline. Radii scale with image size so previews match the result."""
    img = img.convert("RGB")
    ref = max(img.size)
    if v["exposure"]:
        k = 2 ** v["exposure"]
        img = curve(img, lambda x: x * k)
    lum = None
    for key, inv in (("shadows", True), ("highlights", False)):
        t = v[key] / 100
        if t:
            lum = lum or img.convert("L")
            g = 1 - 0.55 * t
            target = curve(img, lambda x: 255 * (x / 255) ** g)
            mask = lum.point(lut(lambda x: 255 * ((1 - x / 255) if inv else x / 255) ** 2))
            img = Image.composite(target, img, mask)
    if v["brightness"]:
        img = ImageEnhance.Brightness(img).enhance(1 + v["brightness"] / 100)
    if v["contrast"]:
        img = ImageEnhance.Contrast(img).enhance(1 + v["contrast"] / 100)
    if v["fade"]:
        f = v["fade"] / 100 * 60
        img = curve(img, lambda x: f + x * (255 - f) / 255)
    if v["warmth"] or v["tint"]:
        w, t = v["warmth"] * .6, v["tint"] * .6
        r, g, b = img.split()
        img = Image.merge("RGB", (r.point(lut(lambda x: x + w)), g.point(lut(lambda x: x - t)),
                                  b.point(lut(lambda x: x - w))))
    if v["hue"] or v["vibrance"]:
        h, s, val = img.convert("HSV").split()
        if v["hue"]:
            sh = int(round(v["hue"] / 360 * 256))
            h = h.point([(x + sh) % 256 for x in range(256)])
        if v["vibrance"]:
            k = v["vibrance"] / 100
            s = s.point(lut(lambda x: x * (1 + k * (1 - x / 255))))
        img = Image.merge("HSV", (h, s, val)).convert("RGB")
    if v["saturation"]:
        img = ImageEnhance.Color(img).enhance(1 + v["saturation"] / 100)
    if v["clarity"]:
        img = img.filter(ImageFilter.UnsharpMask(radius=max(2, ref * .015), percent=int(v["clarity"] * 1.6), threshold=0))
    if v["sharpness"]:
        img = ImageEnhance.Sharpness(img).enhance(1 + v["sharpness"] / 25)
    if v["blur"]:
        img = img.filter(ImageFilter.GaussianBlur(v["blur"] / 100 * ref * .012))
    if v["vignette"]:
        img = vignette(img, v["vignette"] / 100)
    if v["grain"]:
        noise = Image.effect_noise(img.size, 40).convert("RGB")
        img = Image.blend(img, ImageChops.add(img, noise, 1, -128), min(1.0, v["grain"] / 100 * .85))
    return img


# ---- one-click filters --------------------------------------------------------------
def f_bw(i):
    return ImageOps.grayscale(i).convert("RGB")


def f_noir(i):
    g = ImageOps.autocontrast(ImageOps.grayscale(i), cutoff=1)
    g = g.point(lut(lambda x: 255 * (.5 + .5 * math.tanh(3.2 * (x / 255 - .5)) / math.tanh(1.6))))
    return vignette(g.convert("RGB"), .4)


def f_sepia(i):
    return ImageOps.colorize(ImageOps.grayscale(i), "#2e1f0f", "#ffeccc")


def f_vintage(i):
    i = ImageEnhance.Color(i).enhance(.7)
    r, g, b = i.split()
    i = Image.merge("RGB", (r.point(lut(lambda x: x * .95 + 25)), g.point(lut(lambda x: x * .92 + 20)),
                            b.point(lut(lambda x: x * .8 + 30))))
    return vignette(i, .5)


def f_cool(i):
    r, g, b = i.split()
    return Image.merge("RGB", (r.point(lut(lambda x: x * .9)), g, b.point(lut(lambda x: x * 1.08 + 10))))


def f_warm(i):
    r, g, b = i.split()
    return Image.merge("RGB", (r.point(lut(lambda x: x * 1.06 + 10)), g, b.point(lut(lambda x: x * .88))))


def f_cinema(i):
    i = ImageEnhance.Contrast(i).enhance(1.12)
    toned = ImageOps.colorize(ImageOps.grayscale(i), black=(8, 28, 48), white=(255, 225, 190), mid=(120, 128, 125))
    return vignette(Image.blend(i, toned, .38), .35)


def f_dramatic(i):
    i = ImageEnhance.Contrast(ImageEnhance.Color(i).enhance(.75)).enhance(1.35)
    i = i.filter(ImageFilter.UnsharpMask(radius=max(2, max(i.size) * .012), percent=110, threshold=0))
    return vignette(i, .35)


def f_fade(i):
    return ImageEnhance.Color(curve(i, lambda x: 38 + x * .82)).enhance(.85)


def f_vivid(i):
    return ImageEnhance.Contrast(ImageEnhance.Color(i).enhance(1.55)).enhance(1.08)


def f_duotone(i):
    return ImageOps.colorize(ImageOps.autocontrast(ImageOps.grayscale(i)), "#1b1464", "#ff9a5a")


def f_glow(i):
    b = i.filter(ImageFilter.GaussianBlur(max(i.size) * .012))
    return Image.blend(i, ImageChops.screen(i, b), .7)


def f_sketch(i):
    e = ImageOps.invert(ImageOps.grayscale(i).filter(ImageFilter.FIND_EDGES))
    e = ImageOps.autocontrast(e, cutoff=2).point(lut(lambda x: 255 * (x / 255) ** 3))
    return e.convert("RGB")


def f_pixelate(i):
    k = max(2, max(i.size) // 60)
    small = i.resize((max(1, i.width // k), max(1, i.height // k)), RS.BILINEAR)
    return small.resize(i.size, RS.NEAREST)


FILTERS = {
    "Original": None, "B&W": f_bw, "Noir": f_noir, "Sepia": f_sepia, "Vintage": f_vintage, "Cool": f_cool,
    "Warm": f_warm, "Cinematic": f_cinema, "Dramatic": f_dramatic, "Fade": f_fade, "Vivid": f_vivid,
    "Duotone": f_duotone, "Glow": f_glow, "Sketch": f_sketch,
    "Emboss": lambda i: i.filter(ImageFilter.EMBOSS), "Solarize": lambda i: ImageOps.solarize(i, 120),
    "Posterize": lambda i: ImageOps.posterize(i, 3), "Invert": ImageOps.invert, "Pixelate": f_pixelate,
    "Sharpen": lambda i: i.filter(ImageFilter.UnsharpMask(radius=max(1.5, max(i.size) * .003), percent=170, threshold=2)),
}


def auto_enhance(img):
    out = ImageOps.autocontrast(img, cutoff=1)
    out = ImageEnhance.Color(out).enhance(1.12)
    return out.filter(ImageFilter.UnsharpMask(radius=1.2 + max(img.size) / 2000, percent=70, threshold=2))


def redact(img, box, mode, strength):
    ref = max(img.size)
    region = img.crop(box)
    k = max(2, int(strength / 100 * .06 * ref))
    if mode == "blur":
        region = region.filter(ImageFilter.GaussianBlur(k))
    else:
        region = region.resize((max(1, region.width // k), max(1, region.height // k)), RS.BILINEAR)
        region = region.resize((box[2] - box[0], box[3] - box[1]), RS.NEAREST)
    out = img.copy()
    out.paste(region, box[:2])
    return out


# ---- text / layers / shapes ---------------------------------------------------------
FONTS = {
    "Sans Bold": ["segoeuib.ttf", "arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"],
    "Sans": ["segoeui.ttf", "arial.ttf", "Arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"],
    "Serif": ["georgia.ttf", "times.ttf", "Times New Roman.ttf", "DejaVuSerif.ttf", "LiberationSerif-Regular.ttf"],
    "Mono": ["consola.ttf", "cour.ttf", "Courier New.ttf", "DejaVuSansMono.ttf", "LiberationMono-Regular.ttf"],
}


def load_font(family, size):
    for name in FONTS.get(family, []):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


def finalize_layer(layer, opacity, angle):
    """Apply opacity (10-100) and rotation to an RGBA layer."""
    if opacity < 100:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * opacity / 100)))
    if angle:
        layer = layer.rotate(angle, expand=True, resample=RS.BICUBIC)
    return layer


def make_text_layer(o):
    size = int(o["size"])
    font = load_font(o["font"], size)
    stroke = max(1, size // 14) if o["outline"] else 0
    rgb = ImageColor.getrgb(o["color"])
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    l, t, r, b = probe.multiline_textbbox((0, 0), o["text"], font=font, stroke_width=stroke)
    pad = size // 4 + 4
    layer = Image.new("RGBA", (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if o["shadow"]:
        off = max(2, size // 14)
        d.multiline_text((pad - l + off, pad - t + off), o["text"], font=font, fill=(0, 0, 0, 170),
                         stroke_width=stroke, stroke_fill=(0, 0, 0, 170))
    d.multiline_text((pad - l, pad - t), o["text"], font=font, fill=rgb + (255,),
                     stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    return finalize_layer(layer, int(o["opacity"]), o["angle"])


def composite_into(base, layer, origin):
    """Alpha-composite `layer` onto the RGBA image `base` in place (clipped to the image)."""
    ox, oy = origin
    W, H = base.size
    x0, y0, x1, y1 = max(0, ox), max(0, oy), min(W, ox + layer.width), min(H, oy + layer.height)
    if x1 <= x0 or y1 <= y0:
        return
    part = layer.crop((x0 - ox, y0 - oy, x1 - ox, y1 - oy))
    base.paste(Image.alpha_composite(base.crop((x0, y0, x1, y1)), part), (x0, y0))


def render_shape(kind, pts, color, width, fill):
    """Anti-aliased pen/line/arrow/rect/ellipse -> (RGBA layer, (x, y) origin); supersampled."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    pad = int(width * 2 + 4 + (width * 4 + 14 if kind == "arrow" else 0))
    x0, y0, x1, y1 = int(min(xs)) - pad, int(min(ys)) - pad, int(max(xs)) + pad, int(max(ys)) + pad
    w, h = max(1, x1 - x0), max(1, y1 - y0)
    S = 3 if w * h < 4e6 else 2 if w * h < 12e6 else 1
    layer = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    P = [((x - x0) * S, (y - y0) * S) for x, y in pts]
    rgb, W = ImageColor.getrgb(color) + (255,), max(1, int(width * S))

    def cap(p):
        d.ellipse((p[0] - W / 2, p[1] - W / 2, p[0] + W / 2, p[1] + W / 2), fill=rgb)
    if kind in ("pen", "line"):
        P = [P[0], P[-1]] if kind == "line" else (P if len(P) > 1 else P * 2)
        d.line(P, fill=rgb, width=W, joint="curve")
        cap(P[0]); cap(P[-1])
    elif kind in ("rect", "ellipse"):
        box = (min(P[0][0], P[-1][0]), min(P[0][1], P[-1][1]), max(P[0][0], P[-1][0]), max(P[0][1], P[-1][1]))
        (d.rectangle if kind == "rect" else d.ellipse)(box, outline=rgb, width=W, fill=rgb if fill else None)
    elif kind == "arrow":
        (ax, ay), (bx, by) = P[0], P[-1]
        ang, hl = math.atan2(by - ay, bx - ax), max(W * 3.2, 14 * S)
        d.line(((ax, ay), (bx - hl * .8 * math.cos(ang), by - hl * .8 * math.sin(ang))), fill=rgb, width=W)
        cap(P[0])
        d.polygon([(bx, by), (bx - hl * math.cos(ang - .45), by - hl * math.sin(ang - .45)),
                   (bx - hl * math.cos(ang + .45), by - hl * math.sin(ang + .45))], fill=rgb)
    return (layer.resize((w, h), RS.LANCZOS) if S > 1 else layer), (x0, y0)


# =====================================================================================
#  Widgets
# =====================================================================================
class Btn(tk.Frame):
    """Flat hover button: optional big icon above a small caption."""

    def __init__(self, parent, text, cmd=None, icon=None, accent=False, chip=False, tip=None):
        self._base0 = self.base = ACCENT if accent else CARD
        self._hov0 = self.hov = ACCENT_H if accent else HOVER
        super().__init__(parent, bg=self.base, cursor="hand2")
        self.kids = []
        if icon:
            self.kids.append(tk.Label(self, text=icon, bg=self.base, fg=TEXT, font=(FONT, 15)))
        self.text = tk.Label(self, text=text, bg=self.base, fg=TEXT, font=(FONT, 8 if not chip else 9))
        self.kids.append(self.text)
        for k in self.kids:
            k.pack(padx=10 if not chip else 12, pady=(4, 0) if icon else 5)
        if icon:
            self.text.pack_configure(pady=(0, 4))
        for w in [self] + self.kids:
            w.bind("<Enter>", lambda e: (self.paint(self.hov), tip and HINT[0] and HINT[0](tip)))
            w.bind("<Leave>", lambda e: (self.paint(self.base), tip and HINT[0] and HINT[0](None)))
            if cmd:
                w.bind("<ButtonRelease-1>", lambda e: cmd())

    def paint(self, c):
        self.config(bg=c)
        for k in self.kids:
            k.config(bg=c)

    def set_active(self, on):
        self.base = ACCENT if on else self._base0
        self.hov = ACCENT_H if on else self._hov0
        self.paint(self.base)


class Slider(tk.Canvas):
    """Modern flat slider: label + value on top, filled track from the default value, round knob."""

    def __init__(self, parent, label, lo, hi, default, step, var=None, command=None, width=SIDEBAR_W - 44,
                 unit="", bg=PANEL):
        super().__init__(parent, width=width, height=38, bg=bg, highlightthickness=0, cursor="hand2")
        self.label, self.lo, self.hi, self.default, self.step = label, lo, hi, default, step
        self.var = var or tk.DoubleVar(value=default)
        self.command, self.w, self.unit = command, width, unit
        self.var.trace_add("write", lambda *a: self.redraw())
        self.bind("<Button-1>", self.on_mouse)
        self.bind("<B1-Motion>", self.on_mouse)
        self.bind("<Double-Button-1>", lambda e: self.set(self.default))
        self.redraw()

    def x_of(self, v):
        return 8 + (v - self.lo) / (self.hi - self.lo) * (self.w - 16)

    def set(self, v):
        self.var.set(v)
        if self.command:
            self.command()

    def on_mouse(self, e):
        t = max(0.0, min(1.0, (e.x - 8) / (self.w - 16)))
        v = round(round((self.lo + t * (self.hi - self.lo)) / self.step) * self.step, 4)
        if abs(v - self.default) < (self.hi - self.lo) * .012:
            v = self.default
        self.set(v)

    def text_for(self, v):
        if v == 0 and self.lo < 0:
            return "0"
        s = f"{v:+.2f}" if self.step < 1 and self.lo < 0 else f"{v:.2f}" if self.step < 1 else \
            f"{v:+.0f}" if self.lo < 0 else f"{v:.0f}"
        return s + self.unit

    def redraw(self):
        v = self.var.get()
        self.delete("all")
        changed = abs(v - self.default) > 1e-6
        self.create_text(2, 10, text=self.label, anchor="w", fill=TEXT if changed else "#c4c7d9", font=(FONT, 9))
        self.create_text(self.w - 2, 10, text=self.text_for(v), anchor="e",
                         fill=ACCENT_H if changed else MUTED, font=(FONT, 9, "bold"))
        self.create_line(8, 28, self.w - 8, 28, fill=LINE, width=4, capstyle="round")
        x, x0 = self.x_of(v), self.x_of(self.default)
        if changed:
            self.create_line(x0, 28, x, 28, fill=ACCENT, width=4, capstyle="round")
        self.create_oval(x - 7, 21, x + 7, 35, fill=ACCENT_H if changed else TEXT, outline=BG, width=2)


class Section(tk.Frame):
    def __init__(self, parent, title, open_=True):
        super().__init__(parent, bg=PANEL)
        self.title, self.open = title.upper(), open_
        self.head = tk.Label(self, anchor="w", bg=PANEL, fg=MUTED, font=(FONT, 8, "bold"), cursor="hand2",
                             padx=14, pady=8)
        self.head.pack(fill="x")
        self.head.bind("<Button-1>", lambda e: self.toggle())
        self.body = tk.Frame(self, bg=PANEL)
        tk.Frame(self, bg=LINE, height=1).pack(fill="x", side="bottom")
        self.show()

    def show(self):
        self.head.config(text=("▾  " if self.open else "▸  ") + self.title)
        if self.open:
            self.body.pack(fill="x", padx=14, pady=(0, 6), before=self.winfo_children()[-1])
        else:
            self.body.pack_forget()

    def toggle(self):
        self.open = not self.open
        self.show()


class ScrollFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL)
        self.cv = tk.Canvas(self, bg=PANEL, highlightthickness=0)
        sb = tk.Scrollbar(self, orient="vertical", command=self.cv.yview, width=10, bg=CARD,
                          troughcolor=PANEL, relief="flat", bd=0, activebackground=HOVER)
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.cv, bg=PANEL)
        self.win = self.cv.create_window(0, 0, window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", lambda e: self.cv.itemconfigure(self.win, width=e.width))

    def scroll(self, direction):
        self.cv.yview_scroll(direction * 3, "units")


# =====================================================================================
#  Application
# =====================================================================================
DRAW_TOOLS = ("pen", "line", "arrow", "rect", "ellipse")
REGION_TOOLS = ("blur", "pixelate")
TOOL_TITLES = {"crop": "Crop", "pen": "Pen", "line": "Line", "arrow": "Arrow", "rect": "Rectangle",
               "ellipse": "Ellipse", "blur": "Blur area", "pixelate": "Pixelate area"}
ASPECTS = {"Free": None, "Original": "orig", "1:1": 1, "4:3": 4 / 3, "3:4": 3 / 4, "3:2": 3 / 2, "2:3": 2 / 3,
           "16:9": 16 / 9, "9:16": 9 / 16}


class PhotoEditor(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1480x900")
        self.minsize(1280, 660)
        self.configure(bg=BG)
        self.logo_icon = ImageTk.PhotoImage(draw_logo(64))
        self.logo_small = ImageTk.PhotoImage(draw_logo(38))
        self.logo_big = ImageTk.PhotoImage(draw_logo(132))
        try:
            self.iconphoto(True, self.logo_icon)
        except tk.TclError:
            pass
        self.states, self.idx = [], -1  # undo history: [(label, PIL image)]
        self.original = self.proxy = self.tk_img = None
        self.zoom, self.scale, self.off = None, 1.0, [0, 0]
        self.tool, self.rubber, self.drag_start = None, None, None
        self.pan_last = self.job = None
        self.stroke, self.stroke_ids = None, []
        self.place_layer = self.ghost_tk = self.ghost_scale = None
        self.vars, self.sliders = {}, {}
        self.active_filter = None
        self.filter_strength = tk.DoubleVar(value=100)
        self.draw_color, self.draw_size, self.draw_fill = "#ff3b30", tk.DoubleVar(value=6), tk.BooleanVar(value=False)
        self.crop_aspect = tk.StringVar(value="Free")
        self.redact_strength = tk.DoubleVar(value=40)
        self.thumb_refs, self.filter_cells, self.thumbs_dirty = {}, {}, True
        self.tab = "adjust"
        self.tool_btns = {}
        HINT[0] = self.set_hint
        self._build_ui()
        self._bind_keys()

    @property
    def img(self):
        return self.states[self.idx][1] if self.states else None

    # ---------- UI building ----------
    def need(self, fn):
        def run():
            if self.img is None:
                messagebox.showinfo("No image", "Open an image first (Ctrl+O).")
            else:
                fn()
        return run

    def group(self, parent, title):
        g = tk.Frame(parent, bg=PANEL)
        g.pack(side="left", fill="y")
        body = tk.Frame(g, bg=PANEL)
        body.pack(padx=8, pady=(6, 0))
        tk.Label(g, text=title.upper(), bg=PANEL, fg=MUTED, font=(FONT, 7, "bold")).pack(pady=(3, 4))
        tk.Frame(parent, bg=LINE, width=1).pack(side="left", fill="y", pady=8)
        return body

    def row(self, parent):
        r = tk.Frame(parent, bg=PANEL)
        r.pack(fill="x")
        tk.Frame(parent, bg=LINE, height=1).pack(fill="x")
        return r

    def btn(self, body, icon, text, cmd, accent=False, tip=None):
        b = Btn(body, text, cmd, icon=icon, accent=accent, tip=tip)
        b.pack(side="left", padx=2)
        return b

    def tool_btn(self, body, icon, text, tool, tip):
        self.tool_btns[tool] = self.btn(body, icon, text, self.need(lambda: self.set_tool(tool)), tip=tip)

    def _build_ui(self):
        head = tk.Frame(self, bg=PANEL)
        head.pack(fill="x")
        n, img = self.need, lambda: self.img

        # ---- Row 1: brand, file, edit, transform, view
        r1 = self.row(head)
        brand = tk.Frame(r1, bg=PANEL, cursor="hand2")
        brand.pack(side="left", padx=(14, 16))
        tk.Label(brand, image=self.logo_small, bg=PANEL).pack(side="left")
        tt = tk.Frame(brand, bg=PANEL)
        tt.pack(side="left", padx=(9, 0))
        tk.Label(tt, text="PyPhoto", bg=PANEL, fg=TEXT, font=(FONT, 14, "bold")).pack(anchor="w")
        tk.Label(tt, text=f"EDITOR  ·  v{APP_VERSION}", bg=PANEL, fg=MUTED, font=(FONT, 7, "bold")).pack(anchor="w")
        for w in [brand, tt] + list(brand.winfo_children()) + list(tt.winfo_children()):
            w.bind("<Button-1>", lambda e: self.about())
        tk.Frame(r1, bg=LINE, width=1).pack(side="left", fill="y", pady=8)

        b = self.group(r1, "File")
        self.btn(b, "📂", "Open", self.open_file, True, "Open an image  (Ctrl+O)")
        self.btn(b, "📋", "Paste", self.paste_clipboard, tip="Open the image on the clipboard  (Ctrl+V)")
        self.btn(b, "💾", "Save", self.save_file, tip="Save / export  (Ctrl+S)")
        self.btn(b, "↺", "Revert", n(self.revert), tip="Discard all edits")
        b = self.group(r1, "Edit")
        self.btn(b, "↶", "Undo", self.undo, tip="Undo  (Ctrl+Z)")
        self.btn(b, "↷", "Redo", self.redo, tip="Redo  (Ctrl+Y)")
        b = self.group(r1, "Transform")
        self.btn(b, "⟲", "Left 90°", n(lambda: self.commit(self.img.rotate(90, expand=True), "Rotate left")))
        self.btn(b, "⟳", "Right 90°", n(lambda: self.commit(self.img.rotate(-90, expand=True), "Rotate right")))
        self.btn(b, "⇋", "Flip H", n(lambda: self.commit(ImageOps.mirror(self.img), "Flip horizontal")))
        self.btn(b, "⇅", "Flip V", n(lambda: self.commit(ImageOps.flip(self.img), "Flip vertical")))
        self.btn(b, "∠", "Rotate…", n(self.rotate_custom), tip="Rotate / straighten by any angle")
        self.btn(b, "⤢", "Resize…", n(self.resize_dialog))
        self.tool_btn(b, "✂", "Crop", "crop", "Crop with aspect-ratio presets and a thirds grid")
        b = self.group(r1, "View")
        self.btn(b, "⛶", "Fit", n(self.fit_view), tip="Fit to window  (Ctrl+0)")
        self.btn(b, "1:1", "100%", n(lambda: self.set_zoom(1.0)), tip="Actual pixels  (Ctrl+1)")
        cmp_btn = self.btn(b, "◐", "Compare", None, tip="Hold to see the original  (or hold right mouse button)")
        for w in [cmp_btn] + cmp_btn.kids:
            w.bind("<ButtonPress-1>", lambda e: self.img is not None and self.render(self.original))
            w.bind("<ButtonRelease-1>", lambda e: self.render())
        b = self.group(r1, "Help")
        self.btn(b, "ⓘ", "About", self.about, tip="About PyPhoto, shortcuts  (F1)")

        # ---- Row 2: insert, draw, retouch, enhance
        r2 = self.row(head)
        b = self.group(r2, "Insert")
        self.btn(b, "T", "Text", n(self.add_text), True, "Add styled text")
        self.btn(b, "🖼", "Overlay", n(self.add_overlay), True, "Place another image on top")
        self.btn(b, "◈", "Logo", n(self.add_watermark), True, "Stamp a logo / watermark: corner, centre or tiled")
        b = self.group(r2, "Draw")
        self.tool_btn(b, "✎", "Pen", "pen", "Freehand pen")
        self.tool_btn(b, "╱", "Line", "line", "Straight line")
        self.tool_btn(b, "➜", "Arrow", "arrow", "Arrow")
        self.tool_btn(b, "▭", "Rectangle", "rect", "Rectangle (optionally filled)")
        self.tool_btn(b, "◯", "Ellipse", "ellipse", "Ellipse (optionally filled)")
        b = self.group(r2, "Retouch")
        self.tool_btn(b, "◌", "Blur area", "blur", "Drag a box to blur it (hide faces, plates…)")
        self.tool_btn(b, "▦", "Pixelate", "pixelate", "Drag a box to pixelate it")
        b = self.group(r2, "Enhance")
        self.btn(b, "✨", "Auto", n(lambda: self.commit(auto_enhance(self.img), "Auto enhance")),
                 tip="One-click contrast, colour and sharpness")
        self.btn(b, "▣", "Frame", n(self.add_border), tip="Add a border or polaroid frame")

        # ---- bottom status bar, contextual tool bar, main area
        sb = tk.Frame(self, bg=PANEL)
        sb.pack(side="bottom", fill="x")
        self.pix = tk.Label(sb, text="", bg=PANEL, fg=MUTED, font=("Consolas", 9), padx=12, pady=5)
        self.pix.pack(side="right")
        self.status = tk.Label(sb, text="", bg=PANEL, fg=MUTED, anchor="w", font=(FONT, 9), padx=12, pady=5)
        self.status.pack(side="left", fill="x", expand=True)
        self.optbar = tk.Frame(self, bg=PANEL, highlightthickness=0)
        self.main = tk.Frame(self, bg=BG)
        self.main.pack(fill="both", expand=True)
        self._build_sidebar(self.main)
        self.canvas = tk.Canvas(self.main, bg=BG, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        c = self.canvas
        c.bind("<Configure>", lambda e: self.render())
        c.bind("<ButtonPress-1>", self.on_press)
        c.bind("<B1-Motion>", self.on_drag)
        c.bind("<ButtonRelease-1>", self.on_release)
        c.bind("<Motion>", self.on_motion)
        c.bind("<Leave>", lambda e: self.pix.config(text=""))
        c.bind("<ButtonPress-2>", self.pan_start)
        c.bind("<B2-Motion>", self.pan_move)
        c.bind("<MouseWheel>", self.on_wheel)
        c.bind("<Button-4>", lambda e: self.on_wheel(e, 1))
        c.bind("<Button-5>", lambda e: self.on_wheel(e, -1))
        c.bind("<ButtonPress-3>", lambda e: self.img is not None and self.render(self.original))
        c.bind("<ButtonRelease-3>", lambda e: self.render())
        self.update_status()
        self.draw_empty()

    def _build_sidebar(self, parent):
        side = tk.Frame(parent, bg=PANEL, width=SIDEBAR_W)
        side.pack(side="right", fill="y")
        side.pack_propagate(False)
        tk.Frame(parent, bg=LINE, width=1).pack(side="right", fill="y")
        hb = tk.Frame(side, bg=PANEL)
        hb.pack(fill="x", padx=12, pady=(10, 8))
        tk.Label(hb, text="HISTOGRAM", bg=PANEL, fg=MUTED, font=(FONT, 7, "bold")).pack(anchor="w", pady=(0, 3))
        self.hist = tk.Canvas(hb, width=SIDEBAR_W - 24, height=84, bg=BG, highlightthickness=0)
        self.hist.pack()
        tabs = tk.Frame(side, bg=PANEL)
        tabs.pack(fill="x", padx=8)
        self.tab_lbls = {}
        for key, text in (("adjust", "Adjust"), ("filters", "Filters"), ("history", "History")):
            lb = tk.Label(tabs, text=text, bg=PANEL, fg=MUTED, font=(FONT, 10, "bold"), padx=16, pady=8, cursor="hand2")
            lb.pack(side="left")
            lb.bind("<Button-1>", lambda e, k=key: self.show_tab(k))
            self.tab_lbls[key] = lb
        tk.Frame(side, bg=LINE, height=1).pack(fill="x")

        act = tk.Frame(side, bg=PANEL)  # always-visible Apply / Reset bar
        act.pack(side="bottom", fill="x")
        tk.Frame(act, bg=LINE, height=1).pack(fill="x")
        inner = tk.Frame(act, bg=PANEL)
        inner.pack(fill="x", padx=12, pady=10)
        self.dirty_lbl = tk.Label(inner, text="", bg=PANEL, fg=ACCENT_H, font=(FONT, 9))
        self.dirty_lbl.pack(side="left")
        Btn(inner, "Apply", self.need(self.apply_adjustments), accent=True, chip=True).pack(side="right")
        Btn(inner, "Reset", self.need(self.reset_adjust), chip=True).pack(side="right", padx=6)

        self.tab_body = tk.Frame(side, bg=PANEL)
        self.tab_body.pack(fill="both", expand=True)
        # -- Adjust tab
        self.tab_frames = {}
        adj = ScrollFrame(self.tab_body)
        for group, items in ADJUST_GROUPS.items():
            sec = Section(adj.body, group)
            sec.pack(fill="x")
            for key, label, lo, hi, d, step in items:
                var = tk.DoubleVar(value=d)
                self.vars[key] = var
                sl = Slider(sec.body, label, lo, hi, d, step, var, self.schedule_preview,
                            unit=" EV" if key == "exposure" else "")
                sl.pack(pady=(2, 0))
                self.sliders[key] = sl
        tk.Label(adj.body, text="Double-click a slider to reset it", bg=PANEL, fg=MUTED,
                 font=(FONT, 8)).pack(pady=8)
        self.tab_frames["adjust"] = adj
        # -- Filters tab
        fl = tk.Frame(self.tab_body, bg=PANEL)
        top = tk.Frame(fl, bg=PANEL)
        top.pack(fill="x", padx=14, pady=(8, 0))
        Slider(top, "Filter strength", 0, 100, 100, 1, self.filter_strength, self.schedule_preview,
               unit="%").pack()
        tk.Frame(fl, bg=LINE, height=1).pack(fill="x", pady=(4, 0))
        fs = ScrollFrame(fl)
        fs.pack(fill="both", expand=True)
        self.blank = tk.PhotoImage(width=THUMB_W, height=THUMB_H)
        for i, name in enumerate(FILTERS):
            cell = tk.Frame(fs.body, bg=CARD, cursor="hand2", padx=3, pady=3)
            cell.grid(row=i // 3, column=i % 3, padx=5, pady=5)
            pic = tk.Label(cell, image=self.blank, bg=BG, bd=0)
            pic.pack()
            cap = tk.Label(cell, text=name, bg=CARD, fg=TEXT, font=(FONT, 8))
            cap.pack(pady=(3, 0))
            for w in (cell, pic, cap):
                w.bind("<Button-1>", lambda e, nm=name: self.pick_filter(nm))
            self.filter_cells[name] = (cell, pic, cap)
        self.tab_frames["filters"] = fl
        # -- History tab
        hf = tk.Frame(self.tab_body, bg=PANEL)
        self.hist_list = tk.Listbox(hf, bg=BG, fg=TEXT, selectbackground=ACCENT, selectforeground="white",
                                    activestyle="none", bd=0, highlightthickness=0, font=(FONT, 10), relief="flat")
        hs = tk.Scrollbar(hf, command=self.hist_list.yview, width=10, bg=CARD, troughcolor=PANEL, relief="flat", bd=0)
        self.hist_list.config(yscrollcommand=hs.set)
        hs.pack(side="right", fill="y", pady=8)
        self.hist_list.pack(fill="both", expand=True, padx=(10, 0), pady=8)
        self.hist_list.bind("<<ListboxSelect>>", self.on_history_pick)
        self.tab_frames["history"] = hf
        self.show_tab("adjust")

    def show_tab(self, key):
        self.tab = key
        for k, f in self.tab_frames.items():
            f.pack_forget()
        self.tab_frames[key].pack(fill="both", expand=True)
        for k, lb in self.tab_lbls.items():
            lb.config(fg=TEXT if k == key else MUTED, bg=CARD if k == key else PANEL)
        if key == "filters" and self.thumbs_dirty:
            self.refresh_thumbs()

    def draw_empty(self):
        c = self.canvas
        c.delete("hint")
        if self.img is not None:
            return
        cx, cy = (c.winfo_width() // 2 or 600), (c.winfo_height() // 2 or 300)
        c.create_image(cx, cy - 90, image=self.logo_big, tags="hint")
        c.create_text(cx, cy + 10, text="PyPhoto Editor", fill=TEXT, font=(FONT, 22, "bold"), tags="hint")
        c.create_text(cx, cy + 44, text="Open a photo to start editing", fill=MUTED, font=(FONT, 12), tags="hint")
        if not hasattr(self, "open_big"):
            self.open_big = Btn(c, "Open image…", self.open_file, accent=True, chip=True)
        c.create_window(cx - 58, cy + 92, window=self.open_big, tags="hint")
        c.create_text(cx + 90, cy + 92, text="Ctrl+O open  ·  Ctrl+V paste", fill=MUTED, font=(FONT, 9),
                      anchor="w", tags="hint")

    def _bind_keys(self):
        self.bind("<Control-o>", lambda e: self.open_file())
        self.bind("<Control-s>", lambda e: self.save_file())
        self.bind("<Control-v>", lambda e: self.paste_clipboard())
        self.bind("<Control-z>", lambda e: self.undo())
        self.bind("<Control-y>", lambda e: self.redo())
        self.bind("<Control-Shift-Z>", lambda e: self.redo())
        self.bind("<Control-0>", lambda e: self.img is not None and self.fit_view())
        self.bind("<Control-1>", lambda e: self.img is not None and self.set_zoom(1.0))
        self.bind("<F1>", lambda e: self.about())
        self.bind("<Return>", lambda e: self.tool == "crop" and self.apply_crop())
        self.bind("<Escape>", lambda e: self.set_tool(None))
        self.bind_all("<MouseWheel>", self.on_global_wheel, add="+")
        self.bind_all("<Button-4>", self.on_global_wheel, add="+")
        self.bind_all("<Button-5>", self.on_global_wheel, add="+")

    def on_global_wheel(self, e):
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except (KeyError, tk.TclError):
            return
        while w is not None and not isinstance(w, ScrollFrame):
            w = getattr(w, "master", None)
        if w is not None:
            w.scroll(-1 if (getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4) else 1)

    # ---------- status ----------
    def set_hint(self, text):
        if text:
            self.status.config(text=text)
        else:
            self.update_status()

    def update_status(self):
        if self.img is None:
            self.status.config(text="Open an image to begin  ·  wheel = zoom  ·  middle-drag = pan  ·  "
                                    "double-click a slider to reset it")
            return
        W, H = self.img.size
        self.status.config(text=f"{W}×{H}px   ·   zoom {self.scale * 100:.0f}%   ·   step {self.idx} of "
                                f"{len(self.states) - 1}   ·   hold right-click to compare with the original")

    # ---------- files ----------
    def open_file(self):
        p = filedialog.askopenfilename(filetypes=IMG_TYPES)
        if p:
            self.open_path(p)

    def open_path(self, p):
        try:
            im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
        except Exception as e:
            return messagebox.showerror("Error", f"Cannot open image:\n{e}")
        self.load_image(im, p)

    def paste_clipboard(self):
        try:
            from PIL import ImageGrab
            data = ImageGrab.grabclipboard()
        except Exception:
            data = None
        if isinstance(data, Image.Image):
            self.load_image(data.convert("RGB"), "Clipboard")
        elif isinstance(data, list) and data:
            self.open_path(data[0])
        else:
            messagebox.showinfo("Paste", "There is no image on the clipboard.")

    def load_image(self, im, name):
        self.canvas.delete("hint")
        self.original = im
        self.states, self.idx = [("Original", im)], 0
        self.set_tool(None)
        self.title(f"{APP_NAME} — {name}")
        self.zoom, self.active_filter = None, None
        self.after_state_change()

    def save_file(self):
        if self.img is None:
            return messagebox.showinfo("No image", "Nothing to save yet.")
        p = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[
            ("PNG", "*.png"), ("JPEG", "*.jpg *.jpeg"), ("WebP", "*.webp"), ("BMP", "*.bmp"), ("TIFF", "*.tif")])
        if not p:
            return
        kw = {}
        if p.lower().endswith((".jpg", ".jpeg", ".webp")):
            o = self.ask("Export quality", [("quality", "Quality", "scale", (40, 100, 92))], "Save")
            if not o:
                return
            kw = {"quality": int(o["quality"])}
            if not p.lower().endswith(".webp"):
                kw.update(optimize=True, subsampling=0 if kw["quality"] >= 90 else 2)
        try:
            self.img.save(p, **kw)
            self.status.config(text=f"Saved → {p}")
        except Exception as e:
            messagebox.showerror("Error", f"Cannot save image:\n{e}")

    def revert(self):
        if messagebox.askyesno("Revert", "Discard all edits?"):
            self.commit(self.original.copy(), "Revert to original")

    # ---------- history ----------
    def make_proxy(self):
        self.proxy = self.img.copy()
        self.proxy.thumbnail((PROXY_SIZE, PROXY_SIZE))

    def commit(self, new, label="Edit"):
        old = self.img
        new = new.convert("RGB")
        self.states = (self.states[: self.idx + 1] + [(label, new)])[-MAX_HISTORY:]
        self.idx = len(self.states) - 1
        if old is not None and old.size != new.size:
            self.zoom = None
        self.after_state_change()

    def jump(self, i):
        if 0 <= i < len(self.states) and i != self.idx:
            if self.states[i][1].size != self.img.size:
                self.zoom = None
            self.idx = i
            self.after_state_change()

    def undo(self):
        self.jump(self.idx - 1)

    def redo(self):
        self.jump(self.idx + 1)

    def after_state_change(self):
        self.make_proxy()
        self.reset_adjust(render=False)
        self.thumbs_dirty = True
        self.refresh_history()
        if self.tab == "filters":
            self.refresh_thumbs()
        self.render(recenter=self.zoom is None)

    def refresh_history(self):
        self._hist_guard = True
        self.hist_list.delete(0, "end")
        for i, (label, _) in enumerate(self.states):
            self.hist_list.insert("end", f"  {i:>2}   {label}")
        self.hist_list.selection_clear(0, "end")
        self.hist_list.selection_set(self.idx)
        self.hist_list.see(self.idx)
        self._hist_guard = False

    def on_history_pick(self, e):
        sel = self.hist_list.curselection()
        if sel and not getattr(self, "_hist_guard", False):
            self.jump(sel[0])

    # ---------- adjustments & filters ----------
    def values(self):
        return {k: v.get() for k, v in self.vars.items()}

    def changed_adjustments(self):
        return [k for k, d in SLIDER_DEFAULTS.items() if abs(self.vars[k].get() - d) > 1e-6]

    def is_dirty(self):
        return self.active_filter is not None or bool(self.changed_adjustments())

    def preview_image(self, base):
        out = adjust(base, self.values())
        fn = FILTERS.get(self.active_filter)
        if fn:
            f = fn(out).convert("RGB")
            s = self.filter_strength.get() / 100
            out = f if s >= .999 else Image.blend(out, f, s)
        return out

    def update_dirty(self):
        ch = self.changed_adjustments()
        parts = ([self.active_filter] if self.active_filter else []) + [SLIDER_LABELS[k] for k in ch[:2]]
        more = len(ch) - 2
        self.dirty_lbl.config(text=("● " + ", ".join(parts) + (f" +{more}" if more > 0 else "")) if parts else "")

    def schedule_preview(self):
        if self.img is None:
            return
        self.update_dirty()
        if self.job:
            self.after_cancel(self.job)
        self.job = self.after(25, lambda: self.render(self.preview_image(self.proxy)))

    def reset_adjust(self, render=True):
        for k, d in SLIDER_DEFAULTS.items():
            self.vars[k].set(d)
        self.active_filter = None
        self.filter_strength.set(100)
        self.highlight_filter()
        self.update_dirty()
        if render and self.img is not None:
            self.render()

    def apply_adjustments(self):
        if not self.is_dirty():
            return
        labels = ([f"Filter: {self.active_filter}"] if self.active_filter else []) + \
                 [SLIDER_LABELS[k] for k in self.changed_adjustments()]
        label = ", ".join(labels[:3]) + ("…" if len(labels) > 3 else "")
        self.busy(True)
        try:
            self.commit(self.preview_image(self.img), label)
        finally:
            self.busy(False)

    def busy(self, on):
        self.config(cursor="watch" if on else "")
        self.update_idletasks()

    def pick_filter(self, name):
        if self.img is None:
            return messagebox.showinfo("No image", "Open an image first (Ctrl+O).")
        self.active_filter = None if name == "Original" else name
        self.highlight_filter()
        self.schedule_preview()

    def highlight_filter(self):
        cur = self.active_filter or "Original"
        for name, (cell, pic, cap) in self.filter_cells.items():
            col = ACCENT if name == cur and self.img is not None else CARD
            cell.config(bg=col)
            cap.config(bg=col)

    def refresh_thumbs(self):
        self.thumbs_dirty = False
        if self.img is None:
            return
        small = self.img.copy()
        small.thumbnail((400, 400))
        small = ImageOps.fit(small, (THUMB_W * 2, THUMB_H * 2), RS.BILINEAR)
        for name, fn in FILTERS.items():
            try:
                t = (fn(small) if fn else small).convert("RGB").resize((THUMB_W, THUMB_H), RS.LANCZOS)
            except Exception:
                t = small.resize((THUMB_W, THUMB_H))
            ph = ImageTk.PhotoImage(t)
            self.thumb_refs[name] = ph
            self.filter_cells[name][1].config(image=ph)
        self.highlight_filter()

    # ---------- transforms ----------
    def rotate_custom(self):
        a = simpledialog.askfloat("Rotate", "Angle in degrees (counter-clockwise):", parent=self)
        if a:
            self.commit(self.img.rotate(a, expand=True, resample=RS.BICUBIC, fillcolor=(0, 0, 0)), f"Rotate {a:g}°")

    def resize_dialog(self):
        w, h = self.img.size
        nw = simpledialog.askinteger("Resize", f"New width (now {w}×{h}, aspect ratio kept):",
                                     parent=self, minvalue=1, maxvalue=20000)
        if nw:
            self.commit(self.img.resize((nw, max(1, round(h * nw / w))), RS.LANCZOS), f"Resize to {nw}px")

    def add_border(self):
        o = self.ask("Frame", [("size", "Width (% of image)", "scale", (1, 25, 4)), ("color", "Color", "color", "#ffffff"),
                               ("style", "Style", "choice", ["Solid", "Polaroid"])], "Add frame")
        if not o:
            return
        b = max(1, int(max(self.img.size) * o["size"] / 100))
        border = (b, b, b, b * 4 if o["style"] == "Polaroid" else b)
        self.commit(ImageOps.expand(self.img, border=border, fill=o["color"]), "Frame")

    # ---------- tools ----------
    def set_tool(self, name):
        if name == self.tool:
            name = None if name not in (None, "place") else name
        self.cancel_ops()
        self.tool = name
        for t, b in self.tool_btns.items():
            b.set_active(t == name)
        self.canvas.config(cursor="crosshair" if name else "")
        self.show_options()
        if name:
            hints = {"crop": "Drag on the image to choose the crop area, then press Enter or Apply.  Esc cancels.",
                     "blur": "Drag a box over the area to blur.", "pixelate": "Drag a box over the area to pixelate.",
                     }
            self.status.config(text=hints.get(name, f"{TOOL_TITLES[name]}: click and drag on the image.  "
                                                    "Middle-drag pans.  Esc to finish."))

    def cancel_ops(self):
        self.rubber = self.drag_start = self.stroke = None
        self.canvas.delete("rubber", "stroke")
        if self.place_layer is not None:
            self.place_layer = self.ghost_tk = self.ghost_scale = None
            self.canvas.delete("ghost")
        self.update_status()

    def show_options(self):
        bar = self.optbar
        for w in bar.winfo_children():
            w.destroy()
        t = self.tool
        if t is None or t == "place":
            bar.pack_forget()
            return
        bar.pack(fill="x", before=self.main)
        tk.Frame(bar, bg=LINE, height=1).pack(side="bottom", fill="x")
        tk.Label(bar, text=TOOL_TITLES[t].upper(), bg=PANEL, fg=ACCENT_H, font=(FONT, 9, "bold")).pack(
            side="left", padx=(14, 14), pady=6)
        if t == "crop":
            tk.Label(bar, text="Aspect", bg=PANEL, fg=TEXT, font=(FONT, 9)).pack(side="left", padx=(0, 6))
            om = tk.OptionMenu(bar, self.crop_aspect, *ASPECTS, command=lambda _v: self.set_rubber(None))
            om.config(bg=CARD, fg=TEXT, activebackground=HOVER, activeforeground=TEXT, highlightthickness=0, bd=0)
            om["menu"].config(bg=CARD, fg=TEXT)
            om.pack(side="left")
            Btn(bar, "Apply  ↵", self.apply_crop, accent=True, chip=True).pack(side="left", padx=(14, 6))
            Btn(bar, "Cancel", lambda: self.set_tool(None), chip=True).pack(side="left")
        elif t in DRAW_TOOLS:
            self.swatch = tk.Label(bar, text="   ", bg=self.draw_color, width=3, cursor="hand2", bd=1, relief="solid")
            self.swatch.pack(side="left", padx=(0, 6))
            self.swatch.bind("<Button-1>", lambda e: self.pick_color())
            for col in PALETTE:
                s = tk.Label(bar, text="", bg=col, width=2, height=1, cursor="hand2")
                s.pack(side="left", padx=1)
                s.bind("<Button-1>", lambda e, c=col: self.set_draw_color(c))
            Slider(bar, "Size", 1, 40, 6, 1, self.draw_size, width=200, bg=PANEL).pack(side="left", padx=(16, 4))
            if t in ("rect", "ellipse"):
                tk.Checkbutton(bar, text="Filled", variable=self.draw_fill, bg=PANEL, fg=TEXT, selectcolor=BG,
                               activebackground=PANEL, activeforeground=TEXT, highlightthickness=0).pack(
                    side="left", padx=10)
            Btn(bar, "Done", lambda: self.set_tool(None), chip=True).pack(side="left", padx=10)
        else:
            Slider(bar, "Strength", 5, 100, 40, 1, self.redact_strength, width=220, bg=PANEL).pack(side="left")
            Btn(bar, "Done", lambda: self.set_tool(None), chip=True).pack(side="left", padx=14)

    def pick_color(self):
        res = colorchooser.askcolor(self.draw_color, parent=self)[1]
        if res:
            self.set_draw_color(res)

    def set_draw_color(self, c):
        self.draw_color = c
        if self.swatch.winfo_exists():
            self.swatch.config(bg=c)

    def eff_width(self):
        return self.draw_size.get() * max(1.0, max(self.img.size) / 900)

    # ---- crop
    def aspect_ratio(self):
        r = ASPECTS[self.crop_aspect.get()]
        return self.img.width / self.img.height if r == "orig" else r

    def set_rubber(self, rect):
        self.rubber = rect
        self.draw_rubber()

    def constrain_drag(self, sx, sy, ix, iy):
        W, H = self.img.size
        dx, dy = ix - sx, iy - sy
        gx, gy = (1 if dx >= 0 else -1), (1 if dy >= 0 else -1)
        w = min(abs(dx), (W - sx) if gx > 0 else sx)
        h = min(abs(dy), (H - sy) if gy > 0 else sy)
        r = self.aspect_ratio() if self.tool == "crop" else None
        if r:
            w, h = (h * r, h) if w / r > h else (w, w / r)
        return sx, sy, sx + gx * w, sy + gy * h

    def apply_crop(self):
        if not self.rubber:
            return
        x0, y0, x1, y1 = self.rubber
        box = (int(round(min(x0, x1))), int(round(min(y0, y1))), int(round(max(x0, x1))), int(round(max(y0, y1))))
        if box[2] - box[0] > 1 and box[3] - box[1] > 1:
            self.set_tool(None)
            self.commit(self.img.crop(box), f"Crop {box[2] - box[0]}×{box[3] - box[1]}")

    def draw_rubber(self):
        c = self.canvas
        c.delete("rubber")
        if not self.rubber or self.img is None:
            return
        s, (ox, oy) = self.scale, self.off
        x0, y0, x1, y1 = [(v * s) + (ox if i % 2 == 0 else oy) for i, v in enumerate(self.rubber)]
        x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        if self.tool == "crop":
            W, H = self.img.size
            cw, ch = max(1, c.winfo_width()), max(1, c.winfo_height())
            dim = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))  # real alpha: Tk stipple is ignored on Windows
            dd = ImageDraw.Draw(dim)
            dd.rectangle((ox, oy, ox + W * s, oy + H * s), fill=(0, 0, 0, 150))
            dd.rectangle((x0, y0, x1, y1), fill=(0, 0, 0, 0))
            self.dim_tk = ImageTk.PhotoImage(dim)
            c.create_image(0, 0, anchor="nw", image=self.dim_tk, tags="rubber")
            for k in (1, 2):
                c.create_line(x0 + (x1 - x0) * k / 3, y0, x0 + (x1 - x0) * k / 3, y1, fill="white", dash=(2, 4), tags="rubber")
                c.create_line(x0, y0 + (y1 - y0) * k / 3, x1, y0 + (y1 - y0) * k / 3, fill="white", dash=(2, 4), tags="rubber")
            c.create_rectangle(x0, y0, x1, y1, outline="white", width=2, tags="rubber")
            rx0, ry0, rx1, ry1 = self.rubber
            c.create_text(x0 + 6, y0 + 6, anchor="nw", fill="white", font=(FONT, 9, "bold"), tags="rubber",
                          text=f"{abs(rx1 - rx0):.0f} × {abs(ry1 - ry0):.0f}")
        else:
            c.create_rectangle(x0, y0, x1, y1, outline="#00e5ff", width=2, dash=(5, 3), tags="rubber")

    # ---------- insert: text, overlay, logo ----------
    def ask(self, title, fields, ok_text="Apply"):
        """Dark modal dialog. fields: (key, label, kind, arg). Returns dict or None."""
        dlg = tk.Toplevel(self, bg=PANEL)
        dlg.title(title)
        dlg.transient(self)
        dlg.resizable(False, False)
        try:
            dlg.iconphoto(False, self.logo_icon)
        except tk.TclError:
            pass
        getters, result = {}, {}
        for key, label, kind, arg in fields:
            r = tk.Frame(dlg, bg=PANEL)
            r.pack(fill="x", padx=16, pady=4)
            tk.Label(r, text=label, width=16, anchor="w", bg=PANEL, fg=TEXT, font=(FONT, 9)).pack(side="left")
            if kind == "text":
                w = tk.Text(r, width=30, height=3, bg=BG, fg=TEXT, insertbackground=TEXT, relief="flat",
                            font=(FONT, 11), padx=6, pady=4)
                w.insert("1.0", arg)
                w.pack(side="left")
                getters[key] = lambda w=w: w.get("1.0", "end").strip()
            elif kind == "choice":
                v = tk.StringVar(value=arg[0])
                om = tk.OptionMenu(r, v, *arg)
                om.config(bg=CARD, fg=TEXT, activebackground=HOVER, activeforeground=TEXT, highlightthickness=0, bd=0)
                om["menu"].config(bg=CARD, fg=TEXT)
                om.pack(side="left")
                getters[key] = v.get
            elif kind == "scale":
                lo, hi, d = arg
                v = tk.DoubleVar(value=d)
                Slider(r, "", lo, hi, d, 1, v, width=240, bg=PANEL).pack(side="left")
                getters[key] = v.get
            elif kind == "color":
                cur = [arg]
                sw = tk.Label(r, text="    click to pick    ", bg=arg, fg="#888", cursor="hand2", pady=3)

                def pick(sw=sw, cur=cur):
                    res = colorchooser.askcolor(cur[0], parent=dlg)[1]
                    if res:
                        cur[0] = res
                        sw.config(bg=res)
                sw.bind("<Button-1>", lambda e, f=pick: f())
                sw.pack(side="left")
                getters[key] = lambda cur=cur: cur[0]
            elif kind == "check":
                v = tk.BooleanVar(value=arg)
                tk.Checkbutton(r, variable=v, bg=PANEL, fg=TEXT, selectcolor=BG, activebackground=PANEL,
                               highlightthickness=0).pack(side="left")
                getters[key] = v.get
            elif kind == "file":
                cur = [""]
                lab = tk.Label(r, text="click to choose a file…", bg=CARD, fg=MUTED, anchor="w", width=28,
                               padx=6, pady=3, cursor="hand2")

                def choose(lab=lab, cur=cur):
                    p = filedialog.askopenfilename(parent=dlg, filetypes=IMG_TYPES)
                    if p:
                        cur[0] = p
                        lab.config(text=os.path.basename(p), fg=TEXT)
                lab.bind("<Button-1>", lambda e, f=choose: f())
                lab.pack(side="left")
                getters[key] = lambda cur=cur: cur[0]

        def ok():
            result.update({k: g() for k, g in getters.items()})
            dlg.destroy()
        bar = tk.Frame(dlg, bg=PANEL)
        bar.pack(fill="x", padx=16, pady=12)
        Btn(bar, ok_text, ok, accent=True, chip=True).pack(side="right")
        Btn(bar, "Cancel", dlg.destroy, chip=True).pack(side="right", padx=6)
        dlg.update_idletasks()
        dlg.geometry(f"+{self.winfo_x() + (self.winfo_width() - dlg.winfo_width()) // 2}"
                     f"+{self.winfo_y() + max(40, (self.winfo_height() - dlg.winfo_height()) // 3)}")
        dlg.grab_set()
        self.wait_window(dlg)
        return result or None

    def add_text(self):
        W = self.img.width
        o = self.ask("Add text", [
            ("text", "Text", "text", "Your text"), ("font", "Font", "choice", list(FONTS)),
            ("size", "Size (px)", "scale", (12, max(200, W // 3), max(32, W // 14))),
            ("color", "Color", "color", "#ffffff"), ("opacity", "Opacity %", "scale", (10, 100, 100)),
            ("angle", "Rotation °", "scale", (-180, 180, 0)),
            ("outline", "Outline", "check", False), ("shadow", "Shadow", "check", True)], "Place on image")
        if o and o["text"]:
            self.start_place(make_text_layer(o), "Text")

    def add_overlay(self):
        p = filedialog.askopenfilename(title="Choose image to overlay", filetypes=IMG_TYPES)
        if not p:
            return
        try:
            ov = ImageOps.exif_transpose(Image.open(p)).convert("RGBA")
        except Exception as e:
            return messagebox.showerror("Error", f"Cannot open image:\n{e}")
        o = self.ask("Overlay image", [
            ("size", "Size (% width)", "scale", (5, 150, 40)), ("opacity", "Opacity %", "scale", (10, 100, 100)),
            ("angle", "Rotation °", "scale", (-180, 180, 0)), ("circle", "Circle crop", "check", False)],
            "Place on image")
        if not o:
            return
        w = max(1, int(self.img.width * o["size"] / 100))
        ov = ov.resize((w, max(1, int(ov.height * w / ov.width))), RS.LANCZOS)
        if o["circle"]:
            m = Image.new("L", ov.size, 0)
            ImageDraw.Draw(m).ellipse((0, 0, ov.width - 1, ov.height - 1), fill=255)
            ov.putalpha(ImageChops.multiply(ov.getchannel("A"), m))
        self.start_place(finalize_layer(ov, int(o["opacity"]), o["angle"]), "Overlay")

    def add_watermark(self):
        o = self.ask("Logo / watermark", [
            ("source", "Source", "choice", ["PyPhoto logo", "Image file…", "Text"]),
            ("file", "Logo file", "file", None), ("text", "Text", "text", "© Your Name"),
            ("position", "Position", "choice", ["Bottom right", "Bottom left", "Top right", "Top left", "Center", "Tile"]),
            ("size", "Size (% width)", "scale", (3, 90, 18)), ("opacity", "Opacity %", "scale", (10, 100, 75)),
            ("margin", "Margin %", "scale", (0, 15, 3)), ("angle", "Rotation °", "scale", (-90, 90, 0))], "Stamp")
        if not o:
            return
        W, H = self.img.size
        try:
            if o["source"] == "Text":
                layer = make_text_layer({"text": o["text"] or "© PyPhoto", "font": "Sans Bold", "color": "#ffffff",
                                         "size": max(12, int(W * o["size"] / 100 * .32)), "outline": False,
                                         "shadow": True, "opacity": 100, "angle": 0})
            else:
                if o["source"] == "PyPhoto logo":
                    src = draw_logo(512)
                elif not o["file"]:
                    return messagebox.showinfo("Logo", "Choose a logo image file first.")
                else:
                    src = ImageOps.exif_transpose(Image.open(o["file"])).convert("RGBA")
                w = max(8, int(W * o["size"] / 100))
                layer = src.resize((w, max(1, int(src.height * w / src.width))), RS.LANCZOS)
        except Exception as e:
            return messagebox.showerror("Error", f"Cannot build the logo:\n{e}")
        layer = finalize_layer(layer, int(o["opacity"]), int(o["angle"]))
        lw, lh, m = layer.width, layer.height, int(W * o["margin"] / 100)
        base = self.img.convert("RGBA")
        pos = o["position"]
        if pos == "Tile":
            gx, gy = int(lw * 1.5), int(lh * 1.8)
            for r, y in enumerate(range(m, H, gy)):
                for x in range(m - (gx // 2 if r % 2 else 0), W, gx):
                    composite_into(base, layer, (x, y))
        else:
            xy = {"Top left": (m, m), "Top right": (W - lw - m, m), "Bottom left": (m, H - lh - m),
                  "Bottom right": (W - lw - m, H - lh - m), "Center": ((W - lw) // 2, (H - lh) // 2)}[pos]
            composite_into(base, layer, xy)
        self.commit(base, "Logo / watermark")

    def start_place(self, layer, label="Insert"):
        self.set_tool(None)
        self.place_layer, self.ghost_scale, self.place_label = layer, None, label
        self.tool = "place"
        self.canvas.config(cursor="crosshair")
        self.status.config(text="Click on the image to place it (centered at the click).  Esc cancels.")

    def finish_place(self, e):
        layer = self.place_layer
        cx, cy = int((e.x - self.off[0]) / self.scale), int((e.y - self.off[1]) / self.scale)
        label = self.place_label
        self.set_tool(None)
        base = self.img.convert("RGBA")
        composite_into(base, layer, (cx - layer.width // 2, cy - layer.height // 2))
        self.commit(base, label)

    # ---------- canvas events ----------
    def to_img(self, e):
        return (e.x - self.off[0]) / self.scale, (e.y - self.off[1]) / self.scale

    def on_motion(self, e):
        if self.img is None:
            return
        x, y = self.to_img(e)
        W, H = self.img.size
        if 0 <= x < W and 0 <= y < H:
            r, g, b = self.img.getpixel((int(x), int(y)))[:3]
            self.pix.config(text=f"x {int(x):>5}  y {int(y):>5}   R{r:>4} G{g:>4} B{b:>4}   #{r:02x}{g:02x}{b:02x}")
        else:
            self.pix.config(text="")
        if self.tool == "place" and self.place_layer is not None:
            if self.ghost_scale != self.scale:  # rebuild cached ghost only when zoom changes
                l = self.place_layer
                g = l.resize((max(1, int(l.width * self.scale)), max(1, int(l.height * self.scale))), RS.BILINEAR)
                self.ghost_tk, self.ghost_scale = ImageTk.PhotoImage(g), self.scale
                self.canvas.delete("ghost")
            if not self.canvas.find_withtag("ghost"):
                self.canvas.create_image(e.x, e.y, image=self.ghost_tk, tags="ghost")
            self.canvas.coords("ghost", e.x, e.y)

    def pan_start(self, e):
        if self.zoom is None and self.img is not None:
            self.zoom = self.scale
        self.pan_last = (e.x, e.y)

    def pan_move(self, e):
        if self.pan_last and self.img is not None:
            self.off[0] += e.x - self.pan_last[0]
            self.off[1] += e.y - self.pan_last[1]
            self.pan_last = (e.x, e.y)
            self.render()

    def on_press(self, e):
        if self.img is None:
            return
        t = self.tool
        if t == "place":
            return self.finish_place(e)
        if t == "crop" or t in REGION_TOOLS:
            x, y = self.to_img(e)
            W, H = self.img.size
            self.drag_start = (max(0, min(W, x)), max(0, min(H, y)))
            self.set_rubber(None)
        elif t in DRAW_TOOLS:
            self.stroke = [self.to_img(e)]
            self.stroke_last = (e.x, e.y)
        else:
            self.pan_start(e)

    def on_drag(self, e):
        t = self.tool
        if (t == "crop" or t in REGION_TOOLS) and self.drag_start:
            x, y = self.to_img(e)
            self.set_rubber(self.constrain_drag(*self.drag_start, x, y))
        elif t in DRAW_TOOLS and self.stroke:
            pt = self.to_img(e)
            w = self.eff_width() * self.scale
            c = self.canvas
            if t == "pen":
                self.stroke.append(pt)
                c.create_line(*self.stroke_last, e.x, e.y, fill=self.draw_color, width=w, capstyle="round",
                              tags="stroke")
                self.stroke_last = (e.x, e.y)
            else:
                self.stroke = [self.stroke[0], pt]
                c.delete("stroke")
                (x0, y0), (x1, y1) = [(p[0] * self.scale + self.off[0], p[1] * self.scale + self.off[1]) for p in self.stroke]
                if t in ("line", "arrow"):
                    c.create_line(x0, y0, x1, y1, fill=self.draw_color, width=w, capstyle="round", tags="stroke",
                                  arrow="last" if t == "arrow" else None, arrowshape=(w * 3, w * 3.5, w * 1.4))
                else:
                    (c.create_rectangle if t == "rect" else c.create_oval)(
                        x0, y0, x1, y1, outline=self.draw_color, width=w, tags="stroke",
                        fill=self.draw_color if self.draw_fill.get() else "")
        elif self.pan_last and t is None and self.img is not None:
            self.pan_move(e)

    def on_release(self, e):
        t = self.tool
        self.pan_last = None
        if t in REGION_TOOLS and self.rubber:
            x0, y0, x1, y1 = self.rubber
            box = (int(min(x0, x1)), int(min(y0, y1)), int(max(x0, x1)), int(max(y0, y1)))
            self.drag_start = None
            self.set_rubber(None)
            if box[2] - box[0] > 2 and box[3] - box[1] > 2:
                self.commit(redact(self.img, box, t, self.redact_strength.get()),
                            "Blur area" if t == "blur" else "Pixelate area")
        elif t in DRAW_TOOLS and self.stroke:
            pts = self.stroke if t == "pen" else [self.stroke[0], self.to_img(e)]
            self.stroke = None
            self.canvas.delete("stroke")
            layer, origin = render_shape(t, pts, self.draw_color, self.eff_width(), self.draw_fill.get())
            base = self.img.convert("RGBA")
            composite_into(base, layer, origin)
            self.commit(base, TOOL_TITLES[t])

    # ---------- view ----------
    def fit_view(self):
        self.zoom = None
        self.render(recenter=True)

    def set_zoom(self, z):
        if self.img is not None:
            self.zoom = max(0.02, min(16.0, z))
            self.render(recenter=True)

    def on_wheel(self, e, direction=None):
        if self.img is None:
            return
        up = direction > 0 if direction else e.delta > 0
        s0 = self.scale
        s1 = max(0.02, min(16.0, s0 * (1.15 if up else 1 / 1.15)))
        ix, iy = (e.x - self.off[0]) / s0, (e.y - self.off[1]) / s0
        self.zoom = s1
        self.off = [e.x - ix * s1, e.y - iy * s1]  # zoom towards the cursor
        self.render()

    def render(self, img=None, recenter=False):
        if self.img is None:
            self.canvas.delete("img", "rubber")
            return self.draw_empty()
        cw, ch = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        W, H = self.img.size
        self.scale = min(cw / W, ch / H) * 0.96 if self.zoom is None else self.zoom
        s = self.scale
        dw, dh = max(1, int(W * s)), max(1, int(H * s))
        if recenter or self.zoom is None:
            self.off = [(cw - dw) // 2, (ch - dh) // 2]
        ox, oy = self.off
        if img is None:  # use the small proxy when zoomed far out (fast), full image otherwise
            img = self.proxy if s < 0.8 * self.proxy.width / W else self.img
        fx, fy = img.width / W, img.height / H
        x0, y0 = max(0, int(math.floor(-ox / s))), max(0, int(math.floor(-oy / s)))
        x1, y1 = min(W, int(math.ceil((cw - ox) / s))), min(H, int(math.ceil((ch - oy) / s)))
        self.canvas.delete("img")
        if x1 > x0 and y1 > y0:  # only the visible part is resampled
            bx0, by0 = int(x0 * fx), int(y0 * fy)
            box = (bx0, by0, min(img.width, max(bx0 + 1, int(math.ceil(x1 * fx)))),
                   min(img.height, max(by0 + 1, int(math.ceil(y1 * fy)))))
            shown = img.crop(box).resize((max(1, round((x1 - x0) * s)), max(1, round((y1 - y0) * s))),
                                         RS.BILINEAR if s < 1 else RS.NEAREST)
            self.tk_img = ImageTk.PhotoImage(shown)
            self.canvas.create_image(ox + x0 * s, oy + y0 * s, anchor="nw", image=self.tk_img, tags="img")
        self.canvas.create_rectangle(ox, oy, ox + dw, oy + dh, outline="#3a3e57", tags="img")
        self.canvas.tag_lower("img")
        self.draw_histogram(img)
        self.draw_rubber()
        self.update_status()

    def draw_histogram(self, img):
        small = img.copy()
        small.thumbnail((256, 256))
        h = small.histogram()
        c = self.hist
        c.delete("all")
        W, Hh = int(c["width"]), int(c["height"])
        for gx in (W // 4, W // 2, 3 * W // 4):
            c.create_line(gx, 0, gx, Hh, fill=LINE)
        peak = max(max(h[i * 256 + 1:(i + 1) * 256 - 1]) for i in range(3)) or 1  # ignore clipped end bins
        lum = small.convert("L").histogram()
        lp = max(lum[1:-1]) or 1
        c.create_polygon(0, Hh, *[v for x in range(256) for v in (x * (W - 1) / 255, Hh - 3 - min(1, lum[x] / lp) * (Hh - 10))],
                         W, Hh, fill="#262a3f", outline="")
        for ch, col in enumerate(("#ff5c7a", "#4be3a0", "#5c9cff")):
            pts = []
            for x in range(256):
                pts += [x * (W - 1) / 255, Hh - 3 - min(1, h[ch * 256 + x] / peak) * (Hh - 10)]
            c.create_line(*pts, fill=col, width=1.4)

    # ---------- about ----------
    def about(self):
        dlg = tk.Toplevel(self, bg=PANEL)
        dlg.title(f"About {APP_NAME}")
        dlg.transient(self)
        dlg.resizable(False, False)
        tk.Label(dlg, image=self.logo_big, bg=PANEL).pack(pady=(22, 6), padx=60)
        tk.Label(dlg, text="PyPhoto Editor", bg=PANEL, fg=TEXT, font=(FONT, 18, "bold")).pack()
        tk.Label(dlg, text=f"Version {APP_VERSION}  ·  Python, Tkinter & Pillow", bg=PANEL, fg=MUTED,
                 font=(FONT, 9)).pack(pady=(0, 12))
        keys = [("Ctrl+O / Ctrl+V", "Open / paste image"), ("Ctrl+S", "Save / export"),
                ("Ctrl+Z / Ctrl+Y", "Undo / redo"), ("Ctrl+0 / Ctrl+1", "Fit / 100% zoom"),
                ("Wheel / middle-drag", "Zoom at cursor / pan"), ("Right-click hold", "Compare with original"),
                ("Enter / Esc", "Apply crop / cancel tool"), ("Double-click slider", "Reset slider")]
        box = tk.Frame(dlg, bg=BG)
        box.pack(padx=24, fill="x")
        for i, (k, d) in enumerate(keys):
            tk.Label(box, text=k, bg=BG, fg=ACCENT_H, font=(FONT, 9, "bold"), anchor="w", width=20).grid(
                row=i, column=0, padx=(12, 6), pady=2, sticky="w")
            tk.Label(box, text=d, bg=BG, fg=TEXT, font=(FONT, 9), anchor="w").grid(row=i, column=1, padx=(0, 12),
                                                                                  sticky="w")
        Btn(dlg, "Close", dlg.destroy, accent=True, chip=True).pack(pady=16)
        dlg.update_idletasks()
        dlg.geometry(f"+{self.winfo_x() + (self.winfo_width() - dlg.winfo_width()) // 2}"
                     f"+{self.winfo_y() + max(40, (self.winfo_height() - dlg.winfo_height()) // 3)}")
        dlg.grab_set()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--export-logo":
        print("Logo written to", os.path.abspath(export_logo(sys.argv[2] if len(sys.argv) > 2 else "assets")))
        sys.exit()
    app = PhotoEditor()
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        app.after(100, lambda: app.open_path(sys.argv[1]))
    app.mainloop()
