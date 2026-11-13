/* CJ-PROJECT | progressive motion (sem bibliotecas ou chamadas de rede) */
(() => {
  'use strict';

  const root = document.documentElement;
  const motionPreference = window.matchMedia?.('(prefers-reduced-motion: reduce)');
  if (motionPreference?.matches) return;

  const path = window.location.pathname;
  const landing = path === '/' || path.endsWith('/index.html');
  root.dataset.motionPage = landing ? 'landing' : 'banking';

  const landingSelectors = [
    '.hero > div',
    '.pillars .pillar',
    '.section-head',
    '.features .feature',
    '.observability > div',
    '.cta > *',
    '.site-footer .footer-inner'
  ];
  const bankingSelectors = [
    '.login-container',
    '.first-access-container',
    '.main-content > section',
    '.main-content .page-header',
    '.main-content .account-card',
    '.main-content .balance-summary',
    '.main-content .shortcuts-section',
    '.main-content .profile-card',
    '.main-content .payment-panel',
    '.main-content .transfer-panel',
    '.main-content .panel',
    '.main-content .security-notice'
  ];

  const selectors = landing ? landingSelectors : bankingSelectors;
  const elements = [...document.querySelectorAll(selectors.join(', '))]
    .filter(element => !element.closest('[hidden]'));

  const show = element => element.classList.add('is-visible');
  for (let i = 0; i < elements.length; i += 1) {
    const element = elements[i];
    element.classList.add('motion-reveal');
    element.style.setProperty('--cj-delay', String(Math.min(i % 5, 4) * 55) + 'ms');
  }

  root.classList.add('motion-enabled');

  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        show(entry.target);
        observer.unobserve(entry.target);
      });
    }, { threshold: .08, rootMargin: '0px 0px -5% 0px' });
    elements.forEach(element => observer.observe(element));
  } else {
    elements.forEach(show);
  }

  // A landing é o único lugar com efeitos ambientais; telas transacionais
  // recebem apenas efeitos de entrada e feedback visual.
  if (!landing) return;

  // Barra de leitura: transform em vez de width para evitar layout/reflow.
  const progress = document.createElement('div');
  progress.className = 'cj-scroll-progress';
  progress.setAttribute('aria-hidden', 'true');
  document.body.appendChild(progress);

  let scheduled = false;
  const updateProgress = () => {
    scheduled = false;
    const total = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
    const ratio = total ? Math.min(1, Math.max(0, window.scrollY / total)) : 0;
    progress.style.setProperty('--cj-scroll-progress', String(ratio));
  };
  const scheduleProgress = () => {
    if (scheduled) return;
    scheduled = true;
    window.requestAnimationFrame(updateProgress);
  };
  window.addEventListener('scroll', scheduleProgress, { passive: true });
  window.addEventListener('resize', scheduleProgress, { passive: true });
  scheduleProgress();

  // Parallax deliberadamente curto e restrito a ponteiros de precisão.
  const hero = document.querySelector('.hero-visual');
  if (hero && window.matchMedia?.('(hover: hover) and (pointer: fine)').matches) {
    let frame = 0;
    hero.addEventListener('pointermove', event => {
      const rect = hero.getBoundingClientRect();
      const x = ((event.clientX - rect.left) / rect.width - .5) * 10;
      const y = ((event.clientY - rect.top) / rect.height - .5) * 8;
      if (frame) window.cancelAnimationFrame(frame);
      frame = window.requestAnimationFrame(() => {
        hero.style.setProperty('--cj-parallax-x', x.toFixed(2) + 'px');
        hero.style.setProperty('--cj-parallax-y', y.toFixed(2) + 'px');
        frame = 0;
      });
    }, { passive: true });
    hero.addEventListener('pointerleave', () => {
      if (frame) window.cancelAnimationFrame(frame);
      frame = 0;
      hero.style.setProperty('--cj-parallax-x', '0px');
      hero.style.setProperty('--cj-parallax-y', '0px');
    });
  }
})();
