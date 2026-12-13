/* Fiocchi di nastro per le palline: geometria e materiali.

   Un fiocco è descritto in spec.json della pallina (chiave "fiocchi", vedi la skill
   pallina-da-foto) e arriva qui così com'è. Le misure sono in raggi della pallina (la pallina
   ha raggio 1), gli angoli in gradi, la posizione con la stessa convenzione delle mappe:
   lon 0 = davanti, positiva a destra; lat +90 = in cima.

   Ogni nastro è una striscia di triangoli lungo una curva (le anse a goccia, le code che si
   appoggiano sulla sfera e finiscono con un taglio obliquo, il nodo che le stringe). Il raso
   ha un riflesso anisotropo, steso lungo il nastro; l'organza è velata; il gros-grain è opaco
   e a coste. Nessun materiale è metallico. */
import * as THREE from 'three';
import { decori } from './decori.js';

const DEG = Math.PI / 180;
const punto = (lon, lat) => new THREE.Vector3(
  Math.sin(lon * DEG) * Math.cos(lat * DEG), Math.sin(lat * DEG), Math.cos(lon * DEG) * Math.cos(lat * DEG));

function rng(seed) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

/* drappeggio: il nastro è una griglia di particelle (n lungo, M di traverso) tenute insieme da
   vincoli di distanza: lunghezza e larghezza (il nastro non si allunga), diagonali (non si
   sforma) e vincoli a salto doppio (rigidità alla piegatura). Le lunghezze a riposo sono quelle
   della forma disegnata; la sfera è un ostacolo con attrito e la gravità tira giù. Dopo un po'
   di passi il nastro si appoggia e si piega sulla sfera invece di attraversarla.
   P: Float32Array xyz, modificato sul posto. */
function drappeggia(P, n, M, { raggio, gravita = 0, fisso = () => false, passi = 90, rigidita = 0.7, iterazioni = 6 }) {
  const N = n * M;
  const inv = new Float32Array(N);
  for (let i = 0; i < n; i++) for (let j = 0; j < M; j++) inv[i * M + j] = fisso(i / (n - 1)) ? 0 : 1;
  const va = [], vb = [], vr = [], vk = [];
  const dist = (a, b) => Math.hypot(P[b * 3] - P[a * 3], P[b * 3 + 1] - P[a * 3 + 1], P[b * 3 + 2] - P[a * 3 + 2]);
  const add = (a, b, k) => { va.push(a); vb.push(b); vr.push(dist(a, b)); vk.push(k); };
  for (let i = 0; i < n; i++) for (let j = 0; j < M; j++) {
    const id = i * M + j;
    if (i + 1 < n) add(id, id + M, 1);
    if (j + 1 < M) add(id, id + 1, 1);
    if (i + 1 < n && j + 1 < M) { add(id, id + M + 1, 0.7); add(id + 1, id + M, 0.7); }
    if (i + 2 < n) add(id, id + 2 * M, rigidita);
    if (j + 2 < M) add(id, id + 2, rigidita * 0.6);
  }
  const collidi = (k) => {
    const x = P[k * 3], y = P[k * 3 + 1], z = P[k * 3 + 2];
    const l = Math.hypot(x, y, z);
    if (l >= raggio) return false;
    const f = raggio / l; P[k * 3] = x * f; P[k * 3 + 1] = y * f; P[k * 3 + 2] = z * f;
    return true;
  };
  // la forma disegnata può già entrare nella sfera: la si spinge fuori (anche i punti fissi,
  // che stanno sul nodo) e i vincoli, con le lunghezze di prima, la fanno ripiegare
  for (let k = 0; k < N; k++) collidi(k);
  const prev = Float32Array.from(P);
  const nv = va.length;
  for (let s = 0; s < passi; s++) {
    for (let k = 0; k < N; k++) {
      if (!inv[k]) continue;
      for (let c = 0; c < 3; c++) {
        const q = k * 3 + c, v = (P[q] - prev[q]) * 0.94;
        prev[q] = P[q]; P[q] += v;
      }
      P[k * 3 + 1] -= gravita;
    }
    for (let it = 0; it < iterazioni; it++) {
      for (let c = 0; c < nv; c++) {
        const a = va[c], b = vb[c], wa = inv[a], wb = inv[b];
        if (wa + wb === 0) continue;
        const dx = P[b * 3] - P[a * 3], dy = P[b * 3 + 1] - P[a * 3 + 1], dz = P[b * 3 + 2] - P[a * 3 + 2];
        const l = Math.hypot(dx, dy, dz);
        if (l < 1e-9) continue;
        const corr = ((l - vr[c]) / l) * vk[c] / (wa + wb);
        P[a * 3] += dx * corr * wa; P[a * 3 + 1] += dy * corr * wa; P[a * 3 + 2] += dz * corr * wa;
        P[b * 3] -= dx * corr * wb; P[b * 3 + 1] -= dy * corr * wb; P[b * 3 + 2] -= dz * corr * wb;
      }
      for (let k = 0; k < N; k++) {
        if (inv[k] && collidi(k) && it === iterazioni - 1) {
          // attrito: dove tocca la sfera il nastro non scivola via
          for (let c = 0; c < 3; c++) prev[k * 3 + c] += (P[k * 3 + c] - prev[k * 3 + c]) * 0.6;
        }
      }
    }
  }
  // garanzia finale: nessun punto dentro la sfera
  for (let k = 0; k < N; k++) collidi(k);
}

/* striscia: centro e direzione della larghezza per ogni punto -> mesh a griglia con UV
   (u lungo, v traverso). Con opz.fisica il nastro viene drappeggiato sulla sfera. */
function striscia(punti, lati, larghezza, opz = {}) {
  const n = punti.length;
  // abbastanza colonne di traverso da poter curvare sulla sfera senza che il piano tra due
  // bordi ci entri dentro
  const M = Math.min(9, Math.max(3, Math.ceil(larghezza / 0.05) + 1));
  const P = new Float32Array(n * M * 3);
  const ombra = opz.ombra || (() => 1);
  const taglio = opz.taglio || 0;                 // taglio obliquo in fondo, in frazioni della larghezza
  const lungo = [0];
  for (let i = 1; i < n; i++) lungo.push(lungo[i - 1] + punti[i].distanceTo(punti[i - 1]));
  const tmp = new THREE.Vector3();
  for (let i = 0; i < n; i++) {
    const w = larghezza * (opz.stringi ? opz.stringi(i / (n - 1)) : 1);
    const tg = i === n - 1 ? punti[i].clone().sub(punti[i - 1]).normalize() : null;
    for (let j = 0; j < M; j++) {
      const f = j / (M - 1) - 0.5;
      tmp.copy(punti[i]).addScaledVector(lati[i], w * f);
      // il bordo sinistro finisce prima: il nastro è tagliato in diagonale
      if (tg && taglio) tmp.addScaledVector(tg, -taglio * larghezza * (0.5 - f));
      tmp.toArray(P, (i * M + j) * 3);
    }
  }
  if (opz.fisica) drappeggia(P, n, M, opz.fisica);
  const uv = [], idx = [], col = [];
  for (let i = 0; i < n; i++) for (let j = 0; j < M; j++) {
    const k = i * M + j;
    uv.push(lungo[i] / larghezza, j / (M - 1));
    const o = ombra(tmp.fromArray(P, k * 3), i / (n - 1));
    col.push(o, o, o);
    if (i < n - 1 && j < M - 1) idx.push(k, k + 1, k + M, k + 1, k + M + 1, k + M);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

/* trama del nastro su canvas: colore, cimosa ai bordi, righe in senso della lunghezza, coste */
const cacheTrame = new Map();
function trama(f) {
  const key = JSON.stringify([f.colore, f.righe, f.materiale, f.bordo]);
  if (cacheTrame.has(key)) return cacheTrame.get(key);
  const W = 64, H = 128;                           // x = lungo il nastro (ripete), y = traverso
  const c = document.createElement('canvas'); c.width = W; c.height = H;
  const g = c.getContext('2d');
  const righe = f.righe && f.righe.length ? f.righe : [f.colore];
  const h = H / righe.length;
  righe.forEach((col, i) => { g.fillStyle = col; g.fillRect(0, Math.round(i * h), W, Math.ceil(h)); });
  // cimosa: un filo più chiaro e uno più scuro lungo i due bordi
  g.fillStyle = f.bordo || 'rgba(255,255,255,0.18)'; g.fillRect(0, 2, W, 3); g.fillRect(0, H - 5, W, 3);
  g.fillStyle = 'rgba(0,0,0,0.18)'; g.fillRect(0, 0, W, 2); g.fillRect(0, H - 2, W, 2);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping; tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.anisotropy = 8;
  const out = { tex };
  cacheTrame.set(key, out);
  return out;
}

/* rilievo della trama come normal map, calcolata da una mappa di altezze.
   x = lungo il nastro (ripete), y = traverso (0 e 1 sono le cimose). Una tessera copre un
   tratto di nastro lungo quanto è largo. */
const cacheRilievi = new Map();
function rilievo(tipo) {
  if (cacheRilievi.has(tipo)) return cacheRilievi.get(tipo);
  const W = 256, H = 256;
  const h = new Float32Array(W * H);
  const r = rng(tipo.length * 977);
  const rumore = new Float32Array(W * H).map(() => r() - 0.5);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const u = x / W, v = y / H;
    let z;
    if (tipo === 'grosgrain') {
      // coste di traverso, fitte e tonde, con il filo di trama che le attraversa
      z = Math.pow(Math.abs(Math.sin(u * Math.PI * 34)), 0.6) * 0.9 + Math.sin(v * Math.PI * 140) * 0.08;
    } else if (tipo === 'organza') {
      // rete aperta di fili sottili: ordito e trama che si incrociano
      const a = Math.pow(Math.abs(Math.cos(u * Math.PI * 70)), 8), b = Math.pow(Math.abs(Math.cos(v * Math.PI * 70)), 8);
      z = Math.max(a, b) * 0.6;
    } else {
      // raso a 5 licci: fili lunghi di ordito sfalsati, quasi lisci
      const riga = Math.floor(v * 90);
      const fase = (u * 18 + (riga * 2 % 5) / 5) % 1;
      z = 0.5 + 0.5 * Math.cos(v * Math.PI * 180) * 0.35 + (fase < 0.12 ? -0.35 : 0);
    }
    // cimose rialzate ai due bordi e un velo di irregolarità
    const bordo = Math.min(v, 1 - v);
    z += 0.9 * Math.exp(-Math.pow((bordo - 0.03) / 0.018, 2));
    z += rumore[y * W + x] * 0.05;
    h[y * W + x] = z;
  }
  const c = document.createElement('canvas'); c.width = W; c.height = H;
  const g = c.getContext('2d');
  const img = g.createImageData(W, H);
  const forza = tipo === 'grosgrain' ? 2.2 : tipo === 'organza' ? 1.4 : 1.1;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const hx = h[y * W + ((x + 1) % W)] - h[y * W + ((x - 1 + W) % W)];
    const hy = h[Math.min(H - 1, y + 1) * W + x] - h[Math.max(0, y - 1) * W + x];
    let nx = -hx * forza, ny = -hy * forza, nz = 1;
    const l = Math.hypot(nx, ny, nz); nx /= l; ny /= l; nz /= l;
    const k = (y * W + x) * 4;
    img.data[k] = (nx * 0.5 + 0.5) * 255; img.data[k + 1] = (ny * 0.5 + 0.5) * 255; img.data[k + 2] = (nz * 0.5 + 0.5) * 255; img.data[k + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.NoColorSpace;
  t.wrapS = THREE.RepeatWrapping; t.wrapT = THREE.ClampToEdgeWrapping;
  t.anisotropy = 8;
  cacheRilievi.set(tipo, t);
  return t;
}

function materiale(f, ambiente) {
  const { tex } = trama(f);
  const colore = new THREE.Color(f.colore);
  const chiaro = colore.clone().lerp(new THREE.Color(0xffffff), 0.3);
  const riflesso = colore.clone().lerp(new THREE.Color(0xffffff), 0.45);
  const base = { map: tex, normalMap: rilievo(f.materiale || 'raso'), side: THREE.DoubleSide, metalness: 0,
    vertexColors: true, envMap: ambiente || null };
  if (f.materiale === 'organza') {
    // velo trasparente che cangia appena di colore con l'angolo (i fili di ordito e trama
    // hanno toni diversi), con un alone chiaro sui bordi in controluce
    return new THREE.MeshPhysicalMaterial({ ...base, roughness: 0.42, transparent: true, opacity: f.opacita ?? 0.55,
      depthWrite: false, normalScale: new THREE.Vector2(0.6, 0.6),
      sheen: 1, sheenRoughness: 0.25, sheenColor: new THREE.Color(0xffffff),
      iridescence: 0.3, iridescenceIOR: 1.35, iridescenceThicknessRange: [180, 420], envMapIntensity: 0.5 });
  }
  if (f.materiale === 'grosgrain') {
    // opaco, la luce si rompe sulle coste
    return new THREE.MeshPhysicalMaterial({ ...base, roughness: 0.82, normalScale: new THREE.Vector2(1.3, 1.3),
      sheen: 0.35, sheenRoughness: 0.55, sheenColor: chiaro, envMapIntensity: 0.25 });
  }
  // raso: riflesso lungo e colorato, stirato lungo i fili (anisotropia in direzione del nastro),
  // pochissimo pelo; dove il nastro si piega il riflesso corre come una lama di luce
  // la parte diffusa del raso è più scura del colore che si percepisce: la luce torna quasi tutta
  // nel riflesso, ed è il contrasto tra piega in ombra e lama di luce che lo fa sembrare raso
  return new THREE.MeshPhysicalMaterial({ ...base, color: new THREE.Color(0.72, 0.72, 0.72), roughness: 0.3, anisotropy: 0.9, anisotropyRotation: 0,
    specularIntensity: 1, specularColor: riflesso, normalScale: new THREE.Vector2(0.45, 0.45),
    sheen: 0.12, sheenRoughness: 0.3, sheenColor: colore, envMapIntensity: 0.45 });
}

/* sposta fuori dalla sfera i punti che ci entrerebbero */
const fuori = (p, r) => (p.length() < r ? p.setLength(r) : p);

function unFiocco(f, indice, ambiente) {
  const R = rng((f.seme ?? 7) + indice * 101);
  const gruppo = new THREE.Group();
  const mat = materiale(f, ambiente);
  const w = f.larghezza ?? 0.3;
  const spess = 1 + (f.stacco ?? 0.02) + indice * 0.012;
  // il nodo e il suo sistema di riferimento: n fuori dalla sfera, e verso destra, d verso il basso
  const K = punto(...(f.posizione ?? [0, 72]));
  const n = K.clone();
  let e = new THREE.Vector3(0, 1, 0).cross(n);
  if (e.lengthSq() < 1e-4) e.set(1, 0, 0);
  e.normalize();
  const rot = (f.rotazione ?? 0) * DEG;
  let d = n.clone().cross(e).normalize();          // tangente verso il basso
  e = e.clone().multiplyScalar(Math.cos(rot)).addScaledVector(d, Math.sin(rot)).normalize();
  d = n.clone().cross(e).normalize();
  // il nastro sta in piedi sul nodo: il suo centro è mezza larghezza sopra la sfera
  const centro = K.clone().multiplyScalar(spess + w * 0.42);

  // anse: riferimento "da vetrina" attorno al nodo: su = verticale, davanti = orizzontale verso
  // il nodo, lato = a destra. Un'ansa è un cilindro schiacciato: il nastro esce di lato (e un po'
  // in giù), passa davanti, gira dietro e torna al nodo. La larghezza del nastro sta quasi in piedi,
  // così da davanti se ne vede la faccia, e il filo dietro sale un poco: si vede il buco dell'ansa.
  const su = new THREE.Vector3(0, 1, 0);
  let davanti = new THREE.Vector3(K.x, 0, K.z);
  if (davanti.lengthSq() < 1e-4) davanti.set(0, 0, 1);
  davanti.normalize().applyAxisAngle(su, rot);
  const latoDir = su.clone().cross(davanti).normalize().negate();     // destra guardando il nodo
  const anse = f.anse ?? 2;
  for (let a = 0; a < anse; a++) {
    const lato = a % 2 === 0 ? 1 : -1;
    const strato = Math.floor(a / 2);
    const L = (f.lunghezza_anse ?? 0.75) * (1 - strato * 0.18) * (0.92 + R() * 0.16);
    const Hh = (f.altezza_anse ?? 0.42) * (1 - strato * 0.12) * (0.9 + R() * 0.2);
    const caduta = ((f.pendenza ?? 22) + strato * 16 + (R() - 0.5) * 10) * DEG;
    const fuoriDir = latoDir.clone().multiplyScalar(lato * Math.cos(caduta)).addScaledVector(su, -Math.sin(caduta))
      .addScaledVector(davanti, -0.12 * strato).normalize();
    const larghDir = latoDir.clone().multiplyScalar(lato * Math.sin(caduta)).addScaledVector(su, Math.cos(caduta)).normalize();
    const prof = davanti.clone();
    const apre = ((f.apertura_anse ?? 16) + (R() - 0.5) * 8) * DEG;
    prof.applyAxisAngle(fuoriDir, -apre * lato); larghDir.applyAxisAngle(fuoriDir, -apre * lato);
    const pts = [], lati = [];
    const N = 48;
    for (let i = 0; i <= N; i++) {
      const t = i / N;
      const u = L * Math.pow(Math.sin(Math.PI * t), 0.7);
      const v = Hh * 0.5 * Math.sin(2 * Math.PI * t) * (1 - 0.2 * t);
      const p = centro.clone().addScaledVector(fuoriDir, u).addScaledVector(prof, v);
      pts.push(fuori(p, spess + 0.01 + w * 0.45));
      // il nastro si torce un poco lungo l'ansa, come quando è annodato davvero
      const tw = Math.sin(Math.PI * t) * (0.18 + R() * 0.06) * lato;
      lati.push(larghDir.clone().applyAxisAngle(fuoriDir, tw));
    }
    // ombra: vicino al nodo il nastro è stretto e chiuso, e il filo dietro sta all'ombra di quello davanti
    const ombra = (p, t) => {
      const vicino = Math.exp(-p.distanceTo(centro) / (w * 0.9));
      const dietro = Math.max(0, -Math.sin(2 * Math.PI * t));
      return 1 - 0.55 * vicino - 0.25 * dietro;
    };
    // le anse sono rigide (il raso ha corpo) e pesano poco: tengono la forma, ma se toccano la
    // sfera ci si appoggiano e si piegano; i due capi sono tenuti fermi dal nodo
    gruppo.add(new THREE.Mesh(striscia(pts, lati, w, { stringi: (t) => 0.5 + 0.5 * Math.pow(Math.sin(Math.PI * t), 0.3), ombra,
      fisica: { raggio: spess, gravita: 0.00006, rigidita: 0.9, fisso: (t) => t < 0.07 || t > 0.93, passi: 80 } }), mat));
  }

  // code: scendono appoggiate sulla sfera, divaricate, con un'onda morbida e il taglio obliquo
  const code = f.code ?? 0.9;
  const numCode = f.numero_code ?? 2;
  for (let c = 0; c < numCode; c++) {
    const lato = c % 2 === 0 ? 1 : -1;
    const lungh = code * (0.85 + R() * 0.3) * (c === 1 ? (f.asimmetria ?? 0.85) : 1);
    const apertura = ((f.apertura_code ?? 28) + (R() - 0.5) * 10) * DEG;
    const dir = d.clone().multiplyScalar(Math.cos(apertura)).addScaledVector(e, lato * Math.sin(apertura)).normalize();
    const asse = K.clone().cross(dir).normalize();         // ruotando K attorno a questo asse si scende lungo la sfera
    const pts = [], lati = [];
    const N = 40;
    for (let i = 0; i <= N; i++) {
      const t = i / N;
      const ang = lungh * t;                              // arco sulla sfera (raggi = radianti)
      const onda = Math.sin(t * Math.PI * 2.2 + c) * 0.05 * t;
      const p = K.clone().applyAxisAngle(asse, -ang).applyAxisAngle(K, onda);
      const r = spess + 0.008 + 0.05 * (1 - t) * (1 - t);
      const q = p.clone().multiplyScalar(r);
      // la coda si stacca dalla sfera quando arriva sotto l'equatore: cade dritta
      if (q.y < (f.stacco_code ?? -0.2)) {
        const prev = pts[pts.length - 1];
        q.copy(prev).add(new THREE.Vector3(0, -lungh / N, 0)).setLength(Math.max(prev.length(), r));
        q.y = prev.y - lungh / N;
      }
      pts.push(q);
      const tang = i > 0 ? q.clone().sub(pts[i - 1]).normalize() : dir.clone();
      lati.push(q.clone().normalize().cross(tang).normalize().applyAxisAngle(tang, Math.sin(t * Math.PI * 1.5) * 0.35 * lato));
    }
    // le code sono morbide e pesano: scivolano giù aderendo alla sfera e, sotto l'equatore, se ne staccano
    gruppo.add(new THREE.Mesh(striscia(pts, lati, w * 0.92, { taglio: 0.7 * lato, ombra: (p, t) => 1 - 0.5 * Math.exp(-t * 6),
      fisica: { raggio: spess, gravita: 0.00025, rigidita: 0.45, fisso: (t) => t < 0.05, passi: 120 } }), mat));
  }

  // nodo: un giro corto di nastro che stringe anse e code, gonfio davanti e schiacciato in
  // profondità, così da davanti si vede la faccia del nastro e non il buco
  {
    const pts = [], lati = [];
    const rr = w * 0.3, N = 32;
    for (let i = 0; i <= N; i++) {
      const a = (i / N) * Math.PI * 2;
      const p = centro.clone().addScaledVector(su, Math.cos(a) * rr * 0.9).addScaledVector(davanti, Math.sin(a) * rr * 0.45 + rr * 0.2);
      pts.push(fuori(p, spess + 0.005));
      lati.push(latoDir.clone());
    }
    gruppo.add(new THREE.Mesh(striscia(pts, lati, w * 0.6, { stringi: (t) => 0.8 + 0.2 * Math.cos(t * Math.PI * 4),
      fisica: { raggio: spess, fisso: () => true, passi: 0 },
      ombra: (p) => 0.75 + 0.25 * Math.max(0, p.clone().sub(centro).dot(davanti) / (w * 0.3)) }), mat));
  }
  gruppo.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.renderOrder = f.materiale === 'organza' ? 2 : 0; } });
  return gruppo;
}

/* tutti i fiocchi di una pallina, nell'ordine (il primo sotto, gli altri sopra) */
export function fiocchi(lista, opz = {}) {
  const g = new THREE.Group();
  g.name = 'fiocchi';
  (lista || []).forEach((f, i) => g.add(unFiocco(f, i, opz.ambiente)));
  // bacche, pigne, foglie e rametti che accompagnano il fiocco
  if (opz.decori) g.add(decori(opz.decori, opz.ambiente));
  return g;
}
