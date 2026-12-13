---
name: pallina-da-foto
description: Ricostruisce in 3D una pallina di Natale in tessuto (ricamata, con passamanerie, perline, paillettes) partendo da una sua foto. Scontorna la sfera, ne ricava una mappa sferica equirettangolare senza ripetizioni innaturali (inventa il lato che non si vede), dà rilievo a ricami e passamanerie con una normal map e la pubblica nella pagina di visualizzazione public/palline.html. Usala quando l'utente porta la foto di una pallina nuova e chiede di "farla in 3D", "aggiungerla", "costruire la texture", "renderla sferica", o quando chiede di rifare o migliorare una pallina già fatta.
---

# Pallina da foto

Dalla foto di una pallina in tessuto a una sfera 3D credibile: colore, rilievo, luce da cotone o velluto.
Gli script fanno il lavoro pesante; il tuo compito è **guardare** la foto e descriverla in `spec.json`.

Script in `.claude/skills/pallina-da-foto/scripts/` (Python 3 con numpy, scipy, Pillow; lanciali da quella cartella o con il percorso completo, **senza** `python3 -I`, che non trova PIL):

| Script | Passo |
|---|---|
| `scontorna.py <foto> <lavoro>` | trova la sfera, scrive `analisi.json`, `griglia.png`, `ritaglio.png`, `maschera.png` |
| `costruisci.py <lavoro>/spec.json [--veloce]` | dalla specifica alle mappe `colore.jpg` + `rilievo.jpg`, con `anteprima.png` e `confronto.png` |
| `pubblica.py <lavoro> <id>` | copia tutto in `public/assets/palline/<id>/` e aggiorna `indice.json` |

Cartelle: foto originali in `materiali/foto-palline/<id>.jpg`, lavoro in `strumenti/palline-lavoro/<id>/`. Gli `<id>` sono in italiano, minuscoli, con trattini (`velluto-ottanio`).

## Procedimento

### 1. Capire e scontornare

```bash
python3 scontorna.py materiali/foto-palline/<id>.jpg strumenti/palline-lavoro/<id>
```

Apri **`griglia.png`** con Read. Il cerchio giallo deve combaciare col bordo della sfera, non col fiocco.
- Se sbaglia (capita con fiocchi grandi o fili che toccano il bordo), stima tu centro e raggio in pixel e rilancia con `--cerchio CX,CY,R` (rilanciando senza opzioni i valori restano).
- Se la pallina è ripresa un po' dall'alto o storta, regola `--inclinazione` (gradi, >0 = vista dall'alto) e `--rotazione`, finché meridiani e paralleli seguono cuciture e passamanerie.

Poi descrivi a te stesso la pallina, guardando la foto e la griglia:
- **Tessuto/i**: velluto (pelo, riflesso morbido ai bordi), cotone stampato, raso, damasco/jacquard. Tinta unita o fantasia? La fantasia è un motivo ripetuto (damasco, piume, fiorellini) o un'illustrazione unica (gnomo, uccellino, renna)?
- **Struttura**: spicchi (quanti, dove sono le cuciture in longitudine), medaglioni ovali davanti/dietro, fasce, calotte.
- **Passamanerie**: dove corrono (meridiani, paralleli, bordi di ovali, spirali); larghezza in gradi; aspetto (gimp a riccioli, cordoncino ritorto, nastro con specchietti, treccia traforata).
- **Applicazioni**: perle, perline, cristalli, paillettes, stelline, fiorellini; dove e quanto grandi.
- **Da escludere** dalle mappe: fiocchi, nastri, fili per appendere, rametti, bacche e pigne. Sono fuori dalla sfera: coprono pezzi di tessuto, che vanno esclusi con poligoni in `escludi` e verranno reinventati.
- **Fiocchi di nastro**: dopo aver escluso il fiocco dalle mappe, puoi ricostruirlo in 3D con la sezione `fiocchi` della specifica (colore, materiale, larghezza, anse, code). Bacche, pigne, palline, foglie e rametti d'abete si ricostruiscono con la sezione `decori`.

Leggi le coordinate dalla griglia: longitudine 0 al centro, positiva a destra; latitudine +90 in alto. Le linee sono ogni 15°.

### 2. Scrivere `spec.json`

Formato completo, con esempi, in **[riferimento-spec.md](riferimento-spec.md)**: leggilo prima di scrivere la prima specifica.

Regole che contano:
- **Illustrazione unica** (gnomo, uccellino, renne): regione con `foto` attiva, così si usa la foto vera dove si vede. Per il retro usa `ripeti` con `specchia: true` (il retro è la stessa stampa, specchiata: niente doppione identico). Quello che resta scoperto si riempie da solo con toppe prese dai bordi.
- **Tessuto uniforme o motivo ripetuto** (velluto, damasco, piume): regione con `campioni`, rettangoli **puliti** della foto (niente passamanerie, perline, riflessi). Il tessuto viene **inventato a toppe** su tutta la sfera, scegliendo ogni toppa perché si raccordi con quelle vicine: è questo che toglie le ripetizioni regolari. Scegli 2-4 campioni in zone diverse, così le toppe variano. Il tono generale viene uniformato da solo (le luci e le ombre della foto non vanno nella mappa).
- **Tinta unita** (i fianchi rossi dello gnomo): `tinta` più `grana` (`velluto` o `cotone`).
- **Passamanerie**: se la foto ne mostra un tratto ben visibile e frontale, prendile dalla foto (`campione` con i punti della linea centrale in pixel e la larghezza in pixel); i trafori diventano trasparenti con `trasparenti`. Se no, `stile` procedurale (`cordoncino`, `gimp`, `nastro`) con due colori.
  - La passamaneria deve **coprire** la cucitura e la passamaneria fotografata: regola `larghezza` in modo che nell'anteprima non si veda una seconda passamaneria fantasma accanto.
- **Inventa con coerenza**: dove la foto non dice niente (il retro, i fianchi nascosti), completa con lo stesso linguaggio della pallina. Se davanti c'è una passamaneria su un meridiano, mettine una opposta; se ci sono perline sparse, distribuiscine anche dietro; se il medaglione davanti è un'illustrazione, dietro va lo specchio, non un doppione.
- **Niente metallo**: la pagina rende tutto come tessuto (roughness alta, metalness zero, sheen). Anche l'oro delle passamanerie viene letto come filato dorato, opaco. Non cercare riflessi speculari.

### 3. Costruire e guardare

```bash
python3 costruisci.py strumenti/palline-lavoro/<id>/spec.json --veloce   # pochi secondi, per iterare
```

Apri con Read **`confronto.png`** (foto a sinistra, resa a destra, stessa inquadratura) e **`anteprima.png`** (quattro lati e mappa piatta). Controlla:
- la resa frontale assomiglia alla foto (colori, posizione delle passamanerie);
- nessuna passamaneria doppia, nessun pezzo di fiocco o filo finito nel tessuto (aggiungi `escludi`);
- il retro (lati 180°) è credibile e **non** è una copia evidente del davanti;
- nessuna cucitura verticale netta a longitudine ±180° (bordo della mappa);
- nessuna griglia di toppe visibile: se si vede, aumenta `tassello` o scegli campioni più uniformi;
- ai poli le passamanerie convergono in modo ordinato.

Correggi la specifica e rilancia finché va. Di solito servono 2-4 giri. Poi la versione definitiva, senza `--veloce`:

```bash
python3 costruisci.py strumenti/palline-lavoro/<id>/spec.json
```

### 4. Pubblicare

```bash
python3 pubblica.py strumenti/palline-lavoro/<id> <id>
```

Si vede in `public/palline.html` (i fiocchi si accendono e spengono con l'interruttore "Fiocco") (servi `public/` con `python3 -m http.server 8765 --directory public` e apri `http://localhost:8765/palline.html#<id>`). Per controllare la resa reale nel browser, se hai Playwright, fai uno screenshot della vista "Pallina 3D" e della vista "Confronto".

Per usarla sull'albero (`public/index.html`), il prodotto nel `CATALOGO` prende `texture: 'assets/palline/<id>/colore.jpg'`; il rilievo `rilievo.jpg` va passato come `normalMap` (oggi l'albero non lo carica: chiedi prima di toccare la pagina dell'albero).

## Quando chiedere all'utente

- Il nome commerciale e la descrizione della pallina: proponi tu un nome e lascia `descrizione` vuota, a meno che l'utente non li dia.
- Se la foto è troppo storta, sfocata o coperta (più di metà sfera nascosta da fiocchi), dillo e chiedi un'altra foto invece di inventare quasi tutto.

## Limiti noti

- La sfera è una sfera: rigonfiamenti, pieghe del tessuto e il gancio in cima non ci sono.
- Le applicazioni (perle, cristalli, paillettes) sono disegnate, non prese dalla foto: colore e diametro li scegli tu.
- Le paillettes cucite fitte (l'alberello di paillettes) conviene tenerle dalla foto, dentro la regione con `foto` attiva, invece di ridisegnarle una a una.
