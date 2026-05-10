const VybeCheck = {
  devLogin(name) {
    const form = new FormData();
    form.append('name', name);
    fetch('/auth/google', { method: 'POST', body: form })
      .then(r => r.json())
      .then(data => {
        if (data.success) window.location.href = data.redirect || '/dashboard';
        else this.showToast(data.error || 'login failed');
      })
      .catch(() => this.showToast('connection error'));
  },

  // Animated particle background
  initParticles() {
    const canvas = document.getElementById('bg-canvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    let w, h;
    const particles = [];
    const colors = ['#bf5af2','#2997ff','#30d158','#ff9f0a','#ff375f'];
    const count = 120;
    const maxDist = 160;

    const resize = () => {
      w = window.innerWidth; h = window.innerHeight;
      canvas.width = w * dpr; canvas.height = h * dpr;
      ctx.scale(dpr, dpr);
      canvas.style.width = w + 'px'; canvas.style.height = h + 'px';
    };
    resize();
    window.addEventListener('resize', () => { ctx.setTransform(1,0,0,1,0,0); resize(); });

    for (let i = 0; i < count; i++) {
      particles.push({
        x: Math.random() * w, y: Math.random() * h,
        vx: (Math.random() - 0.5) * 0.5, vy: (Math.random() - 0.5) * 0.5,
        r: Math.random() * 2.5 + 1,
        color: colors[Math.floor(Math.random() * colors.length)],
        alpha: Math.random() * 0.5 + 0.25,
      });
    }

    const draw = () => {
      ctx.clearRect(0, 0, w, h);
      // Draw connections
      for (let i = 0; i < particles.length; i++) {
        for (let j = i + 1; j < particles.length; j++) {
          const dx = particles[i].x - particles[j].x;
          const dy = particles[i].y - particles[j].y;
          const dist = Math.sqrt(dx*dx + dy*dy);
          if (dist < maxDist) {
            ctx.beginPath();
            ctx.strokeStyle = `rgba(255,255,255,${0.06 * (1 - dist/maxDist)})`;
            ctx.lineWidth = 0.5;
            ctx.moveTo(particles[i].x, particles[i].y);
            ctx.lineTo(particles[j].x, particles[j].y);
            ctx.stroke();
          }
        }
      }
      // Draw particles
      particles.forEach(p => {
        p.x += p.vx; p.y += p.vy;
        if (p.x < 0 || p.x > w) p.vx *= -1;
        if (p.y < 0 || p.y > h) p.vy *= -1;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fillStyle = p.color;
        ctx.globalAlpha = p.alpha;
        ctx.fill();
        ctx.globalAlpha = 1;
      });
      requestAnimationFrame(draw);
    };
    draw();
  },

  initHeroWaveform() {
    const canvas = document.getElementById('hero-canvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const resize = () => {
      const dpr = window.devicePixelRatio || 1;
      canvas.width = canvas.parentElement.clientWidth * dpr;
      canvas.height = canvas.parentElement.clientHeight * dpr;
      ctx.scale(dpr, dpr);
    };
    resize();
    window.addEventListener('resize', resize);
    const w = () => canvas.clientWidth, h = () => canvas.clientHeight;
    let t = 0;
    const draw = () => {
      const W = w(), H = h();
      ctx.clearRect(0, 0, W, H);
      ['rgba(191,90,242,0.2)','rgba(41,151,255,0.15)','rgba(48,209,88,0.1)'].forEach((color, wave) => {
        ctx.beginPath(); ctx.strokeStyle = color; ctx.lineWidth = 1.5;
        for (let x = 0; x < W; x++) {
          const y = H/2 + Math.sin(x*0.012+t+wave*1.5)*(15+wave*10)*Math.sin(x*0.003+t*0.4);
          x === 0 ? ctx.moveTo(x,y) : ctx.lineTo(x,y);
        }
        ctx.stroke();
      });
      t += 0.015;
      requestAnimationFrame(draw);
    };
    draw();
  },

  initReveal() {
    const obs = new IntersectionObserver(entries => {
      entries.forEach(e => { if (e.isIntersecting) e.target.classList.add('visible'); });
    }, { threshold: 0.1 });
    document.querySelectorAll('.reveal').forEach(el => obs.observe(el));
  },

  // Public upload (no auth, goes to preview)
  initPublicUpload() {
    const input = document.getElementById('file-input');
    if (!input) return;
    // Drag-drop anywhere on the page
    document.body.addEventListener('dragover', e => { e.preventDefault(); });
    document.body.addEventListener('drop', e => {
      e.preventDefault();
      if (e.dataTransfer.files.length) { input.files = e.dataTransfer.files; this.handlePublicUpload(); }
    });
    input.addEventListener('change', () => this.handlePublicUpload());
  },

  handlePublicUpload() {
    const input = document.getElementById('file-input');
    const file = input.files[0];
    if (!file) return;
    if (file.size > 50*1024*1024) { this.showToast('file too large (50mb max)'); return; }

    // Show progress overlay
    const overlay = document.getElementById('progress-overlay');
    const fill = document.getElementById('progress-fill');
    const pct = document.getElementById('progress-pct');
    const step = document.getElementById('progress-step');
    overlay.classList.add('progress-overlay--active');

    // Animated progress simulation
    const steps = [
      { at: 5, text: 'uploading audio...' },
      { at: 20, text: 'extracting waveform...' },
      { at: 35, text: 'analyzing tempo and rhythm...' },
      { at: 50, text: 'measuring energy and mood...' },
      { at: 65, text: 'evaluating hook strength...' },
      { at: 80, text: 'scoring production quality...' },
      { at: 90, text: 'calculating virality score...' },
    ];
    let progress = 0;
    const progressInterval = setInterval(() => {
      if (progress < 90) {
        progress += Math.random() * 3 + 0.5;
        progress = Math.min(progress, 90);
        fill.style.width = progress + '%';
        pct.textContent = Math.round(progress) + '%';
        const current = steps.filter(s => s.at <= progress).pop();
        if (current) step.textContent = current.text;
      }
    }, 200);

    const form = new FormData();
    form.append('audio', file);
    form.append('_csrf_token', document.querySelector('[name=_csrf_token]').value);

    fetch('/upload-public', { method: 'POST', body: form })
      .then(r => r.json().then(data => ({ status: r.status, data })))
      .then(({ data }) => {
        clearInterval(progressInterval);
        if (data.success) {
          // Complete the bar
          fill.style.width = '100%';
          pct.textContent = '100%';
          step.textContent = 'done. loading results...';
          setTimeout(() => { window.location.href = '/preview/' + data.analysis_id; }, 600);
        } else {
          overlay.classList.remove('progress-overlay--active');
          this.showToast(data.error || 'upload failed');
          this.resetUpload();
        }
      })
      .catch(() => {
        clearInterval(progressInterval);
        overlay.classList.remove('progress-overlay--active');
        this.showToast('connection error');
        this.resetUpload();
      });
  },

  // Authenticated upload (dashboard)
  initUpload() {
    const zone = document.getElementById('upload-zone');
    const input = document.getElementById('file-input');
    if (!zone || !input) return;
    zone.addEventListener('click', () => input.click());
    zone.addEventListener('dragover', e => { e.preventDefault(); zone.classList.add('upload-zone--drag'); });
    zone.addEventListener('dragleave', () => zone.classList.remove('upload-zone--drag'));
    zone.addEventListener('drop', e => {
      e.preventDefault(); zone.classList.remove('upload-zone--drag');
      if (e.dataTransfer.files.length) { input.files = e.dataTransfer.files; this.handleUpload(); }
    });
    input.addEventListener('change', () => this.handleUpload());
  },

  handleUpload() {
    const input = document.getElementById('file-input');
    const file = input.files[0];
    if (!file) return;
    if (file.size > 50*1024*1024) { this.showToast('file too large (50mb max)'); return; }

    document.getElementById('upload-content').style.display = 'none';
    document.getElementById('upload-progress').style.display = 'block';

    const form = new FormData();
    form.append('audio', file);
    form.append('_csrf_token', document.querySelector('[name=_csrf_token]').value);

    fetch('/upload', { method: 'POST', body: form })
      .then(r => r.json().then(data => ({ status: r.status, data })))
      .then(({ data }) => {
        if (data.success) window.location.href = '/analysis/' + data.analysis_id;
        else { this.showToast(data.error || 'upload failed'); this.resetUpload(); }
      })
      .catch(() => { this.showToast('connection error'); this.resetUpload(); });
  },

  resetUpload() {
    const c = document.getElementById('upload-content');
    const p = document.getElementById('upload-progress');
    if (c) c.style.display = 'block';
    if (p) p.style.display = 'none';
  },

  initAnalysis(waveformData, score) {
    this.animateGauge(score);
    this.drawWaveform(waveformData);
    this.animateMetrics();
  },

  animateGauge(score) {
    const progress = document.getElementById('gauge-progress');
    const scoreEl = document.getElementById('gauge-score');
    if (!progress || !scoreEl) return;
    const maxDash = 534, targetDash = (score/100)*maxDash;
    setTimeout(() => { progress.style.strokeDasharray = `${targetDash} ${maxDash}`; }, 300);
    const start = performance.now(), duration = 1500;
    const tick = (now) => {
      const p = Math.min((now-start)/duration, 1);
      const eased = 1-Math.pow(1-p,3);
      scoreEl.textContent = Math.round(eased*score);
      if (p < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  },

  drawWaveform(data) {
    const canvas = document.getElementById('waveform-canvas');
    if (!canvas || !data.length) return;
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    canvas.width = canvas.clientWidth*dpr; canvas.height = canvas.clientHeight*dpr;
    ctx.scale(dpr, dpr);
    const w = canvas.clientWidth, h = canvas.clientHeight, barW = w/data.length, mid = h/2;
    const grad = ctx.createLinearGradient(0,0,w,0);
    grad.addColorStop(0,'#bf5af2'); grad.addColorStop(0.5,'#2997ff'); grad.addColorStop(1,'#30d158');
    ctx.fillStyle = grad;
    data.forEach((v,i) => {
      const barH = v*h*0.7;
      ctx.fillRect(i*barW, mid-barH/2, Math.max(barW-0.5,1), barH);
    });
  },

  animateMetrics() {
    document.querySelectorAll('.metric-card').forEach((card,i) => {
      const score = card.dataset.score;
      const fill = card.querySelector('.metric-bar__fill');
      if (fill) setTimeout(() => { fill.style.width = score+'%'; }, 400+i*120);
    });
  },

  showToast(msg) {
    let t = document.querySelector('.toast');
    if (!t) { t = document.createElement('div'); t.className = 'toast'; document.body.appendChild(t); }
    t.textContent = msg; t.classList.add('toast--visible');
    setTimeout(() => t.classList.remove('toast--visible'), 4000);
  }
};

function handleGoogleAuth(response) {
  const form = new FormData();
  form.append('credential', response.credential);
  fetch('/auth/google', { method: 'POST', body: form })
    .then(r => r.json())
    .then(data => {
      if (data.success) window.location.href = data.redirect || '/dashboard';
      else VybeCheck.showToast(data.error || 'auth failed');
    });
}
