"""Passo 5: copia una pallina finita nel sito e la registra nella pagina di visualizzazione.

Uso:
  python3 pubblica.py <cartella-lavoro> <id> [--sito public]

Copia in <sito>/assets/palline/<id>/: foto.jpg (la foto originale), ritaglio.png, colore.jpg,
rilievo.jpg, confronto.png; poi aggiunge o aggiorna la voce in <sito>/assets/palline/indice.json
con nome, materiale e descrizione presi da spec.json.
"""
import sys, json, os, shutil, argparse
from PIL import Image, ImageChops

ap = argparse.ArgumentParser()
ap.add_argument('cartella'); ap.add_argument('id'); ap.add_argument('--sito', default='public')
a = ap.parse_args()
spec = json.load(open(os.path.join(a.cartella, 'spec.json')))
an = json.load(open(os.path.join(a.cartella, 'analisi.json')))
dest = os.path.join(a.sito, 'assets', 'palline', a.id)
os.makedirs(dest, exist_ok=True)

foto = Image.open(an['foto']).convert('RGB')
# via la cornice uniforme (bianca o grigia) che alcune foto hanno attorno allo sfondo colorato:
# nella scheda la foto riempie il riquadro e la cornice si vedrebbe come una fascia
bordo = foto.getpixel((1, foto.height // 2))
# si tolgono dai quattro lati le righe e colonne fatte quasi solo del colore della cornice
# (un filo che attraversa la cornice non basta a tenerla)
import numpy as np
cornice = (np.asarray(ImageChops.difference(foto, Image.new('RGB', foto.size, bordo)).convert('L')) <= 18)
righe, colonne = cornice.mean(1) > 0.8, cornice.mean(0) > 0.8
def margini(v):
    a = 0
    while a < len(v) and v[a]: a += 1
    b = len(v)
    while b > a and v[b - 1]: b -= 1
    return a, b
(y0, y1), (x0, x1) = margini(righe), margini(colonne)
if (x1 - x0) * (y1 - y0) > 0.3 * foto.width * foto.height:
    foto = foto.crop((x0, y0, x1, y1))
foto.thumbnail((1200, 1200))
foto.save(os.path.join(dest, 'foto.jpg'), quality=86)            # senza EXIF
for f in ('colore.jpg', 'rilievo.jpg', 'ritaglio.png', 'confronto.png'):
    src = os.path.join(a.cartella, f)
    if not os.path.exists(src):
        sys.exit(f'manca {src}: esegui prima costruisci.py (senza --veloce)')
    if f == 'ritaglio.png':
        im = Image.open(src); im.thumbnail((360, 360)); im.save(os.path.join(dest, f), optimize=True)
    else:
        shutil.copyfile(src, os.path.join(dest, f))

idx_path = os.path.join(a.sito, 'assets', 'palline', 'indice.json')
indice = json.load(open(idx_path)) if os.path.exists(idx_path) else []
voce = {
    'id': a.id,
    'nome': spec.get('nome', a.id),
    'materiale': spec.get('materiale', 'cotone'),
    'descrizione': spec.get('descrizione', ''),
    'cartella': f'assets/palline/{a.id}/',
}
if spec.get('fiocchi'):
    voce['fiocchi'] = spec['fiocchi']                 # disegnati in 3D da public/fiocchi.js
if spec.get('decori'):
    voce['decori'] = spec['decori']                   # bacche, pigne, foglie: public/decori.js
indice = [v for v in indice if v['id'] != a.id] + [voce]
indice.sort(key=lambda v: v['nome'].lower())
json.dump(indice, open(idx_path, 'w'), indent=2, ensure_ascii=False)
print(f'pubblicata {a.id} in {dest} ({len(indice)} palline nell\'indice)')
