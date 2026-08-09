/* ============================================================
   SEHDAAR LLP — main.js
   Complete vanilla JS: cursor, preloader, nav, scroll,
   gallery lightbox, tabs, accordion, FAQ, forms, counters
   ============================================================ */

'use strict';

/* ----- DOM READY ----- */
document.addEventListener('DOMContentLoaded', () => {
  initPreloader();
  initNav();
  initScrollProgress();
  initScrollReveal();
  initCounters();
  initTabs();
  initAccordion();
  initGallery();
  initContactTabs();
  initBackToTop();
  initActiveNavHighlight();
  initTabAutoSwitch();
});

/* ============================================================
   PRELOADER
   ============================================================ */
function initPreloader() {
  const preloader = document.getElementById('preloader');
  const fill = document.getElementById('preloaderFill');
  if (!preloader) return;

  let progress = 0;
  const interval = setInterval(() => {
    progress += Math.random() * 15 + 5;
    if (progress >= 100) {
      progress = 100;
      clearInterval(interval);
      setTimeout(() => preloader.classList.add('done'), 400);
    }
    if (fill) fill.style.width = progress + '%';
  }, 120);
}



/* ============================================================
   NAVIGATION
   ============================================================ */
function initNav() {
  const navbar   = document.getElementById('navbar');
  const toggle   = document.getElementById('navToggle');
  const mobileMenu = document.getElementById('mobileMenu');
  if (!navbar) return;

  // Scroll → switch between transparent and scrolled
  function updateNav() {
    if (window.scrollY > 80) {
      navbar.classList.remove('transparent');
      navbar.classList.add('scrolled');
    } else {
      navbar.classList.add('transparent');
      navbar.classList.remove('scrolled');
    }
  }
  window.addEventListener('scroll', updateNav, { passive: true });
  updateNav();

  // Hamburger toggle
  if (toggle && mobileMenu) {
    toggle.addEventListener('click', () => {
      const isOpen = toggle.classList.toggle('open');
      mobileMenu.classList.toggle('open', isOpen);
      toggle.setAttribute('aria-expanded', String(isOpen));
      document.body.style.overflow = isOpen ? 'hidden' : '';
    });

    // Close on link click
    mobileMenu.querySelectorAll('.nav-link').forEach(link => {
      link.addEventListener('click', () => {
        toggle.classList.remove('open');
        mobileMenu.classList.remove('open');
        toggle.setAttribute('aria-expanded', 'false');
        document.body.style.overflow = '';
      });
    });
  }

  // Smooth scroll with offset for all anchor links
  document.querySelectorAll('a[href^="#"]').forEach(link => {
    link.addEventListener('click', e => {
      const id = link.getAttribute('href').slice(1);
      const target = document.getElementById(id);
      if (!target) return;
      e.preventDefault();
      const top = target.getBoundingClientRect().top + window.scrollY - parseInt(getComputedStyle(document.documentElement).getPropertyValue('--nav-h') || 72);
      window.scrollTo({ top, behavior: 'smooth' });
    });
  });
}

/* ============================================================
   SCROLL PROGRESS BAR
   ============================================================ */
function initScrollProgress() {
  const bar = document.getElementById('scrollProgress');
  if (!bar) return;
  window.addEventListener('scroll', () => {
    const total = document.documentElement.scrollHeight - window.innerHeight;
    bar.style.width = (window.scrollY / total * 100) + '%';
  }, { passive: true });
}

/* ============================================================
   SCROLL REVEAL (IntersectionObserver)
   ============================================================ */
function initScrollReveal() {
  const items = document.querySelectorAll('.reveal');
  if (!items.length) return;
  const observer = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('visible');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
  items.forEach(el => observer.observe(el));
}

/* ============================================================
   COUNTER ANIMATION
   ============================================================ */
function initCounters() {
  const counters = document.querySelectorAll('.counter');
  if (!counters.length) return;
  const observer = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      const el = entry.target;
      const target = parseInt(el.dataset.count, 10);
      let current = 0;
      const step = target / 50;
      const timer = setInterval(() => {
        current += step;
        if (current >= target) { current = target; clearInterval(timer); }
        el.textContent = Math.floor(current);
      }, 30);
      observer.unobserve(el);
    });
  }, { threshold: 0.5 });
  counters.forEach(c => observer.observe(c));
}

/* ============================================================
   ACTIVITY TABS
   ============================================================ */
function initTabs() {
  document.querySelectorAll('.tabs-nav').forEach(nav => {
    const buttons = nav.querySelectorAll('.tab-btn');
    buttons.forEach(btn => {
      btn.addEventListener('click', () => {
        const tabKey = btn.dataset.tab;
        // Toggle active btn
        buttons.forEach(b => { b.classList.remove('active'); b.setAttribute('aria-selected','false'); });
        btn.classList.add('active');
        btn.setAttribute('aria-selected','true');
        // Toggle panels
        document.querySelectorAll('.tab-panel').forEach(panel => {
          panel.classList.remove('active');
        });
        const target = document.getElementById('tab-' + tabKey);
        if (target) target.classList.add('active');
      });
    });
  });
}

/* ============================================================
   SUSTAINABILITY ACCORDION
   ============================================================ */
function initAccordion() {
  document.querySelectorAll('.accordion-item').forEach(item => {
    const btn  = item.querySelector('.accordion-btn');
    const body = item.querySelector('.accordion-body');
    if (!btn || !body) return;

    btn.addEventListener('click', () => {
      const isOpen = item.classList.toggle('open');
      btn.setAttribute('aria-expanded', String(isOpen));
      body.style.maxHeight = isOpen ? body.scrollHeight + 'px' : '0';
    });
  });
}

/* ============================================================
   FAQ ACCORDION
   ============================================================ */
window.toggleFaq = function(item) {
  const btn  = item.querySelector('.faq-q');
  const body = item.querySelector('.faq-a');
  if (!btn || !body) return;
  const isOpen = item.classList.toggle('open');
  btn.setAttribute('aria-expanded', String(isOpen));
  body.style.maxHeight = isOpen ? body.scrollHeight + 'px' : '0';
};

/* ============================================================
   GALLERY LIGHTBOX
   ============================================================ */
let galleryItems = [];
let currentIndex = 0;

function initGallery() {
  // Filter buttons
  document.querySelectorAll('.gallery-filter-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.gallery-filter-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');

      const filter = btn.dataset.filter;
      document.querySelectorAll('.gallery-item').forEach(item => {
        const match = filter === 'all' || item.dataset.category === filter;
        item.classList.toggle('hidden', !match);
        if (match) item.style.display = '';
        else item.style.display = 'none';
      });
    });
  });

  // Build galleryItems array
  galleryItems = Array.from(document.querySelectorAll('.gallery-item'));

  // Lightbox controls
  const lightbox = document.getElementById('lightbox');
  const closeBtn = document.getElementById('lightboxClose');
  const prevBtn  = document.getElementById('lightboxPrev');
  const nextBtn  = document.getElementById('lightboxNext');

  if (closeBtn) closeBtn.addEventListener('click', closeLightbox);
  if (prevBtn)  prevBtn.addEventListener('click', () => navigateLightbox(-1));
  if (nextBtn)  nextBtn.addEventListener('click', () => navigateLightbox(1));

  if (lightbox) {
    lightbox.addEventListener('click', e => { if (e.target === lightbox) closeLightbox(); });
  }

  document.addEventListener('keydown', e => {
    if (!lightbox || !lightbox.classList.contains('open')) return;
    if (e.key === 'Escape') closeLightbox();
    if (e.key === 'ArrowLeft')  navigateLightbox(-1);
    if (e.key === 'ArrowRight') navigateLightbox(1);
  });
}

window.openLightbox = function(el) {
  const lightbox = document.getElementById('lightbox');
  const img = document.getElementById('lightboxImg');
  const caption = document.getElementById('lightboxCaption');
  if (!lightbox || !img) return;

  // Find index among visible items
  const visible = galleryItems.filter(i => !i.classList.contains('hidden'));
  currentIndex = visible.indexOf(el);

  const src = el.querySelector('img').src;
  const alt = el.querySelector('img').alt;
  const cat = el.dataset.caption || '';

  img.src = src;
  img.alt = alt;
  if (caption) caption.textContent = cat;

  lightbox.classList.add('open');
  document.body.style.overflow = 'hidden';
};

function closeLightbox() {
  const lightbox = document.getElementById('lightbox');
  if (lightbox) lightbox.classList.remove('open');
  document.body.style.overflow = '';
}

function navigateLightbox(dir) {
  const visible = galleryItems.filter(i => !i.classList.contains('hidden'));
  currentIndex = (currentIndex + dir + visible.length) % visible.length;
  const el = visible[currentIndex];
  const img = document.getElementById('lightboxImg');
  const caption = document.getElementById('lightboxCaption');
  if (!el || !img) return;
  img.src = el.querySelector('img').src;
  img.alt = el.querySelector('img').alt;
  if (caption) caption.textContent = el.dataset.caption || '';
}

/* ============================================================
   CONTACT FORM TABS
   ============================================================ */
function initContactTabs() {
  document.querySelectorAll('.form-tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.form-tab-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const key = btn.dataset.formTab;
      document.querySelectorAll('.form-panel').forEach(panel => panel.classList.remove('active'));
      const target = document.getElementById('form-' + key);
      if (target) target.classList.add('active');
    });
  });
}

/* ============================================================
   FORM SUBMIT HANDLER
   ============================================================ */
window.handleFormSubmit = function(e, successId) {
  e.preventDefault();
  const form = e.target;
  const btn  = form.querySelector('button[type="submit"]');
  const orig = btn ? btn.innerHTML : '';

  if (btn) { btn.innerHTML = 'Sending...'; btn.disabled = true; }

  setTimeout(() => {
    const success = document.getElementById(successId);
    if (success) { success.style.display = 'flex'; success.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }
    form.reset();
    if (btn) { btn.innerHTML = orig; btn.disabled = false; }
  }, 900);
};

/* ============================================================
   BACK TO TOP
   ============================================================ */
function initBackToTop() {
  const btn = document.getElementById('backToTop');
  if (!btn) return;
  window.addEventListener('scroll', () => {
    btn.classList.toggle('visible', window.scrollY > 400);
  }, { passive: true });
  btn.addEventListener('click', () => window.scrollTo({ top: 0, behavior: 'smooth' }));
}

/* ============================================================
   ACTIVE NAV HIGHLIGHT (IntersectionObserver)
   ============================================================ */
function initActiveNavHighlight() {
  const sections = document.querySelectorAll('section[id], div[id="home"]');
  const navLinks = document.querySelectorAll('.nav-link[data-section]');
  if (!sections.length || !navLinks.length) return;

  const observer = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        const id = entry.target.id;
        navLinks.forEach(link => {
          link.classList.toggle('active', link.dataset.section === id);
        });
      }
    });
  }, { rootMargin: `-${parseInt(getComputedStyle(document.documentElement).getPropertyValue('--nav-h') || 72)}px 0px -55% 0px`, threshold: 0 });

  sections.forEach(s => observer.observe(s));
}

/* ============================================================
   AUTO TAB SWITCH ON CTA CLICK
   ============================================================ */
function initTabAutoSwitch() {
  document.querySelectorAll('a[href="#contact"], .booking-card button').forEach(link => {
    link.addEventListener('click', () => {
      const text = link.textContent.toLowerCase();
      const id = link.id || '';
      
      let tabToSelect = 'general';
      if (text.includes('stay') || text.includes('book') || id.includes('stay') || id === 'hero-book-stay') {
        tabToSelect = 'stay';
      } else if (text.includes('order') || text.includes('bulk') || text.includes('pricing') || text.includes('quote') || id.includes('bulk') || id.includes('sales')) {
        tabToSelect = 'order';
      }
      
      const tabBtn = document.querySelector(`.form-tab-btn[data-form-tab="${tabToSelect}"]`);
      if (tabBtn) {
        tabBtn.click();
      }
    });
  });
}

