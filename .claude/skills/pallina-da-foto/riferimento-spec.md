# Formato di `spec.json`

Tutti gli angoli sono in **gradi**: longitudine `lon` (0 al centro della foto, positiva a destra, ±180 dietro), latitudine `lat` (+90 in alto, dove si appende). Le coordinate **in pixel** (poligoni, campioni, punti delle passamanerie) sono quelle della foto originale, le stesse di `griglia.png`.

```jsonc
{
  "nome": "Gnomo sul ramo",          // nome mostrato nella pagina
  "descrizione": "",                  // facoltativa
  "materiale": "cotone",              // velluto | cotone | raso | damasco: decide la luce nella pagina
  "seme": 1,                          // cambia il seme per un'altra variante delle parti inventate
  "luce": 0.85,                       // quanto togliere il chiaroscuro della foto (0 = niente, 1 = tutto)
  "rilievo_tessuto": 0.5,             // rilievo del dettaglio fine (trama, ricami stampati), per tutte le regioni
  "forza_rilievo": 1.0,               // moltiplica tutto il rilievo della normal map
  "occlusione": 0.9,                  // quanto scurire i solchi (bordi delle passamanerie, tra i riccioli,
                                      //   attorno alle perle): fa leggere il rilievo anche con luce frontale
  "polo": 80,                         // oltre questa latitudine il tessuto si raccoglie verso il polo
  "escludi": [ [[x,y], [x,y], ...] ], // poligoni in pixel: fiocchi, fili, rametti, passamanerie già coperte
  "regioni": [ ... ],
  "passamanerie": [ ... ],
  "applicazioni": [ ... ]
}
```

## Regioni

Si dipingono **nell'ordine**: la seconda copre la prima. Di solito la prima è `{"tipo": "tutto"}`.

```jsonc
{
  "id": "medaglione",                 // nome, serve a passamanerie e applicazioni
  "forma": { ... },                   // vedi sotto
  // da dove viene il colore, una di tre:
  "tinta": "#c42a3c",                 // 1) tinta unita (con "grana" per la trama)
  "campioni": [[x0,y0,x1,y1], ...],   // 2) tessuto inventato a toppe da questi rettangoli puliti della foto
  "foto": true,                       // 3) la foto proiettata. Predefinita se non ci sono né tinta né campioni,
                                      //    oppure se c'è "ripeti". Con "campioni" e senza "ripeti" scrivi
                                      //    "foto": true esplicitamente, altrimenti la foto viene ignorata

  "grana": "velluto",                 // velluto | cotone: trama procedurale sopra il colore
  "tassello": 10,                     // lato delle toppe in gradi (motivi grandi = tasselli grandi)
  "armonizza": 0.7,                   // 0..1, quanto uniformare il tono di fondo (0 per tenere le sfumature della foto)
  "raggio_armonizza": 6,              // gradi; più grande per motivi grandi (predefinito: 0.6 × tassello, almeno 6)
  "appiattisci": 0.05,                // raggio (in frazioni del raggio della sfera) delle variazioni di tono tolte
                                      //   alle toppe. Motivi grandi come il damasco: 0.2-0.3, oppure 0 = toppe come sono
  "solo_campioni": false,             // true: le toppe vengono solo dai campioni, mai dalla parte nota
                                      //   (evita frammenti di figure, abeti, rami nei riempimenti)
  "sfuma": 0,                         // gradi: bordo morbido con le regioni sotto (confine foto/tessuto inventato)
  "visibilita_min": 0.18,             // con "foto": usa la foto solo dove la sfera guarda la camera almeno così
                                      //   (0.3-0.4 per scartare i bordi schiacciati e le zone sotto il fiocco)
  "ripeti": {"volte": 2, "specchia": true, "sfasamento": 0},
                                      // con "foto": la stessa foto ripetuta girando attorno all'asse;
                                      //   "specchia" capovolge le copie dispari (consigliato).
                                      //   Con specchia e 2 volte, il punto a lon L dietro prende la foto a
                                      //   lon 180 − L − sfasamento: per un medaglione centrato su C davanti,
                                      //   sfasamento = −2·C lo rimette centrato su 180 + C
  "rilievo": 0.5,                     // rilievo del dettaglio fine di questa regione
  "ritocco": {"luminosita": 1.05, "saturazione": 1.1}
}
```

Con `foto` attiva, le zone che la foto non copre (il retro, i bordi esclusi) si riempiono comunque a toppe, prese dalla parte nota della stessa regione e dai `campioni`, se ci sono.

### Forme

```jsonc
{"tipo": "tutto"}
{"tipo": "spicchio", "intervalli": [[-60, 60], [120, 240]]}       // lenti da polo a polo tra due longitudini
{"tipo": "spicchi", "quanti": 8, "quali": [0, 2, 4, 6], "sfasamento": 0}   // spicchi uguali, alcuni sì
{"tipo": "ovale", "centro": [lon, lat], "assi": [a, b], "inclinazione": 0,
                  "centri": [[0, 0], [180, 0]]}                  // semiassi in gradi di arco sulla sfera, non di
                                                                 //   longitudine; "centri" = più ovali uguali.
                                                                 //   Con |lat del centro| + b > 85 l'ovale passa oltre
                                                                 //   il polo: per medaglioni da polo a polo usa "spicchio"
{"tipo": "calotta", "da": 55, "verso": "su"}                     // sopra (o sotto, "giu") una latitudine
{"tipo": "fascia", "polo": [lon, lat], "raggio": 90, "larghezza": 30}   // fascia lungo un cerchio (90 = cerchio massimo)
```

## Passamanerie

Si posano sopra le regioni, con un'ombra morbida e un rilievo a cupola.

```jsonc
{
  "curva": { ... },                   // vedi sotto
  "larghezza": 12,                    // in gradi: deve coprire la cucitura e la passamaneria fotografata
  "rilievo": 1.0,

  // A) presa dalla foto (meglio): un tratto ben visibile, il più frontale possibile
  "campione": {
    "punti": [[x,y], [x,y], ...],     // linea centrale della passamaneria nella foto, in pixel, nel verso della lunghezza
    "larghezza_px": 60,               // larghezza del campione in pixel (solo la passamaneria, poco margine)
    "trasparenti": ["#d8344a"],       // colori che diventano trasparenti (trafori, tessuto ai lati)
    "tolleranza": 0.14,               // quanto deve essere vicino un colore per diventare trasparente
    "periodo_px": 40                  // facoltativo: forza il periodo del motivo se quello trovato è sbagliato
  },
  "scala": 1.0,                       // stira il motivo lungo la passamaneria

  // B) procedurale, quando la foto non basta
  "stile": "cordoncino",              // cordoncino (corda ritorta) | gimp (riccioli) | nastro
  "colori": ["#e8c25a", "#9a6f1e"]    // chiaro e scuro
}
```

Una passamaneria presa dalla foto si porta dietro le perle e le paillettes cucite sopra: non aggiungerle anche come `applicazioni` lungo la stessa passamaneria, verrebbero doppie. Se il tratto scelto è vicino al bordo della sfera, entra lo sfondo: scegli punti più verso il centro.

Il campione viene usato per **intero** (chiuso ad anello sfumando la fine nell'inizio), non un solo periodo ripetuto: più è lungo, meno si vede la ripetizione. Scegli un tratto lungo e frontale.

### Curve

```jsonc
{"tipo": "meridiano", "lon": 60, "lat_min": -90, "lat_max": 90}   // da polo a polo, o solo tra due latitudini
{"tipo": "parallelo", "lat": -20}                    // giro orizzontale
{"tipo": "cerchio", "polo": [lon, lat], "raggio": 90}// cerchio qualunque: raggio 90 = cerchio massimo inclinato
                                                     //   (spirali e fasce oblique: es. polo [40, 50])
{"tipo": "bordo", "regione": "medaglione"}           // il contorno di una regione ovale
```

## Applicazioni

Disegnate sopra tutto, con rilievo forte e ombra di contatto. Tipi: `perla`, `perlina`, `cristallo`, `paillette`, `stella`, `fiore`.

```jsonc
{
  "tipo": "perla", "colore": "#f3ece0", "diametro": 3.5,   // diametro in gradi (1 cm su una pallina da 8 cm ≈ 14°)
  "variazione": 0.12,                                       // piccole differenze di colore e misura tra un pezzo e l'altro

  // dove, una o più di queste:
  "punti": [[lon, lat], ...],
  "lungo": 0, "passo": 8, "scarto": [3, -3], "alterna": 1,  // lungo la passamaneria n. 0 (indice nell'elenco),
                                                            //   una ogni "passo" gradi, spostate di "scarto" gradi
                                                            //   ai lati; "alterna": 1 = sfalsate tra i due lati
  "sparse": {"quante": 14, "distanza": 18, "regione": "fondo"}   // a caso, lontane almeno "distanza" gradi
}
```

## Fiocchi (facoltativi)

I fiocchi **non** vanno nelle mappe: sono nastri 3D disegnati dalla pagina (`public/fiocchi.js`), sopra la sfera. `pubblica.py` li copia nell'indice e albero, scheda e laboratorio li costruiscono da lì. Misure in **raggi della pallina** (1 = raggio), angoli in gradi. Più fiocchi uno sopra l'altro: il primo è quello sotto.

```jsonc
"fiocchi": [
  {
    "colore": "#c64a1b",
    "materiale": "raso",          // raso (riflesso stirato lungo il nastro) | organza (velata) | grosgrain (opaco, a coste)
    "opacita": 0.6,               // solo organza
    "righe": ["#7a1f22", "#2f5a3a", "#c9a03a"],   // facoltativo: righe nel senso della lunghezza, dall'alto in basso
    "larghezza": 0.4,             // larghezza del nastro (0.4 = un nastro largo come nell'astratto arancio)
    "anse": 2,                    // 2 = un fiocco semplice, 4 o 6 = anse doppie e triple, più corte sopra
    "lunghezza_anse": 0.9,        // quanto escono di lato
    "altezza_anse": 0.45,         // quanto sono gonfie (profondità dell'ansa)
    "pendenza": 22,               // quanto cadono verso il basso; negativa = anse all'insù
    "apertura_anse": 16,          // quanto si apre il buco dell'ansa visto da davanti
    "code": 1.2,                  // lunghezza delle code, come arco sulla sfera
    "numero_code": 2,
    "apertura_code": 30,          // quanto si divaricano
    "asimmetria": 0.85,           // la seconda coda è un po' più corta
    "posizione": [0, 70],         // [lon, lat] del nodo
    "rotazione": 0,               // gira tutto il fiocco attorno alla verticale
    "seme": 3                     // piccole irregolarità diverse
  }
]
```

Guardando la foto: stima la larghezza del nastro rispetto al raggio della sfera, conta le anse, guarda dove cadono le code. Non serve copiare la piega esatta: conta che colore, materiale, misura e numero di anse siano giusti. Rametti, bacche e pigne non sono nastri e non si fanno.

## Decori (facoltativi)

Bacche, palline, pigne, foglie e rametti d'abete appoggiati sulla sfera, di solito attorno al fiocco. Come i fiocchi sono oggetti 3D (`public/decori.js`), non vanno nelle mappe. Misure in raggi, angoli in gradi.

```jsonc
"decori": [
  { "tipo": "bacca",   "colore": "#cc1220", "posizione": [20, 89], "dimensione": 0.13, "gambo": 0.4, "sopra": 0.12 },
  { "tipo": "pallina", "colore": "#c49a3e", "posizione": [-60, 84], "dimensione": 0.14, "sopra": 0.28 },
  { "tipo": "pigna",   "posizione": [90, 82], "direzione": 70, "alza": 55, "dimensione": 0.38, "punte": "#d4ab57", "sopra": 0.16 },
  { "tipo": "foglia",  "forma": "agrifoglio", "materiale": "glitter", "colore": "#c8962e", "posizione": [-60, 82], "direzione": -70, "alza": 55, "dimensione": 0.5, "sopra": 0.14 },
  { "tipo": "foglia",  "forma": "ovale", "colore": "#b3121e", "bordo": "#d6ad4c", "larghezza": 0.5, "posizione": [-20, 86], "alza": 70, "dimensione": 0.5 },
  { "tipo": "rametto", "posizione": [-120, 84], "direzione": -90, "alza": 28, "lunghezza": 0.77, "colore": "#55806f" }
]
```

- `posizione`: dove il decoro tocca la sfera. `sopra`: quanto è sollevato (serve per farlo spuntare sopra il nodo del fiocco).
- `direzione`: verso dove punta l'asse, in gradi attorno alla verticale (0 = verso chi guarda, 90 = a destra). `alza`: quanto si solleva dal piano tangente (90 = dritto in su).
- foglie: `forma` `agrifoglio` o `ovale`; `materiale` `glitter` (foglia dorata) oppure tessuto, con `bordo` dipinto; `piega` e `curva` per la forma.
- La pagina inquadra da sola l'altezza dei decori. La scatola della confezione arriva a 1,9: un mazzetto più alto ci sbatte contro.

## Esempi

Medaglione stampato davanti e dietro, fianchi in velluto rosso, passamaneria traforata presa dalla foto (lo gnomo):

```json
{
  "nome": "Gnomo", "materiale": "cotone",
  "regioni": [
    {"id": "fondo", "forma": {"tipo": "tutto"}, "tinta": "#c42a3c", "grana": "velluto"},
    {"id": "medaglione", "forma": {"tipo": "spicchio", "intervalli": [[-60, 60], [120, 240]]},
     "ripeti": {"volte": 2, "specchia": true}, "visibilita_min": 0.3}
  ],
  "passamanerie": [
    {"curva": {"tipo": "meridiano", "lon": -60}, "larghezza": 19,
     "campione": {"punti": [[372,520],[345,580],[337,650],[334,740],[340,830]], "larghezza_px": 62,
                  "trasparenti": ["#d8344a"], "tolleranza": 0.2}}
  ]
}
```
(nel file vero le passamanerie sono quattro, a -60, 60, 120 e -120.)

Velluto uniforme inventato su tutta la sfera, nastro preso dalla foto, cordoncino procedurale con perline (avorio e blu):

```json
{
  "nome": "Avorio e blu", "materiale": "velluto",
  "escludi": [[[690,360],[800,360],[830,600],[810,800],[730,965],[630,965],[690,800],[700,600]]],
  "regioni": [
    {"id": "fondo", "forma": {"tipo": "tutto"}, "campioni": [[520,520,680,900]], "tassello": 9, "grana": "velluto"}
  ],
  "passamanerie": [
    {"curva": {"tipo": "meridiano", "lon": 20}, "larghezza": 14,
     "campione": {"punti": [[752,430],[770,560],[768,700],[745,830]], "larghezza_px": 74}},
    {"curva": {"tipo": "meridiano", "lon": -42}, "larghezza": 3.2, "stile": "cordoncino", "colori": ["#e8c25a", "#9a6f1e"]}
  ],
  "applicazioni": [
    {"tipo": "cristallo", "colore": "#c8203c", "diametro": 5, "punti": [[-42, 8]]},
    {"tipo": "perlina", "colore": "#3fb5c9", "diametro": 2.2, "lungo": 1, "passo": 22, "scarto": [3, -3]}
  ]
}
```

Le specifiche complete delle palline già fatte sono in `strumenti/palline-lavoro/<id>/spec.json`: guardale prima di scriverne una simile.
