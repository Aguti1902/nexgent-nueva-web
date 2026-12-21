#!/usr/bin/env python3
"""Motor de diseño de NexGent: compone las piezas con la identidad de la marca.

La IA (Higgsfield) genera solo la imagen de fondo, sin texto. Este script pone encima el
logo, los titulares, los datos y la llamada a la acción, siempre con la misma tipografía
(Inter Tight + Inter), los mismos colores y la misma retícula. Así todas las piezas parecen
del mismo equipo de diseño.

Uso:  python3 design/render.py <pieza.json> <carpeta_salida>

pieza.json:
{
  "tipo": "blog" | "post" | "carrusel" | "dato" | "linkedin" | "historia" | "chat",
  "titulo": "…", "subtitulo": "…", "etiqueta": "Casos de éxito",
  "fondo": "ruta/a/imagen.jpg"            (opcional; si falta, fondo de marca),
  "diapositivas": [ {"tipo":"portada"|"texto"|"dato"|"lista"|"cta"|"antes_despues", "titulo":"…", "texto":"…",
                     "numero":"71 %", "items":["…"], "nota":"…",
                     "antes":"…", "despues":"…"} ],      (carrusel; antes_despues tacha la frase «antes»)
  "numero": "71 %", "nota": "Fuente o periodo"                            (dato)
}
Salidas:
  blog      -> cover.jpg (1600x900, sin texto, para la web) y og.jpg (1200x630, con titular)
  post      -> post.jpg (1080x1350, Instagram/Facebook)
  carrusel  -> 01.jpg, 02.jpg… (1080x1350) y portada en post.jpg
  dato      -> dato.jpg (1080x1350)
  linkedin  -> linkedin.jpg (1200x1200)
  chat      -> post.jpg (1080x1350): titular arriba, conversación de ejemplo en burbujas y frase de cierre.
               Campos: titulo, etiqueta, mensajes [{"de":"sede"|"cliente","nombre":"…","hora":"…","texto":"…"}], cierre, nota
  banner    -> banner.jpg (1584x396, portada de perfil de LinkedIn; texto en la mitad derecha)
  historia  -> h01.jpg, h02.jpg… (1080x1920, historias de Instagram a pantalla completa). Usa
               "diapositivas" (portada, dato, texto, lista, cta). El texto queda entre y=260 e y=1580,
               fuera de lo que tapa Instagram. La portada usa "fondo" (IA vertical 9:16) si lo hay.
Cada salida también se guarda en miniatura (thumb-*.jpg, 360 px de ancho) para el panel.
"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
F = HERE / "fonts"
LOGO_W = ROOT / "assets" / "img" / "logo-nexgent-blanco.png"

INK = (0, 0, 0)
NIGHT = (8, 9, 16)
WHITE = (255, 255, 255)
MUTED = (174, 178, 190)
TURQ = (111, 202, 216)
ICE = (184, 238, 242)
BLUE = (59, 130, 246)
GRAD = [(0.0, ICE), (0.4, TURQ), (1.0, BLUE)]


def font(kind, size):
    name = {"display": "inter-tight-latin-800-normal.woff", "bold": "inter-tight-latin-700-normal.woff",
            "text": "inter-latin-400-normal.woff", "medium": "inter-latin-500-normal.woff", "semi": "inter-latin-600-normal.woff"}[kind]
    return ImageFont.truetype(str(F / name), size)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def grad_color(t):
    for (p0, c0), (p1, c1) in zip(GRAD, GRAD[1:]):
        if t <= p1:
            return lerp(c0, c1, (t - p0) / (p1 - p0))
    return GRAD[-1][1]


def gradient(w, h):
    g = Image.new("RGB", (w, 1))
    for x in range(w):
        g.putpixel((x, 0), grad_color(x / max(1, w - 1)))
    return g.resize((w, h))


def brand_bg(w, h, seed=0):
    """Fondo de marca sin IA: negro con luces turquesa y azules."""
    base = Image.new("RGB", (w, h), NIGHT)
    glow = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(glow)
    spots = [((0.72, 0.28), TURQ, 0.55), ((0.18, 0.82), BLUE, 0.6), ((0.5, 0.05), ICE, 0.35)]
    for i, ((cx, cy), c, r) in enumerate(spots):
        cx = (cx + 0.13 * ((seed + i) % 3 - 1)) % 1
        R = int(r * max(w, h))
        d.ellipse([cx * w - R / 2, cy * h - R / 2, cx * w + R / 2, cy * h + R / 2], fill=c)
    glow = glow.filter(ImageFilter.GaussianBlur(max(w, h) / 6))
    return Image.blend(base, glow, 0.55)


def side_shade(img, strength=0.78, until=0.75):
    """Oscurece de izquierda a derecha, para texto sobre fotos."""
    w, h = img.size
    m = Image.new("L", (w, 1))
    for x in range(w):
        t = x / w
        m.putpixel((x, 0), int(255 * strength * max(0, 1 - t / until) ** 1.1))
    return Image.composite(Image.new("RGB", (w, h), INK), img, m.resize((w, h)))


def cover(img, w, h):
    return ImageOps.fit(img.convert("RGB"), (w, h), Image.LANCZOS, centering=(0.5, 0.45))


def shade(img, top=0.15, bottom=0.92, start=0.35):
    """Oscurece hacia abajo para que el texto se lea."""
    w, h = img.size
    mask = Image.new("L", (1, h))
    for y in range(h):
        t = y / h
        a = top if t < start else top + (bottom - top) * ((t - start) / (1 - start)) ** 1.2
        mask.putpixel((0, y), int(255 * min(1, a)))
    mask = mask.resize((w, h))
    dark = Image.new("RGB", (w, h), INK)
    return Image.composite(dark, img, mask)


def wrap(draw, text, fnt, maxw):
    words, lines, cur = str(text).split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if draw.textlength(t, font=fnt) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def fit_text(draw, text, kind, maxw, maxh, start, minsize=28, lh=1.06):
    size = start
    while size >= minsize:
        f = font(kind, size)
        lines = wrap(draw, text, f, maxw)
        if len(lines) * size * lh <= maxh:
            return f, lines, size
        size -= 4
    f = font(kind, minsize)
    return f, wrap(draw, text, f, maxw), minsize


def draw_lines(draw, xy, lines, fnt, size, fill=WHITE, lh=1.06):
    x, y = xy
    for ln in lines:
        draw.text((x, y), ln, font=fnt, fill=fill)
        y += int(size * lh)
    return y


def logo(img, x, y, width):
    lg = Image.open(LOGO_W).convert("RGBA")
    r = width / lg.width
    lg = lg.resize((int(lg.width * r), int(lg.height * r)), Image.LANCZOS)
    img.paste(lg, (x, y), lg)


def chip(img, draw, x, y, text, size=30):
    f = font("semi", size)
    tw = draw.textlength(text, font=f)
    pad = int(size * 0.7)
    h = int(size * 1.9)
    box = [x, y, x + tw + pad * 2, y + h]
    g = gradient(int(box[2] - box[0]), h)
    m = Image.new("L", g.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, g.size[0] - 1, h - 1], radius=h // 2, fill=255)
    img.paste(g, (int(box[0]), int(box[1])), m)
    draw.text((x + pad, y + (h - size) / 2 - size * 0.12), text, font=f, fill=NIGHT)
    return box


def grad_text(img, xy, lines, fnt, size, lh=1.06):
    """Texto con el degradado de la marca (como .grad en la web)."""
    x, y = xy
    w = int(max(ImageDraw.Draw(img).textlength(l, font=fnt) for l in lines)) + 10
    h = int(len(lines) * size * lh) + int(size * 0.3)
    m = Image.new("L", (w, h), 0)
    dm = ImageDraw.Draw(m)
    yy = 0
    for l in lines:
        dm.text((0, yy), l, font=fnt, fill=255)
        yy += int(size * lh)
    img.paste(gradient(w, h), (x, y), m)
    return y + yy


def footer(img, draw, w, h, pad, page=None, total=None, url="nexgent.io"):
    f = font("medium", 26)
    draw.text((pad, h - pad - 26), url, font=f, fill=MUTED)
    if page:
        t = f"{page}/{total}"
        draw.text((w - pad - draw.textlength(t, font=f), h - pad - 26), t, font=f, fill=MUTED)


def save(img, out, name):
    out.mkdir(parents=True, exist_ok=True)
    p = out / name
    img.convert("RGB").save(p, "JPEG", quality=86, optimize=True, progressive=True)
    th = img.copy()
    th.thumbnail((360, 9999), Image.LANCZOS)
    th.convert("RGB").save(out / f"thumb-{name}", "JPEG", quality=72, optimize=True)
    return p


def bg_from(spec, w, h, seed=0):
    if spec.get("fondo") and Path(spec["fondo"]).exists():
        return cover(Image.open(spec["fondo"]), w, h)
    return brand_bg(w, h, seed)


# ---------- plantillas ----------
def blog(spec, out):
    base = bg_from(spec, 1600, 900)
    save(base, out, "cover.jpg")
    W, H, P = 1200, 630, 64
    img = shade(cover(base, W, H), top=0.25, bottom=0.94, start=0.15)
    d = ImageDraw.Draw(img)
    logo(img, P, P, 170)
    y = H - P - 40
    f, lines, s = fit_text(d, spec["titulo"], "display", W - 2 * P, 230, 64, 36)
    y -= int(len(lines) * s * 1.06)
    draw_lines(d, (P, y), lines, f, s)
    if spec.get("etiqueta"):
        chip(img, d, P, y - 78, spec["etiqueta"], 24)
    d.text((P, H - P - 10), "nexgent.io/blog", font=font("medium", 22), fill=MUTED)
    save(img, out, "og.jpg")


def post(spec, out, name="post.jpg"):
    W, H, P = 1080, 1350, 80
    img = shade(bg_from(spec, W, H), top=0.1, bottom=0.95, start=0.3)
    d = ImageDraw.Draw(img)
    logo(img, P, P, 190)
    f, lines, s = fit_text(d, spec["titulo"], "display", W - 2 * P, 420, 92, 52)
    sub = spec.get("subtitulo")
    fs = font("text", 36)
    sl = wrap(d, sub, fs, W - 2 * P) if sub else []
    y = H - P - 70 - len(sl) * 48 - (30 if sl else 0) - int(len(lines) * s * 1.04)
    if spec.get("etiqueta"):
        chip(img, d, P, y - 92, spec["etiqueta"], 30)
    y = draw_lines(d, (P, y), lines, f, s, lh=1.04)
    if sl:
        y += 30
        for l in sl:
            d.text((P, y), l, font=fs, fill=(220, 223, 230))
            y += 48
    footer(img, d, W, H, P)
    return save(img, out, name)


def slide_text(sl, W, H, P, i, n):
    img = brand_bg(W, H, i)
    img = Image.blend(img, Image.new("RGB", (W, H), NIGHT), 0.35)
    d = ImageDraw.Draw(img)
    logo(img, P, P, 150)
    y = 260
    t = sl.get("tipo", "texto")
    if t == "dato":
        f = font("display", 220)
        y = grad_text(img, (P - 6, y), [sl["numero"]], f, 220, 1.0) + 30
    elif sl.get("kicker"):
        d.text((P, y), sl["kicker"], font=font("semi", 32), fill=TURQ)
        y += 64
    if sl.get("titulo"):
        f, lines, s = fit_text(d, sl["titulo"], "display", W - 2 * P, 360, 76, 44)
        y = draw_lines(d, (P, y), lines, f, s) + 34
    if t == "lista":
        fi = font("medium", 38)
        for k, it in enumerate(sl.get("items", [])[:6]):
            ll = wrap(d, it, fi, W - 2 * P - 70)
            d.ellipse([P, y + 14, P + 22, y + 36], fill=TURQ)
            for l in ll:
                d.text((P + 50, y), l, font=fi, fill=WHITE)
                y += 52
            y += 22
    if sl.get("texto"):
        ft = font("text", 40)
        for l in wrap(d, sl["texto"], ft, W - 2 * P)[:12]:
            d.text((P, y), l, font=ft, fill=(214, 218, 226))
            y += 56
    if sl.get("nota"):
        fn = font("text", 26)
        yy = H - P - 90
        for l in wrap(d, sl["nota"], fn, W - 2 * P)[-2:]:
            d.text((P, yy), l, font=fn, fill=MUTED)
            yy += 34
    footer(img, d, W, H, P, i if n > 1 else None, n)
    return img


def slide_antes_despues(sl, W, H, P, i, n):
    """Arriba la frase «antes», apagada y tachada; abajo la de «después», iluminada."""
    img = Image.blend(brand_bg(W, H, i), Image.new("RGB", (W, H), NIGHT), 0.35)
    d = ImageDraw.Draw(img)
    logo(img, P, P, 150)
    y = 270
    d.text((P, y), "Antes", font=font("semi", 34), fill=(140, 145, 158))
    f, lines, s = fit_text(d, sl["antes"], "display", W - 2 * P, 240, 60, 40, 1.16)
    y = draw_lines(d, (P, y + 62), lines, f, s, fill=(128, 133, 146), lh=1.16)
    yl = y - int(len(lines) * int(s * 1.16))
    for l in lines:
        ym = yl + int(s * 0.66)
        d.line([P - 6, ym, P + d.textlength(l, font=f) + 6, ym], fill=(170, 175, 188), width=5)
        yl += int(s * 1.16)
    y = max(y + 110, 640)
    chip(img, d, P, y, "Después", 34)
    f, lines, s = fit_text(d, sl["despues"], "display", W - 2 * P, 420, 80, 48, 1.1)
    draw_lines(d, (P, y + 110), lines, f, s, lh=1.1)
    footer(img, d, W, H, P, i, n)
    return img


def slide_cta(sl, W, H, P, i, n):
    img = brand_bg(W, H, i + 2)
    d = ImageDraw.Draw(img)
    logo(img, P, P, 150)
    f, lines, s = fit_text(d, sl.get("titulo") or "¿Cuántos clientes se quedan sin respuesta en tu red?", "display", W - 2 * P, 420, 84, 48)
    y = draw_lines(d, (P, 330), lines, f, s) + 40
    ft = font("text", 40)
    for l in wrap(d, sl.get("texto") or "Te lo medimos en el diagnóstico de atención, sede por sede.", ft, W - 2 * P):
        d.text((P, y), l, font=ft, fill=(214, 218, 226))
        y += 56
    y += 50
    bw, bh = W - 2 * P, 120
    g = gradient(bw, bh)
    m = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, bw - 1, bh - 1], radius=60, fill=255)
    img.paste(g, (P, y), m)
    fb = font("bold", 44)
    txt = sl.get("boton") or "Solicita tu diagnóstico en nexgent.io"
    d.text((P + (bw - d.textlength(txt, font=fb)) / 2, y + 34), txt, font=fb, fill=NIGHT)
    footer(img, d, W, H, P, i, n)
    return img


def carrusel(spec, out):
    W, H, P = 1080, 1350, 80
    sls = spec.get("diapositivas") or []
    n = len(sls)
    for i, sl in enumerate(sls, 1):
        t = sl.get("tipo", "texto")
        if t == "portada":
            s = dict(spec, titulo=sl.get("titulo", spec.get("titulo")), subtitulo=sl.get("texto", spec.get("subtitulo")))
            p = post(s, out, f"{i:02d}.jpg")
            img = Image.open(p)
            d = ImageDraw.Draw(img)
            footer(img, d, W, H, P, i, n)
            save(img, out, f"{i:02d}.jpg")
            save(img, out, "post.jpg")
        elif t == "cta":
            save(slide_cta(sl, W, H, P, i, n), out, f"{i:02d}.jpg")
        elif t == "antes_despues":
            save(slide_antes_despues(sl, W, H, P, i, n), out, f"{i:02d}.jpg")
        else:
            save(slide_text(sl, W, H, P, i, n), out, f"{i:02d}.jpg")


def chat(spec, out):
    """Post 1080x1350 con una conversación genérica (sin imitar ninguna app)."""
    W, H, P = 1080, 1350, 80
    img = Image.blend(bg_from(spec, W, H), Image.new("RGB", (W, H), NIGHT), 0.62)
    d = ImageDraw.Draw(img)
    logo(img, P, P, 190)
    y = 210
    f, lines, s = fit_text(d, spec["titulo"], "display", W - 2 * P, 270, 88, 52, 1.04)
    y = draw_lines(d, (P, y), lines, f, s, lh=1.04) + 56
    ft, fn, fh = font("medium", 38), font("semi", 28), font("display", 40)
    for m in spec.get("mensajes", []):
        mio = m.get("de") == "sede"
        ll = wrap(d, m["texto"], ft, 660)
        hw = d.textlength(m.get("nombre", ""), font=fn) + 40 + d.textlength(m.get("hora", ""), font=fh)
        bw = int(max([d.textlength(l, font=ft) for l in ll] + [hw]) + 72)
        bh = 100 + len(ll) * 52 + 26
        x = P if mio else W - P - bw
        mk = Image.new("L", (bw, bh), 0)
        ImageDraw.Draw(mk).rounded_rectangle([0, 0, bw - 1, bh - 1], radius=36, fill=255)
        img.paste(Image.new("RGB", (bw, bh), (30, 36, 52)) if mio else gradient(bw, bh), (x, y), mk)
        c1, c2 = (TURQ, WHITE) if mio else (NIGHT, NIGHT)
        d.text((x + 36, y + 34), m.get("nombre", ""), font=fn, fill=c1)
        if m.get("hora"):
            d.text((x + bw - 36 - d.textlength(m["hora"], font=fh), y + 24), m["hora"], font=fh, fill=c2)
        yy = y + 90
        for l in ll:
            d.text((x + 36, yy), l, font=ft, fill=c2)
            yy += 52
        y += bh + 30
    if spec.get("cierre"):
        fc, cl, cs = fit_text(d, spec["cierre"], "display", W - 2 * P, 130, 56, 40)
        grad_text(img, (P, max(y + 30, H - P - 90 - int(len(cl) * cs * 1.06))), cl, fc, cs)
    footer(img, d, W, H, P)
    if spec.get("nota"):
        t = spec["nota"]
        d.text((W - P - d.textlength(t, font=font("text", 24)), H - P - 24), t, font=font("text", 24), fill=MUTED)
    save(img, out, "post.jpg")


def dato(spec, out):
    sl = {"tipo": "dato", "numero": spec["numero"], "titulo": spec.get("titulo"), "texto": spec.get("subtitulo"), "nota": spec.get("nota")}
    save(slide_text(sl, 1080, 1350, 80, 1, 1).crop((0, 0, 1080, 1350)), out, "dato.jpg")


def linkedin(spec, out):
    W = H = 1200
    P = 84
    img = shade(side_shade(bg_from(spec, W, H, 1)), top=0.3, bottom=0.95, start=0.2)
    d = ImageDraw.Draw(img)
    logo(img, P, P, 200)
    y = 380
    if spec.get("numero"):
        y = grad_text(img, (P - 6, y), [spec["numero"]], font("display", 200), 200, 1.0) + 24
    f, lines, s = fit_text(d, spec["titulo"], "display", W - 2 * P, 380, 80, 44)
    y = draw_lines(d, (P, y), lines, f, s) + 28
    if spec.get("subtitulo"):
        ft = font("text", 38)
        for l in wrap(d, spec["subtitulo"], ft, W - 2 * P)[:5]:
            d.text((P, y), l, font=ft, fill=(214, 218, 226))
            y += 52
    if spec.get("nota"):
        d.text((P, H - P - 70), spec["nota"], font=font("text", 24), fill=MUTED)
    footer(img, d, W, H, P)
    save(img, out, "linkedin.jpg")


# ---------- historias de Instagram (1080x1920, a pantalla completa) ----------
SW, SH, SP = 1080, 1920, 84
SAFE_TOP, SAFE_BOT = 260, 1920 - 340   # Instagram tapa arriba (barra y perfil) y abajo (responder)


def story_bg(spec, sl, i, full):
    if full and spec.get("fondo") and Path(spec["fondo"]).exists():
        img = cover(Image.open(spec["fondo"]), SW, SH)
        return shade(img, top=0.35, bottom=0.96, start=0.2)
    img = brand_bg(SW, SH, i + 3)
    # aro de luz de la marca, para que cada historia tenga profundidad
    ring = Image.new("L", (SW, SH), 0)
    rd = ImageDraw.Draw(ring)
    cx, cy, R = (SW * (0.85 if i % 2 else 0.15)), SH * 0.32, 520
    rd.ellipse([cx - R, cy - R, cx + R, cy + R], outline=255, width=46)
    ring = ring.filter(ImageFilter.GaussianBlur(38))
    img = Image.composite(gradient(SW, SH), img, ring.point(lambda v: int(v * 0.55)))
    # retícula de puntos muy suave
    dots = Image.new("L", (SW, SH), 0)
    dd = ImageDraw.Draw(dots)
    for y in range(40, SH, 56):
        for x in range(40, SW, 56):
            dd.ellipse([x, y, x + 3, y + 3], fill=40)
    img = Image.composite(Image.new("RGB", (SW, SH), (90, 110, 130)), img, dots)
    return img


def story_frame(img, d):
    logo(img, SP, SAFE_TOP - 70, 210)
    d.text((SP, SAFE_BOT - 40), "nexgent.io", font=font("medium", 30), fill=MUTED)


def accent(img, x, y, w=120, h=8):
    img.paste(gradient(w, h), (x, y))


def historia(spec, out):
    """Historias de Instagram en vertical (1080x1920), a pantalla completa. Todo el texto queda entre
    SAFE_TOP y SAFE_BOT para que Instagram no lo tape. Tipos: portada, dato, texto, lista, cta."""
    sls = spec.get("diapositivas") or [{"tipo": "portada", "titulo": spec.get("titulo"), "texto": spec.get("subtitulo")}]
    for i, sl in enumerate(sls, 1):
        t = sl.get("tipo", "texto")
        img = story_bg(spec, sl, i, t == "portada")
        d = ImageDraw.Draw(img)
        story_frame(img, d)
        maxw = SW - 2 * SP
        if t == "portada":
            f, lines, sz = fit_text(d, sl.get("titulo") or spec.get("titulo", ""), "display", maxw, 640, 128, 64, 1.02)
            sub = sl.get("texto") or spec.get("subtitulo")
            fs = font("text", 46)
            sll = wrap(d, sub, fs, maxw)[:4] if sub else []
            y = SAFE_BOT - 110 - len(sll) * 62 - int(len(lines) * sz * 1.02)
            et = sl.get("etiqueta") or spec.get("etiqueta")
            if et:
                chip(img, d, SP, y - 110, et, 34)
            else:
                accent(img, SP, y - 50)
            y = draw_lines(d, (SP, y), lines, f, sz, lh=1.02) + 34
            for l in sll:
                d.text((SP, y), l, font=fs, fill=(226, 230, 236))
                y += 62
        elif t == "dato":
            num = sl.get("numero", "")
            size = 330
            while size > 120 and d.textlength(num, font=font("display", size)) > maxw:
                size -= 10
            y = 560
            if sl.get("kicker"):
                d.text((SP, y - 90), sl["kicker"], font=font("semi", 38), fill=TURQ)
            y = grad_text(img, (SP - 8, y), [num], font("display", size), size, 1.0) + 40
            if sl.get("titulo"):
                f, lines, sz = fit_text(d, sl["titulo"], "display", maxw, 420, 92, 52)
                y = draw_lines(d, (SP, y), lines, f, sz) + 30
            if sl.get("texto"):
                ft = font("text", 46)
                for l in wrap(d, sl["texto"], ft, maxw)[:5]:
                    d.text((SP, y), l, font=ft, fill=(214, 218, 226))
                    y += 62
            if sl.get("nota"):
                fn = font("text", 28)
                yy = SAFE_BOT - 120
                for l in wrap(d, sl["nota"], fn, maxw)[-2:]:
                    d.text((SP, yy), l, font=fn, fill=MUTED)
                    yy += 38
        elif t == "cta":
            y = 620
            accent(img, SP, y - 50)
            f, lines, sz = fit_text(d, sl.get("titulo") or "¿Cuántos clientes se quedan sin respuesta en tu red?", "display", maxw, 520, 104, 56)
            y = draw_lines(d, (SP, y), lines, f, sz) + 36
            ft = font("text", 46)
            for l in wrap(d, sl.get("texto") or "Te lo medimos sede por sede, sin compromiso.", ft, maxw)[:4]:
                d.text((SP, y), l, font=ft, fill=(214, 218, 226))
                y += 62
            bw, bh = maxw, 150
            by = SAFE_BOT - 150 - bh
            g = gradient(bw, bh)
            m = Image.new("L", (bw, bh), 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, bw - 1, bh - 1], radius=75, fill=255)
            img.paste(g, (SP, by), m)
            fb = font("bold", 50)
            txt = sl.get("boton") or "Escríbenos por privado"
            tw = d.textlength(txt, font=fb)
            x0 = SP + (bw - tw - 70) / 2
            d.text((x0, by + 44), txt, font=fb, fill=NIGHT)
            ax, ay = x0 + tw + 30, by + bh / 2 + 2   # flecha dibujada (la tipografía no trae →)
            d.line([(ax, ay), (ax + 38, ay)], fill=NIGHT, width=7)
            d.polygon([(ax + 46, ay), (ax + 28, ay - 15), (ax + 28, ay + 15)], fill=NIGHT)
        else:  # texto o lista
            y = 560
            if sl.get("kicker"):
                d.text((SP, y - 80), sl["kicker"], font=font("semi", 38), fill=TURQ)
            else:
                accent(img, SP, y - 50)
            if sl.get("titulo"):
                f, lines, sz = fit_text(d, sl["titulo"], "display", maxw, 440, 96, 54)
                y = draw_lines(d, (SP, y), lines, f, sz) + 44
            if t == "lista":
                fi = font("medium", 46)
                for it in sl.get("items", [])[:5]:
                    ll = wrap(d, it, fi, maxw - 80)
                    dm = Image.new("L", (28, 28), 0)
                    ImageDraw.Draw(dm).ellipse([0, 0, 27, 27], fill=255)
                    img.paste(gradient(28, 28), (SP, y + 16), dm)
                    for l in ll:
                        d.text((SP + 60, y), l, font=fi, fill=WHITE)
                        y += 62
                    y += 30
            if sl.get("texto"):
                ft = font("text", 46)
                for l in wrap(d, sl["texto"], ft, maxw)[:10]:
                    if y > SAFE_BOT - 120:
                        break
                    d.text((SP, y), l, font=ft, fill=(214, 218, 226))
                    y += 64
        save(img, out, f"h{i:02d}.jpg")


def banner(spec, out):
    """Portada de perfil de LinkedIn (1584x396). La foto de perfil tapa abajo a la izquierda:
    el texto va en la mitad derecha. Campos: etiqueta, titulo (2 líneas), subtitulo (1 línea), cta."""
    W, H = 1584, 396
    img = bg_from(spec, W, H, 4) if spec.get("fondo") else brand_bg(W, H, 4)
    img = Image.blend(img, Image.new("RGB", (W, H), NIGHT), 0.35)
    dots = Image.new("L", (W, H), 0)
    dd = ImageDraw.Draw(dots)
    for yy in range(18, H, 34):
        for xx in range(18, W, 34):
            dd.ellipse([xx, yy, xx + 2, yy + 2], fill=46)
    img = Image.composite(Image.new("RGB", (W, H), (110, 140, 160)), img, dots)
    d = ImageDraw.Draw(img)
    x0, maxw = 600, W - 600 - 64
    y = 30 if spec.get("datos") else 44
    if spec.get("etiqueta"):
        chip(img, d, x0, y, spec["etiqueta"], 20)
        y += 54
    f, lines, sz = fit_text(d, spec.get("titulo", ""), "display", maxw, 110 if spec.get("datos") else 130, 50 if spec.get("datos") else 58, 32, 1.04)
    y = draw_lines(d, (x0, y), lines[:2], f, sz, lh=1.04) + 12
    if spec.get("subtitulo"):
        fs = font("text", 26)
        d.text((x0, y), wrap(d, spec["subtitulo"], fs, maxw)[0], font=fs, fill=(220, 224, 232))
        y += 44
    datos = spec.get("datos") or []
    if datos:
        y += 6
        xx = x0
        for num, txt in datos:
            fn, ft = font("display", 34), font("medium", 18)
            w = max(d.textlength(num, font=fn), d.textlength(txt, font=ft)) + 34
            box = Image.new("RGBA", (int(w), 78), (255, 255, 255, 18))
            m = Image.new("L", box.size, 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, box.size[0] - 1, 77], radius=14, fill=255)
            img.paste(Image.new("RGB", box.size, (30, 40, 58)), (int(xx), int(y)), m)
            grad_text(img, (int(xx) + 17, int(y) + 8), [num], fn, 34, 1.0)
            d.text((xx + 17, y + 48), txt, font=ft, fill=(205, 212, 222))
            xx += w + 14
        y += 96
    fb = font("semi", 24)
    cta = spec.get("cta", "Reserva 30 minutos  ·  nexgent.io/reunion")
    d.text((x0, y), cta, font=fb, fill=TURQ)
    save(img, out, "banner.jpg")

def main():
    spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    {"blog": blog, "post": post, "carrusel": carrusel, "dato": dato, "linkedin": linkedin, "historia": historia, "banner": banner, "chat": chat}[spec["tipo"]](spec, out)
    print("\n".join(sorted(p.name for p in out.glob("*.jpg") if not p.name.startswith("thumb-"))))


if __name__ == "__main__":
    main()
