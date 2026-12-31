document.addEventListener('DOMContentLoaded', () => {

    /* -------------------------------------------------------
     1. SMARTCRUIT INTRO ANIMATION
  ------------------------------------------------------- */

  const intro = document.getElementById('introSplash');

  if (intro && document.documentElement.classList.contains('intro-pending')) {
    try {
      sessionStorage.setItem('smartcruitIntroSeen', 'true');
    } catch (e) {
      // Continue without session persistence.
    }

    setTimeout(() => {
      intro.classList.add('intro-exit');

      setTimeout(() => {
        intro.remove();
        document.documentElement.classList.remove('intro-pending');
      }, 650);

    }, 2300);
  }

  /* -------------------------------------------------------
     2. LIGHT & DARK MODE TOGGLE
  ------------------------------------------------------- */
  const toggleBtn = document.getElementById('themeToggle');
  const syncThemeIcon = () => {
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    if (toggleBtn) toggleBtn.textContent = isDark ? '☀️' : '🌙';
  };
  syncThemeIcon();

  if (toggleBtn) {
    toggleBtn.addEventListener('click', () => {
      const current = document.documentElement.getAttribute('data-theme');
      const next = current === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      localStorage.setItem('theme', next);
      syncThemeIcon();
    });
  }

  /* -------------------------------------------------------
     3. SMOOTH PAGE TRANSITION ON NAVIGATION
  ------------------------------------------------------- */
  const shell = document.getElementById('pageShell');
  document.querySelectorAll('a[href]').forEach((link) => {
    const href = link.getAttribute('href');
    if (
      !href ||
      href.startsWith('#') ||
      href.startsWith('mailto:') ||
      link.target === '_blank' ||
      link.hasAttribute('download')
    ) return;

    link.addEventListener('click', (e) => {
      if (e.metaKey || e.ctrlKey || e.shiftKey) return;
      e.preventDefault();
      if (shell) shell.classList.add('is-leaving');
      setTimeout(() => { window.location.href = href; }, 260);
    });
  });

  // Restore smoothly if user hits browser Back button
  window.addEventListener('pageshow', () => {
    if (shell) shell.classList.remove('is-leaving');
  });

  /* -------------------------------------------------------
     4. SCROLL PROGRESS BAR
  ------------------------------------------------------- */
  const progressBar = document.getElementById('scrollProgress');
  window.addEventListener('scroll', () => {
    if (!progressBar) return;
    const scrollTop = window.scrollY;
    const docHeight = document.documentElement.scrollHeight - window.innerHeight;
    const pct = docHeight > 0 ? (scrollTop / docHeight) * 100 : 0;
    progressBar.style.width = `${pct}%`;
  }, { passive: true });

  /* -------------------------------------------------------
     5. SCROLL-REVEAL ANIMATIONS (IntersectionObserver)
  ------------------------------------------------------- */
  const revealObserver = new IntersectionObserver((entries, observer) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        const delay = entry.target.getAttribute('data-delay') || 0;
        setTimeout(() => entry.target.classList.add('revealed'), Number(delay));
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.12 });

  document.querySelectorAll('[data-reveal]').forEach((el) => revealObserver.observe(el));

  /* -------------------------------------------------------
     6. ANIMATED KPI COUNTERS
  ------------------------------------------------------- */
  const counterObserver = new IntersectionObserver((entries, observer) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      const el = entry.target;
      const target = Number(el.getAttribute('data-count'));
      let current = 0;
      const step = Math.max(1, Math.ceil(target / 35));
      const timer = setInterval(() => {
        current += step;
        if (current >= target) {
          el.textContent = target;
          clearInterval(timer);
        } else {
          el.textContent = current;
        }
      }, 24);
      observer.unobserve(el);
    });
  }, { threshold: 0.4 });

  document.querySelectorAll('[data-count]').forEach((el) => counterObserver.observe(el));

  /* -------------------------------------------------------
     7. INTERACTIVE TABS (Login Role / Import Source Tabs)
  ------------------------------------------------------- */
  document.querySelectorAll('[data-tabs]').forEach((group) => {
    const buttons = group.querySelectorAll('.tab-btn');
    const panels = group.querySelectorAll('.tab-panel');
    buttons.forEach((btn) => {
      btn.addEventListener('click', () => {
        buttons.forEach((b) => b.classList.remove('active'));
        panels.forEach((p) => p.classList.remove('active'));
        btn.classList.add('active');
        const targetPanel = group.querySelector(`#${btn.dataset.target}`);
        if (targetPanel) targetPanel.classList.add('active');
      });
    });
  });

  /* -------------------------------------------------------
     8. LIVE CLIENT JOB SEARCH & CATEGORY FILTER (UI)
  ------------------------------------------------------- */
  const jobSearch = document.getElementById('jobSearch');
  const catButtons = document.querySelectorAll('.cat-pill');
  const jobCards = document.querySelectorAll('.job-card');
  let activeCategory = 'ALL';

  const filterJobs = () => {
    const query = (jobSearch?.value || '').toLowerCase();
    jobCards.forEach((card) => {
      const text = card.textContent.toLowerCase();
      const cat = card.dataset.category;
      const show = text.includes(query) && (activeCategory === 'ALL' || cat === activeCategory);
      card.style.display = show ? 'flex' : 'none';
    });
  };

  if (jobSearch) jobSearch.addEventListener('input', filterJobs);
  catButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      catButtons.forEach((b) => b.classList.remove('btn-primary'));
      catButtons.forEach((b) => b.classList.add('btn-outline'));
      btn.classList.remove('btn-outline');
      btn.classList.add('btn-primary');
      activeCategory = btn.dataset.cat;
      filterJobs();
    });
  });
  document.querySelectorAll('.progress-fill[data-width]').forEach((bar) => {
    bar.style.width = `${bar.dataset.width}%`;
  });
  document.querySelectorAll('.alert-msg').forEach((alertBox) => {
    alertBox.style.cursor = 'pointer';
    alertBox.title = 'Click to dismiss';
    const dismiss = () => {
      alertBox.style.transition = 'opacity 0.35s ease, transform 0.35s ease';
      alertBox.style.opacity = '0';
      alertBox.style.transform = 'translateY(-10px)';
      setTimeout(() => alertBox.remove(), 350);
    };
    alertBox.addEventListener('click', dismiss);
    setTimeout(dismiss, 5000);
  });


/* ==========================================
   9. SMARTCRUIT MOBILE NAVIGATION
   ========================================== */

// Keep the active navigation item visible on mobile
const activeNavLink = document.querySelector(
    '.nav-links .nav-link.active'
);

if (activeNavLink && window.innerWidth <= 760) {
    activeNavLink.scrollIntoView({
        behavior: 'smooth',
        block: 'nearest',
        inline: 'center'
    });
}

// Theme toggle animation
const themeToggle = document.getElementById("themeToggle");

if (themeToggle) {
    themeToggle.addEventListener("click", () => {

        themeToggle.classList.remove("theme-animating");

        // Restart animation on every click
        void themeToggle.offsetWidth;

        themeToggle.classList.add("theme-animating");

        themeToggle.addEventListener("animationend", () => {
            themeToggle.classList.remove("theme-animating");
        }, { once: true });
    });
}

});