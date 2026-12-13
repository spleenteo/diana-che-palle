"""Passo 1: trova la sfera nella foto e la scontorna.

Uso:
  python3 scontorna.py <foto.jpg> <cartella-lavoro> [--cerchio CX,CY,R] [--inclinazione G]
                       [--rotazione G] [--imbardata G]

Scrive nella cartella di lavoro:
  analisi.json   cerchio della sfera (cx, cy, r in pixel), vista (inclinazione, rotazione,
                 imbardata in gradi) e colore di sfondo stimato
  griglia.png    la foto con meridiani e paralleli ogni 15°: serve per leggere lon/lat di
                 cuciture, passamanerie, medaglioni e applicazioni
  ritaglio.png   la sfera scontornata (fondo trasparente), quadrata
  maschera.png   cosa lo script ha riconosciuto come oggetto (sfera + fiocchi + fili)

Il cerchio si trova da solo (RANSAC sul contorno dell'oggetto: fiocchi e fili sporgono
ma non formano un arco di cerchio). Se sbaglia, passalo a mano con --cerchio.
Senza opzioni di vista, i valori già presenti in analisi.json vengono conservati.
"""
import sys, json, argparse, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from sfera import carica, vista, punto, DEG

ap = argparse.ArgumentParser()
ap.add_argument('foto'); ap.add_argument('out')
ap.add_argument('--cerchio'); ap.add_argument('--inclinazione', type=float)
ap.add_argument('--rotazione', type=float); ap.add_argument('--imbardata', type=float)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
jpath = os.path.join(a.out, 'analisi.json')
prev = json.load(open(jpath)) if os.path.exists(jpath) else {}

img = carica(a.foto)
h, w = img.shape[:2]

# sfondo: anello appena dentro il riquadro colorato (le foto hanno spesso una cornice bianca)
yy, xx = np.mgrid[0:h, 0:w]
bordo = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)) / min(w, h)
anello = (bordo > 0.06) & (bordo < 0.09)
quasi_bianco = img.min(-1) > 0.9
pix = img[anello & ~quasi_bianco]
sfondo = np.median(pix, 0)
dev = np.median(np.abs(pix - sfondo)) + 1e-3
dist = np.linalg.norm(img - sfondo, axis=-1)
soglia = max(0.09, dev * 9)
ogg = (dist > soglia) & (bordo > 0.055)
ogg = ndimage.binary_opening(ogg, iterations=2)
lab, n = ndimage.label(ogg)
if n == 0:
    sys.exit('nessun oggetto trovato: passa --cerchio')
sizes = ndimage.sum(ogg, lab, range(1, n + 1))
ogg = lab == (1 + int(np.argmax(sizes)))
ogg = ndimage.binary_fill_holes(ogg)
Image.fromarray((ogg * 255).astype(np.uint8)).save(os.path.join(a.out, 'maschera.png'))

if a.cerchio:
    cx, cy, r = map(float, a.cerchio.split(','))
elif all(k in prev for k in ('cx', 'cy', 'r')):
    cx, cy, r = prev['cx'], prev['cy'], prev['r']
else:
    contorno = ogg & ~ndimage.binary_erosion(ogg, iterations=1)
    ys, xs = np.nonzero(contorno)
    pts = np.stack([xs, ys], 1).astype(np.float64)
    rng = np.random.default_rng(0)
    best, best_n = None, 0
    ang = rng.random(400) * 2 * np.pi; rad = np.sqrt(rng.random(400)) * 0.97
    disco = np.stack([np.cos(ang) * rad, np.sin(ang) * rad], 1)
    tol = max(2.0, min(w, h) * 0.003)
    for _ in range(4000):
        p = pts[rng.choice(len(pts), 3, replace=False)]
        A = np.c_[2 * p, np.ones(3)]
        b = (p ** 2).sum(1)
        try:
            sol = np.linalg.solve(A, b)
        except np.linalg.LinAlgError:
            continue
        ccx, ccy = sol[0], sol[1]
        rr = np.sqrt(sol[2] + ccx ** 2 + ccy ** 2)
        if not (0.12 * min(w, h) < rr < 0.5 * min(w, h)):
            continue
        d = np.abs(np.hypot(pts[:, 0] - ccx, pts[:, 1] - ccy) - rr)
        # l'arco in basso conta di più: fiocchi, fili e decorazioni stanno quasi sempre in alto
        k = float(((d < tol) * np.where(pts[:, 1] > ccy, 1.0, 0.35)).sum())
        if k > best_n:
            # il disco deve essere pieno: un cerchio che abbraccia fiocco e sfondo non vale
            sx = np.clip((ccx + disco[:, 0] * rr).astype(int), 0, w - 1)
            sy = np.clip((ccy + disco[:, 1] * rr).astype(int), 0, h - 1)
            if ogg[sy, sx].mean() < 0.97:
                continue
            best, best_n = (ccx, ccy, rr), k
    ccx, ccy, rr = best
    # rifinitura ai minimi quadrati sugli inlier
    d = np.abs(np.hypot(pts[:, 0] - ccx, pts[:, 1] - ccy) - rr)
    q = pts[d < tol * 1.5]
    A = np.c_[2 * q, np.ones(len(q))]
    sol = np.linalg.lstsq(A, (q ** 2).sum(1), rcond=None)[0]
    cx, cy = sol[0], sol[1]
    r = float(np.sqrt(sol[2] + cx ** 2 + cy ** 2))
    print(f'cerchio trovato (punteggio {best_n:.0f} su {len(pts)} punti del contorno)')

analisi = {
    'foto': os.path.relpath(a.foto),             # relativo alla radice del progetto, da cui si lanciano gli script
    'cx': round(float(cx), 1), 'cy': round(float(cy), 1), 'r': round(float(r), 1),
    'inclinazione': a.inclinazione if a.inclinazione is not None else prev.get('inclinazione', 0),
    'rotazione': a.rotazione if a.rotazione is not None else prev.get('rotazione', 0),
    'imbardata': a.imbardata if a.imbardata is not None else prev.get('imbardata', 0),
    'sfondo': [round(float(c), 3) for c in sfondo],
}
json.dump(analisi, open(jpath, 'w'), indent=2)
print(json.dumps(analisi))

# griglia di meridiani e paralleli sulla foto
g = Image.fromarray((img * 255).astype(np.uint8)).convert('RGB')
d = ImageDraw.Draw(g, 'RGBA')
try:
    font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', max(11, int(r / 22)))
except OSError:
    font = ImageFont.load_default()
d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 0, 255), width=2)

def linea(pts3, col, wd):
    x, y, z = vista(pts3, analisi)
    seg = []
    for i in range(len(z)):
        if z[i] > 0:
            seg.append((float(x[i]), float(y[i])))
        elif len(seg) > 1:
            d.line(seg, fill=col, width=wd); seg = []
        else:
            seg = []
    if len(seg) > 1:
        d.line(seg, fill=col, width=wd)

t = np.linspace(-90, 90, 181)
for lo in range(-180, 180, 15):
    P = np.stack([punto(lo, la) for la in t])
    linea(P, (255, 60, 60, 230) if lo == 0 else (255, 255, 255, 150), 2 if lo % 45 == 0 else 1)
t = np.linspace(-180, 180, 361)
for la in range(-75, 90, 15):
    P = np.stack([punto(lo, la) for lo in t])
    linea(P, (255, 60, 60, 230) if la == 0 else (120, 220, 255, 150), 2 if la % 45 == 0 else 1)
for lo in range(-75, 90, 15):
    x, y, z = vista(punto(lo, 0)[None], analisi)
    if z[0] > 0.2:
        d.text((x[0] + 3, y[0] + 2), f'{lo}', fill=(255, 255, 255, 255), font=font, stroke_width=2, stroke_fill=(0, 0, 0, 255))
for la in range(-75, 90, 15):
    if la == 0:
        continue
    x, y, z = vista(punto(0, la)[None], analisi)
    if z[0] > 0.2:
        d.text((x[0] + 3, y[0] - 14), f'{la}', fill=(120, 220, 255, 255), font=font, stroke_width=2, stroke_fill=(0, 0, 0, 255))
g.save(os.path.join(a.out, 'griglia.png'))

# ritaglio quadrato con la sola sfera
pad = int(r * 1.04)
x0, y0 = int(cx - pad), int(cy - pad)
crop = Image.fromarray((img * 255).astype(np.uint8)).crop((x0, y0, x0 + 2 * pad, y0 + 2 * pad)).convert('RGBA')
m = Image.new('L', crop.size, 0)
ImageDraw.Draw(m).ellipse([pad - r, pad - r, pad + r, pad + r], fill=255)
crop.putalpha(m)
crop.save(os.path.join(a.out, 'ritaglio.png'))
