"""Uso: python3 strumenti/texture-pallina-damasco.py public/assets/texture.jpeg public/assets/pallina-damasco.webp

Texture sferica (equirettangolare 2:1, RGBA) della pallina in damasco, come nella foto reale:
quattro spicchi di jacquard oro e azzurro, con la passamaneria dorata a riccioli lungo le cuciture
che si incontrano ai poli.

Il canale alfa marca la passamaneria (0 = passamaneria, 1 = tessuto): la pagina lo usa per non
tingere la passamaneria con il colore del prodotto e per renderla metallica.
"""
import sys
import numpy as np
from PIL import Image

SRC, OUT = sys.argv[1], sys.argv[2]
W, H = 2048, 1024

fabric = np.asarray(Image.open(SRC).convert('RGB')).astype(np.float32) / 255.0   # 1024×1024

def sample(img, x, y):
    h, w = img.shape[:2]
    x = np.mod(x, w); y = np.clip(y, 0, h - 1.001)
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
    x1 = (x0 + 1) % w; y1 = np.minimum(y0 + 1, h - 1)
    fx = (x - x0)[..., None]; fy = (y - y0)[..., None]
    return (img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy) + (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy

u = (np.arange(W) + 0.5) / W
v = (np.arange(H) + 0.5) / H
U, V = np.meshgrid(u, v)
lon = U * 2 * np.pi
lat = np.pi / 2 - V * np.pi

# 1) tessuto: un giro intero del damasco in orizzontale, mezzo in verticale (come prima sull'albero).
#    Le righe 255..767 sono la fascia senza la passamaneria stampata; le colonne della passamaneria
#    stampata (x≈256 e 768) finiscono sotto due delle cuciture, coperte dalla passamaneria vera.
fx = U * 1024
fy = 255 + V * 512
tex = sample(fabric, fx, fy)
# leggera schiaritura: la foto reale è più luminosa del vecchio campione
tex = np.clip(tex * 1.06, 0, 1)

# 2) passamaneria a riccioli: la stessa del campione (colonna x≈257), ritagliata e ripetuta lungo le cuciture
C0, C1, R0, R1 = 225, 289, 300, 740
st_rgb_src = fabric[R0:R1, C0:C1]
SW, SH = st_rgb_src.shape[1], st_rgb_src.shape[0]
xs = np.arange(SW) + C0 - 257
lum = st_rgb_src.mean(-1); sat = st_rgb_src.max(-1) - st_rgb_src.min(-1)
core = np.clip((26 - np.abs(xs)) / 6, 0, 1)[None, :] * np.ones((SH, 1))
looks_trim = np.clip((0.5 - lum) * 8, 0, 1) * np.clip((sat - 0.15) * 10, 0, 1)
st_a_src = np.maximum(np.clip((20 - np.abs(xs)) / 3, 0, 1)[None, :], core * looks_trim)
# chiusura della ripetizione: le ultime 40 righe sfumano nelle prime
F = 40
w = np.linspace(0, 1, F)[:, None, None]
st_rgb_src[-F:] = st_rgb_src[-F:] * (1 - w) + st_rgb_src[:F] * w
st_a_src[-F:] = st_a_src[-F:] * (1 - w[..., 0]) + st_a_src[:F] * w[..., 0]
st = np.concatenate([st_rgb_src, st_a_src[..., None]], -1).astype(np.float32)

HALF = 0.1                            # semi-larghezza angolare della passamaneria (rad)
N = 4
gw = 2 * np.pi / N
dl = np.mod(lon, gw)
sgn = np.where(dl < gw / 2, 1.0, -1.0)
dle = np.minimum(dl, gw - dl)
dist = np.arcsin(np.clip(np.cos(lat) * np.sin(dle), -1, 1)) * sgn   # distanza con segno dalla cucitura
PXR = (SW / 2) / (HALF * 1.28)       # px della striscia per radiante
sx = dist * PXR + SW / 2
sy = np.mod(lat * PXR + np.floor(lon / gw + 0.5) * 97, SH - F)
inside = np.abs(dist) < HALF * 1.3
st_rgb = sample(st[..., :3], sx, sy)
st_a = sample(st[..., 3:4], sx, sy)[..., 0] * inside

# 3) ai poli le cuciture si chiudono in una rosetta: anelli concentrici della stessa passamaneria
PL = np.radians(80)
rad = (np.pi / 2 - np.abs(lat))                 # distanza angolare dal polo
pole = np.abs(lat) > PL
rx = np.mod(rad * PXR * 1.0, SW * 0.62) + SW * 0.19
ry = np.mod(lon * PXR * 0.25, SH - F)
p_rgb = sample(st[..., :3], rx, ry)
p_a = np.ones_like(rad)
fade = np.clip((np.abs(lat) - PL) / np.radians(1.5), 0, 1)
st_rgb = st_rgb * (1 - fade[..., None]) + p_rgb * fade[..., None]
st_a = np.maximum(st_a * (1 - fade), p_a * fade)

# ombra della passamaneria sul tessuto
shadow = np.clip(np.exp(-((np.abs(dist) - HALF) / 0.025) ** 2) * 0.35, 0, 0.35) * (np.abs(dist) > HALF * 0.8)
tex = tex * (1 - shadow[..., None])
tex = tex * (1 - st_a[..., None]) + st_rgb * st_a[..., None]

alpha = 1 - st_a
rgba = np.concatenate([np.clip(tex, 0, 1), alpha[..., None]], -1)
Image.fromarray((rgba * 255).astype(np.uint8)).save(OUT, quality=88, method=6, exact=True)  # exact: tiene i colori anche dove alfa = 0
print('salvata', OUT)
