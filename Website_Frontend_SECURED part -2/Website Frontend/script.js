/* ===================================
   SEHDAAR LLP - 3D Immersive JavaScript
   Premium Sustainable Aquaculture
   =================================== */

document.addEventListener('DOMContentLoaded', () => {

    // =============================
    // PRELOADER
    // =============================
    const preloader = document.getElementById('preloader');
    const progressBar = document.getElementById('progressBar');
    let progress = 0;
    
    const progressInterval = setInterval(() => {
        progress += Math.random() * 15 + 5;
        if (progress >= 100) {
            progress = 100;
            clearInterval(progressInterval);
            setTimeout(() => {
                preloader.classList.add('loaded');
                document.body.style.overflow = '';
                initAnimations();
            }, 400);
        }
        progressBar.style.width = progress + '%';
    }, 200);

    // =============================
    // CUSTOM CURSOR
    // =============================
    const cursor = document.getElementById('cursor');
    const cursorFollower = document.getElementById('cursorFollower');
    
    if (cursor && cursorFollower && window.innerWidth > 768) {
        let mouseX = 0, mouseY = 0;
        let followerX = 0, followerY = 0;
        
        document.addEventListener('mousemove', (e) => {
            mouseX = e.clientX;
            mouseY = e.clientY;
            cursor.style.left = mouseX - 4 + 'px';
            cursor.style.top = mouseY - 4 + 'px';
        });

        function animateFollower() {
            followerX += (mouseX - followerX) * 0.12;
            followerY += (mouseY - followerY) * 0.12;
            cursorFollower.style.left = followerX - 18 + 'px';
            cursorFollower.style.top = followerY - 18 + 'px';
            requestAnimationFrame(animateFollower);
        }
        animateFollower();

        // Cursor hover effects
        const hoverElements = document.querySelectorAll('a, button, .pond-card, .breed-card, .gallery-item');
        hoverElements.forEach(el => {
            el.addEventListener('mouseenter', () => {
                cursorFollower.style.width = '50px';
                cursorFollower.style.height = '50px';
                cursorFollower.style.borderColor = '#E8A830';
                cursor.style.transform = 'scale(1.5)';
            });
            el.addEventListener('mouseleave', () => {
                cursorFollower.style.width = '36px';
                cursorFollower.style.height = '36px';
                cursorFollower.style.borderColor = '';
                cursor.style.transform = 'scale(1)';
            });
        });
    }

    // =============================
    // NAVBAR
    // =============================
    const navbar = document.getElementById('navbar');
    const navToggle = document.getElementById('navToggle');
    const navLinks = document.getElementById('navLinks');
    const navLinkElements = document.querySelectorAll('.nav-link');

    // Scroll handler for navbar
    let lastScrollY = 0;
    
    window.addEventListener('scroll', () => {
        const scrollY = window.scrollY;
        
        if (scrollY > 80) {
            navbar.classList.add('scrolled');
        } else {
            navbar.classList.remove('scrolled');
        }
        
        lastScrollY = scrollY;
        
        // Back to top button
        const backToTop = document.getElementById('backToTop');
        if (backToTop) {
            if (scrollY > 600) {
                backToTop.classList.add('visible');
            } else {
                backToTop.classList.remove('visible');
            }
        }

        // Active section detection
        updateActiveNavLink();
    });

    // Mobile nav toggle
    if (navToggle) {
        navToggle.addEventListener('click', () => {
            navLinks.classList.toggle('active');
            navToggle.classList.toggle('active');
        });
    }

    // Close mobile nav on link click
    navLinkElements.forEach(link => {
        link.addEventListener('click', () => {
            navLinks.classList.remove('active');
            navToggle?.classList.remove('active');
        });
    });

    // Update active nav link based on scroll position
    function updateActiveNavLink() {
        const sections = document.querySelectorAll('section[id]');
        const scrollPos = window.scrollY + 200;

        sections.forEach(section => {
            const top = section.offsetTop;
            const height = section.offsetHeight;
            const id = section.getAttribute('id');
            const navLink = document.querySelector(`.nav-link[data-section="${id}"]`);

            if (navLink && scrollPos >= top && scrollPos < top + height) {
                navLinkElements.forEach(l => l.classList.remove('active'));
                navLink.classList.add('active');
            }
        });
    }

    // =============================
    // BACK TO TOP
    // =============================
    const backToTopBtn = document.getElementById('backToTop');
    if (backToTopBtn) {
        backToTopBtn.addEventListener('click', () => {
            window.scrollTo({ top: 0, behavior: 'smooth' });
        });
    }

    // =============================
    // SCROLL ANIMATIONS (Custom AOS)
    // =============================
    function initAnimations() {
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    const delay = entry.target.getAttribute('data-aos-delay') || 0;
                    setTimeout(() => {
                        entry.target.classList.add('aos-animate');
                    }, parseInt(delay));
                    observer.unobserve(entry.target);
                }
            });
        }, {
            threshold: 0.15,
            rootMargin: '0px 0px -50px 0px'
        });

        document.querySelectorAll('[data-aos]').forEach(el => {
            observer.observe(el);
        });
    }

    // =============================
    // COUNTER ANIMATION
    // =============================
    const counterObserver = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                animateCounter(entry.target);
                counterObserver.unobserve(entry.target);
            }
        });
    }, { threshold: 0.5 });

    document.querySelectorAll('[data-count]').forEach(el => {
        counterObserver.observe(el);
    });

    function animateCounter(element) {
        const target = parseInt(element.getAttribute('data-count'));
        const duration = 2000;
        const start = performance.now();

        function update(currentTime) {
            const elapsed = currentTime - start;
            const progress = Math.min(elapsed / duration, 1);
            
            // Easing function
            const easeOutQuart = 1 - Math.pow(1 - progress, 4);
            const current = Math.floor(target * easeOutQuart);
            
            element.textContent = current;
            
            if (progress < 1) {
                requestAnimationFrame(update);
            } else {
                element.textContent = target;
            }
        }
        
        requestAnimationFrame(update);
    }

    // =============================
    // 3D TILT EFFECT FOR CARDS
    // =============================
    const tiltElements = document.querySelectorAll('[data-tilt]');
    
    tiltElements.forEach(el => {
        const maxTilt = parseInt(el.getAttribute('data-tilt-max')) || 10;
        
        el.addEventListener('mousemove', (e) => {
            const rect = el.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            const centerX = rect.width / 2;
            const centerY = rect.height / 2;
            
            const tiltX = ((y - centerY) / centerY) * -maxTilt;
            const tiltY = ((x - centerX) / centerX) * maxTilt;
            
            el.style.transform = `perspective(1000px) rotateX(${tiltX}deg) rotateY(${tiltY}deg) scale3d(1.03, 1.03, 1.03)`;
        });

        el.addEventListener('mouseleave', () => {
            el.style.transform = '';
            el.style.transition = 'transform 0.5s ease';
            setTimeout(() => {
                el.style.transition = '';
            }, 500);
        });
    });

    // =============================
    // PARALLAX EFFECT ON SCROLL
    // =============================
    const parallaxElements = document.querySelectorAll('.floating-particle');
    
    window.addEventListener('scroll', () => {
        const scrollY = window.scrollY;
        parallaxElements.forEach((el, index) => {
            const speed = 0.2 + (index * 0.05);
            el.style.transform = `translateY(${scrollY * speed}px)`;
        });
    });

    // =============================
    // BREED CARDS 3D HOVER
    // =============================
    const breedCards = document.querySelectorAll('.breed-card-3d');
    
    breedCards.forEach(card => {
        card.addEventListener('mousemove', (e) => {
            const rect = card.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            const centerX = rect.width / 2;
            const centerY = rect.height / 2;
            
            const rotateX = ((y - centerY) / centerY) * -8;
            const rotateY = ((x - centerX) / centerX) * 8;
            
            card.style.transform = `perspective(800px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) translateZ(20px)`;
        });

        card.addEventListener('mouseleave', () => {
            card.style.transform = '';
            card.style.transition = 'transform 0.6s ease';
            setTimeout(() => {
                card.style.transition = '';
            }, 600);
        });
    });

    // =============================
    // GALLERY LIGHTBOX EFFECT
    // =============================
    const galleryItems = document.querySelectorAll('.gallery-item');
    
    galleryItems.forEach(item => {
        item.addEventListener('click', () => {
            const img = item.querySelector('img');
            if (!img) return;
            
            // Create lightbox
            const lightbox = document.createElement('div');
            lightbox.style.cssText = `
                position: fixed;
                inset: 0;
                z-index: 9998;
                background: rgba(0,0,0,0.9);
                display: flex;
                align-items: center;
                justify-content: center;
                cursor: pointer;
                opacity: 0;
                transition: opacity 0.3s ease;
                backdrop-filter: blur(10px);
            `;
            
            const lightboxImg = document.createElement('img');
            lightboxImg.src = img.src;
            lightboxImg.alt = img.alt;
            lightboxImg.style.cssText = `
                max-width: 90%;
                max-height: 85vh;
                object-fit: contain;
                border-radius: 16px;
                box-shadow: 0 30px 60px rgba(0,0,0,0.5);
                transform: scale(0.9);
                transition: transform 0.4s cubic-bezier(0.34, 1.56, 0.64, 1);
            `;

            const closeBtn = document.createElement('div');
            closeBtn.innerHTML = '&times;';
            closeBtn.style.cssText = `
                position: absolute;
                top: 20px;
                right: 30px;
                font-size: 2.5rem;
                color: white;
                cursor: pointer;
                width: 50px;
                height: 50px;
                display: flex;
                align-items: center;
                justify-content: center;
                border-radius: 50%;
                background: rgba(255,255,255,0.1);
                transition: background 0.3s ease;
            `;

            closeBtn.addEventListener('mouseenter', () => {
                closeBtn.style.background = 'rgba(255,255,255,0.2)';
            });
            closeBtn.addEventListener('mouseleave', () => {
                closeBtn.style.background = 'rgba(255,255,255,0.1)';
            });
            
            lightbox.appendChild(lightboxImg);
            lightbox.appendChild(closeBtn);
            document.body.appendChild(lightbox);
            
            requestAnimationFrame(() => {
                lightbox.style.opacity = '1';
                lightboxImg.style.transform = 'scale(1)';
            });
            
            function closeLightbox() {
                lightboxImg.style.transform = 'scale(0.9)';
                lightbox.style.opacity = '0';
                setTimeout(() => lightbox.remove(), 300);
            }
            
            lightbox.addEventListener('click', (e) => {
                if (e.target !== lightboxImg) {
                    closeLightbox();
                }
            });

            document.addEventListener('keydown', function escHandler(e) {
                if (e.key === 'Escape') {
                    closeLightbox();
                    document.removeEventListener('keydown', escHandler);
                }
            });
        });
    });

    // =============================
    // POND CARDS PARALLAX
    // =============================
    const pondCards = document.querySelectorAll('.pond-card');
    
    pondCards.forEach(card => {
        card.addEventListener('mousemove', (e) => {
            const rect = card.getBoundingClientRect();
            const x = (e.clientX - rect.left) / rect.width;
            const y = (e.clientY - rect.top) / rect.height;
            
            const img = card.querySelector('img');
            if (img) {
                img.style.transform = `scale(1.1) translate(${(x - 0.5) * -10}px, ${(y - 0.5) * -10}px)`;
            }
        });

        card.addEventListener('mouseleave', () => {
            const img = card.querySelector('img');
            if (img) {
                img.style.transform = '';
                img.style.transition = 'transform 0.5s ease';
                setTimeout(() => {
                    img.style.transition = '';
                }, 500);
            }
        });
    });

    // =============================
    // SMOOTH SCROLL FOR ANCHORS
    // =============================
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {
                const offsetTop = target.offsetTop - 80;
                window.scrollTo({
                    top: offsetTop,
                    behavior: 'smooth'
                });
            }
        });
    });

    // =============================
    // CONTACT FORM
    // =============================
    const contactForm = document.getElementById('contactForm');
    if (contactForm) {
        contactForm.addEventListener('submit', (e) => {
            e.preventDefault();
            
            const btn = contactForm.querySelector('.btn-submit');
            const originalContent = btn.innerHTML;
            
            btn.innerHTML = `
                <span>Sending...</span>
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="spin-icon"><circle cx="12" cy="12" r="10"/><path d="M12 2a10 10 0 0 1 0 20"/></svg>
            `;
            btn.style.pointerEvents = 'none';
            
            // Add spinning animation
            const spinIcon = btn.querySelector('.spin-icon');
            if (spinIcon) {
                spinIcon.style.animation = 'spin 1s linear infinite';
            }

            // Add keyframe for spin
            if (!document.querySelector('#spin-keyframe')) {
                const style = document.createElement('style');
                style.id = 'spin-keyframe';
                style.textContent = '@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }';
                document.head.appendChild(style);
            }
            
            setTimeout(() => {
                btn.innerHTML = `
                    <span>Message Sent!</span>
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
                `;
                btn.style.background = 'linear-gradient(135deg, #2da882, #1a8a6e)';
                
                contactForm.reset();
                
                setTimeout(() => {
                    btn.innerHTML = originalContent;
                    btn.style.pointerEvents = '';
                    btn.style.background = '';
                }, 3000);
            }, 1500);
        });
    }

    // =============================
    // WATER RIPPLE EFFECT ON HERO
    // =============================
    const hero = document.querySelector('.hero');
    if (hero) {
        hero.addEventListener('mousemove', (e) => {
            const rect = hero.getBoundingClientRect();
            const x = ((e.clientX - rect.left) / rect.width) * 100;
            const y = ((e.clientY - rect.top) / rect.height) * 100;
            
            hero.style.background = `
                radial-gradient(circle at ${x}% ${y}%, rgba(26, 138, 110, 0.15) 0%, transparent 50%),
                linear-gradient(135deg, 
                    #042f2e 0%, 
                    #0c2d48 30%,
                    #0a0f14 60%,
                    #0a4d3c 100%
                )
            `;
        });
    }

    // =============================
    // REVEAL ANIMATIONS ON SCROLL
    // =============================
    function addScrollReveal() {
        const revealElements = document.querySelectorAll(
            '.sustain-card, .stat-card, .process-step, .contact-item'
        );

        const revealObserver = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.style.opacity = '1';
                    entry.target.style.transform = 'translateY(0)';
                    revealObserver.unobserve(entry.target);
                }
            });
        }, { threshold: 0.2 });

        revealElements.forEach(el => {
            el.style.opacity = '0';
            el.style.transform = 'translateY(30px)';
            el.style.transition = 'all 0.6s cubic-bezier(0.4, 0, 0.2, 1)';
            revealObserver.observe(el);
        });
    }
    
    // Delay reveal animations until after preloader
    setTimeout(addScrollReveal, 2500);

    // =============================
    // MAGNETIC BUTTONS
    // =============================
    const magneticButtons = document.querySelectorAll('.btn, .nav-cta');
    
    if (window.innerWidth > 768) {
        magneticButtons.forEach(btn => {
            btn.addEventListener('mousemove', (e) => {
                const rect = btn.getBoundingClientRect();
                const x = e.clientX - rect.left - rect.width / 2;
                const y = e.clientY - rect.top - rect.height / 2;
                
                btn.style.transform = `translate(${x * 0.15}px, ${y * 0.15}px)`;
            });

            btn.addEventListener('mouseleave', () => {
                btn.style.transform = '';
                btn.style.transition = 'transform 0.4s ease';
                setTimeout(() => {
                    btn.style.transition = '';
                }, 400);
            });
        });
    }

    // =============================
    // TYPING EFFECT FOR HERO SUBTITLE
    // =============================
    const heroSubtitle = document.querySelector('.hero-subtitle');
    if (heroSubtitle) {
        const text = heroSubtitle.textContent;
        heroSubtitle.textContent = '';
        heroSubtitle.style.opacity = '1';
        
        let charIndex = 0;
        function typeWriter() {
            if (charIndex < text.length) {
                heroSubtitle.textContent += text.charAt(charIndex);
                charIndex++;
                setTimeout(typeWriter, 50);
            }
        }
        
        // Start typing after preloader
        setTimeout(typeWriter, 2200);
    }

    // =============================
    // STATS SECTION COUNTERS (stat-num)
    // =============================
    const statNums = document.querySelectorAll('.stat-num');
    const statObserver = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                animateCounter(entry.target);
                statObserver.unobserve(entry.target);
            }
        });
    }, { threshold: 0.5 });

    statNums.forEach(el => {
        statObserver.observe(el);
    });

    // =============================
    // INTERSECTION ANIMATION STAGGER
    // =============================
    const staggerContainers = [
        '.features-grid',
        '.breeds-carousel',
        '.sustainability-grid',
        '.stats-grid'
    ];

    staggerContainers.forEach(containerSelector => {
        const container = document.querySelector(containerSelector);
        if (!container) return;

        const staggerObserver = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    const children = entry.target.children;
                    Array.from(children).forEach((child, index) => {
                        setTimeout(() => {
                            child.style.opacity = '1';
                            child.style.transform = 'translateY(0)';
                        }, index * 150);
                    });
                    staggerObserver.unobserve(entry.target);
                }
            });
        }, { threshold: 0.2 });

        staggerObserver.observe(container);
    });

    // =============================
    // DYNAMIC DATABASE LIVE TELEMETRY
    // =============================
    async function loadPublicTelemetry() {
        const tempEl = document.getElementById('public-metric-temp');
        const doEl = document.getElementById('public-metric-do');
        const pondsEl = document.getElementById('public-metric-ponds');
        const phEl = document.getElementById('public-metric-ph');

        if (!tempEl && !doEl && !pondsEl && !phEl) return;

        try {
            const baseUrl = (typeof window.getApiBaseUrl === 'function') ? window.getApiBaseUrl() : (localStorage.getItem('sehdaar_custom_api_url') || 'http://localhost:5000/api');
            const res = await fetch(`${baseUrl}/sensors/public/live-telemetry`);
            if (res.ok) {
                const data = await res.json();
                if (data.success) {
                    if (tempEl) tempEl.textContent = data.temperature || 'N/A';
                    if (doEl) doEl.textContent = data.dissolvedOxygen || 'N/A';
                    if (pondsEl) pondsEl.textContent = (data.activePonds !== undefined) ? `${data.activePonds} Ponds` : 'N/A';
                    if (phEl) phEl.textContent = data.ph || 'N/A';
                }
            }
        } catch (e) {
            console.log('Public telemetry database check note:', e);
        }
    }

    loadPublicTelemetry();
});
