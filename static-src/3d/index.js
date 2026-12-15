// Entrada do pacote 3D: `npm run 3d` gera static/js/cenas3d.js.
import { Palco } from './palco.js';
import { criarRio } from './rio.js';
import { criarGpu, criarViga, criarDados } from './bancada.js';
import { criarSala } from './sala.js';
import { criarRobo } from './robo.js';

const CENAS = { rio: criarRio, gpu: criarGpu, viga: criarViga, dados: criarDados, sala: criarSala, robo: criarRobo };

export function iniciar(canvas, nome, opcoes) {
  const palco = new Palco(canvas, opcoes);
  const prontas = {};
  palco.mostrar = n => {
    palco.usar(prontas[n] ||= CENAS[n]());
    return palco.cena;
  };
  palco.mostrar(nome);
  canvas.palco = palco;
  return palco;
}
