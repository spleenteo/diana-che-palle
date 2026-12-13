# Diana, che palle!

Un albero di Natale in 3D per mostrare le palline di stoffa ricamate a mano dell'atelier.
Le palline e le decorazioni pendono dai rami con la loro fisica, l'albero si gira trascinandolo
e le frecce lo fanno scorrere pallina per pallina. Cliccando una pallina si apre la scheda con
tre viste: il modello 3D, la confezione e la foto reale.

Online: https://diana-che-palle.spleenteo.workers.dev

## Com'è fatto

Una sola pagina, `public/index.html`, con [three.js](https://threejs.org) caricato da CDN:
niente build, niente dipendenze da installare.

- `public/assets/`: texture sferiche delle palline, tappeto, foto, musica e campanellino.
- `strumenti/`: gli script Python (Pillow + NumPy) che costruiscono le texture sferiche
  dalle foto delle palline; `strumenti/palette/` contiene i colori delle varianti.
- `materiali/`: foto e immagini originali da cui sono partite le texture, non usate dalla pagina.

## In locale

```sh
python3 -m http.server 8765 --directory public
```

e poi http://localhost:8765.

## Pubblicazione

Il sito è un Worker di sola pagina statica su Cloudflare:

```sh
cf deploy public
```

(serve `cf` 1.1 o successivo; il nome del Worker viene da `package.json`).
