// Escoamento bidimensional pelo método de Lattice Boltzmann (D2Q9, dois tempos de relaxação).
// Corrente entra pela esquerda e sai pela direita; as bordas de cima e de baixo deslizam sem atrito.
// Só o cálculo fica aqui, sem nada de tela, para poder ser testado com `npm test`.

// Direções:    0  1  2   3   4  5   6   7   8
const CX = [0, 1, 0, -1, 0, 1, -1, -1, 1];
const CY = [0, 0, 1, 0, -1, 1, 1, -1, -1];
const PESO = [4 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 36, 1 / 36, 1 / 36, 1 / 36];
const SUBMALHA = 18 * 0.02; // modelo de Smagorinsky, com C² = 0,02
const AMORTECE = 12; // colunas mais viscosas junto à entrada e à saída, para a borda não refletir ondas
const LIMITE = 0.25; // velocidade local máxima: acima disso o método deixa de valer

const equilibrio = (k, rho, ux, uy) => {
  const cu = 3 * (CX[k] * ux + CY[k] * uy);
  return PESO[k] * rho * (1 + cu + 0.5 * cu * cu - 1.5 * (ux * ux + uy * uy));
};

export class Escoamento {
  /** nx e ny em células; velocidade e viscosidade em unidades da malha. */
  constructor(nx, ny, { velocidade = 0.1, viscosidade = 0.02 } = {}) {
    this.nx = nx;
    this.ny = ny;
    this.largura = nx + 2; // uma célula de borda de cada lado
    this.velocidade = velocidade;
    this.viscosidade = viscosidade;
    const n = this.largura * (ny + 2);
    this.f = Array.from({ length: 9 }, () => new Float32Array(n));
    this.g = Array.from({ length: 9 }, () => new Float32Array(n));
    this.ux = new Float32Array(n);
    this.uy = new Float32Array(n);
    this.solido = new Uint8Array(n);
    this.vizinho = new Uint8Array(n); // fluido encostado em sólido
    this.vao = CX.map((_, k) => CX[k] + CY[k] * this.largura);
    this.tempos = new Float64Array(this.largura);
    this.forca = 0;
    this.altura = 0;
    this.reiniciar();
  }

  indice(x, y) { return x + 1 + (y + 1) * this.largura; }

  reiniciar() {
    const { largura, ny, velocidade: u } = this;
    for (let y = 0; y < ny + 2; y++) {
      for (let x = 0; x < largura; x++) {
        const i = x + y * largura;
        // Um desvio inicial quebra a simetria, para os redemoinhos surgirem logo. Ele sai com a corrente.
        const v = x > 0 ? 0.3 * u * Math.sin((4 * Math.PI * x) / largura) : 0;
        this.encher(i, this.solido[i] ? 0 : u, this.solido[i] ? 0 : v);
      }
    }
    this.passos = 0;
  }

  encher(i, ux, uy) {
    for (let k = 0; k < 9; k++) this.f[k][i] = this.g[k][i] = equilibrio(k, 1, ux, uy);
    this.ux[i] = ux;
    this.uy[i] = uy;
  }

  /** Troca os obstáculos: `dentro(x, y)` diz se o centro da célula é sólido. O escoamento continua de onde estava. */
  definirObstaculos(dentro) {
    const { nx, ny, largura, solido, vizinho, vao } = this;
    this.altura = 0;
    for (let y = 0; y < ny; y++) {
      let linha = false;
      for (let x = 0; x < nx; x++) {
        const i = this.indice(x, y);
        // As primeiras e últimas colunas ficam livres para a entrada e a saída da corrente.
        const s = x > 1 && x < nx - 3 && dentro(x + 0.5, y + 0.5) ? 1 : 0;
        if (s !== solido[i]) this.encher(i, 0, 0);
        solido[i] = s;
        linha ||= s === 1;
      }
      if (linha) this.altura++;
    }
    for (let x = 0; x < largura; x++) {
      solido[x] = solido[x + largura];
      solido[x + (ny + 1) * largura] = solido[x + ny * largura];
    }
    for (let y = 1; y <= ny; y++) {
      for (let x = 1; x <= nx; x++) {
        const i = x + y * largura;
        let v = 0;
        for (let k = 1; k < 9; k++) v |= solido[i - vao[k]];
        vizinho[i] = v;
      }
    }
  }

  bordas() {
    const { nx, ny, largura, f } = this;
    for (let y = 1; y <= ny; y++) {
      const i = nx + 1 + y * largura;
      const ux = Math.max(this.ux[i - 1], 0);
      const uy = this.uy[i - 1];
      for (const k of [3, 6, 7]) f[k][i] = equilibrio(k, 1, ux, uy);
    }
    const cima = ny * largura;
    for (let x = 0; x < largura; x++) {
      f[2][x] = f[4][x + largura]; f[5][x] = f[8][x + largura]; f[6][x] = f[7][x + largura];
      const i = x + cima;
      const b = i + largura;
      f[4][b] = f[2][i]; f[8][b] = f[5][i]; f[7][b] = f[6][i];
    }
  }

  passo() {
    this.bordas();
    const { nx, ny, largura: L, solido, vizinho, vao, ux: U, uy: V } = this;
    const [f0, f1, f2, f3, f4, f5, f6, f7, f8] = this.f;
    const [g0, g1, g2, g3, g4, g5, g6, g7, g8] = this.g;
    const { tempos } = this;
    const base = 3 * this.viscosidade + 0.5;
    for (let x = 1; x <= nx; x++) {
      const perto = Math.max(0, 1 - Math.min(x - 1, nx - x) / AMORTECE);
      tempos[x] = Math.max(base, base + (0.8 - base) * perto * perto);
    }
    let forca = 0;

    for (let y = 1; y <= ny; y++) {
      for (let x = 1, i = 1 + y * L; x <= nx; x++, i++) {
        if (solido[i]) continue;
        const a0 = f0[i];
        let a1 = f1[i - 1], a2 = f2[i - L], a3 = f3[i + 1], a4 = f4[i + L];
        let a5 = f5[i - 1 - L], a6 = f6[i + 1 - L], a7 = f7[i + 1 + L], a8 = f8[i - 1 + L];
        if (vizinho[i]) {
          // O que iria para dentro do obstáculo volta pelo mesmo caminho e o empurra.
          if (solido[i - vao[1]]) { a1 = f3[i]; forca -= 2 * a1; }
          if (solido[i - vao[2]]) a2 = f4[i];
          if (solido[i - vao[3]]) { a3 = f1[i]; forca += 2 * a3; }
          if (solido[i - vao[4]]) a4 = f2[i];
          if (solido[i - vao[5]]) { a5 = f7[i]; forca -= 2 * a5; }
          if (solido[i - vao[6]]) { a6 = f8[i]; forca += 2 * a6; }
          if (solido[i - vao[7]]) { a7 = f5[i]; forca += 2 * a7; }
          if (solido[i - vao[8]]) { a8 = f6[i]; forca -= 2 * a8; }
        }
        const rho = a0 + a1 + a2 + a3 + a4 + a5 + a6 + a7 + a8;
        let ux = (a1 + a5 + a8 - a3 - a6 - a7) / rho;
        let uy = (a2 + a5 + a6 - a4 - a7 - a8) / rho;
        U[i] = ux;
        V[i] = uy;

        const pxx = a1 + a3 + a5 + a6 + a7 + a8 - rho * (1 / 3 + ux * ux);
        const pyy = a2 + a4 + a5 + a6 + a7 + a8 - rho * (1 / 3 + uy * uy);
        const pxy = a5 + a7 - a6 - a8 - rho * ux * uy;
        let tau = tempos[x];
        const q2 = ux * ux + uy * uy;
        if (q2 > LIMITE * LIMITE) {
          // Jato em passagem quase fechada: segura a velocidade para a conta não divergir.
          const z = LIMITE / Math.sqrt(q2);
          ux *= z;
          uy *= z;
          tau = 1;
        }
        // Os redemoinhos menores que uma célula entram como viscosidade extra.
        tau = 0.5 * (tau + Math.sqrt(tau * tau + SUBMALHA * Math.sqrt(2 * (pxx * pxx + pyy * pyy + 2 * pxy * pxy)) / rho));
        const wp = 0.5 / tau;
        const wm = 0.5 / (0.25 / (tau - 0.5) + 0.5);

        // Cada par de direções opostas relaxa em uma parte simétrica e uma antissimétrica.
        const c = 1 - 1.5 * (ux * ux + uy * uy);
        const r1 = rho / 9;
        const r2 = rho / 36;
        g0[i] = a0 - 2 * wp * (a0 - 4 * r1 * c);
        let s = wp * (a1 + a3 - 2 * r1 * (c + 4.5 * ux * ux));
        let d = wm * (a1 - a3 - 6 * r1 * ux);
        g1[i] = a1 - s - d; g3[i] = a3 - s + d;
        s = wp * (a2 + a4 - 2 * r1 * (c + 4.5 * uy * uy));
        d = wm * (a2 - a4 - 6 * r1 * uy);
        g2[i] = a2 - s - d; g4[i] = a4 - s + d;
        const p = ux + uy;
        s = wp * (a5 + a7 - 2 * r2 * (c + 4.5 * p * p));
        d = wm * (a5 - a7 - 6 * r2 * p);
        g5[i] = a5 - s - d; g7[i] = a7 - s + d;
        const q = uy - ux;
        s = wp * (a6 + a8 - 2 * r2 * (c + 4.5 * q * q));
        d = wm * (a6 - a8 - 6 * r2 * q);
        g6[i] = a6 - s - d; g8[i] = a8 - s + d;
      }
    }
    [this.f, this.g] = [this.g, this.f];
    this.forca = forca;
    this.passos++;
  }

  /** Falso se a conta divergiu. */
  saudavel() {
    for (let i = 0; i < this.ux.length; i += 7) {
      if (!(Math.abs(this.ux[i]) < 0.5 && Math.abs(this.uy[i]) < 0.5)) return false;
    }
    return true;
  }

  get reynolds() { return (this.velocidade * this.altura) / this.viscosidade; }

  get arrasto() { return this.altura ? (2 * this.forca) / (this.velocidade ** 2 * this.altura) : 0; }
}
