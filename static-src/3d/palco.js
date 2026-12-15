// Palco: cuida do que é comum a todas as cenas 3D (tamanho, laço de animação,
// ponteiro, economia de bateria). Cada cena só descreve os objetos e como se movem.
import * as THREE from 'three';

export const COR = { tinta: '#0b2a2c', tapajos: '#0f6f78', ceu: '#dcebea', branco: '#fbfaf5' };

export class Palco {
  constructor(canvas, { aoMudar } = {}) {
    this.canvas = canvas;
    this.aoMudar = aoMudar || (() => {});
    this.render = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.render.shadowMap.enabled = true;
    this.render.shadowMap.type = THREE.PCFSoftShadowMap;
    this.render.localClippingEnabled = true;
    this.escala = Math.min(window.devicePixelRatio || 1, 1.75);
    this.ponteiro = { dentro: false, ndc: new THREE.Vector2(0, 0) };
    this.raio = new THREE.Raycaster();
    this.tempo = 0;
    this.visivel = true;
    this.pausado = false;
    this.quadro = 0;
    this.medidas = [];
    this.ligarPonteiro();
    new ResizeObserver(() => this.ajustar()).observe(canvas.parentElement);
    new IntersectionObserver(([e]) => { this.visivel = e.isIntersecting; this.acordar(); }).observe(canvas);
    document.addEventListener('visibilitychange', () => this.acordar());
    canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); this.perdido = true; });
    canvas.addEventListener('webglcontextrestored', () => { this.perdido = false; this.acordar(); });
  }

  usar(cena) {
    this.cena = cena;
    this.ajustar();
    this.acordar();
  }

  ajustar() {
    const { clientWidth: l, clientHeight: a } = this.canvas.parentElement;
    if (!l || !a || !this.cena) return;
    this.render.setPixelRatio(this.escala);
    this.render.setSize(l, a, false);
    const camera = this.cena.camera;
    camera.aspect = l / a;
    this.cena.enquadrar?.(camera.aspect);
    camera.updateProjectionMatrix();
    this.desenhar(0);
  }

  pausar(sim) {
    this.pausado = sim;
    this.acordar();
  }

  acordar() {
    if (this.quadro || this.pausado || !this.visivel || document.hidden || this.perdido || !this.cena) return;
    this.anterior = performance.now();
    this.quadro = requestAnimationFrame(t => this.passo(t));
  }

  passo(agora) {
    this.quadro = 0;
    const dt = Math.max(0, agora - this.anterior) / 1000;
    this.anterior = agora;
    this.aliviar(dt);
    this.desenhar(Math.min(dt, 0.05));
    if (!this.pausado && this.visivel && !document.hidden && !this.perdido) {
      this.quadro = requestAnimationFrame(t => this.passo(t));
    }
  }

  desenhar(dt) {
    if (!this.cena || this.perdido) return;
    this.tempo += dt;
    this.cena.atualizar(dt, this.tempo, this);
    this.render.render(this.cena.cena, this.cena.camera);
  }

  // Em aparelhos lentos, reduz a resolução antes de deixar a animação travar.
  aliviar(dt) {
    // Os primeiros instantes incluem a preparação da cena e não servem de medida.
    if (dt > 0.5 || this.tempo < 2) return;
    this.medidas.push(dt);
    if (this.medidas.length < 50) return;
    const media = this.medidas.reduce((s, v) => s + v, 0) / this.medidas.length;
    this.medidas.length = 0;
    if (media > 0.034 && this.escala > 0.7) {
      this.escala = Math.max(0.7, this.escala * 0.75);
      this.ajustar();
    }
  }

  ligarPonteiro() {
    const { canvas, ponteiro } = this;
    let inicio = null;
    const mover = e => {
      const r = canvas.getBoundingClientRect();
      ponteiro.ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2);
      ponteiro.dentro = true;
    };
    canvas.addEventListener('pointermove', e => {
      mover(e);
      if (inicio) this.cena?.arrastar?.(e.movementX);
      this.cena?.passar?.(this);
    });
    canvas.addEventListener('pointerdown', e => {
      mover(e);
      inicio = [e.clientX, e.clientY];
    });
    window.addEventListener('pointerup', e => {
      if (inicio && Math.hypot(e.clientX - inicio[0], e.clientY - inicio[1]) < 8 && e.target === canvas) {
        mover(e);
        this.cena?.tocar?.(this);
      }
      if (inicio && e.pointerType !== 'mouse') ponteiro.dentro = false;
      inicio = null;
    });
    window.addEventListener('pointercancel', () => {
      inicio = null;
      ponteiro.dentro = false;
    });
    canvas.addEventListener('pointerleave', () => {
      ponteiro.dentro = false;
      this.cena?.sair?.(this);
    });
  }

  // Ponto em que o ponteiro encontra o plano horizontal de altura y.
  noPlano(y = 0) {
    this.raio.setFromCamera(this.ponteiro.ndc, this.cena.camera);
    return this.raio.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 1, 0), -y), new THREE.Vector3());
  }
}

export function luzes(cena, { sol = [6, 12, 8], area = 12, sombra = 1024 } = {}) {
  cena.add(new THREE.HemisphereLight('#f2fbff', '#b9a98a', 1.7));
  const luz = new THREE.DirectionalLight('#fff1d6', 2.4);
  luz.position.set(...sol);
  luz.castShadow = true;
  luz.shadow.mapSize.set(sombra, sombra);
  Object.assign(luz.shadow.camera, { left: -area, right: area, top: area, bottom: -area, near: 1, far: 50 });
  luz.shadow.bias = -0.0006;
  luz.shadow.normalBias = 0.03;
  cena.add(luz);
}

export function caixa(l, a, p, cor, { x = 0, y = 0, z = 0, sombra = true, rugoso = 0.75 } = {}) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(l, a, p), new THREE.MeshStandardMaterial({ color: cor, roughness: rugoso }));
  m.position.set(x, y, z);
  m.castShadow = sombra;
  m.receiveShadow = true;
  return m;
}
