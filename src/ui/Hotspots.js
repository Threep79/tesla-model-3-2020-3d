import * as THREE from 'three';
import { HOTSPOTS } from '../data/vehicleData.js';

export class Hotspots {
  constructor(model, showroom) {
    this.model = model;
    this.showroom = showroom;
    this.layer = document.getElementById('hotspot-layer');
    this.card = document.getElementById('hotspot-card');
    this.cardTag = document.getElementById('hotspot-card-tag');
    this.cardTitle = document.getElementById('hotspot-card-title');
    this.cardDesc = document.getElementById('hotspot-card-desc');
    this.cardSpecs = document.getElementById('hotspot-card-specs');
    this.cardClose = document.getElementById('hotspot-card-close');

    this.visible = true;
    this.activeId = null;
    this.entries = [];
    this.tmpVec = new THREE.Vector3();

    this.cardClose.addEventListener('click', () => this.closeCard());
  }

  attachAnchors() {
    this.layer.innerHTML = '';
    this.entries = [];

    HOTSPOTS.forEach((h) => {
      const parentGroup = this.model.groups[h.group] || this.model.root;
      const anchor = new THREE.Object3D();
      anchor.name = `Anchor_${h.id}`;
      anchor.position.set(h.localPos[0], h.localPos[1], h.localPos[2]);
      parentGroup.add(anchor);

      const pin = document.createElement('button');
      pin.type = 'button';
      pin.className = `hotspot-pin${h.highlight ? ' hv-highlight' : ''}`;
      pin.dataset.hotspotId = h.id;
      pin.innerHTML = `<span class="hotspot-num">${h.num}</span><span class="hotspot-label">${h.title.split('(')[0].trim()}</span>`;

      // Prevent OrbitControls from intercepting pointerdown on hotspot buttons
      pin.addEventListener('pointerdown', (e) => {
        e.stopPropagation();
      });

      pin.addEventListener('click', (e) => {
        e.stopPropagation();
        this.openCard(h.id);
      });

      // Forward mouse wheel scrolling over hovered hotspots directly to WebGL canvas for seamless zoom
      pin.addEventListener(
        'wheel',
        (e) => {
          e.preventDefault();
          e.stopPropagation();
          const forwarded = new WheelEvent('wheel', {
            deltaX: e.deltaX,
            deltaY: e.deltaY,
            deltaZ: e.deltaZ,
            deltaMode: e.deltaMode,
            clientX: e.clientX,
            clientY: e.clientY,
            ctrlKey: e.ctrlKey,
            shiftKey: e.shiftKey,
            altKey: e.altKey,
            metaKey: e.metaKey,
            bubbles: true,
            cancelable: true,
          });
          this.showroom.canvas.dispatchEvent(forwarded);
        },
        { passive: false }
      );

      this.layer.appendChild(pin);
      this.entries.push({ data: h, anchor, pin, group: parentGroup });
    });
  }

  setVisible(vis) {
    this.visible = vis;
    this.layer.style.display = vis ? 'block' : 'none';
    if (!vis) this.closeCard();
  }

  openCard(id) {
    const entry = this.entries.find((e) => e.data.id === id);
    if (!entry) return;

    if (this.activeId === id) {
      this.closeCard();
      return;
    }

    this.activeId = id;
    this.entries.forEach((e) => e.pin.classList.toggle('active', e.data.id === id));

    const d = entry.data;
    this.cardTag.textContent = d.tag;
    this.cardTitle.textContent = d.title;
    this.cardDesc.textContent = d.description;
    this.cardSpecs.innerHTML = d.specs
      .map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`)
      .join('');
    this.card.classList.remove('hidden');
  }

  closeCard() {
    this.activeId = null;
    this.entries.forEach((e) => e.pin.classList.remove('active'));
    this.card.classList.add('hidden');
  }

  update() {
    if (!this.visible || this.entries.length === 0) return;

    const w = window.innerWidth;
    const h = window.innerHeight;
    const cam = this.showroom.camera;

    this.entries.forEach(({ anchor, pin, group }) => {
      if (!group.visible) {
        pin.style.display = 'none';
        return;
      }
      anchor.getWorldPosition(this.tmpVec);
      this.tmpVec.project(cam);

      // Hide if behind camera
      if (this.tmpVec.z > 1 || this.tmpVec.z < -1) {
        pin.style.display = 'none';
        return;
      }

      const x = (this.tmpVec.x * 0.5 + 0.5) * w;
      const y = (-this.tmpVec.y * 0.5 + 0.5) * h;

      if (x < -40 || x > w + 40 || y < -40 || y > h + 40) {
        pin.style.display = 'none';
        return;
      }

      pin.style.display = 'inline-flex';
      pin.style.left = `${x.toFixed(1)}px`;
      pin.style.top = `${y.toFixed(1)}px`;
    });
  }
}
