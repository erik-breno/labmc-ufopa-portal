import assert from 'node:assert/strict';
import test from 'node:test';
import { Escoamento } from '../../static/js/fluido.js';

const cilindro = viscosidade => {
  const e = new Escoamento(210, 76, { viscosidade });
  e.definirObstaculos((x, y) => Math.hypot(x - 52.5, y - 38) <= 7.5);
  e.reiniciar();
  return e;
};
const avancar = (e, n) => { for (let i = 0; i < n; i++) e.passo(); };

test('sem obstáculo a corrente segue uniforme e sem arrasto', () => {
  const e = new Escoamento(120, 60);
  avancar(e, 3000);
  assert.ok(Math.abs(e.ux[e.indice(60, 30)] - 0.1) < 0.003);
  assert.equal(e.arrasto, 0);
  assert.equal(e.reynolds, 0);
});

test('cilindro em fluido viscoso: escoamento permanente', () => {
  const e = cilindro(0.1);
  avancar(e, 5000);
  const v = e.uy[e.indice(98, 38)];
  avancar(e, 500);
  assert.ok(Math.abs(e.uy[e.indice(98, 38)] - v) < 1e-3);
  assert.ok(e.arrasto > 2.5 && e.arrasto < 4, e.arrasto);
});

test('cilindro em fluido fino: redemoinhos na frequência conhecida', () => {
  const e = cilindro(0.02);
  avancar(e, 4000);
  const subidas = [];
  let antes = 0, arrasto = 0;
  for (let t = 0; t < 3000; t++) {
    e.passo();
    arrasto += e.arrasto / 3000;
    const v = e.uy[e.indice(98, 38)];
    if (antes < 0 && v >= 0) subidas.push(t);
    antes = v;
  }
  // Em canal com 20% da altura ocupada, os valores ficam um pouco acima dos de corrente livre (0,16 e 1,4).
  const strouhal = (15 / 0.1) * (subidas.length - 1) / (subidas.at(-1) - subidas[0]);
  assert.ok(strouhal > 0.15 && strouhal < 0.21, strouhal);
  assert.ok(arrasto > 1.3 && arrasto < 2, arrasto);
});

test('desenhos extremos não fazem a conta divergir', () => {
  const e = new Escoamento(160, 70, { viscosidade: 0.008 });
  let semente = 7;
  const sorteio = n => ((semente = (semente * 48271) % 2147483647) / 2147483647) * n;
  for (let rodada = 0; rodada < 6; rodada++) {
    const blocos = Array.from({ length: 8 }, () => [sorteio(160), sorteio(70), 1 + sorteio(7), sorteio(25)]);
    e.definirObstaculos((x, y) => blocos.some(([a, b, r, l]) => Math.hypot(x - a, y - b - Math.max(-l, Math.min(l, y - b))) < r));
    avancar(e, 600);
    assert.ok(e.saudavel());
  }
  e.definirObstaculos(x => x > 60 && x < 64);
  avancar(e, 2000);
  assert.ok(e.saudavel());
});
