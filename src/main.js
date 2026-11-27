import './styles/main.css';
import { HDRI_ENVIRONMENTS, PAINT_COLORS, RIM_FINISHES } from './data/vehicleData.js';
import { ShowroomScene } from './scene/ShowroomScene.js';
import { TeslaModel } from './scene/TeslaModel.js';
import { VehicleAnimator } from './controls/VehicleAnimator.js';
import { Hotspots } from './ui/Hotspots.js';
import { UIManager } from './ui/UIManager.js';

async function bootstrap() {
  const canvas = document.getElementById('webgl-canvas');
  const loadingOverlay = document.getElementById('loading-overlay');
  const loadingFill = document.getElementById('loading-bar-fill');
  const loadingStatus = document.getElementById('loading-status');

  const showroom = new ShowroomScene(canvas);
  const model = new TeslaModel(showroom.scene);
  const animator = new VehicleAnimator(model, showroom);
  const hotspots = new Hotspots(model, showroom);
  new UIManager({ showroom, model, animator, hotspots });

  try {
    loadingStatus.textContent = 'Lade Showroom-Beleuchtung …';
    await showroom.loadHDRI(HDRI_ENVIRONMENTS[0].file);
    loadingFill.style.width = '25%';

    await model.load((pct) => {
      const total = 25 + Math.round(pct * 0.72);
      loadingFill.style.width = `${total}%`;
      loadingStatus.textContent = `Lade 3D-Baugruppen (${pct} %)`;
    });

    // Apply default 2020 SR configuration: Pearl White Multi-Coat + 18" Aero Anthrazit
    model.setPaintColor(PAINT_COLORS[0]);
    model.setRimFinish(RIM_FINISHES[0]);
    hotspots.attachAnchors();

    loadingFill.style.width = '100%';
    loadingStatus.textContent = 'Showroom bereit.';
    setTimeout(() => {
      loadingOverlay.classList.add('fade-out');
      setTimeout(() => loadingOverlay.remove(), 500);
    }, 180);
  } catch (err) {
    console.error('Fehler beim Initialisieren der 3D-Szene:', err);
    loadingStatus.textContent = 'Fehler beim Laden der 3D-Assets. Bitte Konsole prüfen.';
  }

  let prevTime = performance.now();
  function animate(now) {
    requestAnimationFrame(animate);
    const dt = Math.min(0.05, (now - prevTime) / 1000);
    prevTime = now;

    showroom.update(dt);
    animator.update(dt);
    hotspots.update();
    showroom.render();
  }
  requestAnimationFrame(animate);
}

bootstrap();
