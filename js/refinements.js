/* Keyboard-complete profile tabs, truthful email preparation, and interactive homepage carousels. */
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
      return `Name: ${String(values.get('name') || '').trim()}\nEmail: ${String(values.get('email') || '').trim()}\n\n${String(values.get('message') || '').trim()}`;
    };
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (!form.reportValidity()) return;
      const subject = form.querySelector('[name="subject"]').value.trim();
      window.location.href = `mailto:sanjaimatej@gmail.com?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(draft())}`;
      status.textContent = siteLabel(
        'Otvara se vaš program za e-poštu. Pregledajte poruku i pošaljite je ondje. Ako se ništa ne otvori, kopirajte tekst i pošaljite ga na sanjaimatej@gmail.com. Poruka još nije poslana.',
        'Your email app is opening. Review and send the message there. If nothing opens, copy the draft and email sanjaimatej@gmail.com. The message has not been sent yet.'
      );
    });
    form.querySelector('[data-copy-draft]').addEventListener('click', async () => {
      if (!form.reportValidity()) return;
      try {
        await navigator.clipboard.writeText(draft());
        status.textContent = siteLabel(
          'Tekst je kopiran. Zalijepite ga u svoju e-poštu i pošaljite na sanjaimatej@gmail.com.',
          'Draft copied. Paste it into your email app and send it to sanjaimatej@gmail.com.'
        );
      } catch {
        status.textContent = siteLabel(
          'Kopiranje nije uspjelo. Označite tekst poruke i kopirajte ga ručno.',
          'Copying was unavailable. Select your message and copy it manually.'
        );
      }
    });
  }

  document.querySelectorAll('.home-carousel').forEach((carousel, position) => {
    const slides = [...carousel.querySelectorAll('.home-carousel-slides img')];
    const dots = [...carousel.querySelectorAll('[data-slide-to]')];
    const count = carousel.querySelector('.home-carousel-count');
    const toggle = carousel.querySelector('[data-carousel-pause]');
    const stage = carousel.querySelector('.home-carousel-slides');
    if (slides.length < 2 || !stage) return;

    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    let index = 0;
    let paused = motion.matches;
    let timer;
    let firstSwap = true;
    let transitionToken = 0;
    let suppressNextClick = false;
    const firstDelay = position === 0 ? 3200 : 4400;
    const interval = position === 0 ? 5500 : 7000;

    stage.draggable = false;
    slides.forEach((img, i) => {
      img.draggable = false;
      if (i !== 0) {
        img.hidden = true;
        img.setAttribute('aria-hidden', 'true');
      } else {
        img.hidden = false;
        img.removeAttribute('aria-hidden');
      }
    });

    // Preload hidden slides before the visitor interacts so swiping never flashes blank.
    const preloadSlides = () => {
      slides.forEach(img => {
        if (img.loading === 'lazy') img.loading = 'eager';
        if (img.src) {
          const pre = new Image();
          if (img.srcset) pre.srcset = img.srcset;
          if (img.sizes) pre.sizes = img.sizes;
          pre.src = img.currentSrc || img.src;
        }
      });
    };
    if ('IntersectionObserver' in window) {
      const preloader = new IntersectionObserver(entries => {
        if (entries.some(entry => entry.isIntersecting)) {
          preloadSlides();
          preloader.disconnect();
        }
      }, { rootMargin: '300px' });
      preloader.observe(carousel);
    } else {
      preloadSlides();
    }

    const syncDots = () => {
      dots.forEach((dot, dotIndex) => {
        if (dotIndex === index) dot.setAttribute('aria-current', 'true');
        else dot.removeAttribute('aria-current');
      });
      if (count) count.textContent = `${index + 1} / ${slides.length}`;
    };

    const clearSlideAnimations = () => {
      slides.forEach(slide => {
        slide.getAnimations().forEach(animation => animation.cancel());
        slide.style.transform = '';
      });
    };

    const show = (next, direction = 1, fromOffsetPx = 0) => {
      const target = ((next % slides.length) + slides.length) % slides.length;
      if (target === index) {
        clearSlideAnimations();
        slides.forEach((slide, i) => { slide.hidden = i !== index; });
        return;
      }
      const token = ++transitionToken;
      const outgoing = slides[index];
      const incoming = slides[target];
      clearSlideAnimations();
      slides.forEach(slide => {
        if (slide !== outgoing && slide !== incoming) {
          slide.hidden = true;
          slide.setAttribute('aria-hidden', 'true');
        }
      });
      index = target;
      firstSwap = false;
      incoming.hidden = false;
      outgoing.hidden = false;
      outgoing.setAttribute('aria-hidden', 'true');
      incoming.removeAttribute('aria-hidden');
      syncDots();

      if (motion.matches) {
        outgoing.hidden = true;
        return;
      }

      const width = stage.clientWidth || 1;
      const startRatio = Math.max(-1, Math.min(1, fromOffsetPx / width));
      // Going forward (direction = 1, swipe left / next): outgoing exits left (-100%), incoming enters from right (+100%).
      const outStart = `${startRatio * 100}%`;
      const outEnd = `${-direction * 100}%`;
      const inStart = `${(direction + startRatio) * 100}%`;
      const remainingFraction = Math.max(0.25, 1 - Math.abs(startRatio));
      const timing = {
        duration: Math.round((position === 0 ? 440 : 520) * remainingFraction),
        easing: 'cubic-bezier(.22,.68,.2,1)'
      };
      const animations = [
        outgoing.animate([{ transform: `translateX(${outStart})` }, { transform: `translateX(${outEnd})` }], timing),
        incoming.animate([{ transform: `translateX(${inStart})` }, { transform: 'translateX(0)' }], timing)
      ];
      Promise.all(animations.map(animation => animation.finished.catch(() => {}))).then(() => {
        if (token !== transitionToken) return;
        outgoing.hidden = true;
        outgoing.style.transform = '';
        incoming.style.transform = '';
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
      if (!paused && !document.hidden && !stage.classList.contains('is-dragging') &&
          !carousel.matches(':hover') && !carousel.contains(document.activeElement)) {
        timer = setTimeout(() => {
          show(index + 1, 1);
          sync();
        }, firstSwap ? firstDelay : interval);
      }
    };

    dots.forEach(dot => dot.addEventListener('click', () => {
      const target = Number(dot.dataset.slideTo);
      if (!Number.isFinite(target) || target === index) return;
      show(target, target > index ? 1 : -1);
      sync();
    }));

    if (toggle) {
      toggle.addEventListener('click', () => {
        paused = !paused;
        sync();
      });
    }

    // Keyboard navigation when focused anywhere inside the carousel region.
    carousel.addEventListener('keydown', event => {
      if (event.key === 'ArrowRight') {
        event.preventDefault();
        show(index + 1, 1);
        sync();
      } else if (event.key === 'ArrowLeft') {
        event.preventDefault();
        show(index - 1, -1);
        sync();
      }
    });

    // Live interactive pointer drag & touch swipe (mouse, pen, and touch).
    let drag = null;
    const finishDrag = (commit, dx = 0, elapsed = 1) => {
      if (!drag) return;
      const state = drag;
      drag = null;
      stage.classList.remove('is-dragging');
      if (state.captured && stage.hasPointerCapture?.(state.id)) {
        try { stage.releasePointerCapture(state.id); } catch {}
      }
      if (!state.active) {
        sync();
        return;
      }
      suppressNextClick = true;
      setTimeout(() => { suppressNextClick = false; }, 350);

      const velocity = Math.abs(dx) / Math.max(elapsed, 1);
      const shouldAdvance = commit && (Math.abs(dx) >= 36 || (Math.abs(dx) >= 16 && velocity > 0.35));
      if (shouldAdvance) {
        const direction = dx < 0 ? 1 : -1;
        show(index + direction, direction, dx);
      } else {
        const currentSlide = slides[index];
        const peekSlide = state.peek;
        if (!motion.matches && currentSlide) {
          const snapTiming = { duration: 220, easing: 'cubic-bezier(.22,.68,.2,1)' };
          currentSlide.animate([{ transform: `translateX(${dx}px)` }, { transform: 'translateX(0)' }], snapTiming);
          if (peekSlide && peekSlide !== currentSlide) {
            const peekEnd = state.peekDir > 0 ? '100%' : '-100%';
            const peekStart = `calc(${peekEnd} + ${dx}px)`;
            peekSlide.animate([{ transform: `translateX(${peekStart})` }, { transform: `translateX(${peekEnd})` }], snapTiming)
              .finished.catch(() => {}).then(() => {
                if (!drag) {
                  peekSlide.hidden = true;
                  peekSlide.style.transform = '';
                }
              });
          }
        } else if (peekSlide && peekSlide !== currentSlide) {
          peekSlide.hidden = true;
        }
        if (currentSlide) currentSlide.style.transform = '';
        if (peekSlide) peekSlide.style.transform = '';
      }
      sync();
    };

    stage.addEventListener('dragstart', event => event.preventDefault());
    stage.addEventListener('click', event => {
      if (suppressNextClick) {
        event.preventDefault();
        event.stopPropagation();
        suppressNextClick = false;
      }
    });

    stage.addEventListener('pointerdown', event => {
      if (event.pointerType === 'mouse' && event.button !== 0) return;
      preloadSlides();
      clearTimeout(timer);
      clearSlideAnimations();
      slides.forEach((slide, i) => { slide.hidden = i !== index; });
      drag = {
        id: event.pointerId,
        startX: event.clientX,
        startY: event.clientY,
        startTime: performance.now(),
        lastX: event.clientX,
        active: false,
        lockedVertical: false,
        captured: false,
        peek: null,
        peekDir: 0
      };
    });

    stage.addEventListener('pointermove', event => {
      if (!drag || event.pointerId !== drag.id || drag.lockedVertical) return;
      const dx = event.clientX - drag.startX;
      const dy = event.clientY - drag.startY;
      drag.lastX = event.clientX;
      if (!drag.active) {
        if (Math.abs(dy) > 10 && Math.abs(dy) > Math.abs(dx)) {
          drag.lockedVertical = true;
          return;
        }
        if (Math.abs(dx) < 8) return;
        drag.active = true;
        stage.classList.add('is-dragging');
        if (stage.setPointerCapture) {
          try { stage.setPointerCapture(event.pointerId); drag.captured = true; } catch {}
        }
      }
      event.preventDefault();
      const dir = dx < 0 ? 1 : -1;
      const peekIndex = (index + dir + slides.length) % slides.length;
      const peekSlide = slides[peekIndex];
      if (drag.peek && drag.peek !== peekSlide) {
        drag.peek.hidden = true;
        drag.peek.style.transform = '';
      }
      drag.peek = peekSlide;
      drag.peekDir = dir;
      peekSlide.hidden = false;
      slides[index].style.transform = `translateX(${dx}px)`;
      peekSlide.style.transform = `translateX(calc(${dir * 100}% + ${dx}px))`;
    });

    stage.addEventListener('pointerup', event => {
      if (!drag || event.pointerId !== drag.id) return;
      const dx = event.clientX - drag.startX;
      finishDrag(true, dx, performance.now() - drag.startTime);
    });
    stage.addEventListener('pointercancel', event => {
      if (!drag || event.pointerId !== drag.id) return;
      finishDrag(false, drag.lastX - drag.startX, performance.now() - drag.startTime);
    });

    ['mouseenter', 'mouseleave', 'focusin'].forEach(event => carousel.addEventListener(event, sync));
    carousel.addEventListener('focusout', () => setTimeout(sync, 0));
    document.addEventListener('visibilitychange', sync);
    motion.addEventListener('change', () => { paused = motion.matches; sync(); });
    syncDots();
    sync();
  });
})();
