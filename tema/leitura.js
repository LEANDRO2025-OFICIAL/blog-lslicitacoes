const movimento = window.matchMedia('(prefers-reduced-motion: no-preference)');
function ajustarMovimento() {
  document.documentElement.classList.toggle('mov', movimento.matches);
}
ajustarMovimento();
movimento.addEventListener('change', ajustarMovimento);

const texto = document.querySelector('.post .texto');
if (texto) {
  const barra = document.createElement('progress');
  barra.setAttribute('aria-label', 'Progresso de leitura');
  barra.value = 0;
  document.body.prepend(barra);

  const indice = document.querySelector('.indice details');
  const links = [...document.querySelectorAll('.indice a')];
  const titulos = links.map(link => document.getElementById(link.hash.slice(1)));
  if (indice) {
    const desktop = window.matchMedia('(min-width: 64rem)');
    function ajustarIndice() {
      indice.open = desktop.matches;
    }
    ajustarIndice();
    desktop.addEventListener('change', ajustarIndice);
  }

  let atual = -1;
  function atualizarLeitura() {
    const fim = texto.getBoundingClientRect().bottom + window.scrollY;
    const distancia = fim - window.innerHeight;
    barra.value = distancia > 0 ? Math.min(1, Math.max(0, window.scrollY / distancia)) : 1;

    let ativo = -1;
    titulos.forEach((titulo, i) => {
      if (titulo.getBoundingClientRect().top <= window.innerHeight * 0.25) ativo = i;
    });
    if (atual !== ativo) {
      links[atual]?.removeAttribute('aria-current');
      links[ativo]?.setAttribute('aria-current', 'location');
      atual = ativo;
    }
  }
  atualizarLeitura();
  window.addEventListener('scroll', atualizarLeitura, { passive: true });
  window.addEventListener('resize', atualizarLeitura);
  window.addEventListener('load', atualizarLeitura);
  indice?.addEventListener('toggle', atualizarLeitura);
}

// A imagem de cada texto se revela uma vez, ao entrar na tela.
if (movimento.matches && 'IntersectionObserver' in window) {
  const olho = new IntersectionObserver(entradas => {
    for (const { isIntersecting, target } of entradas) {
      if (!isIntersecting) continue;
      olho.unobserve(target);
      target.classList.add('gravada');
      setTimeout(() => target.classList.remove('a-gravar', 'gravada'), 2300);
    }
  }, { threshold: 0.15 });
  for (const img of document.querySelectorAll('img.gravura')) {
    img.classList.add('a-gravar');
    olho.observe(img);
  }
}
