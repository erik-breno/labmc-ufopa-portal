// Comportamento visual comum às páginas públicas: cenas 3D, inclinação dos cartões,
// item ativo do menu e transições. Sem este arquivo, o conteúdo continua legível.
(() => {
  const CENAS = document.currentScript.dataset.cenas;
  const semMovimento = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const economizar = semMovimento || Boolean(navigator.connection?.saveData);
  const paginaCarregada = new Promise(ok => {
    if (document.readyState === 'complete') ok();
    else window.addEventListener('load', ok, { once: true });
  });
  let pacote;

  // Legenda de cada cena, usada no início e nas páginas de projeto.
  window.TEXTOS_CENA = {
    rio: 'Encontro das águas do Tapajós e do Amazonas. As ondas são calculadas agora, no seu navegador. Toque na água para guiar o barco.',
    gpu: 'Cada bloco é uma tarefa, e a GPU faz centenas ao mesmo tempo. Toque para disparar um cálculo.',
    viga: 'Viga presa em uma ponta: as cores quentes mostram onde a tensão é maior. Mova o ponteiro para deslocar a carga.',
    dados: 'Descida do gradiente: cada esfera procura o ponto de menor erro, como um modelo que aprende. Toque para soltar uma.'
  };

  // Liga uma cena 3D a uma área com <canvas>. O pacote só é baixado quando a área
  // se aproxima da tela; até lá (ou sem WebGL) fica a imagem da própria cena.
  window.ligarCena = (area, nome, { aoAbrir, ...opcoes } = {}) => {
    const canvas = area.querySelector('canvas');
    const imagem = area.querySelector('img');
    const cena = { palco: null, nome, rodando: !economizar };
    let abrindo;
    cena.abrir = () => (abrindo ||= (pacote ||= import(CENAS)).then(m => {
      cena.palco = m.iniciar(canvas, cena.nome, opcoes);
      cena.palco.pausar(!cena.rodando);
      area.classList.add('pronto');
      aoAbrir?.(cena.palco);
    }).catch(() => { cena.falhou = true; }));
    cena.mostrar = n => {
      cena.nome = n;
      if (cena.palco) cena.palco.mostrar(n);
      else if (imagem) imagem.src = imagem.src.replace(/[\w-]+\.webp.*$/, `${n}.webp`);
    };
    cena.alternar = () => {
      cena.rodando = !cena.rodando;
      if (cena.palco) cena.palco.pausar(!cena.rodando);
      else cena.abrir();
      return cena.rodando;
    };
    if (!economizar) {
      const vigia = new IntersectionObserver(([e]) => {
        if (!e.isIntersecting) return;
        vigia.disconnect();
        paginaCarregada.then(cena.abrir);
      }, { rootMargin: '250px' });
      vigia.observe(area);
    }
    return cena;
  };

  // Troca de conteúdo com transição suave, quando o navegador oferece.
  window.transitar = mudar => {
    if (semMovimento || document.hidden || !document.startViewTransition) return mudar();
    const t = document.startViewTransition(mudar);
    // Um segundo clique interrompe a animação anterior; a troca acontece do mesmo jeito.
    t.ready.catch(() => {});
    t.finished.catch(() => {});
  };

  // Cartões com [data-inclina] acompanham o ponteiro em perspectiva.
  if (!semMovimento && window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
    document.addEventListener('pointermove', e => {
      const cartao = e.target.closest?.('[data-inclina]');
      if (!cartao) return;
      const r = cartao.getBoundingClientRect();
      cartao.style.setProperty('--ry', `${((e.clientX - r.left) / r.width - 0.5) * 9}deg`);
      cartao.style.setProperty('--rx', `${(0.5 - (e.clientY - r.top) / r.height) * 7}deg`);
    }, { passive: true });
    document.addEventListener('pointerout', e => {
      const cartao = e.target.closest?.('[data-inclina]');
      if (!cartao || cartao.contains(e.relatedTarget)) return;
      cartao.style.removeProperty('--ry');
      cartao.style.removeProperty('--rx');
    });
  }

  // Marca no menu a seção que está na tela.
  const links = [...document.querySelectorAll('.nav-link[href^="#"]')];
  if (links.length) {
    const vigia = new IntersectionObserver(entradas => {
      for (const e of entradas) {
        if (!e.isIntersecting) continue;
        links.forEach(a => a.classList.toggle('ativo', a.hash === `#${e.target.id}`));
      }
    }, { rootMargin: '-45% 0px -50% 0px' });
    document.querySelectorAll('main > section[id]').forEach(s => vigia.observe(s));
  }
})();
