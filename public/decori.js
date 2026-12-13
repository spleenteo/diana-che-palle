/* Decori 3D appoggiati sulla pallina, accanto ai fiocchi: bacche, palline, pigne, foglie,
   rametti d'abete. Si descrivono nella specifica della pallina (sezione "decori", skill
   pallina-da-foto) e si costruiscono qui, in coordinate della sfera di raggio 1.

   Ogni decoro ha "posizione" [lon, lat] del punto in cui tocca la sfera, "dimensione" in raggi,
   "direzione" (gradi attorno alla verticale: 0 = verso chi guarda, 90 = a destra) e "alza"
   (gradi sopra il piano tangente) per l'asse principale, "sopra" per staccarlo dalla sfera. */
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const DEG = Math.PI / 180;
const punto = (lon, lat) => new THREE.Vector3(
  Math.sin(lon * DEG) * Math.cos(lat * DEG), Math.sin(lat * DEG), Math.cos(lon * DEG) * Math.cos(lat * DEG));

function rng(seed) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

/* riferimento del decoro: origine sulla sfera, Y = asse principale (direzione + alza),
   Z = il più possibile verso l'esterno della sfera */
function riferimento(d) {
  const n = punto(...(d.posizione ?? [0, 85]));
  const az = (d.direzione ?? 0) * DEG;
  let dir = new THREE.Vector3(Math.sin(az), 0, Math.cos(az));
  dir.addScaledVector(n, -dir.dot(n));
  if (dir.lengthSq() < 1e-6) dir.set(1, 0, 0);
  dir.normalize();
  const alza = (d.alza ?? 20) * DEG;
  const y = dir.multiplyScalar(Math.cos(alza)).addScaledVector(n, Math.sin(alza)).normalize();
  const x = y.clone().cross(n).normalize();
  const z = x.clone().cross(y).normalize();
  const m = new THREE.Matrix4().makeBasis(x, y, z);
  m.setPosition(n.clone().multiplyScalar(1 + (d.sopra ?? 0)));
  return m;
}

/* porta la geometria in coordinate della sfera e spinge fuori i vertici che ci entrerebbero */
function piazza(geo, m, minimo = 1.006) {
  geo.applyMatrix4(m);
  const P = geo.attributes.position;
  const v = new THREE.Vector3();
  for (let i = 0; i < P.count; i++) {
    v.fromBufferAttribute(P, i);
    if (v.length() < minimo) { v.setLength(minimo); P.setXYZ(i, v.x, v.y, v.z); }
  }
  geo.computeVertexNormals();
  return geo;
}

function colora(geo, f) {
  const P = geo.attributes.position, c = [];
  const v = new THREE.Vector3();
  for (let i = 0; i < P.count; i++) { const col = f(v.fromBufferAttribute(P, i)); c.push(col.r, col.g, col.b); }
  geo.setAttribute('color', new THREE.Float32BufferAttribute(c, 3));
  return geo;
}

/* granelli di glitter: normal map di puntini orientati a caso, ognuno accende un riflesso suo */
let glitterTex;
function glitter() {
  if (glitterTex) return glitterTex;
  const S = 256, c = document.createElement('canvas'); c.width = c.height = S;
  const g = c.getContext('2d');
  g.fillStyle = 'rgb(128,128,255)'; g.fillRect(0, 0, S, S);
  const r = rng(91);
  for (let i = 0; i < 2600; i++) {
    const a = r() * Math.PI * 2, t = r() * 0.8;
    g.fillStyle = `rgb(${128 + Math.cos(a) * t * 127 | 0},${128 + Math.sin(a) * t * 127 | 0},${255 * Math.sqrt(1 - t * t) | 0})`;
    g.fillRect(r() * S | 0, r() * S | 0, 2, 2);
  }
  glitterTex = new THREE.CanvasTexture(c);
  glitterTex.colorSpace = THREE.NoColorSpace;
  glitterTex.wrapS = glitterTex.wrapT = THREE.RepeatWrapping;
  return glitterTex;
}

/* ---- bacca: sferetta laccata, lucida ma non metallica, col puntino scuro del fiore ---- */
function bacca(d, amb) {
  const s = d.dimensione ?? 0.08;
  const g = new THREE.Group();
  const mat = new THREE.MeshPhysicalMaterial({ color: d.colore ?? '#c8101e', roughness: 0.28, metalness: 0,
    clearcoat: 1, clearcoatRoughness: 0.06, envMap: amb, envMapIntensity: 0.7 });
  const m = riferimento({ alza: 90, ...d });
  const centro = new THREE.Vector3(0, 0, 0).applyMatrix4(m);
  const alto = new THREE.Vector3(0, 1, 0).transformDirection(m);
  // gambo: filo verde scuro dalla sfera alla bacca
  const lungo = d.gambo ?? s * 1.6;
  const curva = new THREE.QuadraticBezierCurve3(centro.clone().addScaledVector(alto, -0.01),
    centro.clone().addScaledVector(alto, lungo * 0.5).add(new THREE.Vector3(0.01, 0, 0.01)), centro.clone().addScaledVector(alto, lungo));
  g.add(new THREE.Mesh(new THREE.TubeGeometry(curva, 8, s * 0.09, 5), new THREE.MeshStandardMaterial({ color: 0x3b3a1e, roughness: 0.8 })));
  const b = new THREE.Mesh(new THREE.SphereGeometry(s, 32, 20), mat);
  b.position.copy(centro).addScaledVector(alto, lungo + s * 0.9);
  g.add(b);
  const punta = new THREE.Mesh(new THREE.SphereGeometry(s * 0.12, 8, 6), new THREE.MeshStandardMaterial({ color: 0x2a0c08, roughness: 0.9 }));
  punta.position.copy(b.position).addScaledVector(alto, s * 0.97);
  g.add(punta);
  return g;
}

/* ---- pallina dorata: oro satinato, riflesso largo e morbido ---- */
function pallina(d, amb) {
  const s = d.dimensione ?? 0.1;
  const mat = new THREE.MeshPhysicalMaterial({ color: d.colore ?? '#c9a046', metalness: 0.55, roughness: 0.42,
    envMap: amb, envMapIntensity: 0.8 });
  const m = riferimento({ alza: 90, ...d });
  const b = new THREE.Mesh(new THREE.SphereGeometry(s, 32, 20), mat);
  b.position.set(0, 0, s * 0.95).applyMatrix4(m);
  return b;
}

/* ---- pigna: squame su una spirale a passo aureo, legno scuro dentro e punte dorate ---- */
function pigna(d) {
  const h = d.dimensione ?? 0.22;
  const r = rng(d.seme ?? 3);
  const legno = new THREE.Color(d.colore ?? '#5a3b22'), oro = new THREE.Color(d.punte ?? '#d4ab57');
  const pezzi = [];
  const N = 64;
  for (let i = 0; i < N; i++) {
    const t = i / (N - 1);                                // 0 = attacco, 1 = punta
    const raggio = h * 0.36 * Math.pow(Math.sin(Math.PI * (0.18 + 0.78 * t)), 0.8) + h * 0.03;
    const ang = i * 137.508 * DEG;
    // la squama arriva fino al profilo della pigna: lunga a metà, corta all'attacco e in punta
    const lung = Math.max(h * 0.07, raggio * 1.05), larg = lung * 0.85, spess = h * 0.045;
    const sq = new THREE.SphereGeometry(1, 10, 6);
    sq.scale(larg, spess, lung);
    sq.translate(0, 0, lung * 0.85);                       // la squama parte dall'asse e va fuori
    colora(sq, (v) => legno.clone().lerp(oro, THREE.MathUtils.smoothstep(v.z / (lung * 1.85), 0.55, 0.9) * (0.75 + r() * 0.25)).multiplyScalar(v.y < 0 ? 0.7 : 1));
    const apri = (12 + 30 * t + (r() - 0.5) * 10) * DEG;   // squame aperte, quasi orizzontali in basso
    sq.applyMatrix4(new THREE.Matrix4().makeRotationX(-apri));
    sq.applyMatrix4(new THREE.Matrix4().makeRotationY(ang));
    sq.translate(Math.sin(ang) * h * 0.04, t * h, Math.cos(ang) * h * 0.04);
    pezzi.push(sq);
  }
  const anima = new THREE.CylinderGeometry(h * 0.05, h * 0.09, h, 8); anima.translate(0, h / 2, 0);
  colora(anima, () => legno.clone().multiplyScalar(0.6));
  const geo = mergeGeometries(pezzi.map((p) => p.toNonIndexed()).concat(anima.toNonIndexed()));
  const m = riferimento({ alza: 30, ...d });
  piazza(geo, new THREE.Matrix4().multiplyMatrices(m, new THREE.Matrix4().makeTranslation(0, 0, h * 0.3)));
  return new THREE.Mesh(geo, new THREE.MeshPhysicalMaterial({ vertexColors: true, roughness: 0.62, metalness: 0.12,
    normalMap: glitter(), normalScale: new THREE.Vector2(0.25, 0.25) }));
}

/* ---- foglia: agrifoglio (a punte) o ovale, piegata sulla nervatura e incurvata ---- */
function forma(tipo, L, W) {
  const s = new THREE.Shape();
  s.moveTo(0, 0);
  if (tipo === 'agrifoglio') {
    const punte = 3;
    const lato = (seg) => {
      for (let k = 1; k <= punte * 2; k++) {
        const t = k / (punte * 2 + 1);
        const w = W * 0.5 * Math.sin(Math.PI * t) * (k % 2 ? 1.18 : 0.78);
        s.lineTo(seg * w, t * L);
      }
    };
    lato(1); s.lineTo(0, L);
    for (let k = punte * 2; k >= 1; k--) {
      const t = k / (punte * 2 + 1);
      const w = W * 0.5 * Math.sin(Math.PI * t) * (k % 2 ? 1.18 : 0.78);
      s.lineTo(-w, t * L);
    }
  } else {
    s.bezierCurveTo(W * 0.6, L * 0.25, W * 0.5, L * 0.75, 0, L);
    s.bezierCurveTo(-W * 0.5, L * 0.75, -W * 0.6, L * 0.25, 0, 0);
  }
  return s;
}
function foglia(d, amb) {
  const L = d.dimensione ?? 0.3, W = L * (d.larghezza ?? 0.55);
  const geo = new THREE.ShapeGeometry(forma(d.forma ?? 'agrifoglio', L, W), 10);
  // suddividi per poterla piegare: ShapeGeometry ha pochi triangoli interni
  const fine = new THREE.PlaneGeometry(W * 1.3, L, 10, 24); fine.translate(0, L / 2, 0);
  const contorno = forma(d.forma ?? 'agrifoglio', L, W).getPoints(40).map((p) => new THREE.Vector2(p.x, p.y));
  const dentro = (x, y) => {
    let c = false;
    for (let i = 0, j = contorno.length - 1; i < contorno.length; j = i++) {
      const a = contorno[i], b = contorno[j];
      if ((a.y > y) !== (b.y > y) && x < ((b.x - a.x) * (y - a.y)) / (b.y - a.y) + a.x) c = !c;
    }
    return c;
  };
  // la forma è il contorno, il piano fine dà la piega: si tiene il piano ritagliato col contorno
  // (i triangoli con il baricentro fuori dalla foglia vengono scartati) più il bordo frastagliato
  const P = fine.attributes.position, I = fine.index.array, tieni = [];
  for (let k = 0; k < I.length; k += 3) {
    let cx = 0, cy = 0;
    for (let q = 0; q < 3; q++) { cx += P.getX(I[k + q]) / 3; cy += P.getY(I[k + q]) / 3; }
    if (dentro(cx, cy)) tieni.push(I[k], I[k + 1], I[k + 2]);
  }
  fine.setIndex(tieni);
  const tutto = mergeGeometries([fine.toNonIndexed(), geo.toNonIndexed()]);
  // UV dal rettangolo della foglia, piega a V sulla nervatura e curva all'indietro verso la punta
  const Q = tutto.attributes.position, uv = [];
  const piega = d.piega ?? 0.35, curva = d.curva ?? 0.9;
  for (let i = 0; i < Q.count; i++) {
    const x = Q.getX(i), y = Q.getY(i);
    uv.push(x / (W * 1.3) + 0.5, y / L);
    Q.setZ(i, Math.abs(x) * piega - curva * (y / L) * (y / L) * L * 0.3);
  }
  tutto.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  const m = riferimento({ alza: 25, ...d });
  piazza(tutto, new THREE.Matrix4().multiplyMatrices(m, new THREE.Matrix4().makeTranslation(0, 0, 0.012)));
  const colore = new THREE.Color(d.colore ?? '#c8962e');
  let mat;
  if (d.materiale === 'glitter') {
    mat = new THREE.MeshPhysicalMaterial({ color: colore, metalness: 0.45, roughness: 0.38, normalMap: glitter(),
      normalScale: new THREE.Vector2(0.9, 0.9), side: THREE.DoubleSide, envMap: amb, envMapIntensity: 0.9 });
  } else {
    // foglia di tessuto (velluto o raso) con il bordo dipinto d'oro
    const c = document.createElement('canvas'); c.width = c.height = 128;
    const g = c.getContext('2d');
    g.fillStyle = colore.getStyle(); g.fillRect(0, 0, 128, 128);
    if (d.bordo) {
      const img = g.getImageData(0, 0, 128, 128);
      const bordo = new THREE.Color(d.bordo);
      for (let y = 0; y < 128; y++) for (let x = 0; x < 128; x++) {
        // distanza dal contorno (in pixel della texture), approssimata col campionamento
        const px = (x / 128 - 0.5) * W * 1.3, py = (y / 128) * L;
        let vicino = false;
        for (let a = 0; a < 8 && !vicino; a++) {
          const r = 0.03 * L;
          if (!dentro(px + Math.cos(a * Math.PI / 4) * r, py + Math.sin(a * Math.PI / 4) * r)) vicino = true;
        }
        if (vicino) { const k = ((127 - y) * 128 + x) * 4; img.data[k] = bordo.r * 255; img.data[k + 1] = bordo.g * 255; img.data[k + 2] = bordo.b * 255; }
      }
      g.putImageData(img, 0, 0);
    }
    const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
    mat = new THREE.MeshPhysicalMaterial({ map: tex, roughness: 0.75, metalness: 0, sheen: 0.8, sheenRoughness: 0.4,
      sheenColor: colore.clone().lerp(new THREE.Color(0xffffff), 0.3), side: THREE.DoubleSide });
    // le venature lucide in rilievo
    mat.normalMap = glitter(); mat.normalScale = new THREE.Vector2(0.15, 0.15);
  }
  return new THREE.Mesh(tutto, mat);
}

/* ---- rametto d'abete: stelo e aghi corti tutt'intorno, punte spruzzate di neve ---- */
function rametto(d) {
  const L = d.lunghezza ?? 0.45;
  const r = rng(d.seme ?? 5);
  const m = riferimento({ alza: 12, sopra: 0.02, ...d });
  const g = new THREE.Group();
  const curva = new THREE.QuadraticBezierCurve3(new THREE.Vector3(0, 0, 0.01), new THREE.Vector3(L * 0.08, L * 0.5, 0.05), new THREE.Vector3(-L * 0.05, L, 0.02));
  const stelo = new THREE.TubeGeometry(curva, 12, 0.006, 5);
  g.add(new THREE.Mesh(piazza(stelo, m), new THREE.MeshStandardMaterial({ color: 0x4a3524, roughness: 0.9 })));
  const N = Math.round(L * 650);
  const ago = new THREE.CylinderGeometry(0.004, 0.007, 1, 4); ago.translate(0, 0.5, 0);
  const mat = new THREE.MeshStandardMaterial({ roughness: 0.75, metalness: 0 });
  const aghi = new THREE.InstancedMesh(ago, mat, N);
  const verde = new THREE.Color(d.colore ?? '#55806f'), neve = new THREE.Color('#eef3f2');
  const o = new THREE.Object3D(), tmp = new THREE.Matrix4();
  for (let i = 0; i < N; i++) {
    const t = 0.05 + 0.95 * (i / N);
    const base = curva.getPoint(t), tg = curva.getTangent(t);
    const giro = r() * Math.PI * 2;
    // l'ago esce dallo stelo inclinato in avanti, più corto verso la punta
    const fuori = new THREE.Vector3(Math.cos(giro), 0, Math.sin(giro));
    fuori.addScaledVector(tg, -fuori.dot(tg)).normalize();
    const dirA = fuori.multiplyScalar(0.8).addScaledVector(tg, 0.6).normalize();
    o.position.copy(base);
    o.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dirA);
    o.scale.set(1, 0.11 * (1 - 0.35 * t) * (0.8 + r() * 0.4), 1);
    o.updateMatrix();
    aghi.setMatrixAt(i, tmp.multiplyMatrices(m, o.matrix));
    aghi.setColorAt(i, verde.clone().lerp(neve, r() < 0.5 ? 0.65 + r() * 0.35 : r() * 0.2));
  }
  g.add(aghi);
  return g;
}

const COSTRUTTORI = { bacca, pallina, pigna, foglia, rametto };

export function decori(lista, ambiente) {
  const g = new THREE.Group();
  g.name = 'decori';
  for (const d of lista || []) {
    const f = COSTRUTTORI[d.tipo];
    if (!f) continue;
    const o = f(d, ambiente || null);
    o.traverse((x) => { if (x.isMesh) x.castShadow = true; });
    g.add(o);
  }
  return g;
}
