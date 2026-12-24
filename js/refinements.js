/* Keyboard-complete profile tabs and truthful email preparation. */
(() => {
  document.querySelectorAll('.tabs-nav').forEach((nav, groupIndex) => {
    nav.setAttribute('role', 'tablist');
    nav.setAttribute('aria-label', siteLabel('Podaci o psu', 'Dog records'));
    const tabs = [...nav.querySelectorAll('.tab-btn')];
    const sync = () => tabs.forEach(tab => {
      const active = tab.classList.contains('active');
      tab.setAttribute('aria-selected', String(active));
      tab.tabIndex = active ? 0 : -1;
    });
    tabs.forEach((tab, index) => {
      const panel = nav.closest('.dog-tabs')?.querySelector(`#tab-${tab.dataset.tab}`);
      if (!panel) return;
      tab.id = `profile-tab-${groupIndex}-${index}`;
      tab.setAttribute('role', 'tab');
      tab.setAttribute('aria-controls', panel.id);
      panel.setAttribute('role', 'tabpanel');
      panel.setAttribute('aria-labelledby', tab.id);
      panel.tabIndex = 0;
      tab.addEventListener('click', sync);
      tab.addEventListener('keydown', event => {
        let next;
        if (event.key === 'ArrowRight') next = (index + 1) % tabs.length;
        if (event.key === 'ArrowLeft') next = (index + tabs.length - 1) % tabs.length;
        if (event.key === 'Home') next = 0;
        if (event.key === 'End') next = tabs.length - 1;
        if (next !== undefined) { event.preventDefault(); tabs[next].click(); tabs[next].focus(); }
      });
    });
    sync();
  });
  const form = document.querySelector('#email-composer');
  if (form) {
    const status = form.querySelector('[role="status"]');
    const draft = () => {
      const values = new FormData(form);
      return `Name: ${values.get('name')}\nEmail: ${values.get('email')}\n\n${values.get('message')}`;
    };
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (!form.reportValidity()) return;
      const subject = form.querySelector('[name="subject"]').value.trim();
      window.location.href = `mailto:sanjaimatej@gmail.com?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(draft())}`;
      status.textContent = siteLabel('Otvara se vaš program za e-poštu. Pregledajte poruku i pošaljite je ondje. Ako se ništa ne otvori, kopirajte tekst i pošaljite ga na sanjaimatej@gmail.com. Poruka još nije poslana.', 'Your email app is opening. Review and send the message there. If nothing opens, copy the draft and email sanjaimatej@gmail.com. The message has not been sent yet.');
    });
    form.querySelector('[data-copy-draft]').addEventListener('click', async () => {
      if (!form.reportValidity()) return;
      try {
        await navigator.clipboard.writeText(draft());
        status.textContent = siteLabel('Tekst je kopiran. Zalijepite ga u svoju e-poštu i pošaljite na sanjaimatej@gmail.com.', 'Draft copied. Paste it into your email app and send it to sanjaimatej@gmail.com.');
      } catch {
        status.textContent = siteLabel('Kopiranje nije uspjelo. Označite tekst poruke i kopirajte ga ručno.', 'Copying was unavailable. Select your message and copy it manually.');
      }
    });
  }
  document.querySelectorAll('.home-carousel').forEach((carousel, position) => {
    const slides = [...carousel.querySelectorAll('.home-carousel-slides img')];
    const dots = [...carousel.querySelectorAll('[data-slide-to]')];
    const count = carousel.querySelector('.home-carousel-count');
    const toggle = carousel.querySelector('[data-carousel-pause]');
    const stage = carousel.querySelector('.home-carousel-slides');
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    let index = 0;
    let paused = motion.matches;
    let timer;
    let transitioning = false;
    let firstSwap = true;
    const firstDelay = position === 0 ? 2000 : 3000;
    const interval = position === 0 ? 5500 : 7200;
    const syncDots = () => {
      dots.forEach((dot, dotIndex) => {
        if (dotIndex === index) dot.setAttribute('aria-current', 'true');
        else dot.removeAttribute('aria-current');
      });
    };
    const show = (next, direction = 1) => {
      if (transitioning) return;
      const target = (next + slides.length) % slides.length;
      if (target === index) return;
      const outgoing = slides[index];
      const incoming = slides[target];
      index = target;
      firstSwap = false;
      incoming.hidden = false;
      outgoing.setAttribute('aria-hidden', 'true');
      incoming.removeAttribute('aria-hidden');
      if (count) count.textContent = `${index + 1} / ${slides.length}`;
      syncDots();
      if (motion.matches) {
        outgoing.hidden = true;
        return;
      }
      transitioning = true;
      const timing = { duration: position === 0 ? 600 : 800, easing: 'cubic-bezier(.22,.68,.2,1)' };
      const animations = [
        outgoing.animate([{ transform: 'translateX(0)' }, { transform: `translateX(${direction * 100}%)` }], timing),
        incoming.animate([{ transform: `translateX(${-direction * 100}%)` }, { transform: 'translateX(0)' }], timing)
      ];
      Promise.all(animations.map(animation => animation.finished.catch(() => {}))).then(() => {
        outgoing.hidden = true;
        transitioning = false;
      });
    };
    const sync = () => {
      clearTimeout(timer);
      if (toggle) {
        toggle.setAttribute('aria-label', paused ? toggle.dataset.play : toggle.dataset.pause);
        toggle.setAttribute('aria-pressed', String(paused));
        toggle.textContent = paused
          ? (toggle.dataset.playLabel || siteLabel('Pokreni', 'Play'))
          : (toggle.dataset.pauseLabel || siteLabel('Pauza', 'Pause'));
      }
      if (!paused && !document.hidden && !carousel.matches(':hover') && !carousel.contains(document.activeElement)) {
        timer = setTimeout(() => {
          show(index + 1, 1);
          sync();
        }, firstSwap ? firstDelay : interval);
      }
    };
    dots.forEach(dot => dot.addEventListener('click', () => {
      const target = Number(dot.dataset.slideTo);
      show(target, target >= index ? 1 : -1);
      sync();
    }));
    if (stage) {
      let touchStartX = null;
      stage.addEventListener('touchstart', event => {
        if (event.touches.length === 1) touchStartX = event.touches[0].clientX;
      }, { passive: true });
      stage.addEventListener('touchend', event => {
        if (touchStartX === null || !event.changedTouches.length) return;
        const dx = event.changedTouches[0].clientX - touchStartX;
        touchStartX = null;
        if (Math.abs(dx) > 40) {
          show(index + (dx < 0 ? 1 : -1), dx < 0 ? 1 : -1);
          sync();
        }
      }, { passive: true });
    }
    if (toggle) toggle.addEventListener('click', () => { paused = !paused; sync(); });
    ['mouseenter', 'mouseleave', 'focusin'].forEach(event => carousel.addEventListener(event, sync));
    carousel.addEventListener('focusout', () => setTimeout(sync, 0));
    document.addEventListener('visibilitychange', sync);
    motion.addEventListener('change', () => { paused = motion.matches; sync(); });
    syncDots();
    sync();
  });
})();
