// As outras três cenas da bancada: GPU, estruturas e dados.
import * as THREE from 'three';
import { COR, caixa, luzes } from './palco.js';

const suave = (atual, alvo, dt, ritmo) => atual + (alvo - atual) * Math.min(1, dt * ritmo);
const EIXO_Y = new THREE.Vector3(0, 1, 0);

// Câmera que se afasta em telas estreitas e acompanha de leve o ponteiro.
function criarCamera(posicao, mira, minimo) {
  const camera = new THREE.PerspectiveCamera(28, 1, 0.1, 120);
  const braco = new THREE.Vector3(...posicao).sub(mira);
  let fator = 1, ang = 0;
  return {
    camera,
    enquadrar(aspecto) { fator = aspecto < minimo ? minimo / aspecto : 1; },
    mover(dt, t, { ndc, dentro }) {
      ang = suave(ang, dentro ? ndc.x * 0.16 : Math.sin(t * 0.25) * 0.1, dt, 2);
      camera.position.copy(braco).multiplyScalar(fator).applyAxisAngle(EIXO_Y, ang).add(mira);
      camera.lookAt(mira);
    }
  };
}

/* GPU: cada bloco é uma tarefa; o toque dispara uma onda de blocos calculando juntos. */
export function criarGpu() {
  const cena = new THREE.Scene();
  const { camera, enquadrar, mover } = criarCamera([-9, 12.5, 19], new THREE.Vector3(0, -0.4, 0), 2.75);
  luzes(cena, { sol: [-9, 12, 6], area: 12 });
  const C = 34, L = 18, P = 0.62;
  cena.add(caixa(C * P + 1.2, 0.5, L * P + 1.2, '#123f3c', { y: -0.45 }));
  for (let i = 0; i < 26; i++) {
    for (const z of [-1, 1]) {
      cena.add(caixa(0.26, 0.1, 0.5, '#e0aa4e', { x: (i - 12.5) * 0.8, y: -0.5, z: z * (L * P / 2 + 0.8), sombra: false, rugoso: 0.35 }));
    }
  }
  const blocos = new THREE.InstancedMesh(new THREE.BoxGeometry(P * 0.84, 1, P * 0.84), new THREE.MeshStandardMaterial({ roughness: 0.5 }), C * L);
  blocos.castShadow = blocos.receiveShadow = true;
  blocos.frustumCulled = false;
  cena.add(blocos);
  const frio = new THREE.Color('#2f8f8f'), quente = new THREE.Color('#f0b75a'), pronto = new THREE.Color('#5d9a3f');
  const matriz = new THREE.Matrix4(), cor = new THREE.Color();
  const nivel = new Float32Array(C * L), feito = new Float32Array(C * L);
  const ondas = [{ x: -4, z: 1, r: 3.5 }];
  let proxima = 2;
  const disparar = (x, z) => {
    ondas.push({ x, z, r: 0 });
    if (ondas.length > 5) ondas.shift();
  };
  return {
    cena, camera, enquadrar,
    tocar(palco) {
      const p = palco.noPlano(0.4);
      if (p) disparar(p.x, p.z);
    },
    atualizar(dt, t, palco) {
      if ((proxima -= dt) < 0) {
        proxima = 3.4;
        disparar((Math.random() - 0.5) * C * P * 0.8, (Math.random() - 0.5) * L * P * 0.8);
      }
      for (const o of ondas) o.r += dt * 6.5;
      mover(dt, t, palco.ponteiro);
      const p = palco.ponteiro.dentro ? palco.noPlano(0.4) : null;
      for (let j = 0, n = 0; j < L; j++) {
        for (let i = 0; i < C; i++, n++) {
          const x = (i - (C - 1) / 2) * P, z = (j - (L - 1) / 2) * P;
          let alvo = 0;
          for (const o of ondas) alvo = Math.max(alvo, 1 - Math.abs(Math.hypot(x - o.x, z - o.z) - o.r) / 1.5);
          if (p) alvo = Math.max(alvo, 1 - Math.hypot(x - p.x, z - p.z) / 2);
          nivel[n] = suave(nivel[n], alvo, dt || 1, alvo > nivel[n] ? 14 : 3.2);
          feito[n] = Math.max(feito[n] - dt * 0.22, nivel[n]);
          const a = 0.35 + 0.13 * Math.sin(x * 0.9 + t * 0.7) * Math.cos(z * 0.8) + nivel[n] * 1.5;
          blocos.setMatrixAt(n, matriz.makeScale(1, a, 1).setPosition(x, a / 2 - 0.2, z));
          blocos.setColorAt(n, cor.copy(frio).lerp(pronto, feito[n] * 0.85).lerp(quente, nivel[n]));
        }
      }
      blocos.instanceMatrix.needsUpdate = blocos.instanceColor.needsUpdate = true;
    }
  };
}

/* Estruturas: viga engastada com carga concentrada. O deslocamento e a tensão seguem
   a teoria de Euler-Bernoulli; só a escala é ampliada para dar para ver. */
export function criarViga() {
  const cena = new THREE.Scene();
  const { camera, enquadrar, mover } = criarCamera([7, 5.5, 20], new THREE.Vector3(0.2, -0.9, 0), 1.75);
  luzes(cena, { sol: [-5, 13, 9], area: 11 });
  const V = 13, A = 1.5;
  const chao = new THREE.Mesh(new THREE.PlaneGeometry(60, 40), new THREE.ShadowMaterial({ opacity: 0.16 }));
  chao.rotation.x = -Math.PI / 2;
  chao.position.y = -4;
  chao.receiveShadow = true;
  cena.add(chao, caixa(1.6, 7, 5, '#17494f', { x: -V / 2 - 0.8, y: -0.5 }));
  for (const y of [-1.2, 1.2]) {
    for (const z of [-1.8, 1.8]) {
      const p = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.2, 0.25, 6), new THREE.MeshStandardMaterial({ color: '#e0aa4e', roughness: 0.4 }));
      p.rotation.z = Math.PI / 2;
      p.position.set(-V / 2 + 0.1, y, z);
      cena.add(p);
    }
  }
  const geo = new THREE.BoxGeometry(V, A, 2.6, 44, 5, 8);
  const ref = geo.attributes.position.array.slice();
  geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(ref.length), 3));
  const viga = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.55 }));
  const fios = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: '#ffffff', wireframe: true, transparent: true, opacity: 0.38 }));
  viga.castShadow = true;
  fios.scale.set(1, 1.002, 1.002);
  viga.frustumCulled = fios.frustumCulled = false;
  const seta = new THREE.Group();
  const aco = new THREE.MeshStandardMaterial({ color: COR.tinta, roughness: 0.5 });
  const haste = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 1.6, 12), aco);
  const ponta = new THREE.Mesh(new THREE.ConeGeometry(0.3, 0.7, 20), aco);
  haste.position.y = 1.5;
  ponta.rotation.x = Math.PI;
  ponta.position.y = 0.36;
  haste.castShadow = ponta.castShadow = true;
  seta.add(haste, ponta);
  cena.add(viga, fios, seta);

  const tons = ['#17707a', '#6fae8f', '#f0d9a0', '#dc8f3c', '#b23a24'].map(c => new THREE.Color(c));
  const cor = new THREE.Color();
  let a = V * 0.8, carga = 0.7, vel = 0, batida = 0;
  return {
    cena, camera, enquadrar,
    tocar() { batida = 1.1; },
    atualizar(dt, t, palco) {
      const { ndc, dentro } = palco.ponteiro;
      const alvoA = dentro ? THREE.MathUtils.clamp((ndc.x * 0.62 + 0.5) * V, 2, V) : V * (0.78 + 0.2 * Math.sin(t * 0.4));
      const alvoC = (dentro ? THREE.MathUtils.clamp(0.62 - ndc.y * 0.5, 0.15, 1.1) : 0.7 + 0.25 * Math.sin(t * 0.9)) + batida;
      batida = Math.max(0, batida - dt * 6);
      a = suave(a, alvoA, dt, 4);
      for (let r = dt; r > 1e-4; r -= 1 / 120) {
        const passo = Math.min(r, 1 / 120);
        vel += ((alvoC - carga) * 60 - vel * 4.5) * passo;
        carga += vel * passo;
      }
      const k = (carga * 3.1) / (V ** 3 / 3);
      const desvio = x => -k * (x <= a ? x * x * (3 * a - x) / 6 : a * a * (3 * x - a) / 6);
      const giro = x => -k * (x <= a ? (2 * a * x - x * x) / 2 : a * a / 2);
      const q = geo.attributes.position, c = geo.attributes.color;
      for (let i = 0; i < ref.length; i += 3) {
        const x = ref[i] + V / 2, y = ref[i + 1];
        q.array[i] = ref[i] - y * giro(x);
        q.array[i + 1] = y + desvio(x);
        const tensao = Math.min(0.999, (Math.abs(carga) * Math.max(0, a - x) / V) * (Math.abs(y) / (A / 2)) * 1.15);
        const u = tensao * (tons.length - 1), n = Math.floor(u);
        cor.copy(tons[n]).lerp(tons[n + 1], u - n).toArray(c.array, i);
      }
      q.needsUpdate = c.needsUpdate = true;
      geo.computeVertexNormals();
      seta.position.set(a - V / 2 - (A / 2) * giro(a), A / 2 + desvio(a) + 0.02, 0);
      seta.scale.setScalar(0.75 + Math.max(0, carga) * 0.5);
      mover(dt, t, palco.ponteiro);
    }
  };
}

/* Dados: descida do gradiente com momento sobre uma superfície de erro. */
export function criarDados() {
  const cena = new THREE.Scene();
  const { camera, enquadrar, mover } = criarCamera([-6, 13, 17], new THREE.Vector3(0, -0.2, 0), 2.2);
  luzes(cena, { sol: [-7, 12, 5], area: 10 });
  const LX = 8.6, LZ = 6;
  const morros = [[2.6, -3.4, 2.4, 2.2], [2.1, 3.6, -3, 2.4], [1.9, 4.6, 3.8, 1.8], [-2.6, 1.6, 1.4, 2.1], [-1.7, -4.2, -2.8, 1.9], [1.1, -0.6, -1.2, 1.5]];
  const f = (x, z) => morros.reduce((s, [a, cx, cz, r]) => s + a * Math.exp(-((x - cx) ** 2 + (z - cz) ** 2) / (2 * r * r)), 0.018 * (x * x + z * z));
  const grad = (x, z) => [(f(x + 0.02, z) - f(x - 0.02, z)) / 0.04, (f(x, z + 0.02) - f(x, z - 0.02)) / 0.04];
  const geo = new THREE.PlaneGeometry(LX * 2, LZ * 2, 130, 90);
  geo.rotateX(-Math.PI / 2);
  const q = geo.attributes.position;
  for (let i = 0; i < q.count; i++) q.setY(i, f(q.getX(i), q.getZ(i)));
  geo.computeVertexNormals();
  const tom = c => ({ value: new THREE.Color(c) });
  const terreno = new THREE.Mesh(geo, new THREE.ShaderMaterial({
    side: THREE.DoubleSide,
    uniforms: { c0: tom('#0d5c66'), c1: tom('#6faa7a'), c2: tom('#f1dca6'), c3: tom('#cf8536') },
    vertexShader: 'varying vec3 vP, vN; void main() { vP = position; vN = normal; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `
      varying vec3 vP, vN; uniform vec3 c0, c1, c2, c3;
      void main() {
        float h = clamp((vP.y + 1.9) / 4.9, 0., 1.);
        vec3 cor = h < .35 ? mix(c0, c1, h / .35) : h < .65 ? mix(c1, c2, (h - .35) / .3) : mix(c2, c3, (h - .65) / .35);
        cor *= .5 + .62 * max(dot(normalize(vN), normalize(vec3(-.55, .75, .35))), 0.);
        float n = vP.y * 3.4, l = abs(fract(n - .5) - .5) / fwidth(n);
        gl_FragColor = vec4(mix(cor, vec3(1.), (1. - min(l / 1.1, 1.)) * .55), 1.);
        #include <colorspace_fragment>
      }`
  }));
  cena.add(terreno);
  const bolas = [];
  function soltar(x, z) {
    if (bolas.length > 9) {
      const velha = bolas.shift();
      cena.remove(velha.malha, velha.rastro);
      velha.malha.geometry.dispose();
      velha.rastro.geometry.dispose();
    }
    const malha = new THREE.Mesh(new THREE.SphereGeometry(0.24, 24, 16), new THREE.MeshStandardMaterial({ color: COR.branco, roughness: 0.25 }));
    const trilha = new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array(900), 3));
    const rastro = new THREE.Line(trilha, new THREE.LineBasicMaterial({ color: COR.tinta }));
    trilha.setDrawRange(0, 0);
    rastro.frustumCulled = false;
    cena.add(malha, rastro);
    bolas.push({ x, z, vx: 0, vz: 0, malha, rastro, n: 0 });
  }
  let proxima = 0.4;
  return {
    cena, camera, enquadrar,
    tocar(palco) {
      palco.raio.setFromCamera(palco.ponteiro.ndc, camera);
      const p = palco.raio.intersectObject(terreno)[0]?.point;
      if (!p) return;
      soltar(p.x, p.z);
      proxima = 5;
    },
    atualizar(dt, t, palco) {
      if ((proxima -= dt) < 0) {
        proxima = 2.6;
        soltar((Math.random() - 0.5) * 13, (Math.random() - 0.5) * 9);
      }
      for (const b of bolas) {
        const [gx, gz] = grad(b.x, b.z);
        b.vx += (-gx * 3.2 - b.vx * 1.5) * dt;
        b.vz += (-gz * 3.2 - b.vz * 1.5) * dt;
        b.x = THREE.MathUtils.clamp(b.x + b.vx * dt, -LX, LX);
        b.z = THREE.MathUtils.clamp(b.z + b.vz * dt, -LZ, LZ);
        const y = f(b.x, b.z);
        b.malha.position.set(b.x, y + 0.2, b.z);
        if (b.n < 300 && Math.hypot(b.vx, b.vz) > 0.05) {
          const p = b.rastro.geometry.attributes.position;
          p.setXYZ(b.n++, b.x, y + 0.06, b.z);
          p.needsUpdate = true;
          b.rastro.geometry.setDrawRange(0, b.n);
        }
      }
      mover(dt, t, palco.ponteiro);
    }
  };
}
