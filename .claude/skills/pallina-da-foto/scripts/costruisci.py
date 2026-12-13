"""Passi 2-4: dalla specifica della pallina alle mappe sferiche, con rilievo e anteprima.

Uso:
  python3 costruisci.py <cartella-lavoro>/spec.json [--veloce]

Legge spec.json (formato in riferimento-spec.md) e analisi.json, poi scrive nella stessa cartella:
  colore.jpg      mappa colore equirettangolare 2048×1024 (convenzioni di three.js)
  rilievo.jpg     normal map in spazio tangente, stessa geometria
  altezza.png     mappa delle altezze (solo per controllo)
  anteprima.png   la pallina resa da quattro lati, con luce da tessuto, più la mappa piatta
  confronto.png   la foto accanto alla resa frontale: devono assomigliarsi

--veloce lavora a metà risoluzione (per provare la specifica in pochi secondi).
"""
import sys, json, os, argparse, warnings
warnings.filterwarnings('ignore', category=RuntimeWarning)   # numpy+Accelerate su macOS: avvisi spuri di matmul
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
import sfera
from sfera import DEG, campiona, campiona_rip, sfoca, carica, salva, smooth, punto, vista

ap = argparse.ArgumentParser()
ap.add_argument('spec'); ap.add_argument('--veloce', action='store_true')
args = ap.parse_args()
spec = json.load(open(args.spec))
cart = os.path.dirname(os.path.abspath(args.spec))
an = json.load(open(os.path.join(cart, spec.get('analisi', 'analisi.json'))))
W, H = (1024, 512) if args.veloce else (sfera.W, sfera.H)
rng = np.random.default_rng(spec.get('seme', 1))
lon, lat, P = sfera.griglia(W, H)
COSL = np.maximum(np.cos(lat), 1e-3)
PXR = H / np.pi                                    # pixel della mappa per radiante (in verticale)

def col(c):
    c = c.lstrip('#'); return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)]) / 255.0

# ------------------------------------------------------------------ foto: luce, esclusioni
foto = carica(an['foto'])
fh, fw = foto.shape[:2]
maschera_ogg = np.asarray(Image.open(os.path.join(cart, 'maschera.png'))).astype(np.float32) / 255.0 \
    if os.path.exists(os.path.join(cart, 'maschera.png')) else np.ones((fh, fw), np.float32)
escl = Image.new('L', (fw, fh), 0)
for poly in spec.get('escludi', []):
    ImageDraw.Draw(escl).polygon([tuple(p) for p in poly], fill=255)
escl = np.asarray(escl).astype(np.float32) / 255.0
escl = np.maximum(escl, 1 - maschera_ogg)
escl = np.clip(sfoca(escl, 2) * 1.5, 0, 1)

# luce: la luminosità della foto si spiega come a + b·n (n = normale della sfera vista):
# la dividiamo via e resta il colore del tessuto, senza il chiaroscuro della ripresa
yy, xx = np.mgrid[0:fh, 0:fw]
nx = (xx - an['cx']) / an['r']; ny = -(yy - an['cy']) / an['r']
rr2 = nx ** 2 + ny ** 2
disco = (rr2 < 0.92) & (escl < 0.5)
nz = np.sqrt(np.clip(1 - rr2, 0, 1))
L = foto.mean(-1)
A = np.stack([np.ones(disco.sum()), nx[disco], ny[disco], nz[disco]], 1)
y = L[disco]; wgt = np.ones_like(y)
for _ in range(3):
    coef = np.linalg.lstsq(A * wgt[:, None], y * wgt, rcond=None)[0]
    res = y - A @ coef
    wgt = 1 / np.maximum(1, np.abs(res) / (np.median(np.abs(res)) * 2 + 1e-4))
illum = coef[0] + coef[1] * nx + coef[2] * ny + coef[3] * nz
forza_luce = spec.get('luce', 0.85)
fattore = np.clip(np.percentile(illum[disco], 85) / np.maximum(illum, 0.05), 0.55, 2.2) ** forza_luce
foto_c = np.clip(foto * fattore[..., None], 0, 1)
# la stessa foto senza le variazioni ampie di tono: da qui si prendono le toppe per inventare tessuto,
# così le toppe non portano con sé luci e ombre della ripresa
_low = sfoca(foto_c, an['r'] * 0.05)
foto_piatta = np.clip(foto_c - _low + foto_c[disco].mean(0), 0, 1)

def da_foto(Pv, zmin=0.18):
    """colore e peso di visibilità della foto per i punti Pv (array ...×3)"""
    px, py, z = vista(Pv, an)
    w = smooth(zmin, zmin + 0.24, z) * (1 - campiona(escl, px, py))
    w *= (np.hypot(px - an['cx'], py - an['cy']) < an['r'] * 0.985)
    return campiona(foto_c, px, py), w

def ruota_y(Pv, gradi, specchia=False):
    a = gradi * DEG
    x, y_, z = Pv[..., 0], Pv[..., 1], Pv[..., 2]
    if specchia:
        x = -x
    return np.stack([x * np.cos(a) - z * np.sin(a), y_, x * np.sin(a) + z * np.cos(a)], -1)

# ------------------------------------------------------------------ forme sulla sfera
def base_locale(c):
    c = c / np.linalg.norm(c)
    E = np.cross([0, 1, 0], c); E = E / np.linalg.norm(E) if np.linalg.norm(E) > 1e-6 else np.array([1, 0, 0])
    N = np.cross(c, E)
    return c, E, N

def coord_ovale(f):
    """per un ovale: raggio normalizzato q (q<1 dentro), distanza dal bordo d (rad), ascissa s (rad)"""
    c, E, N = base_locale(punto(*f['centro']))
    t = f.get('inclinazione', 0) * DEG
    E, N = E * np.cos(t) + N * np.sin(t), -E * np.sin(t) + N * np.cos(t)
    th = np.arccos(np.clip(P @ c, -1, 1))
    pe, pn = P @ E, P @ N
    beta = np.arctan2(pn, pe)
    xi, eta = th * np.cos(beta), th * np.sin(beta)
    a, b = f['assi'][0] * DEG, f['assi'][1] * DEG
    q = np.sqrt((xi / a) ** 2 + (eta / b) ** 2)
    psi = np.arctan2(eta / b, xi / a)
    r_ell = 1 / np.sqrt((np.cos(psi) / a) ** 2 + (np.sin(psi) / b) ** 2)
    return q, (q - 1) * r_ell, psi * (a + b) / 2

def maschera_forma(f):
    t = f['tipo']
    if t == 'tutto':
        return np.ones((H, W), bool)
    if t == 'ovale':
        m = np.zeros((H, W), bool)
        for cen in f.get('centri', [f['centro']]):
            m |= coord_ovale({**f, 'centro': cen})[0] < 1
        return m
    if t == 'spicchi':
        n = f['quanti']; off = f.get('sfasamento', 0) * DEG
        k = np.floor(((lon - off) % (2 * np.pi)) / (2 * np.pi / n)).astype(int)
        scelti = f.get('quali', list(range(0, n, 2)))
        return np.isin(k, scelti)
    if t == 'spicchio':
        # uno o più intervalli di longitudine [da, a] in gradi: lenti che vanno da polo a polo
        m = np.zeros((H, W), bool)
        for da, a_ in f['intervalli']:
            m |= ((lon / DEG - da) % 360) < ((a_ - da) % 360)
        return m
    if t == 'calotta':
        return lat * (1 / DEG) > f['da'] if f.get('verso', 'su') == 'su' else lat * (1 / DEG) < f['da']
    if t == 'fascia':
        d, _ = coord_curva({**f, 'tipo': 'cerchio'})
        return np.abs(d) < f['larghezza'] * DEG / 2
    raise ValueError(f'forma sconosciuta: {t}')

def coord_curva(c, regioni=None):
    """distanza con segno d e ascissa s (radianti) dalla curva"""
    t = c['tipo']
    if t == 'meridiano':
        dl = (lon - c['lon'] * DEG + np.pi) % (2 * np.pi) - np.pi
        d = np.arcsin(np.clip(np.cos(lat) * np.sin(dl), -1, 1))
        d = np.where(np.cos(dl) > 0, d, 9.0)        # solo il semicerchio da polo a polo
        dentro = (lat >= c.get('lat_min', -90) * DEG) & (lat <= c.get('lat_max', 90) * DEG)
        return np.where(dentro, d, 9.0), lat.copy()
    if t == 'parallelo':
        return lat - c['lat'] * DEG, lon * np.cos(c['lat'] * DEG)
    if t == 'cerchio':
        p, e1, e2 = base_locale(punto(*c['polo']))
        th = np.arccos(np.clip(P @ p, -1, 1))
        rho = c['raggio'] * DEG
        return th - rho, np.arctan2(P @ e2, P @ e1) * np.sin(rho)
    if t == 'bordo':
        f = regioni[c['regione']]['forma']
        best_d = np.full((H, W), 9.0); best_s = np.zeros((H, W))
        for cen in f.get('centri', [f['centro']]):
            _, d, s = coord_ovale({**f, 'centro': cen})
            m = np.abs(d) < np.abs(best_d)
            best_d = np.where(m, d, best_d); best_s = np.where(m, s, best_s)
        return best_d, best_s
    raise ValueError(f'curva sconosciuta: {t}')

# ------------------------------------------------------------------ sintesi del tessuto (patch quilting)
def sintetizza(colore, noto, dove, fonti_foto, tassello, K=14, sorgente=None, solo_campioni=False):
    """riempie colore[dove & ~noto] con tasselli presi dal già noto o da riquadri della foto,
    scegliendo ogni volta quello che si raccorda meglio con ciò che c'è già intorno"""
    hp = max(8, int(round(tassello * DEG * PXR)))
    da_fare = dove & ~noto
    if not da_fare.any():
        return colore
    pieno = noto.copy()
    # serbatoio di centri: zone note e poco deformate della stessa regione
    er = ndimage.binary_erosion(noto & dove, iterations=max(1, hp // 2))
    er &= np.abs(lat) < 62 * DEG
    ys, xs = np.nonzero(er)
    pool = list(zip(lon[ys, xs], lat[ys, xs])) if len(ys) and not (solo_campioni and fonti_foto) else []
    if len(pool) > 4000:
        pool = [pool[i] for i in rng.choice(len(pool), 4000, replace=False)]
    fonti = []
    for (x0, y0, x1, y1) in fonti_foto:
        m = hp / PXR * an['r'] / 2
        if x1 - x0 > 2 * m and y1 - y0 > 2 * m:
            fonti.append((x0 + m, y0 + m, x1 - m, y1 - m))
    # tono medio delle zone campione: le toppe appiattite vengono riportate a questo colore
    if fonti_foto:
        tono = np.mean([foto_c[int(y0):int(y1), int(x0):int(x1)].reshape(-1, 3).mean(0) for (x0, y0, x1, y1) in fonti_foto], 0)
        sposta = tono - foto_c[disco].mean(0)
    else:
        sposta = 0
    if not pool and not fonti:
        raise SystemExit('nessuna sorgente per la sintesi: aggiungi "campioni" alla regione')
    dy = np.linspace(tassello / 2, -tassello / 2, hp) * DEG
    # celle da riempire, dalla più vicina al noto alla più lontana
    celle = []
    passo_r = max(4, int(hp * 0.62))
    for r0 in range(hp // 2, H - hp // 2, passo_r):
        la = lat[r0, 0]
        if abs(la) > 80 * DEG:
            continue
        wp = int(min(hp / max(np.cos(la), 0.2), W / 3))
        for c0 in range(0, W, max(4, int(wp * 0.62))):
            if da_fare[r0, c0] or da_fare[max(0, r0 - hp // 3):r0 + hp // 3, c0].any():
                celle.append((r0, c0, wp))
    dist = ndimage.distance_transform_edt(~noto)
    celle.sort(key=lambda t: dist[t[0], t[1]] + rng.random() * hp * 0.3)
    for r0, c0, wp in celle:
        rows = np.arange(r0 - hp // 2, r0 - hp // 2 + hp)
        cols = np.arange(c0 - wp // 2, c0 - wp // 2 + wp) % W
        win = colore[rows][:, cols]
        fm = pieno[rows][:, cols]
        dx = np.linspace(-tassello / 2, tassello / 2, wp) * DEG
        cand = []
        for _ in range(K):
            if pool and (not fonti or rng.random() < 0.7):
                lo_c, la_c = pool[rng.integers(len(pool))]
                LA = la_c + dy[:, None] + 0 * dx[None]
                LO = lo_c + dx[None] / np.cos(la_c) + 0 * dy[:, None]
                cc = (LO / (2 * np.pi) + 0.25) * W - 0.5
                rr = (np.pi / 2 - LA) / np.pi * H - 0.5
                cand.append(campiona_rip(colore, cc, rr))
            else:
                x0, y0, x1, y1 = fonti[rng.integers(len(fonti))]
                pcx, pcy = x0 + rng.random() * (x1 - x0), y0 + rng.random() * (y1 - y0)
                cand.append(np.clip(campiona(sorgente if sorgente is not None else foto_piatta, pcx + dx[None] * an['r'] + 0 * dy[:, None], pcy - dy[:, None] * an['r'] + 0 * dx[None]) + sposta, 0, 1))
        cand = np.stack(cand)
        if fm.mean() > 0.05:
            err = (((cand - win[None]) ** 2).sum(-1) * fm[None]).sum((1, 2)) / fm.sum()
            scelta = cand[np.argmin(err + rng.random(len(err)) * err.min() * 0.15)]
        else:
            scelta = cand[0]
        # incolla: pieno dove era vuoto, sfumato dove c'era altra sintesi, mai sopra il noto
        fy = np.sin(np.linspace(0, np.pi, hp)) ** 0.5
        fx = np.sin(np.linspace(0, np.pi, wp)) ** 0.5
        a = np.minimum(1, (fy[:, None] * fx[None]) * 1.6)
        a = np.where(fm, a, 1.0)
        a = np.where(noto[rows][:, cols], 0.0, a)
        a *= dove[rows][:, cols]
        blk = win * (1 - a[..., None]) + scelta * a[..., None]
        colore[np.ix_(rows, cols)] = blk
        pieno[np.ix_(rows, cols)] |= a > 0.5
    # buchi residui: il pixel pieno più vicino
    buchi = dove & ~pieno
    if buchi.any():
        _, (iy, ix) = ndimage.distance_transform_edt(~pieno, return_indices=True)
        colore[buchi] = colore[iy[buchi], ix[buchi]]
    return colore

def trama(tipo):
    """grana procedurale per le tinte unite: tela per il cotone, pelo mosso per il velluto"""
    n = rng.normal(size=(H, W)).astype(np.float32)
    if tipo == 'velluto':
        g = sfoca(n, 6) * 9 + sfoca(n, 1.2) * 0.8
        g = 1 + 0.12 * g / (np.abs(g).max() + 1e-6)
    else:
        x = np.arange(W)[None] * (1 / np.maximum(np.cos(lat), 0.15)) ** 0 ; y_ = np.arange(H)[:, None]
        tela = np.sin(x * 2.1) * np.sin(y_ * 2.1)
        g = 1 + 0.035 * tela + 0.05 * sfoca(n, 0.8) + 0.04 * sfoca(n, 8) * 6
    return np.clip(g, 0.8, 1.2)

# ------------------------------------------------------------------ regioni
regioni = {r['id']: r for r in spec.get('regioni', [{'id': 'fondo', 'forma': {'tipo': 'tutto'}}])}
colore = np.zeros((H, W, 3), np.float32)
altezza = np.zeros((H, W), np.float32)
rilievo_tessuto = np.zeros((H, W), np.float32)
for reg in regioni.values():
    m = maschera_forma(reg['forma'])
    sf_px = reg.get('sfuma', 0) * DEG * PXR
    mm = ndimage.binary_dilation(m, iterations=3 + int(np.ceil(sf_px * 2)))
    rc = np.zeros((H, W, 3), np.float32)
    noto = np.zeros((H, W), bool)
    if reg.get('tinta'):
        rc[:] = col(reg['tinta'])
    if reg.get('foto', (not reg.get('campioni')) or ('ripeti' in reg)) and not reg.get('tinta'):
        best_w = np.zeros((H, W), np.float32)
        rip = reg.get('ripeti', {'volte': 1})
        for k in range(rip.get('volte', 1)):
            Pk = ruota_y(P, -k * 360 / rip['volte'] + rip.get('sfasamento', 0) * (k > 0), rip.get('specchia', False) and k % 2 == 1)
            c_k, w_k = da_foto(Pk, reg.get('visibilita_min', 0.18))
            better = w_k > best_w
            rc[better] = c_k[better]; best_w = np.maximum(best_w, w_k)
        noto = (best_w > 0.5) & mm
    if not reg.get('tinta'):
        ap_r = reg.get('appiattisci', 0.05)
        sorg = foto_piatta if ap_r == 0.05 else (foto_c if ap_r <= 0 else
               np.clip(foto_c - sfoca(foto_c, an['r'] * ap_r) + foto_c[disco].mean(0), 0, 1))
        rc = sintetizza(rc, noto, mm, reg.get('campioni', []), reg.get('tassello', 10),
                        sorgente=sorg, solo_campioni=reg.get('solo_campioni', False))
    else:
        # tinta unita: grana del tessuto presa dai campioni, ricolorata
        if reg.get('campioni'):
            gr = sintetizza(np.zeros((H, W, 3), np.float32), np.zeros((H, W), bool), mm, reg['campioni'], reg.get('tassello', 8))
            g = gr.mean(-1); g = g / max(g[mm].mean(), 1e-3)
            rc = rc * np.clip(g, 0.6, 1.4)[..., None]
        else:
            rc = rc * trama(reg.get('grana', 'cotone'))[..., None]
    # armonizzazione: toppe dalla foto e toppe inventate hanno toni un po' diversi (luce della
    # ripresa); si tiene il loro dettaglio e si uniforma il tono di fondo
    if not reg.get('tinta') and reg.get('armonizza', 0.7) > 0:
        k = reg.get('armonizza', 0.7)
        sg = reg.get('raggio_armonizza', max(6, reg.get('tassello', 10) * 0.6)) * DEG * PXR
        mf = mm.astype(np.float32)
        def gb(a):
            return ndimage.gaussian_filter(a, sg, mode=['nearest', 'wrap'])
        low = np.stack([gb(rc[..., c] * mf) for c in range(3)], -1) / np.maximum(gb(mf), 1e-4)[..., None]
        media = rc[m].mean(0) if m.any() else rc.mean((0, 1))
        rc = np.clip(rc - low * k + media * k, 0, 1)
    if reg.get('grana') and not reg.get('tinta'):
        rc = rc * trama(reg['grana'])[..., None]
    if reg.get('ritocco'):
        rt = reg['ritocco']
        rc = np.clip(rc * rt.get('luminosita', 1.0), 0, 1)
        if 'saturazione' in rt:
            g = rc.mean(-1, keepdims=True); rc = np.clip(g + (rc - g) * rt['saturazione'], 0, 1)
    sel = m
    if sf_px > 0:
        a_ = np.clip(ndimage.gaussian_filter(m.astype(np.float32), sf_px, mode=['nearest', 'wrap']) * 2 - 0.0, 0, 1)
        a_ = np.where(m, np.maximum(a_, 0.5), a_) * mm
        colore[:] = colore * (1 - a_[..., None]) + rc * a_[..., None]
    else:
        colore[sel] = rc[sel]
    rilievo_tessuto[sel] = reg.get('rilievo', spec.get('rilievo_tessuto', 0.5))

# poli: il tessuto si raccoglie, i colori convergono verso una media
polo = spec.get('polo', 80) * DEG
for verso in (1, -1):
    r_bordo = int(round((np.pi / 2 - polo) / np.pi * H)) if verso > 0 else int(round((np.pi / 2 + polo) / np.pi * H)) - 1
    bordo = colore[r_bordo]
    media = bordo.mean(0)
    zona = (lat * verso) > polo
    t = np.clip((np.abs(lat) - polo) / (np.pi / 2 - polo), 0, 1)
    rif = np.broadcast_to(bordo[None], colore.shape)
    mix = rif * (1 - t[..., None] ** 0.8) + media * t[..., None] ** 0.8
    colore = np.where(zona[..., None], mix, colore)

# rilievo del tessuto: il dettaglio fine (trama, ricami, paillettes stampati nella foto) diventa altezza
lum = colore.mean(-1)
dett = lum - sfoca(lum, 3 if not args.veloce else 1.5)
altezza += dett * 4 * rilievo_tessuto

# ------------------------------------------------------------------ passamanerie
def striscia_da_foto(c):
    pts = np.array(c['punti'], np.float64)
    seg = np.diff(pts, axis=0); lun = np.hypot(seg[:, 0], seg[:, 1])
    s_cum = np.r_[0, np.cumsum(lun)]
    s = np.arange(0, s_cum[-1], 1.0)
    x = np.interp(s, s_cum, pts[:, 0]); y_ = np.interp(s, s_cum, pts[:, 1])
    x = ndimage.gaussian_filter1d(x, 6, mode='nearest'); y_ = ndimage.gaussian_filter1d(y_, 6, mode='nearest')
    tx = np.gradient(x); ty = np.gradient(y_); n = np.hypot(tx, ty) + 1e-6
    nx_, ny_ = -ty / n, tx / n
    wpx = c['larghezza_px']
    t = np.linspace(-wpx / 2, wpx / 2, int(wpx))
    X = x[:, None] + nx_[:, None] * t[None]; Y = y_[:, None] + ny_[:, None] * t[None]
    st = campiona(foto_c, X, Y)                      # lunghezza × larghezza
    lumi = st.mean((1, 2)); lumi_s = ndimage.gaussian_filter1d(lumi, max(8, wpx), mode='nearest')
    st = np.clip(st * (lumi.mean() / np.maximum(lumi_s, 0.05))[:, None, None], 0, 1)
    # periodo del motivo: correlazione della striscia con sé stessa spostata
    flat = (st - st.mean(0)).reshape(len(st), -1)
    best, per = -1, int(wpx)
    for lag in range(int(max(6, wpx * 0.3)), len(st) // 2):
        a_, b_ = flat[:-lag].ravel(), flat[lag:].ravel()
        cc = float(a_ @ b_ / (np.linalg.norm(a_) * np.linalg.norm(b_) + 1e-6))
        if cc > best:
            best, per = cc, lag
    per = c.get('periodo_px', per)
    # tassello: il tratto più lungo fatto di periodi interi (più lungo = meno ripetizioni visibili),
    # chiuso sfumando l'inizio nel suo seguito naturale
    F = max(2, per // 2)
    k = max(1, (len(st) - F) // per)
    L_ = per * k
    blocco = st[:L_].copy()
    w_ = np.linspace(0, 1, F)[:, None, None]
    blocco[:F] = st[L_:L_ + F] * (1 - w_) + st[:F] * w_
    print(f'  passamaneria: periodo {per}px (correlazione {best:.2f}), tassello {len(blocco)}px')
    # alfa: bordi morbidi; i colori elencati in "trasparenti" (il tessuto che si vede nei trafori
    # o ai lati del campione) diventano trasparenti
    Wb = blocco.shape[1]
    al = np.ones(blocco.shape[:2], np.float32)
    for hx in c.get('trasparenti', []):
        dd = np.linalg.norm(blocco - col(hx), axis=-1)
        al = np.minimum(al, smooth(c.get('tolleranza', 0.14) * 0.6, c.get('tolleranza', 0.14), dd))
    al = sfoca(al, 0.6)
    bordo = smooth(0, 0.12, np.minimum(np.arange(Wb), Wb - 1 - np.arange(Wb)) / Wb)
    al = np.clip(al, 0, 1) * bordo[None]
    return np.concatenate([blocco, al[..., None]], -1).astype(np.float32)

def striscia_procedurale(c):
    stile = c.get('stile', 'nastro'); cs = [col(x) for x in c.get('colori', ['#c9a35c', '#8a6a2c'])]
    Lp, Wp = 64, 32
    s = np.arange(Lp)[:, None]; t = np.linspace(-1, 1, Wp)[None]
    if stile == 'cordoncino':
        # corda ritorta: fili in diagonale, ognuno tondo, più scuri dove entrano sotto il vicino
        fase = (s / Lp * 6 + t * 1.1) % 1
        f = np.sin(fase * np.pi) ** 0.6 * np.sqrt(np.clip(1 - t ** 2, 0, 1))
    elif stile == 'gimp':
        f = 0.5 + 0.5 * np.cos(np.hypot((s % 16) - 8, (np.abs(t) * 12 - 6)) / 2)
    else:
        f = 0.55 + 0.1 * np.sin(s * 1.7) + 0 * t
    out = cs[0][None, None] * f[..., None] + cs[min(1, len(cs) - 1)][None, None] * (1 - f[..., None])
    bordo = smooth(0.0, 0.25, 1 - np.abs(t))[..., None] * np.ones((Lp, 1, 1))
    return np.concatenate([out, bordo], -1).astype(np.float32)

pas_coord = []
for i, pm in enumerate(spec.get('passamanerie', [])):
    d, s = coord_curva(pm['curva'], regioni)
    half = pm['larghezza'] * DEG / 2
    near = np.abs(d) < half * 1.15
    st = striscia_da_foto(pm['campione']) if 'campione' in pm else striscia_procedurale(pm)
    Ls, Ws = st.shape[:2]
    # la striscia ha la sua scala reale: px della foto per radiante = r
    px_per_rad = an['r'] if 'campione' in pm else Ws / (2 * half)
    u = (d / (2 * half) + 0.5) * (Ws - 1)
    v = s * px_per_rad * pm.get('scala', 1.0)
    rgba = campiona_rip(st, np.clip(u, 0, Ws - 1.001), v)
    rgb = rgba[..., :3]
    prof = np.clip(1 - np.abs(d) / half, 0, 1)
    alfa = rgba[..., 3] * smooth(0.0, 0.04, prof) * near
    # rilievo: un corpo a bordi netti (la passamaneria è spessa e cucita sopra) più il disegno
    # dei suoi fili, ricavato dal dettaglio fine della striscia (riccioli, trecce, maglie)
    sc = 1.0 if not args.veloce else 0.5
    lum_s = rgb.mean(-1)
    dett_pm = lum_s - sfoca(lum_s, 2.5 * sc)
    dett_pm = dett_pm / (dett_pm[near].std() + 1e-3) if near.any() else dett_pm
    corpo = np.sqrt(np.clip(sfoca(alfa, 1.2 * sc), 0, 1))
    h_pm = (corpo * 1.1 + np.clip(dett_pm, -2.5, 2.5) * 0.32 * corpo) * pm.get('rilievo', 1.0)
    # ombra morbida della passamaneria sul tessuto
    ombra = np.clip(sfoca(alfa, 4 if not args.veloce else 2) - alfa, 0, 1) * 0.8 + np.clip(sfoca(alfa, 1.2 * sc) - alfa, 0, 1) * 0.5
    colore *= (1 - ombra)[..., None]
    colore = colore * (1 - alfa[..., None]) + rgb * alfa[..., None]
    altezza = np.where(alfa > 0.01, altezza * (1 - alfa) + h_pm * alfa, altezza)
    pas_coord.append((pm['curva'], half))

# ------------------------------------------------------------------ applicazioni: perle, cristalli, paillettes, stelline
def sprite(tipo, u, v, c):
    """u, v in [-1,1] nel quadrato dell'applicazione -> colore, alfa, altezza"""
    r = np.hypot(u, v)
    if tipo in ('perla', 'perlina'):
        a = smooth(1.0, 0.85, r)
        z = np.sqrt(np.clip(1 - r ** 2, 0, 1))
        rgb = c[None] * (0.82 + 0.25 * z[..., None])
        return rgb, a, z * (1.2 if tipo == 'perla' else 0.9)
    if tipo == 'cristallo':
        a = smooth(1.0, 0.88, r)
        fac = np.floor((np.arctan2(v, u) + np.pi) / (np.pi / 4))
        shade = 0.75 + 0.3 * ((fac % 2) * 0.5 + (1 - r) * 0.5)
        rgb = c[None] * shade[..., None]
        return rgb, a, np.clip(1 - r, 0, 1) * 1.1
    if tipo == 'paillette':
        a = smooth(1.0, 0.9, r) * smooth(0.12, 0.22, r)
        rgb = c[None] * (0.85 + 0.2 * np.cos(r * 9))[..., None]
        return rgb, a, 0.35 + 0.15 * smooth(0.6, 1.0, r)
    if tipo == 'stella':
        ang = np.arctan2(v, u) + np.pi / 2
        rs = 0.45 + 0.55 * np.abs(np.cos(ang * 2.5)) ** 3
        a = smooth(rs, rs * 0.9, r)
        return c[None] * (0.95 + 0 * r[..., None]), a, 0.4 * a
    if tipo == 'fiore':
        ang = np.arctan2(v, u)
        rs = 0.55 + 0.45 * np.abs(np.cos(ang * 2.5))
        a = smooth(rs, rs * 0.88, r)
        rgb = np.where((r < 0.28)[..., None], c[None] * 0.7 + 0.3, c[None] * (0.85 + 0.2 * (1 - r))[..., None])
        return rgb, a, a * (0.6 + 0.4 * (1 - r))
    raise ValueError(tipo)

def posa(tipo, c, centro, rho):
    """disegna un'applicazione di raggio angolare rho centrata nel versore centro"""
    global colore, altezza
    c0, E, N = base_locale(centro)
    la_c = np.arcsin(np.clip(c0[1], -1, 1)); lo_c = np.arctan2(c0[0], c0[2])
    r0 = int((np.pi / 2 - la_c) / np.pi * H)
    dr = int(rho * PXR) + 3
    rows = np.arange(max(0, r0 - dr), min(H, r0 + dr + 1))
    dc = int(min(W / 2, (rho * PXR) / max(np.cos(la_c), 0.05))) + 3
    c_mid = int((lo_c / (2 * np.pi) + 0.25) * W)
    cols = np.arange(c_mid - dc, c_mid + dc + 1) % W
    Pb = P[rows][:, cols]
    u = (Pb @ E) / rho; v = (Pb @ N) / rho
    front = (Pb @ c0) > 0
    rgb, a, h = sprite(tipo, u, v, c)
    a = a * front
    blk = colore[np.ix_(rows, cols)]
    colore[np.ix_(rows, cols)] = blk * (1 - a[..., None]) + rgb * a[..., None]
    hb = altezza[np.ix_(rows, cols)]
    altezza[np.ix_(rows, cols)] = np.where(a > 0.02, np.maximum(hb, hb * (1 - a) + (h * 1.6 + 0.4) * a), hb)
    # piccola ombra di contatto
    ombra = smooth(1.25, 0.9, np.hypot(u - 0.12, v + 0.12)) * (1 - a) * 0.16 * front
    colore[np.ix_(rows, cols)] *= (1 - ombra[..., None])

def punti_lungo(curva, passo, scarto, half):
    out = []
    t = curva['tipo']
    if t == 'meridiano':
        for la in np.arange(-78, 78.01, passo):
            d = scarto * DEG
            out.append(punto(curva['lon'] + np.arcsin(np.clip(np.sin(d) / max(np.cos(la * DEG), 0.2), -1, 1)) / DEG, la))
    elif t == 'parallelo':
        for lo in np.arange(-180, 180, passo / max(np.cos(curva['lat'] * DEG), 0.2)):
            out.append(punto(lo, curva['lat'] + scarto))
    elif t == 'cerchio':
        p, e1, e2 = base_locale(punto(*curva['polo']))
        rho = (curva['raggio'] + scarto) * DEG
        n = int(360 * np.sin(rho) / passo)
        for k in range(max(n, 1)):
            az = 2 * np.pi * k / max(n, 1)
            out.append(np.cos(rho) * p + np.sin(rho) * (np.cos(az) * e1 + np.sin(az) * e2))
    elif t == 'bordo':
        f = regioni[curva['regione']]['forma']
        a, b = f['assi']
        for cen in f.get('centri', [f['centro']]):
            c0, E, N = base_locale(punto(*cen))
            tt = f.get('inclinazione', 0) * DEG
            E, N = E * np.cos(tt) + N * np.sin(tt), -E * np.sin(tt) + N * np.cos(tt)
            per = np.pi * (a + b)
            n = int(per / passo)
            for k in range(n):
                psi = 2 * np.pi * k / n
                rr = 1 / np.sqrt((np.cos(psi) / a) ** 2 + (np.sin(psi) / b) ** 2) + scarto
                th = rr * DEG
                dirv = np.cos(psi) * E + np.sin(psi) * N
                out.append(np.cos(th) * c0 + np.sin(th) * dirv)
    return out

for ap_ in spec.get('applicazioni', []):
    c = col(ap_['colore']); rho = ap_['diametro'] * DEG / 2
    centri = []
    if 'lungo' in ap_:
        curva, half = pas_coord[ap_['lungo']]
        scarti = ap_.get('scarto', 0)
        scarti = scarti if isinstance(scarti, list) else [scarti]
        for j, sc in enumerate(scarti):
            pts = punti_lungo(curva, ap_.get('passo', 8), sc, half)
            sf = ap_.get('alterna', 0)
            centri += pts[(j * sf) % 2::1] if sf == 0 else pts[j % 2::2]
    if 'sparse' in ap_:
        sp = ap_['sparse']
        m = maschera_forma(regioni[sp['regione']]['forma']) if sp.get('regione') else np.ones((H, W), bool)
        dmin = sp.get('distanza', 12) * DEG
        tent = 0
        while len(centri) < sp['quante'] and tent < 20000:
            tent += 1
            v_ = rng.normal(size=3); v_ /= np.linalg.norm(v_)
            la = np.arcsin(v_[1]); lo = np.arctan2(v_[0], v_[2])
            if abs(la) > 72 * DEG:
                continue
            rr_ = int((np.pi / 2 - la) / np.pi * H); cc_ = int((lo / (2 * np.pi) + 0.25) * W) % W
            if not m[min(rr_, H - 1), cc_]:
                continue
            if all(np.arccos(np.clip(v_ @ q, -1, 1)) > dmin for q in centri):
                centri.append(v_)
    for p_ in ap_.get('punti', []):
        centri.append(punto(*p_))
    for q in centri:
        jit = ap_.get('variazione', 0.12)
        cc = np.clip(c * (1 + rng.normal(0, jit * 0.5, 3)), 0, 1)
        posa(ap_['tipo'], cc, q, rho * (1 + rng.normal(0, jit * 0.3)))

# ------------------------------------------------------------------ occlusione nei solchi
# i punti più bassi dei dintorni (il tessuto accanto alla passamaneria, i solchi tra i riccioli,
# la base delle perle) ricevono meno luce: si scuriscono nel colore, così il rilievo si legge
# anche con luce frontale, dove la sola normal map non basta
hh = sfoca(altezza, 0.8 if not args.veloce else 0.5)
sc = 1.0 if not args.veloce else 0.5
cav = (np.clip(sfoca(hh, 2.0 * sc) - hh, 0, None) * 0.7 + np.clip(sfoca(hh, 7.0 * sc) - hh, 0, None) * 0.5)
ao = 1 - np.clip(cav * spec.get('occlusione', 0.9), 0, 0.5)
colore = colore * ao[..., None]

# ------------------------------------------------------------------ normal map
k = 0.0034 * spec.get('forza_rilievo', 1.0) * (H / 1024)
dlon = 2 * np.pi / W; dlat = np.pi / H
dhx = (np.roll(hh, -1, 1) - np.roll(hh, 1, 1)) / (2 * dlon * np.maximum(np.cos(lat), 0.08))
dhy = (np.roll(hh, 1, 0) - np.roll(hh, -1, 0)) / (2 * dlat)
dhy[0] = dhy[-1] = 0
nrm = np.stack([-k * dhx, -k * dhy, np.ones_like(hh)], -1)
nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)

salva(colore, os.path.join(cart, 'colore.jpg'), quality=90)
salva(nrm * 0.5 + 0.5, os.path.join(cart, 'rilievo.jpg'), quality=93)
hv = (hh - hh.min()) / (np.ptp(hh) + 1e-6)
salva(hv, os.path.join(cart, 'altezza.png'))

# ------------------------------------------------------------------ anteprima: quattro lati con luce da tessuto
materiale = spec.get('materiale', 'cotone')
def verso_sfera(v, yaw, e=0.0, roll=0.0):
    """dallo spazio della camera alla sfera: l'inverso di sfera.vista"""
    x, y, z = v[..., 0], v[..., 1], v[..., 2]
    c, s_ = np.cos(roll * DEG), np.sin(roll * DEG)
    x, y = x * c - y * s_, x * s_ + y * c
    c, s_ = np.cos(e * DEG), np.sin(e * DEG)
    y, z = y * c + z * s_, -y * s_ + z * c
    c, s_ = np.cos(yaw * DEG), np.sin(yaw * DEG)
    x, z = x * c + z * s_, -x * s_ + z * c
    return np.stack([x, y, z], -1)

def rendi(yaw, size=420, e=0.0, roll=0.0):
    g = (np.arange(size) + 0.5) / size * 2 - 1
    X, Y = np.meshgrid(g, -g)
    R2 = X ** 2 + Y ** 2; dentro = R2 < 1
    Z = np.sqrt(np.clip(1 - R2, 0, 1))
    Pb = verso_sfera(np.stack([X, Y, Z], -1), yaw, e, roll)
    lo_ = np.arctan2(Pb[..., 0], Pb[..., 2]); la_ = np.arcsin(np.clip(Pb[..., 1], -1, 1))
    cc = (lo_ / (2 * np.pi) + 0.25) * W - 0.5; rr = (np.pi / 2 - la_) / np.pi * H - 0.5
    cl = campiona_rip(colore, cc, rr)
    nt = campiona_rip(nrm, cc, rr)
    T = np.stack([np.cos(lo_), 0 * lo_, -np.sin(lo_)], -1)
    B = np.stack([-np.sin(lo_) * np.sin(la_), np.cos(la_), -np.cos(lo_) * np.sin(la_)], -1)
    n = T * nt[..., :1] + B * nt[..., 1:2] + Pb * nt[..., 2:3]
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-6
    Lv = np.array([-0.35, 0.55, 0.76]); Lv /= np.linalg.norm(Lv)
    Lb = verso_sfera(Lv, yaw, e, roll)
    Vb = verso_sfera(np.array([0.0, 0, 1]), yaw, e, roll)
    ndl = np.clip(n @ Lb, 0, 1)
    sh = 0.32 + 0.78 * ndl
    out = cl * sh[..., None]
    ndv = np.clip(n @ Vb, 0, 1)
    if materiale == 'velluto':
        out += (1 - ndv)[..., None] ** 3 * 0.35 * (cl * 0.6 + 0.4)
    elif materiale == 'raso':
        Hh = Lb + Vb; Hh /= np.linalg.norm(Hh)
        out += np.clip(n @ Hh, 0, 1)[..., None] ** 24 * 0.18
    bg = np.array([0.08, 0.06, 0.05])
    return np.where(dentro[..., None], np.clip(out, 0, 1), bg)

viste = [rendi(y) for y in (0, 90, 180, 270)]
riga = np.concatenate(viste, 1)
mappa = np.asarray(Image.fromarray((np.clip(colore, 0, 1) * 255).astype(np.uint8)).resize((riga.shape[1], riga.shape[1] // 2))).astype(np.float32) / 255
salva(np.concatenate([riga, mappa], 0), os.path.join(cart, 'anteprima.png'))

# confronto con la foto, stessa inquadratura
fr = rendi(an.get('imbardata', 0), 420, an.get('inclinazione', 0), an.get('rotazione', 0))
pad = an['r']
crop = Image.fromarray((foto * 255).astype(np.uint8)).crop((int(an['cx'] - pad), int(an['cy'] - pad), int(an['cx'] + pad), int(an['cy'] + pad))).resize((420, 420))
salva(np.concatenate([np.asarray(crop).astype(np.float32) / 255, fr], 1), os.path.join(cart, 'confronto.png'))
print('fatto:', cart)
