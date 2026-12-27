# MSeq case

A laser-cut box for the MSeq board, from 3 mm clear acrylic: a top and a bottom plate held apart
by the board's standoffs, and 4 sides whose tabs sit in slots in the plates. The names of the
connectors and switches, "MSeq" and the MF Room logo are engraved on the top plate and the sides.
The screen shows through the top plate.

Outside, it measures 135.7 × 82.6 × 38.6 mm.

![The connector side, the switch side and the side opposite the connectors as you face them, and the top plate over the board](out/preview.svg)

## Making the files

`mseq_case.py` draws the case from the board file, so after a board change, just run it again:

```sh
python3 case/mseq_case.py  # Python 3, no packages: writes case/out/
```

It also checks that everything fits: enough acrylic round the holes, room round the plugs and
switches, and labels clear of each other and of the screen. The sizes are set at the top of the
script, each with a comment.

## Cutting

| File | What |
|---|---|
| `out/sheet.svg`, `out/sheet.dxf` | All 6 pieces on one 283 × 175 mm sheet |
| `out/top.svg`, `out/bottom.svg`, `out/side_*.svg` | One piece each |
| `out/print_check.svg` | The plates and sides at 1:1 on A4, to check against the board |

- **Colours:** red lines are cuts, black fills are engraving. In the DXF, they are on the `CUT`
  and `ENGRAVE` layers; fill the engraving even-odd.
- **Engraving** goes on the top plate's top face and on the sides' outer faces.
- **Sheet thickness:** if your sheet isn't exactly 3 mm, set `SHEET` in the script and run it
  again.
- **Kerf:** holes are drawn at their nominal size; allow for the kerf in your laser software.
- **Before cutting,** print `out/print_check.svg` at 100 % and lay it on the board: the holes
  should line up with the screws, the sockets and the switches.

## Hardware

| Use | Parts |
|---|---|
| Case and board | 4 × M3 6 mm male-female standoffs, 4 × M3 25 mm female-female standoffs, 8 × M3 × 6 screws |
| Screen | 4 × M3 12 mm female-female standoffs, 8 × M3 × 6 screws (4 under the board, 4 on the module), a 4-pin 2.54 mm male header soldered under the module |

## Assembly

1. **Screen:** screw the 12 mm standoffs onto the board's screen holes from underneath. Plug the
   screen's header into J1 and screw the module on.
2. **Standoffs:** a 6 mm standoff goes up through each corner hole, and a 25 mm one screws on
   top.
3. **Switch side** into the bottom plate's slots. It goes first because the switches stick out
   past the board's edge.
4. **Board:** set it on the bottom plate about 4 mm short of its place, slide it until the
   switches come through their holes, and screw it on from underneath.
5. **The other 3 sides** into their slots.
6. **Top plate** onto the tabs, screwed into the 25 mm standoffs.

## 3D view

`out/3d/` holds a copy of the project with the case around the board. Open
`out/3d/mseq_in_case.kicad_pro` in KiCad, open its board and press Alt+3.

- **To see inside,** untick `case_top.wrl` in the CASE1 footprint's 3D models.
- **To export to STEP or GLB** (File > Export), tick "Substitute similarly named models", or the
  case is left out.
- **The copy is only for looking:** each run overwrites it, and git ignores it.

## Renders

`render.py` renders the board in its case for the website: three stills (three-quarter view,
top, connector side) and a 12 s turntable loop as MP4 and WebM, on the site's paper colour.

```sh
blender -b -P case/render.py                 # everything: about 75 min on an RTX 2070
blender -b -P case/render.py -- --quick      # small and noisy, to try light and angles
blender -b -P case/render.py -- --only top   # some of: hero top connectors turntable
blender -b -P case/render.py -- --quick --samples 64 --only turntable   # the loop at half size: ~20 min
blender -b -P case/render.py -- --only turntable --frames 80-91         # some frames at full size
```

Check a change with a quick run first: flicker shows only in motion, in the whole loop.

- **Needs** Blender 5, KiCad 10's `kicad-cli` and ffmpeg. With the Geist fonts installed, the
  screen and the silkscreen use them.
- **It downloads** the KiCad library's 3D models that the board names, once, into
  `case/.render/3dmodels/`.
- **Results** are written to `case/.render/out/` (git ignores `case/.render/`). The website keeps
  its own copy.
- **The screen's content** (title, tempo, steps) is set in `screen()` and the `SCREEN_` constants. In
  the turntable its playhead runs at the tempo, 6 bars a turn. The shots and
  their angles are in `SHOTS`.
- **Colours:** the solder mask's colour comes from the board's stackup (a named one, like White,
  through `MASKS` in `render.py`), the silkscreen's too. The pads are ENIG gold, the screen
  module's board is blue, and the case's colours come from `mseq_case.py`.
- **Flicker:** faces that coincide flicker as the board turns. `unfight()` moves apart those in
  view (the MIDI sockets, the slide switches, the plates on the panels), by hundredths of a
  millimetre. After a board change, check that no new ones show.
