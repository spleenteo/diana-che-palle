"""Uso: python3 strumenti/texture-pallina-salvia.py <foto.jpg> <uscita.jpg> [palette.json]

Con palette.json (facoltativo) si ottengono varianti di colore inventate, per esempio:
  {"base": [236, 222, 196], "velluto": [110, 32, 42], "passamaneria": [214, 178, 120],
   "rametti": [222, 188, 120], "fogliaA": [1.0, 0.95, 0.9], "fogliaB": [0.7, 0.85, 0.75]}
I colori sono RGB 0-255; "fogliaA"/"fogliaB" moltiplicano la luminosità delle foglie ricamate.

Costruisce la texture equirettangolare (2:1) della pallina "salvia e ocra" dalla foto.

Struttura: 4 spicchi (ocra ricamato / velluto salvia alternati), separati da passamaneria rosa a pallini.
Il ricamo, la spilla e le perline sono ritagliati dalla foto e proiettati sulla sfera (proiezione gnomonica),
il resto (trama del tessuto, velluto, passamaneria, rametti dorati) è procedurale.
"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import json
PHOTO = sys.argv[1]
OUT = sys.argv[2]
PAL = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else {}
col = lambda k, d: np.array(PAL[k]) / 255.0 if k in PAL else d
W, H = 2048, 1024
rng = np.random.default_rng(7)

photo = np.asarray(Image.open(PHOTO).convert('RGB')).astype(np.float32) / 255.0

# ---------------------------------------------------------------- utilità
def blur(a, r):
    """sfocatura gaussiana di un array float (canali separati)"""
    if a.ndim == 2:
        im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
        return np.asarray(im.filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255.0
    return np.stack([blur(a[..., c], r) for c in range(a.shape[2])], -1)

def value_noise(shape, scale, seed):
    g = np.random.default_rng(seed).random((shape[0] // scale + 2, shape[1] // scale + 2)).astype(np.float32)
    im = Image.fromarray((g * 255).astype(np.uint8)).resize((shape[1] + 2 * scale, shape[0] + 2 * scale), Image.BICUBIC)
    return np.asarray(im).astype(np.float32)[scale:scale + shape[0], scale:scale + shape[1]] / 255.0

def fbm(shape, seed, scales=(64, 32, 16, 8, 4)):
    v = np.zeros(shape, np.float32); a = 0.5; tot = 0
    for i, s in enumerate(scales):
        v += a * value_noise(shape, s, seed + i); tot += a; a *= 0.55
    return v / tot

def sample(img, x, y):
    """campionamento bilineare; x,y in pixel"""
    h, w = img.shape[:2]
    x = np.clip(x, 0, w - 1.001); y = np.clip(y, 0, h - 1.001)
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
    fx = (x - x0)[..., None]; fy = (y - y0)[..., None]
    a = img[y0, x0]; b = img[y0, x0 + 1]; c = img[y0 + 1, x0]; d = img[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy

# ---------------------------------------------------------------- geometria della sfera
u = (np.arange(W) + 0.5) / W
v = (np.arange(H) + 0.5) / H
U, V = np.meshgrid(u, v)
lon = U * 2 * np.pi            # 0..2π
lat = np.pi / 2 - V * np.pi    # +π/2 (nord, in alto) .. -π/2
P = np.stack([np.cos(lat) * np.cos(lon), np.sin(lat), np.cos(lat) * np.sin(lon)], -1).astype(np.float64)
P = np.nan_to_num(P)

N_GORES = 4
gw = 2 * np.pi / N_GORES
gore = np.floor(lon / gw).astype(int) % N_GORES
dl = lon - (np.floor(lon / gw) * gw)          # distanza in longitudine dal bordo sinistro dello spicchio
dl_edge = np.minimum(dl, gw - dl)             # dal bordo più vicino
side = np.where(dl < gw / 2, 1.0, -1.0)       # +1 vicino al bordo sinistro
d_edge = np.arcsin(np.clip(np.cos(lat) * np.sin(dl_edge), -1, 1))  # distanza angolare vera dalla cucitura
x_metric = lon * np.cos(lat)                  # coordinata "orizzontale" locale per le trame

# ---------------------------------------------------------------- 1) campiona i colori dalla foto
def patch_mean(x0, y0, x1, y1):
    return photo[y0:y1, x0:x1].reshape(-1, 3).mean(0)

ochre = patch_mean(470, 560, 540, 625)
sage = np.array([97, 105, 98]) / 255.0   # media dei soli pixel verdi del velluto
print('ocra', (ochre * 255).astype(int), 'salvia', (sage * 255).astype(int))
# la foto è sotto una lampada calda: alziamo un po' la luminosità per riportarli a luce neutra
ochre = np.clip(ochre * 1.12, 0, 1)
sage = np.clip(sage * np.array([1.0, 1.08, 1.12]) * 1.12, 0, 1)
photo_ochre = ochre.copy()          # riferimento per correggere la luce dei ritagli
ochre = col('base', ochre)
sage = col('velluto', sage)
pink = col('passamaneria', np.array([0.80, 0.53, 0.47]))
gold = col('rametti', np.array([0.86, 0.70, 0.38]))

# ---------------------------------------------------------------- 2) basi dei tessuti
detail = fbm((H, W), 11)
# jacquard ocra: diagonale fitta (twill) + irregolarità
twill = 0.5 + 0.5 * np.sin((x_metric * 2 + lat) * 900.0 + detail * 3)
fine = value_noise((H, W), 2, 5)
ochre_tex = ochre[None, None] * (0.9 + 0.08 * twill[..., None] + 0.08 * (fine[..., None] - 0.5) + 0.1 * (detail[..., None] - 0.5))
# velluto salvia: niente trama visibile, solo pelo con riflessi irregolari
pile = fbm((H, W), 31, scales=(48, 24, 12, 6, 3))
velvet = sage[None, None] * (0.88 + 0.18 * pile[..., None] + 0.06 * (value_noise((H, W), 1, 9)[..., None] - 0.5))

is_ochre = (gore % 2 == 0)
tex = np.where(is_ochre[..., None], ochre_tex, velvet)

# ---------------------------------------------------------------- 3) decalcomanie proiettate sulla sfera
def project(img, alpha, lon0, lat0, width_rad, mirror=False):
    """incolla img (H,W,3)+alpha sulla sfera centrata in (lon0, lat0), larga width_rad radianti"""
    C = np.array([np.cos(lat0) * np.cos(lon0), np.sin(lat0), np.cos(lat0) * np.sin(lon0)])
    E = np.array([-np.sin(lon0), 0.0, np.cos(lon0)])     # est
    Nn = np.cross(C, E); Nn /= np.linalg.norm(Nn)
    if Nn[1] < 0: Nn = -Nn
    dc = P @ C
    front = dc > 0.2
    x = (P @ E) / np.maximum(dc, 1e-3)
    y = (P @ Nn) / np.maximum(dc, 1e-3)
    if mirror: x = -x
    h, w = img.shape[:2]
    scale = w / width_rad
    px = x * scale + w / 2
    py = h / 2 - y * scale
    inside = front & (px >= 0) & (px < w - 1) & (py >= 0) & (py < h - 1)
    rgb = sample(img, px, py)
    a = sample(alpha[..., None], px, py)[..., 0] * inside
    return rgb, a

def apply(rgb, a):
    global tex
    tex = tex * (1 - a[..., None]) + rgb * a[..., None]

def extract(box, keep_poly=None, thr=0.075):
    """ritaglia dalla foto, separa il ricamo dal fondo ocra e corregge la luce della lampada"""
    x0, y0, x1, y1 = box
    crop = photo[y0:y1, x0:x1].copy()
    # stima del fondo: media pesata escludendo man mano ciò che non è tessuto
    mask = np.ones(crop.shape[:2], np.float32)
    for _ in range(3):
        num = blur(crop * mask[..., None], 14)
        den = blur(mask, 14)[..., None] + 1e-4
        bg = num / den
        diff = np.linalg.norm(crop - bg, axis=-1)
        mask = (diff < thr).astype(np.float32)
    alpha = np.clip((diff - thr) / (thr * 0.8), 0, 1)
    # via i puntini isolati della trama: resta solo ciò che forma macchie compatte
    alpha = np.clip(blur(alpha, 2.0) * 1.8 - 0.35, 0, 1)
    if keep_poly is not None:
        m = Image.new('L', (x1 - x0, y1 - y0), 0)
        ImageDraw.Draw(m).polygon([(px - x0, py - y0) for px, py in keep_poly], fill=255)
        alpha *= blur(np.asarray(m).astype(np.float32) / 255.0, 3)
    # correzione della luce: porta il fondo locale alla luminosità dell'ocra di riferimento
    gain = (photo_ochre.mean() / 1.12) / np.maximum(bg.mean(-1, keepdims=True), 0.05)
    corrected = np.clip(crop * gain * 1.12, 0, 1)
    # sui bordi semitrasparenti il fondo ocra della foto lascia il posto al colore del tessuto scelto
    corrected = np.clip(corrected + (ochre - photo_ochre)[None, None] * (1 - alpha)[..., None], 0, 1)
    return corrected, alpha

# ricamo principale: foglie azzurro-argento, foglioline bronzo, spilla a fiocco di neve, perline
motif, motif_a = extract((190, 315, 590, 735), keep_poly=[
    (330, 318), (420, 318), (440, 420), (590, 470), (585, 560), (440, 560), (430, 735),
    (320, 735), (300, 570), (190, 560), (190, 460), (310, 430)])
# fila di perline con fiocco dorato e spilla
beads, beads_a = extract((445, 640, 650, 770), keep_poly=[(445, 640), (650, 690), (650, 770), (445, 700)], thr=0.09)

# seconda variante: foglie rosa (come lo spicchio che si intravede a destra nella foto)
def to_pink(img, a, mult=(1.18, 0.78, 0.72)):
    lum = img.mean(-1, keepdims=True)
    sat = img.max(-1, keepdims=True) - img.min(-1, keepdims=True)
    # le foglie azzurro-argento sono i pixel chiari e poco saturi
    bluish = np.clip((0.16 - sat) * 10, 0, 1) * np.clip((lum - 0.35) * 6, 0, 1)
    pinked = np.clip(lum * np.array(mult), 0, 1)
    return img * (1 - bluish) + pinked * bluish

motif_rgb = {'A': to_pink(motif, motif_a, PAL['fogliaA']) if 'fogliaA' in PAL else motif,
             'B': to_pink(motif, motif_a, PAL.get('fogliaB', (1.18, 0.78, 0.72)))}
mw = (590 - 190) / 330.0        # larghezza angolare: px della foto / raggio apparente della sfera (~330 px)
bw = (650 - 445) / 330.0

for g in range(N_GORES):
    if g % 2: continue
    c = (g + 0.5) * gw
    variant = 'A' if g == 0 else 'B'
    rgb, a = project(motif_rgb[variant], motif_a, c, 0.22, mw, mirror=(variant == 'B'))
    apply(rgb, a * is_ochre)
    # perline in basso, una per lato
    rgb, a = project(beads, beads_a, c + 0.32, -0.62, bw)
    apply(rgb, a * is_ochre)
    rgb, a = project(beads, beads_a, c - 0.32, -0.62, bw, mirror=True)
    apply(rgb, a * is_ochre)

# rametti dorati applicati sul velluto
sprig = Image.new('RGBA', (128, 160), (0, 0, 0, 0))
dr = ImageDraw.Draw(sprig)
g8 = tuple(int(c * 255) for c in gold)
g_dark = tuple(int(c * 190) for c in gold)
# stelo leggermente curvo
stem = [(64 + 6 * np.sin(t * 2.2), 156 - t * 140) for t in np.linspace(0, 1, 30)]
dr.line(stem, fill=g_dark + (255,), width=5)
def leaf(cx, cy, ang, L, Wd):
    pts = []
    for t in np.linspace(0, np.pi, 14):
        x = L * (1 - np.cos(t)) / 2; y = Wd * np.sin(t) / 2
        pts.append((x, y))
    for t in np.linspace(np.pi, 0, 14):
        x = L * (1 - np.cos(t)) / 2; y = -Wd * np.sin(t) / 2
        pts.append((x, y))
    ca, sa = np.cos(ang), np.sin(ang)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]
for i, t in enumerate(np.linspace(0.12, 0.85, 5)):
    cx, cy = 64 + 6 * np.sin(t * 2.2), 156 - t * 140
    L = 40 - i * 5
    for sgn in (-1, 1):
        ang = -np.pi / 2 + sgn * 0.95
        dr.polygon(leaf(cx, cy, ang, L, L * 0.42), fill=g8 + (255,), outline=g_dark + (255,))
dr.polygon(leaf(64 + 6 * np.sin(2.2), 18, -np.pi / 2, 22, 10), fill=g8 + (255,), outline=g_dark + (255,))
sp = np.asarray(sprig).astype(np.float32) / 255.0
sp_rgb = sp[..., :3] * (0.75 + 0.5 * np.linspace(1, 0, 128)[None, :, None])   # un po' di rilievo
sp_a = sp[..., 3]
for g in range(N_GORES):
    if g % 2 == 0: continue
    c = (g + 0.5) * gw
    for k, la in enumerate(np.linspace(-1.0, 1.0, 9)):
        off = (0.3 if k % 2 else -0.3) * np.cos(la)
        rgb, a = project(sp_rgb, sp_a, c + off / max(np.cos(la), 0.3), la, 0.17)
        apply(rgb, a * (~is_ochre))

# ---------------------------------------------------------------- 4) passamaneria rosa a pallini sulle cuciture
s_along = lat                                   # coordinata lungo la cucitura
dd = d_edge * side                              # coordinata trasversale (segno: lato dello spicchio)
on_ochre_side = is_ochre
# nastro piatto a spina sul lato ocra
ribbon = (d_edge > 0.035) & (d_edge < 0.085) & on_ochre_side
hatch = 0.5 + 0.5 * np.sin((s_along * 260 + d_edge * 260))
ribbon_col = pink[None, None] * (0.78 + 0.28 * hatch[..., None])
tex = np.where(ribbon[..., None], ribbon_col, tex)
# ombra morbida della passamaneria sul tessuto
shadow = np.exp(-((d_edge - 0.04) / 0.02) ** 2) * 0.22 * (d_edge > 0.03)
tex *= (1 - shadow[..., None] * (~ribbon)[..., None])
# pallini (asole arrotolate) in fila sulla cucitura, leggermente sfalsati
period = 0.07
k = np.round(s_along / period)
sc = s_along - k * period
cross = d_edge - 0.012 * np.where(k % 2 == 0, 1, -1) * side * 0 - 0.0
rb = 0.034
r = np.sqrt(sc ** 2 + (d_edge - 0.008) ** 2)
ball = r < rb
nz = np.sqrt(np.clip(1 - (r / rb) ** 2, 0, 1))
light = 0.55 + 0.45 * np.clip((-sc / rb) * 0.4 + nz * 0.8, 0, 1)
loops = 0.85 + 0.15 * np.sin(np.arctan2(sc, d_edge - 0.008) * 9)
ball_col = pink[None, None] * (light * loops)[..., None]
tex = np.where(ball[..., None], ball_col, tex)
# filo dorato che corre tra i pallini
wave = 0.018 * np.sin(s_along / period * np.pi)
thread = np.abs(dd - wave) < 0.0045
tex = np.where((thread & (d_edge < 0.05))[..., None], gold[None, None] * (0.8 + 0.2 * hatch[..., None]), tex)
# poli: dove le cuciture si incontrano, una rosetta di passamaneria
pole = np.abs(lat) > np.radians(80)
pole_light = 0.75 + 0.25 * np.sin(lon * 24) * 0.5 + 0.15 * fbm((H, W), 77)
tex = np.where(pole[..., None], pink[None, None] * pole_light[..., None], tex)

out = Image.fromarray((np.clip(tex, 0, 1) * 255).astype(np.uint8))
out.save(OUT, quality=90)
print('salvata', OUT, out.size)
