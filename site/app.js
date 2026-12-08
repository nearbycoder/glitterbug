// GLITTERBUG website. No trackers, no libraries.
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const calm = matchMedia('(prefers-reduced-motion: reduce)');

// ---------------- the top bar hides while you scroll down ----------------
{
  const bar = $('#bar');
  let last = scrollY;
  addEventListener('scroll', () => {
    const y = scrollY;
    bar.classList.toggle('away', y > 300 && y > last + 4);
    if (y < last - 4 || y < 300) bar.classList.remove('away');
    last = y;
  }, { passive: true });
  bar.addEventListener('focusin', () => bar.classList.remove('away'));
}

// ---------------- your platform's download is highlighted ----------------
{
  const ua = navigator.userAgent;
  const ios = /iPhone|iPad|iPod/.test(ua) || (navigator.maxTouchPoints > 1 && /Macintosh/.test(ua));
  const os = /Android/i.test(ua) ? 'android' : ios ? null : /Mac/.test(ua) ? 'mac' : /Win/.test(ua) ? 'win' : /Linux|X11/.test(ua) ? 'linux' : null;
  if (os) $$(`[data-os="${os}"]`).forEach(a => a.classList.add('mine'));
}

// ---------------- one-tap copy for DroidDeck's Add -> GitHub flow ----------------
{
  $$('[data-copy]').forEach(btn => {
    const label = btn.textContent;
    btn.addEventListener('click', () => {
      const text = btn.dataset.copy;
      const done = () => {
        btn.textContent = 'Copied ' + text;
        btn.classList.add('copied');
        clearTimeout(btn._t);
        btn._t = setTimeout(() => { btn.textContent = label; btn.classList.remove('copied'); }, 2400);
      };
      const fallback = () => {
        const ta = Object.assign(document.createElement('textarea'), { value: text, style: 'position:fixed;opacity:0' });
        document.body.append(ta); ta.select(); try { document.execCommand('copy'); } catch {} ta.remove(); done();
      };
      if (navigator.clipboard?.writeText) navigator.clipboard.writeText(text).then(done, fallback);
      else fallback();
    });
  });
}

// ---------------- confetti in the hero ----------------
{
  const cv = $('#confetti'), ctx = cv.getContext('2d');
  const colors = ['#ff8fc7', '#76e6c4', '#b99cff', '#ffd86b', '#8fd3ff', '#fff7ec'];
  let w = 0, h = 0, bits = [], on = true, raf = 0;
  const make = (anyY) => ({
    x: Math.random() * w, y: anyY ? Math.random() * h : -20, s: 4 + Math.random() * 7, c: colors[Math.random() * colors.length | 0],
    vy: 18 + Math.random() * 34, vx: -8 + Math.random() * 16, a: Math.random() * 6.3, va: -2 + Math.random() * 4,
    k: Math.random() < .55 ? 0 : Math.random() < .5 ? 1 : 2, ph: Math.random() * 6.3,
  });
  const size = () => {
    const r = Math.min(devicePixelRatio || 1, 2);
    w = cv.clientWidth; h = cv.clientHeight;
    cv.width = w * r; cv.height = h * r; ctx.setTransform(r, 0, 0, r, 0, 0);
    const n = Math.round(Math.min(90, w * h / 16000));
    bits = Array.from({ length: n }, () => make(true));
  };
  const draw = (b, t) => {
    ctx.save();
    ctx.translate(b.x + Math.sin(t * .8 + b.ph) * 10, b.y);
    ctx.rotate(b.a);
    ctx.fillStyle = b.c;
    ctx.globalAlpha = .9;
    if (b.k === 0) { ctx.scale(1, Math.abs(Math.cos(t * 2 + b.ph)) + .2); ctx.fillRect(-b.s / 2, -b.s / 4, b.s, b.s / 2); }
    else if (b.k === 1) { ctx.beginPath(); ctx.arc(0, 0, b.s / 3, 0, 6.3); ctx.fill(); }
    else { // a four-point sparkle
      const s = b.s * .8;
      ctx.beginPath(); ctx.moveTo(0, -s); ctx.quadraticCurveTo(0, 0, s, 0); ctx.quadraticCurveTo(0, 0, 0, s);
      ctx.quadraticCurveTo(0, 0, -s, 0); ctx.quadraticCurveTo(0, 0, 0, -s); ctx.fill();
    }
    ctx.restore();
  };
  let prev = 0;
  const tick = (ms) => {
    const t = ms / 1000, dt = Math.min(.05, t - prev || 0);
    prev = t;
    ctx.clearRect(0, 0, w, h);
    for (const b of bits) {
      b.y += b.vy * dt; b.x += b.vx * dt; b.a += b.va * dt;
      if (b.y > h + 20) Object.assign(b, make(false));
      draw(b, t);
    }
    raf = on ? requestAnimationFrame(tick) : 0;
  };
  const start = () => {
    if (calm.matches) { cancelAnimationFrame(raf); raf = 0; ctx.clearRect(0, 0, w, h); bits.forEach(b => draw(b, 0)); return; }
    if (!raf && on) raf = requestAnimationFrame(tick);
  };
  size();
  addEventListener('resize', () => { size(); start(); });
  new IntersectionObserver(([e]) => { on = e.isIntersecting; start(); }).observe(cv);
  calm.addEventListener?.('change', start);
  start();
}

// ---------------- things slide in as they arrive ----------------
{
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
  }), { rootMargin: '0px 0px -8% 0px' });
  $$('.reveal').forEach(el => io.observe(el));
}

// ---------------- the trailer arrives with a release; until then, say so ----------------
{
  const tv = $('#tv'), video = $('#trailer-video');
  const missing = () => tv.classList.add('no-trailer');
  video.querySelector('source').addEventListener('error', missing);
  if (location.protocol === 'file:') missing();
  else fetch('trailer.mp4', { method: 'HEAD' }).then(r => {
    const type = r.headers.get('content-type') || '';
    if (!r.ok || type.includes('text/html')) missing();
  }).catch(missing);
}

// ---------------- M.O.P. says things ----------------
{
  const LINES = [ // from game/Assets/Scripts/Core/Talk.cs
    "Welcome to Pompom, Technician! I'm M.O.P., your supervisor. The universe had its birthday party here, and now look at it.",
    'Hold <kbd>Fire</kbd> to sweep. Your TidyCorp-issue toothbrush is small, but it believes in you.',
    'Ten clean plots, please. A garden is just a lot of plots that stopped arguing.',
    "A Bunbot! They're hard-working, loyal, and only mildly sentient.",
    "Liftoff! Now that network pays you while you sleep. Not that you sleep. TidyCorp doesn't allow it.",
    'Sequins! Shiny AND profitable. My two favourite things.',
    "A Fuser presses glitter and sequins into disco gems, worth seven times as much. It's very loud. I love it.",
    'A quarter shiny! The Party Planet has noticed. They sent a fruit basket. I ate it.',
    "TidyCorp motto: 'If it sparkles, it's ours.' Legally, that's been challenged.",
    'I used to be a regular mop. Then I applied myself.',
    'A party float! These things were driven by the most famous guests in the universe. Badly.',
    "Bunbots are cute, but they're also employees. Please don't pet them during work hours.",
    "Did you know Pompom is the 4,000th most popular party planet? We're on the up.",
    "Glitter is forever. That's why we have to keep sweeping.",
  ];
  const q = $('#quote'), dots = $('#q-dots'), box = $('#quotes');
  dots.innerHTML = LINES.map(() => '<i></i>').join('');
  let i = 0, timer = 0, hover = false;
  const show = (n) => {
    i = (n + LINES.length) % LINES.length;
    q.classList.add('out');
    setTimeout(() => { q.innerHTML = LINES[i]; q.classList.remove('out'); }, calm.matches ? 0 : 220);
    $$('i', dots).forEach((d, k) => d.classList.toggle('on', k === i));
  };
  const auto = () => {
    clearInterval(timer);
    if (!calm.matches) timer = setInterval(() => { if (!hover && !document.hidden) show(i + 1); }, 7000);
  };
  $('#q-prev').onclick = () => { show(i - 1); auto(); };
  $('#q-next').onclick = () => { show(i + 1); auto(); };
  box.addEventListener('pointerenter', () => hover = true);
  box.addEventListener('pointerleave', () => hover = false);
  box.addEventListener('focusin', () => hover = true);
  box.addEventListener('focusout', () => hover = false);
  show(0); auto();

  // The hero bubble swaps between a few of the opening lines.
  const say = $('#hero-say'), HERO = [1, 0, 9, 8];
  let h = 0;
  if (!calm.matches) setInterval(() => {
    if (document.hidden) return;
    h = (h + 1) % HERO.length;
    say.style.opacity = 0;
    setTimeout(() => { say.innerHTML = LINES[HERO[h]]; say.style.opacity = 1; }, 300);
  }, 8000);
}

// ---------------- the finale stays blurred until you ask ----------------
{
  const peek = $('#peek'), btn = $('#peek-btn');
  btn.addEventListener('click', () => {
    const img = $('img', peek);
    const sharp = new Image();
    sharp.onload = () => { img.src = sharp.src; img.classList.remove('blur'); img.alt = 'Pompom shining like a giant mirror ball, as party ships arrive'; peek.classList.add('open'); };
    sharp.src = 'img/shots/end_5.webp';
  });
}

// ---------------- controls tabs ----------------
{
  const tabs = $$('[role=tab]');
  const pick = (t) => tabs.forEach(b => {
    const on = b === t;
    b.setAttribute('aria-selected', on);
    b.tabIndex = on ? 0 : -1;
    $('#' + b.getAttribute('aria-controls')).hidden = !on;
  });
  tabs.forEach((t, k) => {
    t.addEventListener('click', () => pick(t));
    t.addEventListener('keydown', e => {
      const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
      if (!d) return;
      const n = tabs[(k + d + tabs.length) % tabs.length];
      pick(n); n.focus();
    });
  });
  // Show touch controls first on a touch-only device.
  if (matchMedia('(hover: none) and (pointer: coarse)').matches) pick($('#t-touch'));
}

// ---------------- screenshot lightbox ----------------
{
  const dlg = $('#lightbox'), img = $('#lb-img'), cap = $('#lb-cap');
  let set = [], at = 0;
  const open = (list, k) => {
    set = list; at = k;
    show();
    if (!dlg.open) dlg.showModal();
  };
  const show = () => {
    const b = set[at];
    img.src = b.dataset.full;
    img.alt = $('img', b).alt;
    cap.textContent = b.dataset.caption || '';
  };
  const step = (d) => { at = (at + d + set.length) % set.length; show(); };
  $$('.shot').forEach(b => b.addEventListener('click', () => {
    const group = b.closest('.grid') ? $$('.grid .shot') : $$('.shot', b.closest('.pics'));
    open(group, group.indexOf(b));
  }));
  $('#lb-close').onclick = () => dlg.close();
  $('#lb-prev').onclick = () => step(-1);
  $('#lb-next').onclick = () => step(1);
  let swiped = false;
  dlg.addEventListener('click', e => { if (e.target === dlg && !swiped) dlg.close(); swiped = false; });
  dlg.addEventListener('keydown', e => {
    if (e.key === 'ArrowRight') step(1);
    if (e.key === 'ArrowLeft') step(-1);
  });
  let x0 = null;
  dlg.addEventListener('pointerdown', e => { x0 = e.clientX; });
  dlg.addEventListener('pointerup', e => {
    swiped = x0 !== null && Math.abs(e.clientX - x0) > 50;
    if (swiped) step(e.clientX < x0 ? 1 : -1);
    x0 = null;
  });
  dlg.addEventListener('close', () => img.removeAttribute('src'));
}
