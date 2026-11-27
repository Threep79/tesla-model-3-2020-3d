import {
  ASSEMBLIES,
  HDRI_ENVIRONMENTS,
  PAINT_COLORS,
  RIM_FINISHES,
} from '../data/vehicleData.js';

export class UIManager {
  constructor({ showroom, model, animator, hotspots }) {
    this.showroom = showroom;
    this.model = model;
    this.animator = animator;
    this.hotspots = hotspots;

    this.explodeSlider = document.getElementById('explode-slider');
    this.explodePct = document.getElementById('explode-pct');
    this.paintName = document.getElementById('paint-name');
    this.rimName = document.getElementById('rim-name');
    this.exposureSlider = document.getElementById('exposure-slider');
    this.exposureVal = document.getElementById('exposure-val');
    this.povBanner = document.getElementById('pov-banner');

    this._initExplosion();
    this._initOpenables();
    this._initAssemblies();
    this._initConfigurator();
    this._initViewModes();
    this._initLighting();
    this._initTopBar();
  }

  _initExplosion() {
    this.explodeSlider.addEventListener('input', (e) => {
      const val = Number(e.target.value);
      this.explodePct.textContent = `${val} %`;
      this.animator.setExplodePercent(val);
      document.querySelectorAll('.preset-btn').forEach((b) => b.classList.remove('active'));
    });

    document.querySelectorAll('.preset-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const preset = btn.dataset.preset;
        document.querySelectorAll('.preset-btn').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        this.animator.applyPreset(preset);

        const targetPct = Math.round(this.animator.explodeTarget * 100);
        this.explodeSlider.value = String(targetPct);
        this.explodePct.textContent = `${targetPct} %`;
      });
    });
  }

  _initOpenables() {
    const btns = document.querySelectorAll('.toggle-btn[data-openable]');
    btns.forEach((btn) => {
      btn.addEventListener('click', () => {
        this.animator.toggleOpenable(btn.dataset.openable);
      });
    });

    this.animator.onOpenableChanged = (states) => {
      btns.forEach((btn) => {
        const key = btn.dataset.openable;
        const active = Boolean(states[key]);
        btn.classList.toggle('active', active);
        if (key === 'Glasdach') {
          btn.textContent = active ? 'Glasdach aufsetzen' : 'Glasdach abnehmen';
        }
      });
    };
  }

  _initAssemblies() {
    const list = document.getElementById('assemblies-list');
    list.innerHTML = '';

    ASSEMBLIES.forEach((asm) => {
      const row = document.createElement('div');
      row.className = 'assembly-row';
      row.dataset.groupId = asm.id;

      const label = document.createElement('span');
      label.className = 'assembly-name';
      label.textContent = asm.label;
      label.title = `${asm.label} (${asm.category})`;

      const actions = document.createElement('div');
      actions.className = 'assembly-actions';

      const visBtn = document.createElement('button');
      visBtn.className = 'mini-btn active';
      visBtn.textContent = 'An';
      visBtn.title = 'Ein-/Ausblenden';
      visBtn.addEventListener('click', () => {
        const next = !this.model.groupVisibility[asm.id];
        this.model.setGroupVisible(asm.id, next);
        visBtn.textContent = next ? 'An' : 'Aus';
        visBtn.classList.toggle('active', next);
        row.classList.toggle('hidden-group', !next);
      });

      const isoBtn = document.createElement('button');
      isoBtn.className = 'mini-btn';
      isoBtn.textContent = 'Fokus';
      isoBtn.title = 'Baugruppe isolieren';
      isoBtn.addEventListener('click', () => {
        this.model.isolateGroup(asm.id);
        this._syncAssemblyRows();
      });

      actions.append(visBtn, isoBtn);
      row.append(label, actions);
      list.appendChild(row);
    });

    document.getElementById('btn-show-all-groups').addEventListener('click', () => {
      this.model.showAllGroups();
      this._syncAssemblyRows();
    });
  }

  _syncAssemblyRows() {
    document.querySelectorAll('.assembly-row').forEach((row) => {
      const id = row.dataset.groupId;
      const vis = this.model.groupVisibility[id];
      const isIso = this.model.isolatedGroup === id;
      row.classList.toggle('hidden-group', !vis);
      row.classList.toggle('isolated', isIso);

      const [visBtn, isoBtn] = row.querySelectorAll('.mini-btn');
      if (visBtn) {
        visBtn.textContent = vis ? 'An' : 'Aus';
        visBtn.classList.toggle('active', vis);
      }
      if (isoBtn) {
        isoBtn.classList.toggle('active', isIso);
      }
    });
  }

  _initConfigurator() {
    const paintWrap = document.getElementById('paint-swatches');
    PAINT_COLORS.forEach((c, idx) => {
      const btn = document.createElement('button');
      btn.className = `swatch-btn${idx === 0 ? ' active' : ''}`;
      btn.style.background = c.swatch;
      btn.title = c.name;
      btn.setAttribute('aria-label', c.name);
      btn.addEventListener('click', () => {
        paintWrap.querySelectorAll('.swatch-btn').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        this.paintName.textContent = c.name;
        this.model.setPaintColor(c);
      });
      paintWrap.appendChild(btn);
    });

    const rimWrap = document.getElementById('rim-swatches');
    RIM_FINISHES.forEach((r, idx) => {
      const btn = document.createElement('button');
      btn.className = `swatch-btn${idx === 0 ? ' active' : ''}`;
      btn.style.background = r.swatch;
      btn.title = r.name;
      btn.setAttribute('aria-label', r.name);
      btn.addEventListener('click', () => {
        rimWrap.querySelectorAll('.swatch-btn').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        this.rimName.textContent = r.name;
        this.model.setRimFinish(r);
      });
      rimWrap.appendChild(btn);
    });
  }

  _initViewModes() {
    document.querySelectorAll('.mode-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.mode-btn').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        this.model.setViewMode(btn.dataset.viewmode);
      });
    });
  }

  _initLighting() {
    const hdriWrap = document.getElementById('hdri-list');
    HDRI_ENVIRONMENTS.forEach((env, idx) => {
      const btn = document.createElement('button');
      btn.className = `hdri-btn${idx === 0 ? ' active' : ''}`;
      btn.innerHTML = `<strong>${env.name}</strong><span>${env.tag}</span>`;
      btn.addEventListener('click', () => {
        hdriWrap.querySelectorAll('.hdri-btn').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        this.showroom.loadHDRI(env.file);
      });
      hdriWrap.appendChild(btn);
    });

    this.exposureSlider.addEventListener('input', (e) => {
      const v = Number(e.target.value);
      this.exposureVal.textContent = v.toFixed(2);
      this.showroom.setExposure(v);
    });
  }

  _initTopBar() {
    const povBtn = document.getElementById('btn-pov');
    const exitPovBtn = document.getElementById('btn-exit-pov');
    const autoBtn = document.getElementById('btn-autorotate');
    const hsBtn = document.getElementById('btn-hotspots');
    const resetBtn = document.getElementById('btn-reset-cam');
    const uiBtn = document.getElementById('btn-toggle-ui');

    const enterPov = () => {
      // Ensure car is assembled when sitting in driver seat
      if (this.animator.explodeTarget > 0.05) {
        this.animator.applyPreset('assembled');
        this.explodeSlider.value = '0';
        this.explodePct.textContent = '0 %';
        document.querySelectorAll('.preset-btn').forEach((b) => {
          b.classList.toggle('active', b.dataset.preset === 'assembled');
        });
      }
      this.showroom.enterCockpitPOV();
      povBtn.classList.add('active');
      autoBtn.classList.remove('active');
      this.povBanner.classList.remove('hidden');
    };

    const exitPov = () => {
      this.showroom.resetCamera();
      povBtn.classList.remove('active');
      this.povBanner.classList.add('hidden');
    };

    povBtn.addEventListener('click', () => {
      if (this.showroom.isPov) exitPov();
      else enterPov();
    });
    exitPovBtn.addEventListener('click', exitPov);

    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && this.showroom.isPov) exitPov();
    });

    autoBtn.addEventListener('click', () => {
      const next = !this.showroom.controls.autoRotate;
      this.showroom.setAutoRotate(next);
      autoBtn.classList.toggle('active', next);
    });

    hsBtn.addEventListener('click', () => {
      const next = !this.hotspots.visible;
      this.hotspots.setVisible(next);
      hsBtn.classList.toggle('active', next);
    });

    resetBtn.addEventListener('click', () => {
      exitPov();
    });

    uiBtn.addEventListener('click', () => {
      document.body.classList.toggle('ui-collapsed');
      uiBtn.classList.toggle('active', document.body.classList.contains('ui-collapsed'));
    });
  }
}
