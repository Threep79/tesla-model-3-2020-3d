import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { ASSEMBLIES } from '../data/vehicleData.js';

export class TeslaModel {
  constructor(scene) {
    this.scene = scene;
    this.root = null;
    this.groups = {};
    this.openables = {};
    this.subParts = {};
    this.paintMaterials = [];
    this.rimMaterials = [];
    this.allMeshes = [];
    this.originalMatProps = new WeakMap();

    this.groupVisibility = {};
    ASSEMBLIES.forEach((a) => {
      this.groupVisibility[a.id] = true;
    });
    this.isolatedGroup = null;
    this.viewMode = 'realistic';
    this.ghostGroups = new Set();
  }

  async load(onProgress) {
    const base = import.meta.env.BASE_URL;
    const dracoLoader = new DRACOLoader();
    dracoLoader.setDecoderPath(`${base}draco/`);

    const gltfLoader = new GLTFLoader();
    gltfLoader.setDRACOLoader(dracoLoader);

    const gltf = await gltfLoader.loadAsync(`${base}models/tesla_model_3_2020.glb`, (evt) => {
      if (evt.total > 0 && onProgress) {
        onProgress(Math.min(99, Math.round((evt.loaded / evt.total) * 100)));
      }
    });

    this.root = gltf.scene;
    this.scene.add(this.root);

    // Index 12 groups, hinged openables & subparts
    const openableNames = new Set([
      'Tuer_VL',
      'Tuer_VR',
      'Tuer_HL',
      'Tuer_HR',
      'Klappe_Frunk',
      'Klappe_Kofferraum',
      'Klappe_Ladeport',
    ]);
    const subPartNames = new Set(['Batterie_Deckel', 'Frunk_Wanne', 'Rad_VL', 'Rad_VR', 'Rad_HL', 'Rad_HR']);
    const groupIds = new Set(ASSEMBLIES.map((a) => a.id));

    this.root.traverse((obj) => {
      if (groupIds.has(obj.name)) {
        this.groups[obj.name] = obj;
        obj.userData.basePos = obj.position.clone();
      }
      if (openableNames.has(obj.name)) {
        this.openables[obj.name] = obj;
        obj.userData.basePos = obj.position.clone();
        obj.userData.baseRot = obj.rotation.clone();
      }
      if (subPartNames.has(obj.name)) {
        this.subParts[obj.name] = obj;
        obj.userData.basePos = obj.position.clone();
      }

      if (obj.isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        this.allMeshes.push(obj);

        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        mats.forEach((mat) => {
          if (!mat) return;
          const mname = mat.name || '';
          const oname = obj.name || '';
          const isGlass = mname.includes('MAT_Glass') || mname.includes('glass') || oname.includes('glass') || oname.includes('windscreen');

          if (isGlass) {
            mat.side = THREE.DoubleSide;
            mat.transparent = true;
            mat.depthWrite = false;
            mat.depthTest = true;
            mat.opacity = mat.opacity < 0.95 ? mat.opacity : 0.36;
            mat.roughness = 0.05;
            mat.metalness = 0.05;
            mat.envMapIntensity = 1.65;
            obj.renderOrder = 2;
            obj.castShadow = false;
          }

          if (mname.startsWith('MAT_CarPaint') && !this.paintMaterials.includes(mat)) {
            this.paintMaterials.push(mat);
          }
          if (mname === 'MAT_Rim' && !this.rimMaterials.includes(mat)) {
            this.rimMaterials.push(mat);
          }

          if (!this.originalMatProps.has(mat)) {
            this.originalMatProps.set(mat, {
              transparent: mat.transparent,
              opacity: mat.opacity,
              depthWrite: mat.depthWrite,
              depthTest: mat.depthTest,
              wireframe: mat.wireframe,
              side: mat.side,
              isGlass,
            });
          }
        });
      }
    });

    dracoLoader.dispose();
  }

  setPaintColor(colorSpec) {
    this.paintMaterials.forEach((mat) => {
      mat.color.set(colorSpec.hex);
      if (!mat.map) {
        mat.metalness = colorSpec.metalness;
        mat.roughness = colorSpec.roughness;
      }
      if ('clearcoat' in mat) {
        mat.clearcoat = colorSpec.clearcoat;
      }
      mat.needsUpdate = true;
    });
  }

  setRimFinish(rimSpec) {
    this.rimMaterials.forEach((mat) => {
      mat.color.set(rimSpec.hex);
      mat.metalness = rimSpec.metalness;
      mat.roughness = rimSpec.roughness;
      mat.needsUpdate = true;
    });
  }

  setViewMode(mode) {
    this.viewMode = mode;
    this._refreshMaterials();
  }

  setGroupVisible(groupId, visible) {
    this.groupVisibility[groupId] = visible;
    const grp = this.groups[groupId];
    if (grp) {
      grp.visible = visible;
    }
  }

  isolateGroup(groupId) {
    if (this.isolatedGroup === groupId) {
      this.isolatedGroup = null;
    } else {
      this.isolatedGroup = groupId;
      // Ensure isolated group is visible
      if (this.groups[groupId]) {
        this.groupVisibility[groupId] = true;
        this.groups[groupId].visible = true;
      }
    }
    this._refreshMaterials();
  }

  setGhostGroups(groupSet) {
    this.ghostGroups = new Set(groupSet);
    this._refreshMaterials();
  }

  showAllGroups() {
    this.isolatedGroup = null;
    this.ghostGroups.clear();
    ASSEMBLIES.forEach((a) => {
      this.groupVisibility[a.id] = true;
      if (this.groups[a.id]) {
        this.groups[a.id].visible = true;
      }
    });
    this._refreshMaterials();
  }

  _getOwnerGroupId(mesh) {
    let cur = mesh;
    while (cur && cur !== this.root) {
      if (this.groups[cur.name]) return cur.name;
      cur = cur.parent;
    }
    return null;
  }

  _refreshMaterials() {
    // To avoid mutating shared materials per-group when isolating or ghosting,
    // clone material per mesh only on first ghost/isolate need if shared across groups
    this._ensurePerGroupMaterialClones();

    this.allMeshes.forEach((mesh) => {
      const ownerId = this._getOwnerGroupId(mesh);
      const isGhost =
        (this.isolatedGroup && ownerId && ownerId !== this.isolatedGroup) ||
        this.ghostGroups.has(ownerId);

      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      mats.forEach((mat) => {
        const orig = this.originalMatProps.get(mat);
        if (!orig) return;

        if (this.viewMode === 'wireframe') {
          mat.wireframe = true;
          mat.transparent = isGhost;
          mat.opacity = isGhost ? 0.16 : orig.opacity;
          mat.depthWrite = orig.isGlass ? false : !isGhost;
          mat.side = orig.isGlass ? THREE.DoubleSide : orig.side;
        } else if (this.viewMode === 'xray' || isGhost) {
          mat.wireframe = false;
          mat.transparent = true;
          mat.opacity = isGhost ? (orig.isGlass ? 0.08 : 0.11) : orig.isGlass ? 0.25 : 0.28;
          mat.depthWrite = false;
          mat.depthTest = true;
          mat.side = THREE.DoubleSide;
        } else {
          mat.wireframe = false;
          mat.transparent = orig.transparent;
          mat.opacity = orig.opacity;
          mat.depthWrite = orig.depthWrite;
          mat.depthTest = orig.depthTest;
          mat.side = orig.side;
        }
        mat.needsUpdate = true;
      });
    });
  }

  _ensurePerGroupMaterialClones() {
    if (this._clonedPerGroup) return;
    this._clonedPerGroup = true;

    const matGroups = new Map();
    this.allMeshes.forEach((mesh) => {
      const gid = this._getOwnerGroupId(mesh) || 'root';
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      mats.forEach((m) => {
        if (!m) return;
        if (!matGroups.has(m)) matGroups.set(m, new Set());
        matGroups.get(m).add(gid);
      });
    });

    const cloneMap = new Map();
    this.allMeshes.forEach((mesh) => {
      const gid = this._getOwnerGroupId(mesh) || 'root';
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      const nextMats = mats.map((m) => {
        if (!m) return m;
        if (matGroups.get(m).size <= 1) return m;
        const key = `${m.uuid}:${gid}`;
        if (!cloneMap.has(key)) {
          const cloned = m.clone();
          const orig = this.originalMatProps.get(m);
          if (orig) this.originalMatProps.set(cloned, { ...orig });
          if (this.paintMaterials.includes(m)) this.paintMaterials.push(cloned);
          if (this.rimMaterials.includes(m)) this.rimMaterials.push(cloned);
          cloneMap.set(key, cloned);
        }
        return cloneMap.get(key);
      });
      mesh.material = Array.isArray(mesh.material) ? nextMats : nextMats[0];
    });
  }
}
