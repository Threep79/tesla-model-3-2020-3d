import * as THREE from 'three';

// Explode offsets in Three.js space (Front=+Z, Rear=-Z, Driver/Left=+X, Passenger/Right=-X, Up=+Y)
const GROUP_EXPLODE_VECTORS = {
  GRP_Karosserie_Struktur: [0.0, 0.0, 0.0],
  GRP_HV_Batterie: [0.0, -0.78, 0.0],
  GRP_Glasdach: [0.0, +0.96, 0.0],
  GRP_Karosserie_Front: [0.0, +0.08, +0.95],
  GRP_Frunk_Thermomanagement: [0.0, -0.04, +0.52],
  GRP_Karosserie_Heck: [0.0, +0.10, -0.95],
  GRP_Antrieb_RWD: [0.0, -0.18, -0.58],
  GRP_Interieur: [0.0, +0.34, 0.0],
  GRP_Fahrwerk: [0.0, -0.22, 0.0],
};

const POWERTRAIN_GHOST_GROUPS = [
  'GRP_Karosserie_Front',
  'GRP_Karosserie_Heck',
  'GRP_Karosserie_Tueren',
  'GRP_Glasdach',
  'GRP_Karosserie_Struktur',
  'GRP_Interieur',
];

export class VehicleAnimator {
  constructor(model, showroom, onOpenableChanged) {
    this.model = model;
    this.showroom = showroom;
    this.onOpenableChanged = onOpenableChanged;

    this.explodeTarget = 0.0;
    this.explodeCurrent = 0.0;
    this.powertrainMode = false;

    this.openStates = {
      Tuer_VL: false,
      Tuer_VR: false,
      Tuer_HL: false,
      Tuer_HR: false,
      Klappe_Frunk: false,
      Klappe_Kofferraum: false,
      Klappe_Ladeport: false,
      Glasdach: false, // true = detached
    };

    this.animValues = {
      Tuer_VL: 0,
      Tuer_VR: 0,
      Tuer_HL: 0,
      Tuer_HR: 0,
      Klappe_Frunk: 0,
      Klappe_Kofferraum: 0,
      Klappe_Ladeport: 0,
      Glasdach: 0,
      Batterie_Deckel: 0,
      Frunk_Wanne: 0,
    };

    this.raycaster = new THREE.Raycaster();
    this.pointerDownPos = null;
    this._bindDirectClicks();
  }

  setExplodePercent(pct) {
    this.explodeTarget = Math.max(0, Math.min(1, pct / 100));
    if (this.powertrainMode && pct < 10) {
      this.powertrainMode = false;
      this.model.setGhostGroups([]);
    }
  }

  applyPreset(preset) {
    if (preset === 'assembled') {
      this.powertrainMode = false;
      this.explodeTarget = 0.0;
      this.model.setGhostGroups([]);
      Object.keys(this.openStates).forEach((k) => {
        this.openStates[k] = false;
      });
      if (this.model.groups.GRP_Glasdach) {
        this.model.groups.GRP_Glasdach.visible = this.model.groupVisibility.GRP_Glasdach;
      }
    } else if (preset === 'partial') {
      this.powertrainMode = false;
      this.explodeTarget = 0.45;
      this.model.setGhostGroups([]);
    } else if (preset === 'full') {
      this.powertrainMode = false;
      this.explodeTarget = 1.0;
      this.model.setGhostGroups([]);
    } else if (preset === 'powertrain') {
      this.powertrainMode = true;
      this.explodeTarget = 0.68;
      this.model.setGhostGroups(POWERTRAIN_GHOST_GROUPS);
      this.showroom.focusPowertrain();
    }
    if (this.onOpenableChanged) this.onOpenableChanged({ ...this.openStates });
  }

  toggleOpenable(key) {
    if (!(key in this.openStates)) return;
    this.openStates[key] = !this.openStates[key];
    if (this.onOpenableChanged) this.onOpenableChanged({ ...this.openStates });
  }

  _bindDirectClicks() {
    const canvas = this.showroom.canvas;
    canvas.addEventListener('pointerdown', (e) => {
      if (e.button !== 0) return;
      this.pointerDownPos = { x: e.clientX, y: e.clientY };
    });

    canvas.addEventListener('pointerup', (e) => {
      if (e.button !== 0 || !this.pointerDownPos || !this.model.root) return;
      const dx = e.clientX - this.pointerDownPos.x;
      const dy = e.clientY - this.pointerDownPos.y;
      this.pointerDownPos = null;
      if (Math.hypot(dx, dy) > 5) return; // Drag, not a click

      const rect = canvas.getBoundingClientRect();
      const ndc = new THREE.Vector2(
        ((e.clientX - rect.left) / rect.width) * 2 - 1,
        -((e.clientY - rect.top) / rect.height) * 2 + 1
      );

      this.raycaster.setFromCamera(ndc, this.showroom.camera);
      const hits = this.raycaster.intersectObjects(this.model.allMeshes, false);
      const validHit = hits.find((h) => h.object.visible && this._isHierarchyVisible(h.object));
      if (!validHit) return;

      const targetKey = this._resolveOpenableFromObject(validHit.object);
      if (targetKey) {
        this.toggleOpenable(targetKey);
      }
    });
  }

  _isHierarchyVisible(obj) {
    let cur = obj;
    while (cur) {
      if (!cur.visible) return false;
      cur = cur.parent;
    }
    return true;
  }

  _resolveOpenableFromObject(obj) {
    let cur = obj;
    while (cur && cur !== this.model.root) {
      if (cur.name in this.openStates) return cur.name;
      if (cur.name === 'GRP_Glasdach') return 'Glasdach';
      cur = cur.parent;
    }
    return null;
  }

  update(dt) {
    if (!this.model.root) return;
    const lerpSpeed = Math.min(1, dt * 6.5);

    this.explodeCurrent += (this.explodeTarget - this.explodeCurrent) * lerpSpeed;
    const e = this.explodeCurrent;

    // 1. Move main 12 groups along explosion vectors
    Object.entries(GROUP_EXPLODE_VECTORS).forEach(([id, vec]) => {
      const grp = this.model.groups[id];
      if (!grp || !grp.userData.basePos) return;
      const extraRoof = id === 'GRP_Glasdach' ? this.animValues.Glasdach * 0.85 : 0;
      grp.position.set(
        grp.userData.basePos.x + vec[0] * e,
        grp.userData.basePos.y + vec[1] * e + extraRoof,
        grp.userData.basePos.z + vec[2] * e
      );
    });

    // 2. Doors slide outward laterally in explosion + rotate cleanly around hinge pivots
    const doorSlide = {
      Tuer_VL: +0.86 * e,
      Tuer_VR: -0.86 * e,
      Tuer_HL: +0.86 * e,
      Tuer_HR: -0.86 * e,
    };
    const doorAngles = {
      Tuer_VL: -1.02, // Left (+X) door swings outward (+X) with negative Y rotation
      Tuer_VR: +1.02, // Right (-X) door swings outward (-X) with positive Y rotation
      Tuer_HL: -0.96,
      Tuer_HR: +0.96,
    };

    Object.keys(doorSlide).forEach((dname) => {
      const target = this.openStates[dname] ? 1 : 0;
      this.animValues[dname] += (target - this.animValues[dname]) * lerpSpeed;
      const obj = this.model.openables[dname];
      if (!obj) return;
      obj.position.x = obj.userData.basePos.x + doorSlide[dname];
      obj.rotation.y = obj.userData.baseRot.y + doorAngles[dname] * this.animValues[dname];
    });

    // 3. Wheels & Brakes slide outward laterally in explosion
    const wheelSlide = {
      Rad_VL: +0.76 * e,
      Rad_VR: -0.76 * e,
      Rad_HL: +0.76 * e,
      Rad_HR: -0.76 * e,
    };
    Object.entries(wheelSlide).forEach(([wname, dx]) => {
      const w = this.model.subParts[wname];
      if (w && w.userData.basePos) {
        w.position.x = w.userData.basePos.x + dx;
      }
    });

    if (this.model.groups.GRP_Bremsen) {
      this.model.groups.GRP_Bremsen.children.forEach((ch) => {
        if (!ch.userData.basePos) ch.userData.basePos = ch.position.clone();
        const isLeft = ch.name.includes('_lf') || ch.name.includes('_lb') || ch.name.includes('_VL') || ch.name.includes('_HL');
        ch.position.x = ch.userData.basePos.x + (isLeft ? +0.44 : -0.44) * e;
      });
    }

    // 4. Frunk, Trunk, Charge Port flap hinges
    ['Klappe_Frunk', 'Klappe_Kofferraum', 'Klappe_Ladeport'].forEach((kname) => {
      const target = this.openStates[kname] ? 1 : 0;
      this.animValues[kname] += (target - this.animValues[kname]) * lerpSpeed;
    });

    if (this.model.openables.Klappe_Frunk) {
      const f = this.model.openables.Klappe_Frunk;
      f.rotation.x = f.userData.baseRot.x - 0.78 * this.animValues.Klappe_Frunk;
    }
    if (this.model.openables.Klappe_Kofferraum) {
      const k = this.model.openables.Klappe_Kofferraum;
      k.rotation.x = k.userData.baseRot.x + 0.90 * this.animValues.Klappe_Kofferraum;
    }
    if (this.model.openables.Klappe_Ladeport) {
      const l = this.model.openables.Klappe_Ladeport;
      // Rotate upward and outward around local Z (hinge aligned to top taillight seam)
      if (!l.userData.baseQuat) l.userData.baseQuat = l.quaternion.clone();
      const qDelta = new THREE.Quaternion().setFromAxisAngle(
        new THREE.Vector3(0, 0, 1),
        +1.62 * this.animValues.Klappe_Ladeport
      );
      l.quaternion.copy(l.userData.baseQuat).multiply(qDelta);
    }

    // 5. Detachable Glass Roof (smooth lift + clean hide when fully detached)
    const roofTarget = this.openStates.Glasdach ? 1 : 0;
    this.animValues.Glasdach += (roofTarget - this.animValues.Glasdach) * lerpSpeed;
    const roofGrp = this.model.groups.GRP_Glasdach;
    if (roofGrp) {
      if (this.openStates.Glasdach && this.animValues.Glasdach > 0.94) {
        roofGrp.visible = false;
      } else {
        roofGrp.visible = this.model.groupVisibility.GRP_Glasdach;
      }
    }

    // 6. Battery Lid & Frunk Tub lift cleanly during explosion / Powertrain mode
    const lidTarget = this.powertrainMode ? 1.0 : Math.min(1, Math.max(0, (e - 0.15) * 1.4));
    this.animValues.Batterie_Deckel += (lidTarget - this.animValues.Batterie_Deckel) * lerpSpeed;
    const batLid = this.model.subParts.Batterie_Deckel;
    if (batLid && batLid.userData.basePos) {
      batLid.position.y = batLid.userData.basePos.y + 0.44 * this.animValues.Batterie_Deckel;
    }

    const tubTarget = this.powertrainMode ? 1.0 : Math.min(1, Math.max(0, (e - 0.2) * 1.4));
    this.animValues.Frunk_Wanne += (tubTarget - this.animValues.Frunk_Wanne) * lerpSpeed;
    const frunkTub = this.model.subParts.Frunk_Wanne;
    if (frunkTub && frunkTub.userData.basePos) {
      frunkTub.position.y = frunkTub.userData.basePos.y + 0.48 * this.animValues.Frunk_Wanne;
    }
  }
}
