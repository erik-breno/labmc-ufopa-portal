// PEEx: robô seguidor de linha com controle proporcional-derivativo e uma
// impressora 3D que constrói uma engrenagem camada por camada.
import * as THREE from 'three';
import { COR, caixa, luzes } from './palco.js';

const EIXO = 0.25; // distância das rodas ao centro do robô

function engrenagem(dentes, raio, altura) {
  const s = new THREE.Shape(), n = dentes * 4;
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2, r = i % 4 < 2 ? raio : raio * 0.8;
    s[i ? 'lineTo' : 'moveTo'](Math.cos(a) * r, Math.sin(a) * r);
  }
  s.closePath();
  const furo = new THREE.Path();
  furo.absarc(0, 0, raio * 0.28, 0, Math.PI * 2, true);
  s.holes.push(furo);
  const g = new THREE.ExtrudeGeometry(s, { depth: altura, bevelEnabled: false });
  g.rotateX(-Math.PI / 2);
  return g;
}

function montarRobo() {
  const g = new THREE.Group(), rodas = [];
  g.add(
    caixa(1.15, 0.1, 0.86, '#e7a945', { y: 0.3 }),
    caixa(0.95, 0.08, 0.78, '#fbfaf5', { x: -0.05, y: 0.72 }),
    caixa(0.6, 0.06, 0.46, '#0f6f78', { x: -0.1, y: 0.8 }),
    caixa(0.18, 0.06, 0.18, '#13292b', { x: -0.02, y: 0.85 }),
    caixa(0.14, 0.1, 0.14, '#cfd8d6', { x: -0.34, y: 0.86, z: 0.1 }),
    caixa(0.5, 0.2, 0.34, '#24474a', { x: -0.15, y: 0.46 }),
    caixa(0.12, 0.14, 0.72, '#17494f', { x: 0.62, y: 0.16 }),
    caixa(0.06, 0.26, 0.56, '#24474a', { x: 0.52, y: 0.55 })
  );
  for (const x of [-0.42, 0.34]) {
    for (const z of [-0.32, 0.32]) g.add(caixa(0.05, 0.36, 0.05, '#e0aa4e', { x, y: 0.52, z }));
  }
  const borracha = new THREE.MeshStandardMaterial({ color: '#1b2b2d', roughness: 0.9 });
  const aro = new THREE.MeshStandardMaterial({ color: '#38761d', roughness: 0.5 });
  for (const z of [-0.52, 0.52]) {
    const roda = new THREE.Group();
    const pneu = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.3, 0.16, 28), borracha);
    const disco = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.2, 0.18, 6), aro);
    pneu.rotation.x = disco.rotation.x = Math.PI / 2;
    pneu.castShadow = true;
    roda.add(pneu, disco);
    roda.position.set(-EIXO, 0.3, z);
    g.add(roda);
    rodas.push(roda);
  }
  for (const z of [-0.12, 0.12]) {
    const olho = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.12, 20), new THREE.MeshStandardMaterial({ color: '#dfe5e2', roughness: 0.3 }));
    olho.rotation.z = Math.PI / 2;
    olho.position.set(0.58, 0.56, z);
    g.add(olho);
  }
  const leds = [-0.2, 0, 0.2].map(z => {
    const l = new THREE.Mesh(new THREE.SphereGeometry(0.05, 12, 8), new THREE.MeshStandardMaterial({ color: '#ffffff', emissive: '#e7a945', emissiveIntensity: 0 }));
    l.position.set(0.62, 0.26, z);
    g.add(l);
    return l;
  });
  return { g, rodas, leds };
}

export function criarRobo() {
  const cena = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(27, 1, 0.1, 100);
  const mira = new THREE.Vector3(0.2, 0.3, 0), base = new THREE.Vector3(-5.5, 9.4, 15.5), eixoY = new THREE.Vector3(0, 1, 0);
  luzes(cena, { sol: [-6, 12, 7], area: 10, sombra: 2048 });
  cena.add(caixa(13.4, 0.3, 8.2, '#fbfaf5', { y: -0.15 }), caixa(13.8, 0.22, 8.6, '#0f6f78', { y: -0.3 }));

  // Pista: fita preta sobre uma curva fechada
  const pontos = [[-5.2, 1.2], [-4.6, -2.4], [-1.8, -2.9], [-0.4, -0.6], [1.4, 0.2], [2.2, 1.3], [4.8, 1.0], [5.4, 2.6], [3.6, 3.3], [0.6, 2.7], [-1.6, 1.5], [-3.2, 3.1]];
  const pista = new THREE.CatmullRomCurve3(pontos.map(([x, z]) => new THREE.Vector3(x, 0, z)), true);
  const N = 600, curva = pista.getSpacedPoints(N).slice(0, N);
  const v = [], idx = [];
  curva.forEach((p, i) => {
    const q = curva[(i + 1) % N], a = Math.atan2(q.z - p.z, q.x - p.x), nx = -Math.sin(a) * 0.13, nz = Math.cos(a) * 0.13;
    v.push(p.x + nx, 0.012, p.z + nz, p.x - nx, 0.012, p.z - nz);
    const k = i * 2, m = ((i + 1) % N) * 2;
    idx.push(k, m, k + 1, k + 1, m, m + 1);
  });
  const fita = new THREE.BufferGeometry();
  fita.setAttribute('position', new THREE.Float32BufferAttribute(v, 3));
  fita.setIndex(idx);
  fita.computeVertexNormals();
  const linha = new THREE.Mesh(fita, new THREE.MeshStandardMaterial({ color: COR.tinta, roughness: 0.9, side: THREE.DoubleSide }));
  linha.receiveShadow = true;
  cena.add(linha);

  // Impressora 3D
  const imp = new THREE.Group();
  imp.position.set(3.6, 0, -2.1);
  imp.add(caixa(2.9, 0.22, 2.3, '#24474a', { y: 0.11 }), caixa(2.2, 0.07, 1.8, '#cfd8d6', { y: 0.27 }), caixa(2.74, 0.14, 0.14, '#24474a', { y: 3.05, z: -0.6 }));
  for (const x of [-1.3, 1.3]) imp.add(caixa(0.14, 2.9, 0.14, '#24474a', { x, y: 1.6, z: -0.6 }));
  const trave = caixa(2.6, 0.12, 0.12, '#e0aa4e', { y: 1, z: -0.45 });
  const cabeca = new THREE.Group();
  const bico = new THREE.Mesh(new THREE.ConeGeometry(0.09, 0.2, 16), new THREE.MeshStandardMaterial({ color: '#e0aa4e', roughness: 0.4 }));
  bico.rotation.x = Math.PI;
  bico.position.y = 0.1;
  cabeca.add(caixa(0.36, 0.38, 0.36, '#38761d', { y: 0.38 }), bico);
  const corte = new THREE.Plane(new THREE.Vector3(0, -1, 0), 0.3);
  const peca = new THREE.Mesh(engrenagem(12, 0.72, 0.95), new THREE.MeshStandardMaterial({ color: '#dc8f3c', roughness: 0.6, clippingPlanes: [corte], clipShadows: true, side: THREE.DoubleSide }));
  peca.position.y = 0.305;
  peca.castShadow = true;
  imp.add(trave, cabeca, peca);
  cena.add(imp);

  // Peças já impressas
  const solta = (geo, cor, x, y, z) => {
    const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: cor, roughness: 0.55, flatShading: true }));
    m.position.set(x, y, z);
    m.castShadow = true;
    cena.add(m);
    return m;
  };
  const rodaA = solta(engrenagem(12, 0.62, 0.22), '#38761d', -2.75, 0, -0.5);
  const rodaB = solta(engrenagem(8, 0.42, 0.22), '#e7a945', -1.8, 0, -0.5);
  solta(new THREE.IcosahedronGeometry(0.42), '#0f6f78', 1.0, 0.34, -2.9);
  solta(new THREE.ConeGeometry(0.4, 0.75, 4), '#dc8f3c', 0.1, 0.375, -3.3).rotation.y = 0.5;

  const { g, rodas, leds } = montarRobo();
  cena.add(g);
  const est = { x: 0, z: 0, ang: 0, i: 0, lido: 0, erro: 0, perdido: 0, gira: 0, saiu: 0 };
  const ctl = { velocidade: 2.2, correcao: 4.5 };
  const voltar = i => {
    const p = curva[i], q = curva[(i + 3) % N];
    Object.assign(est, { x: p.x, z: p.z, ang: Math.atan2(q.z - p.z, q.x - p.x), i, lido: 0, erro: 0, perdido: 0, gira: 0 });
  };
  voltar(330);

  function controlar(dt) {
    // Os sensores ficam à frente das rodas e leem a distância até a linha.
    const sx = est.x + Math.cos(est.ang) * (0.62 + EIXO), sz = est.z + Math.sin(est.ang) * (0.62 + EIXO);
    let melhor = 1e9, bi = est.i;
    for (let k = -25; k < 60; k++) {
      const i = (est.i + k + N) % N, d = (curva[i].x - sx) ** 2 + (curva[i].z - sz) ** 2;
      if (d < melhor) { melhor = d; bi = i; }
    }
    est.i = bi;
    const p = curva[bi], q = curva[(bi + 1) % N], a = Math.atan2(q.z - p.z, q.x - p.x);
    est.erro = -Math.sin(a) * (sx - p.x) + Math.cos(a) * (sz - p.z);
    const lido = THREE.MathUtils.clamp(est.erro, -0.45, 0.45);
    const comando = -lido * ctl.correcao * 2.4 - ((lido - est.lido) / dt) * 0.35;
    est.lido = lido;
    est.gira += (THREE.MathUtils.clamp(comando, -4.2, 4.2) - est.gira) * Math.min(1, dt * 14);
    est.ang += est.gira * dt;
    est.x += Math.cos(est.ang) * ctl.velocidade * dt;
    est.z += Math.sin(est.ang) * ctl.velocidade * dt;
    est.perdido = Math.abs(est.erro) > 0.45 ? est.perdido + dt : 0;
    est.saiu = Math.max(0, est.saiu - dt);
    if (Math.abs(est.erro) > 1.6 || est.perdido > 2.5 || Math.abs(est.x) > 6.5 || Math.abs(est.z) > 3.9) {
      voltar(est.i);
      est.saiu = 1.6;
    }
  }

  let dist = 1, giro = 0, desejado = 0, camada = 0.45, rel = 0;
  return {
    cena, camera, controle: ctl,
    enquadrar(aspecto) { dist = aspecto < 2.15 ? 2.15 / aspecto : 1; },
    arrastar(dx) { desejado = THREE.MathUtils.clamp(desejado - dx * 0.006, -0.9, 1.1); },
    atualizar(dt, t, palco) {
      for (let r = dt; r > 1e-4; r -= 1 / 120) controlar(Math.min(r, 1 / 120));
      g.position.set(est.x + Math.cos(est.ang) * EIXO, 0.005, est.z + Math.sin(est.ang) * EIXO);
      g.rotation.y = -est.ang;
      rodas[0].rotation.z -= (ctl.velocidade + est.gira * 0.5) * dt / 0.3;
      rodas[1].rotation.z -= (ctl.velocidade - est.gira * 0.5) * dt / 0.3;
      leds.forEach((l, i) => { l.material.emissiveIntensity = Math.abs(est.erro + (i - 1) * 0.2) < 0.13 ? 3 : 0.1; });

      camada = (camada + dt * 0.045) % 1.15;
      const y = 0.31 + Math.min(camada, 0.95), recuo = camada > 0.96 ? 0.6 : 0;
      corte.constant = y;
      const r = 0.45 + 0.22 * Math.sin(t * 5);
      cabeca.position.set(Math.cos(t * 2.4) * r, y + recuo, Math.sin(t * 2.4) * r);
      trave.position.y = y + 0.4 + recuo;
      rodaA.rotation.y = t * 0.5;
      rodaB.rotation.y = -t * 0.75 + 0.2;

      const { ndc, dentro } = palco.ponteiro;
      giro += (desejado + (dentro ? ndc.x * 0.1 : Math.sin(t * 0.2) * 0.08) - giro) * (dt ? Math.min(1, dt * 3) : 1);
      camera.position.copy(base).multiplyScalar(dist).applyAxisAngle(eixoY, giro);
      camera.lookAt(mira);
      if ((rel += dt) > 0.25) {
        rel = 0;
        palco.aoMudar(est);
      }
    }
  };
}
