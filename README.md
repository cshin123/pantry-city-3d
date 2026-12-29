# Pantry City

Your pantry as a miniature 3D city at dusk. Each shelf is a neighbourhood, and every food is a building shaped like its package. As you use something up, its contents drop and its lights go out.

![Three phone screens: the whole city, a close-up of the jars shelf, and the list of food to eat soon](docs/screens.jpg)

- **See what's left** by looking at the city, or tap a building to update it.
- **Eat soon** lists food that is close to its date, and **Shopping** lists staples that are running low.
- **Cook** matches recipes to what is on the shelves.
- **In Claude**, type "used some rice" or send a photo of your groceries, and the city updates itself.

The buildings and island are modelled in Blender with Python scripts and drawn in the browser with three.js. The page has no build step and no framework. Built with [Claude](https://claude.com).

## What is here

| Path | What it is |
| --- | --- |
| `site/` | The city itself: a static page, with no build step |
| `index.html`, `.nojekyll` | Let GitHub Pages serve the city from this repository |
| `site/app.js` | Inventory, panels, recipes, and the link to Claude |
| `site/city.js`, `site/setting.js` | The 3D city, and the island around it |
| `site/sound.js` | Music and effects playback |
| `site/lib/three/` | A bundled copy of three.js (MIT licence, included) |
| `models.py` | Builds the buildings and landmarks in Blender: `site/models.json` and `pantry-city.blend` |
| `env.py` | Builds the island in Blender: `site/setting.json`, `site/land.jpg`, `site/far.jpg` |
| `door.py`, `encode.sh` | Render the opening film, where pantry doors open onto the city, and turn it into video |
| `score.py` | Composes the music, film sound and effects |
| `seed.py` | Writes the sample pantry and recipes: `seed/all.json` for Claude, `site/demo.json` for everywhere else |
| `fonts/`, `trumpet-samples/` | Fonts and recordings those scripts use |
| `pantry-city.blend`, `pantry-city-opening.blend` | The models and the opening film as Blender scenes |

## Run it

```
python3 -m http.server 8000 -d site
```

Then open http://localhost:8000. Outside Claude, the city opens with sample stock that you can change freely; nothing is saved. Saved inventories, typed updates and photos use Claude's built-in database and model (`window.claude` in `site/app.js`), so they only work when the page is published in Claude.

## Rebuild the assets

[REBUILD.md](REBUILD.md) has the steps for the opening film and the sound. The scripts are saved as they were used and have not been re-run from this repository, and some contain fixed paths such as `/root/city` that need changing first.

`models.py` and `env.py` need Blender's Python module (`bpy`) and take the output folder as their last argument: `python3 models.py site`.

## Credits

- three.js, MIT licence
- FluidR3 GM sound font, MIT licence
- Trumpet recordings from [tonejs-instruments](https://github.com/nbrosowsky/tonejs-instruments), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), originally from VSCO 2. The seven used are in `trumpet-samples/`, and were pitched, filtered and mixed into `site/music.mp3`. This licence requires credit wherever the music is used.
- Alfa Slab One, Gabarito, Lilita One and Chango, SIL Open Font License. The page loads its fonts from Google Fonts; the copies in `fonts/` come with their licences.
