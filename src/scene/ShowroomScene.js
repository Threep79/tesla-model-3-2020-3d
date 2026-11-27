import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';

export class ShowroomScene {
  constructor(canvas) {
    this.canvas = canvas;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#070a10');
    this.scene.fog = new THREE.FogExp2('#070a10', 0.042);

    this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      powerPreference: 'high-performance',
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setSize(window.innerWidth, window.innerHeight);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    // Default 3/4 Showroom Camera (Front = +Z, Driver Left = +X)
    this.defaultCamPos = new THREE.Vector3(3.35, 1.48, 3.85);
    this.defaultTarget = new THREE.Vector3(0.0, 0.68, 0.05);

    this.camera = new THREE.PerspectiveCamera(42, window.innerWidth / window.innerHeight, 0.04, 80);
    this.camera.position.copy(this.defaultCamPos);

    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.06;
    this.controls.target.copy(this.defaultTarget);
    this.controls.minDistance = 1.6;
    this.controls.maxDistance = 12.0;
    this.controls.minPolarAngle = 0.0;
    this.controls.maxPolarAngle = Math.PI * 0.495;
    this.controls.enablePan = true;
    this.controls.rotateSpeed = 1.0;
    this.controls.autoRotate = false;
    this.controls.autoRotateSpeed = 0.75;

    this.pmremGenerator = new THREE.PMREMGenerator(this.renderer);
    this.pmremGenerator.compileEquirectangularShader();
    this.hdrLoader = new HDRLoader();
    this.envCache = new Map();

    // Smooth camera tween state
    this.camTween = null;
    this.isPov = false;

    this._buildShowroomEnvironment();
    this._bindResize();
  }

  _buildShowroomEnvironment() {
    // Key studio directional light (soft showroom shadows)
    const keyLight = new THREE.DirectionalLight('#ffffff', 2.2);
    keyLight.position.set(4.5, 7.5, 4.2);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(2048, 2048);
    keyLight.shadow.camera.near = 1.0;
    keyLight.shadow.camera.far = 20.0;
    const d = 4.2;
    keyLight.shadow.camera.left = -d;
    keyLight.shadow.camera.right = d;
    keyLight.shadow.camera.top = d;
    keyLight.shadow.camera.bottom = -d;
    keyLight.shadow.bias = -0.0004;
    this.scene.add(keyLight);

    // Cool studio rim light for crisp silhouette edges
    const rimLight = new THREE.DirectionalLight('#9cc8ff', 1.45);
    rimLight.position.set(-4.5, 3.8, -5.0);
    this.scene.add(rimLight);

    // Subtle under-floor fill light so HV battery & RWD motor read crisply during explosion
    const underLight = new THREE.PointLight('#dceaff', 1.1, 10, 1.5);
    underLight.position.set(0.0, 0.25, 0.0);
    this.scene.add(underLight);

    // Subtle dark showroom floor
    const floorGeo = new THREE.CircleGeometry(22, 64);
    const floorMat = new THREE.MeshStandardMaterial({
      color: '#0c1018',
      roughness: 0.34,
      metalness: 0.55,
      envMapIntensity: 0.55,
    });
    const floor = new THREE.Mesh(floorGeo, floorMat);
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -0.002;
    floor.receiveShadow = true;
    this.scene.add(floor);

    // Subtle luxury turntable ring
    const ringGeo = new THREE.RingGeometry(2.68, 2.71, 96);
    const ringMat = new THREE.MeshBasicMaterial({
      color: '#3b82f6',
      transparent: true,
      opacity: 0.28,
      side: THREE.DoubleSide,
    });
    const ring = new THREE.Mesh(ringGeo, ringMat);
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = 0.001;
    this.scene.add(ring);

    // Soft radial contact shadow decal directly under car
    const shadowTex = this._createContactShadowTexture();
    const shadowPlane = new THREE.Mesh(
      new THREE.PlaneGeometry(3.2, 5.4),
      new THREE.MeshBasicMaterial({
        map: shadowTex,
        transparent: true,
        depthWrite: false,
        opacity: 0.78,
      })
    );
    shadowPlane.rotation.x = -Math.PI / 2;
    shadowPlane.position.y = 0.002;
    this.scene.add(shadowPlane);
    this.contactShadow = shadowPlane;
  }

  _createContactShadowTexture() {
    const canvas = document.createElement('canvas');
    canvas.width = 256;
    canvas.height = 512;
    const ctx = canvas.getContext('2d');
    const grad = ctx.createRadialGradient(128, 256, 20, 128, 256, 230);
    grad.addColorStop(0, 'rgba(0, 0, 0, 0.92)');
    grad.addColorStop(0.55, 'rgba(0, 0, 0, 0.55)');
    grad.addColorStop(1, 'rgba(0, 0, 0, 0.0)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 256, 512);
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }

  async loadHDRI(relativePath) {
    const url = `${import.meta.env.BASE_URL}${relativePath}`;
    if (this.envCache.has(url)) {
      this.scene.environment = this.envCache.get(url);
      return;
    }
    const hdrTexture = await this.hdrLoader.loadAsync(url);
    const envRT = this.pmremGenerator.fromEquirectangular(hdrTexture);
    hdrTexture.dispose();
    this.envCache.set(url, envRT.texture);
    this.scene.environment = envRT.texture;
  }

  setExposure(val) {
    this.renderer.toneMappingExposure = val;
  }

  setAutoRotate(enabled) {
    this.controls.autoRotate = enabled;
  }

  flyTo(pos, target, duration = 0.85) {
    this.camTween = {
      startPos: this.camera.position.clone(),
      endPos: pos.clone(),
      startTarget: this.controls.target.clone(),
      endTarget: target.clone(),
      elapsed: 0,
      duration,
    };
  }

  resetCamera() {
    this.isPov = false;
    this.controls.enablePan = true;
    this.controls.rotateSpeed = 1.0;
    this.controls.minDistance = 1.6;
    this.controls.maxDistance = 12.0;
    this.controls.minPolarAngle = 0.0;
    this.controls.maxPolarAngle = Math.PI * 0.495;
    this.flyTo(this.defaultCamPos, this.defaultTarget, 0.85);
  }

  enterCockpitPOV() {
    this.isPov = true;
    this.controls.autoRotate = false;
    this.controls.enablePan = false;
    this.controls.rotateSpeed = -0.45; // Natural head-look inside cabin
    this.controls.minDistance = 0.03;
    this.controls.maxDistance = 0.08;
    this.controls.minPolarAngle = 0.45;
    this.controls.maxPolarAngle = 2.15;
    // Centered directly behind steering wheel (X=0.419), strictly ahead of driver seat backrest (Z=-0.007)
    const eyePos = new THREE.Vector3(0.419, 1.04, 0.03);
    const lookTarget = new THREE.Vector3(0.419, 1.04, 0.09);
    this.flyTo(eyePos, lookTarget, 0.9);
  }

  focusPowertrain() {
    this.isPov = false;
    this.controls.enablePan = true;
    this.controls.rotateSpeed = 1.0;
    this.controls.minDistance = 1.6;
    this.controls.maxDistance = 12.0;
    this.controls.minPolarAngle = 0.0;
    this.controls.maxPolarAngle = Math.PI * 0.495;
    this.flyTo(new THREE.Vector3(2.95, 1.15, -2.55), new THREE.Vector3(0.0, 0.15, -0.25), 0.95);
  }

  update(dt) {
    if (this.camTween) {
      this.camTween.elapsed += dt;
      const t = Math.min(1, this.camTween.elapsed / this.camTween.duration);
      const ease = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
      this.camera.position.lerpVectors(this.camTween.startPos, this.camTween.endPos, ease);
      this.controls.target.lerpVectors(this.camTween.startTarget, this.camTween.endTarget, ease);
      if (t >= 1) {
        this.camTween = null;
      }
    }
    this.controls.update();
  }

  render() {
    this.renderer.render(this.scene, this.camera);
  }

  _bindResize() {
    window.addEventListener('resize', () => {
      this.camera.aspect = window.innerWidth / window.innerHeight;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(window.innerWidth, window.innerHeight);
    });
  }
}
