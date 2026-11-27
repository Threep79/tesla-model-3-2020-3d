# Tesla Model 3 Standard Range (MJ 2020) — Interaktive 3D-Explosionszeichnung

Eine interaktive 3D-Technik- und Explosionszeichnungs-Webseite (Interactive 3D Technical Teardown) für den **Tesla Model 3 Standard Range (Baujahr 2020, Pre-Refresh, Hinterradantrieb)**, entwickelt mit **Three.js**, **Vite** und **Blender 5.3**.

Live-Demo: **[https://threep79.github.io/tesla-model-3-2020-3d/](https://threep79.github.io/tesla-model-3-2020-3d/)**

---

## Authentische 2020 Pre-Refresh Merkmale
- **Exterieur:** Chrom-Zierleisten (Fensterrahmen, flächenbündige Türgriffe, Seitenkameras), 18-Zoll-Aero-Felgen mit Live-Finish-Wechsel, kein Heckspoiler, kein „Dual Motor“-Schriftzug, Standard-Bremssättel in Grau/Silber.
- **2020 Lackpalette:** Pearl White Multi-Coat (Standard), Solid Black, Midnight Silver Metallic, Deep Blue Metallic, Red Multi-Coat, Quicksilver (Showroom).
- **Reiner Hinterradantrieb (RWD):** Ausschließlich Hinterachs-Elektromotor (IPM-SynRM) mit integriertem SiC-Inverter, 1-Gang-Reduktionsgetriebe, Differenzial und Antriebswellen (kein Frontmotor).
- **Unterboden-Hochvoltbatterie:** Abnehmbarer Deckel mit Blick auf 4 längslaufende 2170-Rundzellen-Module, Kühlkanäle, Aluminium-Unterfahrschutz, HV-Penthouse (BMS-Platine, Schütze, Onboard-Charger, DC-DC) und orangefarbene 400-V-Hochvoltleitungen.
- **Frontbereich / Frunk:** Ausgekleidete Frunk-Wanne sowie 2020er Thermomanagement (Kühlerpaket mit Doppellüfter, **Superbottle**, **PTC-Hochvoltheizer**, 12-V-Batterie, Klimakompressor – vor Einführung der Wärmepumpe 2021).
- **Interieur:** Minimalistisches Cockpit ohne Kombiinstrument, schwebender 15"-Querformat-Touchscreen, durchgehende offenporige Holz-Dekorleiste, 3-Speichen-Lenkrad mit Lenkstockhebeln, geschlossene 2020er Mittelkonsole und 5 Sitze in dunklem Anthrazit.

---

## Steuerung & Features
- **Stufenloser Explosions-Slider (0–100 %)** + 4 Presets (*Montiert*, *Teilexplosion*, *Voll zerlegt*, *Batterie & Antrieb*).
- **Direktklick auf Fahrzeugteile & UI-Toggles:** 4 Türen, Frunk, Kofferraum, Ladeklappe, abnehmbares Panorama-Glasdach.
- **Cockpit-Ansicht (POV):** Kamerawechsel auf den Fahrersitz zum freien Umsehen im Innenraum (`ESC` zum Verlassen).
- **12 Baugruppen:** Einzeln ein-/ausblendbar und mit Ghost-Kontext isolierbar.
- **Darstellungsmodi & Licht:** Realistisch, Drahtgitter, Röntgen sowie 3 Studio-HDRIs mit Belichtungsregler.
- **7 3D-verankerte Info-Hotspots:** Bewegen sich in der Explosion exakt mit den Baugruppen mit (Klick öffnet Detailkarte, Mausrad-Scrollen zoomt nahtlos weiter).

---

## Lokale Entwicklung
```bash
npm install
npm run dev
npm run build
```

Die reproduzierbaren Blender-Python-Aufbereitungsskripte befinden sich unter [`blender/`](blender/).

---

## Lizenzen & Asset-Credits
Dieses Projekt ist ein privates, nicht-kommerzielles Technik-Showcase und verwendet ausschließlich Open-Source-Bibliotheken sowie frei lizenzierte Assets:

- **Fahrzeug-Basismodell:** *„Tesla 2018 Model 3“* von **uchiha.321abc** ([Sketchfab UID `5ef9b845aaf44203b6d04e2c677e444f`](https://sketchfab.com/3d-models/tesla-2018-model-3-5ef9b845aaf44203b6d04e2c677e444f)) — Lizenz: **CC Attribution (CC BY 4.0)**. Modifiziert für MJ 2020 Standard Range (18"-Aero-Räder, Standard-Bremssättel, dunkles Interieur, abnehmbare Baugruppen).
- **Hochvoltbatterie-Basisgehäuse:** *„Tesla Batterie Pack V2“* von **animtrx** ([Sketchfab UID `2c31307729b74bbfbc150f4e6f93a54e`](https://sketchfab.com/3d-models/tesla-batterie-pack-v2-2c31307729b74bbfbc150f4e6f93a54e)) — Lizenz: **CC Attribution (CC BY 4.0)**. Ergänzt um 4 längslaufende 2170-Zellmodule, Penthouse-Elektronik, Kühlleitungen und 400-V-HV-Verkabelung.
- **Studio-HDRIs:** `studio_small_09`, `studio_small_03` (Sergej Majboroda / Greg Zaal) und `ferndale_studio_09` (Dimitrios Savva, Jarod Guest) über **[Poly Haven](https://polyhaven.com/)** — Lizenz: **CC0 1.0 Public Domain**.
- **Software & Decoder:** [Three.js](https://threejs.org/) (MIT), [Vite](https://vite.dev/) (MIT), [Google Draco](https://google.github.io/draco/) (Apache-2.0).
