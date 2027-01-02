# DecalForge Lite v2.0 (Free Blender 4.2 – 5.3+ Extension)

![DecalForge-Lite 2027 Showcase](images/decalforge_2027_hero.jpg)

Non-destructive curved-surface procedural decals for Blender 4.2 – 5.3+ (EEVEE Next & Cycles), featuring a **Live 3D GPU Interactive Stamper** and **Auto-Match Host Surface Material**.

![DecalForge v2.0 Showcase](images/decalforge_v2_qa_render.png)

## What's New in v2.0.0

- **Live 3D Viewport GPU Interactive Stamper**: Hover over any curved mesh with a tangent-aligned 3D preview reticle and bottom HUD. Adjust everything without leaving the viewport:
  - `LMB`: Stamp decal continuously
  - `Mouse Wheel`: Resize decal live
  - `Q` / `E` (or `Shift + Wheel`): Rotate decal live
  - `Alt + Wheel`: Tweak surface offset
  - `[` / `]`: Cycle presets on the fly
  - `M`: Toggle Auto-Match Host Surface Material
  - `Backspace`: Undo last stamp without exiting stamp mode
- **Auto-Match Host Surface Material**: Samples the target polygon's `Principled BSDF` Base Color, Metallic, and Roughness so bolts, vents, and hatches blend directly into painted armor, brushed metal, or plastic.
- **Upgraded Cavity AO Depth**: Recessed vents, sockets, and panel grooves include subtle cavity darkening for stronger 3D depth in both EEVEE Next and Cycles.
- **Batch Multi-Decal Inspector & Re-Project**: Select multiple decals to adjust bump depth, color, metallic, roughness, or snap decals back onto edited geometry in one click.

## Free Lite vs. Pro v2.0

| Feature | **Lite v2.0 (Free, GPL-3.0)** | **Pro v2.0 ($14.25 w/ code `DECAL25`)** |
| :--- | :---: | :---: |
| Live 3D GPU Interactive Stamper | Included | Included + **Live `X/Y/Z` Dual-Reticle Symmetry** |
| Auto-Match Host Material & Batch Inspector | Included | Included |
| Procedural Curved Decals (Shrinkwrap + Custom Normals) | 6 Core Decals | **24 Studio Decals** (+Torx, TIG Weld Seam, Corner Bracket, Cable Grommet, Rust Streak, Glow Chevrons, Battle Damage) |
| 1-Click Edge-Loop Rivet & Seam Arrays | — | Included |
| Aspect-Safe Custom PNG & Black/White Stencil Importer + Paint Wear | — | Included (with Live PNG Stamping) |
| Rotation-Preserving X/Y/Z Mirror + Freeze & Join for UE5/Unity/Godot | — | Included |

- **Download Free Lite v2.0.0**: [Latest Release](https://github.com/PolyForgeWorks/DecalForge-Lite/releases/latest)
- **Upgrade to DecalForge Pro v2.0 (25% OFF — `$14.25`)**: [Gumroad (`DECAL25`)](https://polyforgeworks.gumroad.com/l/decalforge-pro/DECAL25)
- **Live Interactive Showcase**: [polyforgeworks.github.io/#decalforge](https://polyforgeworks.github.io/#decalforge)

## Installation

1. Download `decalforge-lite-2.0.0.zip` from [Releases](https://github.com/PolyForgeWorks/DecalForge-Lite/releases/latest).
2. In Blender 4.2 – 5.3+: `Edit -> Preferences -> Get Extensions -> Install from Disk...`
3. Open **3D Viewport -> Sidebar (`N`) -> `DecalForge`**.

## Support & Bug Reports

Report bugs on [GitHub Issues](https://github.com/PolyForgeWorks/DecalForge-Lite/issues) or email `codesummer369@gmail.com`.