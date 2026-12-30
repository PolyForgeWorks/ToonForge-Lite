# ToonForge Lite — Free 1-Click Anime & Ghibli Cel Shader for Blender 4.2 – 5.3+

![ToonForge Lite Cover](assets/cover.png)

Stop wiring 40-node NPR shader graphs by hand! **ToonForge Lite** non-destructively converts any PBR mesh or character (VRoid, Mixamo, GLB, FBX) into **Japanese Cel Anime** or **Ghibli Painterly** shading in **1 click** inside real-time **Blender 4.2 – 5.3+ EEVEE**.

## Key Features (100% Free, GPL-3.0)
- **2 Production-Ready NPR Styles**: Japanese Cel Anime + Ghibli Painterly Brush
- **Preserves Your Existing Textures & Alpha**: Automatically keeps linked Base Color maps AND transparent eyebrows/eyelashes/hair cards intact (v1.0.1+)
- **Shadow-Free Inverted-Hull Outlines**: Live ink color & thickness sliders
- **1-Click Anime Light Rig & Stylized Sky**
- **100% Non-Destructive**: Click **Revert to Original PBR** anytime to restore your original Principled BSDF materials cleanly


## What's New in v1.1.0

- **1-Click Fix Anime Face Shadows**: Eliminates harsh jagged nose/cheek cel shadows on VRoid & anime characters via an automatic hidden spherical `DATA_TRANSFER` custom-normal proxy with a live `Smoothness` slider.
- **VRoid-Safe Smart Auto-Outline Guard**: Automatically skips alpha-cutout eyelash/eyebrow/eye-highlight cards and clamps outline thickness to mesh scale so character faces never get buried by thick ink shells.
- **Live Sun Angle & Elevation Dial**: Sweep cel shadows across your character directly from the `ToonForge` N-panel, plus a 1-click **Sharp Anime vs. Soft Ghibli Shadows** toggle.
- **Sync Look to All Selected Materials**: Copy shadow threshold, softness, tint, brush, and rim settings across multi-material characters in one click while preserving every slot's unique textures.

## Installation (Blender 4.2 – 5.3+)
1. Download **`polyforge_toonforge_lite-1.0.1.zip`** from [**Releases**](https://github.com/PolyForgeWorks/ToonForge-Lite/releases/latest) (also available on [Gumroad](https://polyforgeworks.gumroad.com/l/toonforge-lite) & [itch.io](https://polyforgeworks.itch.io/toonforge-lite)).
2. Open Blender → `Edit` → `Preferences` → `Get Extensions` → Top-right arrow (`v`) → **`Install from Disk...`**
3. Select the `.zip` file, then press **`N`** in the 3D Viewport → **`ToonForge`** tab!

## Video Tutorial (2.5 Min Real-Time Demo)
Watch how to turn any anime character from PBR to Cel Anime in 1 click without breaking eyebrows:
- https://youtu.be/HwlKFR_c1lk

---

## Upgrade to ToonForge Pro (25% OFF for Lite Users — $14.25)
Need **Spider-Verse Comic Halftones**, **Manga Ink & 45° Cross-Hatching**, **Arcane Hand-Painted**, **Cyberpunk Neon**, plus **GPv3 Line Art** outlines?
- [**Unlock ToonForge Pro — $14.25 (25% OFF with code `LITE2PRO25`)**](https://polyforgeworks.gumroad.com/l/toonforge-pro/LITE2PRO25)
