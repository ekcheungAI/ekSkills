# Neon street

Read PROMPTS.md and accept one prompt at a time. Step 1 maps to scene level 0, step 7 to level 6. Keep the camera options identical across steps. Step 3 builds a procedural taxi from `taxi_portable.py`. The reel used a separate Tripo taxi. This skill runs without a GLB, Tripo account or credits.

## Set up once

From the extracted `neon-street` folder, use Blender 5.2 or later and Python 3 with a virtual environment. The commands use a POSIX shell. Set `BLENDER=blender` on systems with Blender on PATH. On macOS with the standard app install:

    BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
    python3 -m venv .venv
    .venv/bin/python -m pip install fonttools certifi
    export SSL_CERT_FILE="$(.venv/bin/python -m certifi)"
    .venv/bin/python get_assets.py assets
    .venv/bin/python fonts.py assets/dl/fonts assets/fonts

Python's standard library downloads the assets, certifi provides a trusted CA bundle, and FontTools builds the local font subsets. Blender ships its own scene runtime. The street and lantern require no Node.js, NumPy or Pillow in the setup environment. CPU is the default for both scenes. Set `NEON_DEVICE=METAL` to use a compatible Mac GPU. `NEON_HOME` can point to an alternate prepared asset root.

## Run each prompt

Replace N with the requested scene level. Use a new output folder per step.

    "$BLENDER" -b --factory-startup --python-exit-code 1 -P street.py -- --steps N --view words --drive 1.4 --start 47 --size 540x960 --samples 48 --out results/step-N

Inspect scale and fixed framing, night lamps, taxi and road contact, wall textures, tinted light spill, mirror puddles, then rain and depth of field. The seventh prompt asks for 1080x1920. Use that size and 160 samples only when you want a full-resolution still.

## Compare two stills

In the same folder and with the same framing, omit wet-road treatment by adding `--without 6` to the level-5 render. For example, use the same output folder for both:

    "$BLENDER" -b --factory-startup --python-exit-code 1 -P street.py -- --steps 5 --view words --drive 1.4 --start 47 --out results/compare
    "$BLENDER" -b --factory-startup --python-exit-code 1 -P street.py -- --steps 5 --view words --drive 1.4 --start 47 --out results/compare --without 6

Compare `step5w.png` and `step5w-without-6.png`. Other omitted steps get their own suffix. Rerunning the same variant writes the same filename.

## Try the seven own-scene prompts

Use the numbered own-scene prompts in PROMPTS.md on your scene, or use the bundled lantern on a workbench to replay each step. The lantern stages are numbered 1 to 7, with no offset.

    "$BLENDER" -b --factory-startup --python-exit-code 1 -P own7.py -- --steps 1,2,3,4,5,6,7 --samples 48 --out results/lantern

Look for the shift from a grey blockout to lit, textured materials, local light spill, uneven bench sheen, then dust, mist and depth of field. To compare the bench sheen with the earlier wall experiment, rerun stage 6 with `--wet wall`. The two stills are `own6.png` and `own6-wall.png`.

## Sources

The code and instructions follow the repository’s MIT license. [Poly Haven textures](https://polyhaven.com/license) are CC0. [Chiron GoRound TC](https://github.com/google/fonts/tree/main/ofl/chirongoroundtc), [Noto Sans HK](https://github.com/google/fonts/tree/main/ofl/notosanshk) and [Manrope](https://github.com/google/fonts/tree/main/ofl/manrope) are distributed upstream under the SIL Open Font License. Setup fetches these assets and builds font subsets locally.

Made in Blender with Claude Code. Taxi shape made with Tripo. Wall photos: Poly Haven.

The Tripo credit applies to the filmed taxi. This skill includes only the procedural taxi code. The filmed model and maps, audio, footage, fonts and textures are outside this repository package.
