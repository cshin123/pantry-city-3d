# Rebuilding the opening film
1. `python door.py 0 180 100 7` renders frames f0000 to f0180 (1080 x 2328, 24 fps). It needs the `bpy` and `Pillow` packages, `pantry-city.blend` from models.py, and the fonts in `film/fonts/` (copies are in `fonts/`). Edit `HERE` at the top to your folder. Last three arguments: size in percent, samples, frame step.
2. `sh encode.sh door/frames site` makes intro.mp4, intro.webm and poster.jpg (ffmpeg with libx264 and libvpx-vp9).
3. `python score.py` makes music.mp3, fx.mp3, film.mp3 and fx.json. It needs numpy, fluidsynth with FluidR3_GM.sf2, and `trumpet-samples/` (from tonejs-instruments, CC BY 3.0). If fx.mp3 changes, copy fx.json into the `const AT =` line of site/sound.js.
`pantry-city-opening.blend` is the same scene, animated, to open in Blender.
After re-encoding intro.mp4, update the `HEAVY` list in site/app.js: kB of video before each half second, from `ffprobe -show_entries packet=pts_time,size`. The page uses it to spot connections too slow for the sharp film.
