"""Geometria comune: sfera, vista della foto, mappa equirettangolare.

Convenzioni (le stesse di three.js SphereGeometry, così la mappa si usa senza ritocchi):
- mappa 2:1, u = colonna / W, v = riga / H; la riga 0 è il polo nord (alto).
- longitudine `lon` in gradi: 0 = centro della foto (u = 0.25), positiva verso destra di chi guarda.
- latitudine `lat` in gradi: +90 in alto (dove si appende), -90 in basso.
- punto sulla sfera: x = sin(lon)cos(lat) (destra), y = sin(lat) (su), z = cos(lon)cos(lat) (verso la camera).
"""
import numpy as np
from PIL import Image, ImageFilter

W, H = 2048, 1024
DEG = np.pi / 180


def griglia(w=W, h=H):
    """lon, lat (radianti) e punto 3D per ogni pixel della mappa"""
    u = (np.arange(w) + 0.5) / w
    v = (np.arange(h) + 0.5) / h
    U, V = np.meshgrid(u, v)
    lon = (U - 0.25) * 2 * np.pi
    lon = (lon + np.pi) % (2 * np.pi) - np.pi
    lat = np.pi / 2 - V * np.pi
    P = np.stack([np.sin(lon) * np.cos(lat), np.sin(lat), np.cos(lon) * np.cos(lat)], -1)
    return lon, lat, P


def punto(lon_deg, lat_deg):
    lo, la = lon_deg * DEG, lat_deg * DEG
    return np.array([np.sin(lo) * np.cos(la), np.sin(la), np.cos(lo) * np.cos(la)])


def vista(P, analisi):
    """dal punto sulla sfera alle coordinate nella foto; z>0 = visibile"""
    e = analisi.get('inclinazione', 0) * DEG      # >0: la camera guarda un po' dall'alto
    roll = analisi.get('rotazione', 0) * DEG      # >0: la pallina è ruotata in senso orario nella foto
    yaw = analisi.get('imbardata', 0) * DEG       # >0: il centro della foto è a lon = +imbardata
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    # imbardata: gira la sfera attorno all'asse verticale
    x, z = x * np.cos(yaw) - z * np.sin(yaw), x * np.sin(yaw) + z * np.cos(yaw)
    # inclinazione: attorno all'asse orizzontale
    y, z = y * np.cos(e) - z * np.sin(e), y * np.sin(e) + z * np.cos(e)
    # rotazione nel piano della foto
    x, y = x * np.cos(roll) + y * np.sin(roll), -x * np.sin(roll) + y * np.cos(roll)
    cx, cy, r = analisi['cx'], analisi['cy'], analisi['r']
    return cx + r * x, cy - r * y, z


def campiona(img, x, y):
    """bilineare, x e y in pixel; fuori dai bordi prende il bordo"""
    h, w = img.shape[:2]
    x = np.clip(x, 0, w - 1.001); y = np.clip(y, 0, h - 1.001)
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
    fx = (x - x0); fy = (y - y0)
    if img.ndim == 3:
        fx = fx[..., None]; fy = fy[..., None]
    return ((img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx) * (1 - fy)
            + (img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx) * fy)


def campiona_rip(img, x, y):
    """bilineare con ripetizione su entrambi gli assi"""
    h, w = img.shape[:2]
    x = np.mod(x, w); y = np.mod(y, h)
    x0 = np.floor(x).astype(int) % w; y0 = np.floor(y).astype(int) % h
    x1 = (x0 + 1) % w; y1 = (y0 + 1) % h
    fx = x - np.floor(x); fy = y - np.floor(y)
    if img.ndim == 3:
        fx = fx[..., None]; fy = fy[..., None]
    return ((img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy)
            + (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy)


def sfoca(a, r):
    if r <= 0:
        return a
    if a.ndim == 3:
        return np.stack([sfoca(a[..., c], r) for c in range(a.shape[2])], -1)
    from scipy.ndimage import gaussian_filter
    return gaussian_filter(a, r, mode='nearest')


def carica(path):
    return np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0


def salva(a, path, **kw):
    a = np.clip(a, 0, 1)
    Image.fromarray((a * 255 + 0.5).astype(np.uint8)).save(path, **kw)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)
