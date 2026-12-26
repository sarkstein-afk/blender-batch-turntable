# Blender 4.2–4.5+ Headless CAD Turntable & Hero Renderer (MIT)

![XuanChuang HardwareViz Blender 4.5 Studio](https://sarkstein-afk.github.io/xuanchuang-3d-studio/assets/sku03_hero.jpg)

One-command **Blender 4.2–4.5+ Cycles OptiX** CLI script that imports any raw CAD `.STL` or `.OBJ`, auto-normalizes millimeter CAD scale (`mm → m`), centers XY & grounds `Z=0`, applies a zero-texture procedural matte FDM PLA shader, sets up AgX 3-point softbox lighting, and renders multi-angle hero PNGs or 360° turntable frames automatically.

## Quick Start
```bash
# Render 4 evenly spaced 1200x1200 studio hero angles using Cycles OptiX GPU
blender -b --python blender_batch_turntable.py -- \
  --input your_part.stl \
  --out ./renders \
  --views 4 \
  --res 1200 \
  --samples 48

# Render a 36-frame 360-degree product turntable sequence
blender -b --python blender_batch_turntable.py -- --input your_part.stl --out ./turntable --views 36 --res 1080 --samples 32
```

## Features
- Zero external image textures — pure procedural Z-axis 0.2 mm FDM micro-layer satin shader
- Automatic millimeter CAD import detection (`max_dim > 1.5 m → scale 0.001`) + `Z=0` grounding
- Automatic **Cycles OptiX / CUDA / HIP / Metal** GPU activation (falls back gracefully to CPU)
- AgX Medium High Contrast color management + scale-adaptive 3-point softbox lighting

## Need 14 Industrial Shaders, 3 Studio Rigs, N-Panel Add-on & 36 Hard-Surface KitBash Parts?
- 📖 **Blender 4.5 Procedural FDM PLA & Studio Lighting Guide (EN/ZH)**: https://sarkstein-afk.github.io/xuanchuang-3d-studio/guides/blender-45-procedural-fdm-pla-hardware-rendering.html
- 🎨 **Ultimate Blender 4.5 Hardware Artist Bundle ($6.99 / ¥7.9 Launch Special)** — 14 Asset-Browser pure procedural metal/PLA/carbon/PCB shaders + 3 Cycles studio rigs + N-Panel add-on + 36 industrial/electronics KitBash parts: https://sarkstein-afk.github.io/xuanchuang-3d-studio/#bundles
- 🧰 **All-8 Digital Master Vault ($9.99 / ¥9.9 Launch Special)**: https://sarkstein-afk.github.io/xuanchuang-3d-studio/#bundles
