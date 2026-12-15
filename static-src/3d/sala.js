// Sala do LabMC: representação ilustrativa com os postos que podem ser reservados.
import * as THREE from 'three';
import { COR, caixa, luzes } from './palco.js';

// Cores iguais às da legenda da página. O boneco na cadeira repete a informação sem depender de cor.
const ESTADOS = {
  livre: { tela: '#7fd866', brilho: 0.75 },
  reservado: { tela: '#e2552c', brilho: 0.8, boneco: '#c9512f' },
  atividade: { tela: '#f0ad3a', brilho: 0.8, boneco: '#d99a2b' },
  fechado: { tela: '#3c5254', brilho: 0.12 }
};

const TIPOS = {
  gpu: { mesa: '#e7a945', tela: '#ffd58a', escala: 1.25 },
  cfd: { mesa: '#1d8089', tela: '#8fe3e0', escala: 1.25 },
  bancada: { mesa: '#f2ead8', tela: '#b9dfa4', escala: 1 }
};

function posto(tipo) {
  const g = new THREE.Group(), e = TIPOS[tipo].escala;
  const m = (...a) => g.add(caixa(...a));
  m(0.92 * e, 0.05, 0.52, TIPOS[tipo].mesa, { y: 0.72 });
  for (const x of [-0.42, 0.42]) m(0.05, 0.7, 0.46, '#24474a', { x: x * e, y: 0.35 });
  const altura = 0.99 + (e - 1) * 0.2;
  m(0.46 * e, 0.3 * e, 0.035, '#1b2b2d', { y: altura, z: -0.12 });
  m(0.05, 0.14, 0.05, '#1b2b2d', { y: 0.8, z: -0.14 });
  const tela = new THREE.Mesh(
    new THREE.PlaneGeometry(0.42 * e, 0.255 * e),
    new THREE.MeshStandardMaterial({ color: '#0c1c1e', emissive: TIPOS[tipo].tela, emissiveIntensity: 0.55 })
  );
  tela.position.set(0, altura, -0.1);
  g.add(tela);
  m(0.34, 0.02, 0.12, '#dfe5e2', { y: 0.755, z: 0.12 });
  m(0.16, 0.36, 0.36, tipo === 'bancada' ? '#31474a' : '#13292b', { x: 0.3 * e, y: 0.2 });
  if (tipo === 'gpu') {
    for (const y of [0.12, 0.28]) {
      const v = new THREE.Mesh(new THREE.TorusGeometry(0.055, 0.014, 8, 20), new THREE.MeshStandardMaterial({ color: '#f0b75a', emissive: '#f0b75a', emissiveIntensity: 0.7 }));
      v.position.set(0.3 * e, y, 0.19);
      g.add(v);
    }
  }
  m(0.36, 0.05, 0.34, '#38761d', { y: 0.44, z: 0.52 });
  m(0.36, 0.34, 0.04, '#38761d', { y: 0.66, z: 0.7 });
  m(0.05, 0.42, 0.05, '#24474a', { y: 0.22, z: 0.52 });
  const boneco = new THREE.Group();
  const roupa = new THREE.MeshStandardMaterial({ color: ESTADOS.reservado.boneco, roughness: 0.7 });
  const corpo = new THREE.Mesh(new THREE.CapsuleGeometry(0.14, 0.24, 6, 16), roupa);
  const cabeca = new THREE.Mesh(new THREE.SphereGeometry(0.125, 20, 16), roupa);
  corpo.position.y = 0.26;
  cabeca.position.y = 0.66;
  for (const p of [corpo, cabeca]) p.castShadow = p.receiveShadow = true;
  boneco.add(corpo, cabeca);
  boneco.position.set(0, 0.46, 0.5);
  boneco.scale.setScalar(0.001);
  boneco.visible = false;
  g.add(boneco);
  g.userData = { tipo, tela, boneco, estado: ESTADOS.livre, cor: new THREE.Color(ESTADOS.livre.tela) };
  return g;
}

export function criarSala() {
  const cena = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(26, 1, 0.1, 80);
  const mira = new THREE.Vector3(0, 0.1, 0), base = new THREE.Vector3(6.6, 7.4, 10.8), eixo = new THREE.Vector3(0, 1, 0);
  luzes(cena, { sol: [5, 9, 6], area: 6, sombra: 2048 });
  const L = 7.4, P = 6.4;
  cena.add(
    caixa(L, 0.2, P, '#d9ddd2', { y: -0.1 }),
    caixa(L, 1.7, 0.12, '#f5f2e8', { y: 0.85, z: -P / 2 }),
    caixa(0.12, 1.7, P, '#e8eee6', { x: -L / 2, y: 0.85 }),
    caixa(2.6, 0.9, 0.04, '#fcfcf8', { x: 0.9, y: 1.05, z: -P / 2 + 0.1 }),
    caixa(2.7, 0.05, 0.08, '#24474a', { x: 0.9, y: 0.58, z: -P / 2 + 0.12 })
  );
  const traco = Array.from({ length: 24 }, (_, i) => new THREE.Vector3(-0.15 + i * 0.09, 1.05 + Math.sin(i * 0.55) * 0.26 * Math.exp(-i * 0.05), -P / 2 + 0.135));
  cena.add(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(traco), 60, 0.014, 6), new THREE.MeshBasicMaterial({ color: COR.tapajos })));
  const postos = [];
  const por = (tipo, x, z, giro = 0) => {
    const g = posto(tipo);
    g.position.set(x, 0, z);
    g.rotation.y = giro;
    cena.add(g);
    postos.push(g);
  };
  for (let l = 0; l < 3; l++) for (let c = 0; c < 5; c++) por('bancada', -1.35 + c * 1.12, -1.7 + l * 1.75);
  por('gpu', -3.2, -1.1, Math.PI / 2);
  por('cfd', -3.2, 1.2, Math.PI / 2);

  // Ordem espalhada, para as bancadas ocupadas não formarem uma fila.
  const espalhada = [7, 1, 13, 4, 10, 6, 2, 14, 8, 0, 11, 5, 3, 12, 9];
  const porTipo = tipo => postos.filter(p => p.userData.tipo === tipo)
    .map((p, i) => [tipo === 'bancada' ? espalhada.indexOf(i) : i, p]).sort((a, b) => a[0] - b[0]).map(x => x[1]);

  let foco = null, passando = null, giro = 0, desejado = 0, dist = 1, aoEscolher = () => {};
  const sob = palco => {
    palco.raio.setFromCamera(palco.ponteiro.ndc, camera);
    let o = palco.raio.intersectObjects(postos, true)[0]?.object;
    while (o && !o.userData.tipo) o = o.parent;
    return o?.userData.tipo || null;
  };
  return {
    cena, camera,
    destacar(tipo) { foco = tipo; },
    escolher(fn) { aoEscolher = fn; },
    // ocupacao: { gpu: { situacao, total, livres }, ... } ou null, que mostra a sala vazia.
    ocupar(ocupacao) {
      for (const tipo of Object.keys(TIPOS)) {
        const o = ocupacao?.[tipo];
        const lista = porTipo(tipo);
        // Havendo mais máquinas do que mesas desenhadas, mantém a proporção.
        const usadas = o && o.total ? Math.ceil((o.total - o.livres) / o.total * Math.min(o.total, lista.length)) : 0;
        lista.forEach((p, i) => {
          const nome = !o ? 'livre' : o.situacao !== 'aberto' ? o.situacao : i < usadas ? 'reservado' : 'livre';
          const u = p.userData;
          u.estado = ESTADOS[nome];
          u.cor.set(u.estado.tela);
          if (u.estado.boneco) u.boneco.children[0].material.color.set(u.estado.boneco);
          p.visible = !o || i < o.total;
        });
      }
    },
    enquadrar(aspecto) { dist = 1.1 * Math.max(1, 1.6 / aspecto); },
    arrastar(dx) { desejado = THREE.MathUtils.clamp(desejado - dx * 0.006, -0.75, 0.55); },
    passar(palco) {
      passando = sob(palco);
      palco.canvas.style.cursor = passando ? 'pointer' : 'grab';
    },
    sair() { passando = null; },
    tocar(palco) {
      const tipo = sob(palco);
      if (tipo) aoEscolher(tipo);
    },
    atualizar(dt, t) {
      const ativo = passando || foco;
      for (const p of postos) {
        const sim = ativo === p.userData.tipo;
        const alvo = sim ? 0.16 + 0.03 * Math.sin(t * 4 + p.position.x) : 0;
        p.position.y += (alvo - p.position.y) * Math.min(1, dt * 9);
        const { estado, cor, boneco } = p.userData;
        const tela = p.userData.tela.material;
        const base = estado.brilho;
        const brilho = sim ? base * 1.7 : ativo ? base * 0.45 : base * (1 + 0.15 * Math.sin(t * 2 + p.position.x * 3 + p.position.z));
        tela.emissive.lerp(cor, dt ? Math.min(1, dt * 7) : 1);
        const tamanho = estado.boneco ? 1 : 0.001;
        boneco.scale.setScalar(boneco.scale.x + (tamanho - boneco.scale.x) * (dt ? Math.min(1, dt * 8) : 1));
        boneco.visible = boneco.scale.x > 0.02;
        tela.emissiveIntensity += (brilho - tela.emissiveIntensity) * Math.min(1, dt * 7);
      }
      giro += (desejado + Math.sin(t * 0.3) * 0.06 - giro) * (dt ? Math.min(1, dt * 5) : 1);
      camera.position.copy(base).multiplyScalar(dist).applyAxisAngle(eixo, giro);
      camera.lookAt(mira);
    }
  };
}
