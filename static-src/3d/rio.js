// Encontro das águas do Tapajós e do Amazonas. As ondas do barco e do ponteiro vêm
// da equação da onda, resolvida por diferenças finitas em uma malha de NX x NZ nós.
import * as THREE from 'three';
import { COR, caixa, luzes } from './palco.js';

const NX = 180, NZ = 92, DX = 0.5;
const NOS = NX * NZ;

function barco() {
  const g = new THREE.Group();
  const contorno = new THREE.Shape();
  contorno.moveTo(-1.7, -0.5);
  contorno.lineTo(0.9, -0.55);
  contorno.quadraticCurveTo(1.7, -0.4, 2.35, 0);
  contorno.quadraticCurveTo(1.7, 0.4, 0.9, 0.55);
  contorno.lineTo(-1.7, 0.5);
  contorno.closePath();
  const casco = (altura, cor, y, escala = 1) => {
    const geo = new THREE.ExtrudeGeometry(contorno, { depth: altura, bevelEnabled: false, curveSegments: 8 });
    geo.rotateX(-Math.PI / 2);
    const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: cor, roughness: 0.6 }));
    m.position.y = y;
    m.scale.set(escala, 1, escala);
    m.castShadow = m.receiveShadow = true;
    g.add(m);
  };
  casco(0.3, '#1c5d8c', -0.2, 0.93);
  casco(0.28, '#fbfaf5', 0.1);
  g.add(caixa(1.9, 0.42, 0.72, '#f4efe2', { x: -0.45, y: 0.6 }));
  for (const z of [-0.365, 0.365]) {
    for (let i = 0; i < 5; i++) g.add(caixa(0.2, 0.18, 0.02, '#17494f', { x: -1.15 + i * 0.36, y: 0.63, z, sombra: false }));
  }
  g.add(caixa(2.5, 0.07, 1.02, '#38761d', { x: -0.3, y: 0.85 }));
  for (const x of [-1.4, -0.5, 0.4, 0.8]) {
    for (const z of [-0.42, 0.42]) g.add(caixa(0.05, 0.45, 0.05, '#fbfaf5', { x, y: 1.1, z }));
  }
  g.add(caixa(0.55, 0.36, 0.6, '#fbfaf5', { x: 0.45, y: 1.06 }));
  g.add(caixa(2.5, 0.07, 1.02, '#e9b44c', { x: -0.3, y: 1.36 }));
  g.add(caixa(0.05, 0.6, 0.05, '#17494f', { x: 0.5, y: 1.65 }));
  return g;
}

function margem(z, cor, altura, semente) {
  const forma = new THREE.Shape();
  forma.moveTo(-70, -1);
  for (let x = -70; x <= 70; x += 0.7) {
    const copa = Math.abs(Math.sin(x * 1.7 + semente)) * 0.35 + Math.abs(Math.sin(x * 0.63 + semente * 2)) * 0.5;
    forma.lineTo(x, altura * (0.65 + 0.35 * Math.sin(x * 0.08 + semente)) + copa);
  }
  forma.lineTo(70, -1);
  const m = new THREE.Mesh(new THREE.ShapeGeometry(forma), new THREE.MeshBasicMaterial({ color: cor }));
  m.position.z = z;
  return m;
}

const VERTICE = `
  attribute vec3 onda; uniform float t; varying vec3 vP; varying vec2 vG; varying float vH;
  void main() {
    vec3 p = position;
    float a = p.x * .55 + p.z * .35 + t * 1.1, b = p.x * -.28 + p.z * .8 + t * .8;
    p.y = onda.x + .07 * sin(a) + .06 * sin(b);
    vG = onda.yz + vec2(.0385 * cos(a) - .0168 * cos(b), .0245 * cos(a) + .048 * cos(b));
    vP = p; vH = onda.x;
    gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.);
  }`;

const FRAGMENTO = `
  uniform float t; uniform vec3 tapajos, amazonas, ceu, sol;
  varying vec3 vP; varying vec2 vG; varying float vH;
  float h2(vec2 p) { p = fract(p * vec2(123.34, 345.45)); p += dot(p, p + 34.345); return fract(p.x * p.y); }
  float ru(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
    return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y);
  }
  float fb(vec2 p) { return ru(p) * .55 + ru(p * 2.1 + 7.) * .3 + ru(p * 4.3 + 3.) * .15; }
  void main() {
    vec2 q = vP.xz;
    float recuo = cameraPosition.z - vP.z, longe = smoothstep(4., 46., recuo);
    vec2 w = vec2(fb(q * .22 + vec2(0., t * .10)), fb(q * .22 + vec2(5.2, t * .08)));
    float linha = q.x * .8 - q.y * .22 - 1.5 + 2.2 * sin(q.y * .17 + t * .06)
      + (fb(q * .42 + w * 2.6 + vec2(0., t * .12)) - .5) * 7.;
    vec3 cor = mix(tapajos * (.82 + .4 * w.x), amazonas * (.86 + .32 * w.y), smoothstep(-.7, .7, linha));
    float espuma = (1. - smoothstep(0., .5, abs(linha))) * smoothstep(.45, .75, fb(q * 2.6 + t * .15));
    float e = .16 * (1. - longe);
    vec2 g = vG + e * (vec2(ru(q * 3.1 + t * .7), ru(q * 3.1 + 9. - t * .6)) - .5);
    vec3 n = normalize(vec3(-g.x, 1., -g.y)), v = normalize(cameraPosition - vP);
    float fres = .04 + .96 * pow(1. - max(dot(n, v), 0.), 5.);
    cor *= .78 + .42 * max(dot(n, normalize(vec3(-.5, .8, .4))), 0.);
    cor = mix(cor, ceu, clamp(fres * .6, 0., .65));
    cor += vec3(1., .93, .78) * pow(max(dot(reflect(-v, n), sol), 0.), 90.) * .55;
    cor = mix(cor, vec3(1.), espuma * .35 + clamp(vH * .6, 0., .22));
    vec2 m = abs(fract(q - .5) - .5) / fwidth(q);
    float malha = (1. - min(min(m.x, m.y), 1.)) * (1. - smoothstep(6., 30., recuo));
    cor = mix(cor, vec3(1.), malha * (.16 + clamp(length(vG) * .9, 0., .5)));
    gl_FragColor = vec4(mix(cor, ceu, longe * .5), 1.);
    #include <colorspace_fragment>
  }`;

export function criarRio() {
  const cena = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 120);
  const mira = new THREE.Vector3(), base = new THREE.Vector3();
  luzes(cena, { sol: [-8, 14, 10], area: 6, sombra: 512 });

  const geo = new THREE.BufferGeometry();
  const pos = new Float32Array(NOS * 3), onda = new Float32Array(NOS * 3), indices = [];
  for (let j = 0; j < NZ; j++) {
    for (let i = 0; i < NX; i++) {
      const n = j * NX + i;
      pos[n * 3] = (i - (NX - 1) / 2) * DX;
      pos[n * 3 + 2] = (j - NZ + 1) * DX + 17;
      if (i < NX - 1 && j < NZ - 1) indices.push(n, n + NX, n + 1, n + 1, n + NX, n + NX + 1);
    }
  }
  const atributo = new THREE.BufferAttribute(onda, 3).setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('onda', atributo);
  geo.setIndex(indices);
  const uniforms = {
    t: { value: 0 },
    tapajos: { value: new THREE.Color('#08606b') },
    amazonas: { value: new THREE.Color('#a86f2a') },
    ceu: { value: new THREE.Color(COR.ceu) },
    sol: { value: new THREE.Vector3(-0.35, 0.62, -0.7).normalize() }
  };
  const agua = new THREE.Mesh(geo, new THREE.ShaderMaterial({ uniforms, vertexShader: VERTICE, fragmentShader: FRAGMENTO }));
  agua.frustumCulled = false;
  const nave = barco();
  cena.add(agua, margem(-29, '#b9d3cb', 2.6, 1.3), margem(-28.6, '#8fb8a6', 1.5, 4.1), nave);

  let h = new Float32Array(NOS), antes = new Float32Array(NOS);
  const perda = new Float32Array(NOS);
  for (let j = 0; j < NZ; j++) {
    for (let i = 0; i < NX; i++) {
      const borda = Math.min(i, NX - 1 - i, j, NZ - 1 - j);
      perda[j * NX + i] = borda < 10 ? 0.9 + 0.0086 * borda : 0.988;
    }
  }
  function empurrar(x, z, forca, raio = 1) {
    const ci = Math.round(x / DX + (NX - 1) / 2), cj = Math.round((z - 17) / DX + NZ - 1);
    for (let j = cj - raio; j <= cj + raio; j++) {
      for (let i = ci - raio; i <= ci + raio; i++) {
        if (i < 2 || j < 2 || i > NX - 3 || j > NZ - 3) continue;
        const d = Math.hypot(i - ci, j - cj) / (raio + 1);
        if (d < 1) h[j * NX + i] += forca * (1 - d * d);
      }
    }
  }
  // Um passo no tempo: u(t+1) = 2u(t) - u(t-1) + k * laplaciano(u)
  function resolver() {
    for (let j = 1; j < NZ - 1; j++) {
      for (let n = j * NX + 1, f = n + NX - 2; n < f; n++) {
        antes[n] = (2 * h[n] - antes[n] + 0.11 * (h[n - 1] + h[n + 1] + h[n - NX] + h[n + NX] - 4 * h[n])) * perda[n];
      }
    }
    [h, antes] = [antes, h];
  }

  const est = { x: -6, z: 3, rumo: 0.1, vel: 2.6, alvo: null };
  let sobra = 0, ultimo = null, limite = 8;
  return {
    cena, camera,
    enquadrar(aspecto) {
      const estreito = aspecto < 1.1;
      camera.fov = estreito ? 40 : 32;
      base.set(0, estreito ? 9.5 : 7.6, estreito ? 22 : 21);
      mira.set(0, estreito ? 1.4 : 1.7, -2);
      limite = estreito ? 3.5 : 8;
    },
    passar(palco) {
      const p = palco.noPlano();
      if (p && ultimo && p.distanceTo(ultimo) > 0.25) empurrar(p.x, p.z, -0.1);
      ultimo = p;
    },
    tocar(palco) {
      const p = palco.noPlano();
      if (!p) return;
      empurrar(p.x, p.z, -0.9, 2);
      est.alvo = { x: THREE.MathUtils.clamp(p.x, -22, 22), z: THREE.MathUtils.clamp(p.z, -18, 7) };
    },
    atualizar(dt, t, palco) {
      const alvo = est.alvo || { x: Math.cos(t * 0.13 + 2.6) * limite, z: Math.sin(t * 0.26 + 1) * 4 };
      const dx = alvo.x - est.x, dz = alvo.z - est.z, dist = Math.hypot(dx, dz);
      if (est.alvo && dist < 1.2) est.alvo = null;
      const falta = Math.atan2(-dz, dx) - est.rumo, erro = Math.atan2(Math.sin(falta), Math.cos(falta));
      est.rumo += THREE.MathUtils.clamp(erro, -1, 1) * 1.1 * dt;
      est.vel += ((est.alvo ? 4.6 : Math.min(3, 0.8 + dist * 0.5)) - est.vel) * dt;
      est.x += Math.cos(est.rumo) * est.vel * dt;
      est.z -= Math.sin(est.rumo) * est.vel * dt;

      sobra = Math.min(sobra + dt, 0.05);
      while (sobra >= 1 / 60) {
        sobra -= 1 / 60;
        const c = Math.cos(est.rumo), s = -Math.sin(est.rumo), f = est.vel * 0.017;
        empurrar(est.x + c * 2, est.z + s * 2, f);
        empurrar(est.x - c * 1.4, est.z - s * 1.4, -f);
        resolver();
      }
      for (let j = 1; j < NZ - 1; j++) {
        for (let i = 1; i < NX - 1; i++) {
          const n = j * NX + i, o = n * 3;
          onda[o] = h[n];
          onda[o + 1] = h[n + 1] - h[n - 1];
          onda[o + 2] = h[n + NX] - h[n - NX];
        }
      }
      atributo.needsUpdate = true;
      uniforms.t.value = t;
      nave.position.set(est.x, 0.05 + Math.sin(t * 1.4) * 0.05, est.z);
      nave.rotation.set(Math.sin(t * 1.1) * 0.03 + erro * 0.05, est.rumo, Math.sin(t * 1.7) * 0.02 + est.vel * 0.006);

      const { ndc, dentro } = palco.ponteiro;
      const destino = new THREE.Vector3(base.x + (dentro ? ndc.x : 0) * 1.1, base.y + (dentro ? ndc.y : 0) * 0.5 + (palco.rolagem || 0) * 5, base.z);
      if (dt) camera.position.lerp(destino, Math.min(1, dt * 2.2));
      else camera.position.copy(destino);
      camera.lookAt(mira);
    }
  };
}
