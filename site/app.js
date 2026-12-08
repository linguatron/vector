/* Вектор — скрипты сайта: тема, поиск, оглавление, анимация поля направлений. */
(function () {
  'use strict';
  const root = document.documentElement;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- тема ---------- */
  const btn = document.getElementById('theme');
  if (btn) {
    btn.addEventListener('click', () => {
      const next = root.dataset.theme === 'light' ? 'dark' : 'light';
      root.dataset.theme = next;
      try { localStorage.setItem('theme', next); } catch (e) { /* приватный режим */ }
    });
  }

  /* ---------- появление карточек при прокрутке ---------- */
  const reveals = document.querySelectorAll('.reveal');
  if (reveals.length && !reduced && 'IntersectionObserver' in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
    }, { rootMargin: '0px 0px -6% 0px', threshold: 0 });
    reveals.forEach((el) => io.observe(el));
  } else {
    reveals.forEach((el) => el.classList.add('in'));
  }

  /* ---------- поиск по проектам на главной ---------- */
  const q = document.getElementById('q');
  if (q) {
    const cards = Array.from(document.querySelectorAll('.dir'));
    const count = document.getElementById('count');
    const empty = document.getElementById('empty');
    const norm = (s) => s.toLowerCase().replace(/ё/g, 'е').trim();
    const apply = () => {
      const v = norm(q.value);
      let shown = 0, hits = 0;
      cards.forEach((card) => {
        const chips = card.querySelectorAll('.chip');
        if (!v) {
          card.hidden = false; shown++;
          chips.forEach((c) => c.classList.remove('hit', 'dim'));
          return;
        }
        let any = false;
        chips.forEach((c) => {
          const hit = norm(c.dataset.s || c.textContent).includes(v);
          c.classList.toggle('hit', hit);
          c.classList.toggle('dim', !hit);
          if (hit) { any = true; hits++; }
        });
        const inCard = norm(card.dataset.s || '').includes(v);
        card.hidden = !(any || inCard);
        if (!card.hidden) shown++;
      });
      if (count) count.textContent = v ? (hits ? `${hits} проект${plural(hits)}` : '') : '';
      if (empty) empty.hidden = shown > 0;
      if (window.location.hash !== '#directions' && v) history.replaceState(null, '', '#directions');
    };
    const plural = (n) => { const m = n % 10, h = n % 100; if (m === 1 && h !== 11) return ''; if (m >= 2 && m <= 4 && (h < 10 || h >= 20)) return 'а'; return 'ов'; };
    q.addEventListener('input', apply);
    q.addEventListener('keydown', (e) => { if (e.key === 'Escape') { q.value = ''; apply(); } });
    document.addEventListener('keydown', (e) => {
      if (e.key === '/' && document.activeElement !== q && !/input|textarea/i.test(document.activeElement.tagName)) { e.preventDefault(); q.focus(); }
    });
  }

  /* ---------- подсветка текущего раздела в оглавлении ---------- */
  const toc = document.querySelector('.toc');
  if (toc && 'IntersectionObserver' in window) {
    const links = Array.from(toc.querySelectorAll('a[href^="#"]'));
    const map = new Map(links.map((a) => [a.getAttribute('href').slice(1), a]));
    const targets = Array.from(map.keys()).map((id) => document.getElementById(id)).filter(Boolean);
    let current = null;
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) {
          if (current) current.classList.remove('on');
          current = map.get(e.target.id);
          if (current) { current.classList.add('on'); current.scrollIntoView({ block: 'nearest' }); }
        }
      });
    }, { rootMargin: '-15% 0px -70% 0px', threshold: 0 });
    targets.forEach((t) => io.observe(t));
  }

  /* ---------- поле направлений: частицы, текущие вдоль векторного поля ---------- */
  const canvas = document.getElementById('field');
  if (canvas) {
    const ctx = canvas.getContext('2d');
    let w = 0, h = 0, pts = [], raf = 0, t = Math.random() * 100, running = false;
    const isDark = () => root.dataset.theme !== 'light';

    const spawn = () => ({ x: Math.random() * w, y: Math.random() * h, life: 80 + Math.random() * 220, hue: 200 + Math.random() * 160, sp: 0.9 + Math.random() * 1.3 });
    const angle = (x, y, tt) => {
      const s = 0.0021;
      return Math.sin(x * s + tt * 0.5) * 1.35 + Math.cos(y * s * 1.27 - tt * 0.37) * 1.1 + Math.sin((x + y) * s * 0.55 + tt * 0.21) * 0.9;
    };
    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = canvas.clientWidth; h = canvas.clientHeight;
      canvas.width = Math.floor(w * dpr); canvas.height = Math.floor(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const n = Math.max(120, Math.min(460, Math.floor((w * h) / 2600)));
      pts = Array.from({ length: n }, spawn);
      ctx.fillStyle = isDark() ? '#0a0c11' : '#f6f7fa';
      ctx.fillRect(0, 0, w, h);
    };
    const step = (fade) => {
      t += 0.0045;
      const dark = isDark();
      ctx.fillStyle = dark ? `rgba(10,12,17,${fade})` : `rgba(246,247,250,${fade})`;
      ctx.fillRect(0, 0, w, h);
      ctx.lineWidth = 1.25;
      for (const p of pts) {
        const a = angle(p.x, p.y, t);
        const nx = p.x + Math.cos(a) * 1.7 * p.sp, ny = p.y + Math.sin(a) * 1.7 * p.sp;
        const hue = (p.hue + t * 25) % 360;
        ctx.strokeStyle = dark ? `hsla(${hue},85%,66%,0.6)` : `hsla(${hue},70%,45%,0.5)`;
        ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(nx, ny); ctx.stroke();
        p.x = nx; p.y = ny; p.life -= 1;
        if (p.life <= 0 || p.x < -4 || p.y < -4 || p.x > w + 4 || p.y > h + 4) Object.assign(p, spawn());
      }
    };
    const loop = () => { if (!running) return; step(0.07); raf = requestAnimationFrame(loop); };
    const start = () => { if (running) return; running = true; cancelAnimationFrame(raf); raf = requestAnimationFrame(loop); };
    const stop = () => { running = false; cancelAnimationFrame(raf); };

    resize();
    let rt; window.addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(resize, 120); });
    if (btn) btn.addEventListener('click', () => { ctx.fillStyle = isDark() ? '#0a0c11' : '#f6f7fa'; ctx.fillRect(0, 0, w, h); });

    if (reduced) {
      for (let i = 0; i < 260; i++) step(0.0);
    } else {
      new IntersectionObserver(([e]) => { if (e.isIntersecting && !document.hidden) start(); else stop(); }).observe(canvas);
      document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); else start(); });
    }
  }
})();
