# MSeq case

A laser-cut box for the MSeq board, all from 3 mm acrylic:

- a bottom plate and a clear top plate with engraved labels, held apart by the board's standoffs;
- 4 side panels, whose tabs sit in slots in the two plates.

The top plate is engraved with the name of every connector and switch, "MSeq" and the MF Room
logo. The connector and switch sides carry the same names under their holes, and the side
opposite the connectors the logo.

The screen shows through the top plate.

![The connector side, the switch side and the side opposite the connectors as you face them, and the top plate over the board](out/preview.svg)

`mseq_case.py` draws it from `../mseq.kicad_pcb`: the outline, the holes and the parts come from
the board, so a board change only needs a rerun.

The labels' outlines are in `labels.json`, in Geist Bold, taken from the board's silkscreen
before the labels moved to the case. On the top plate, the script places:

- the MIDI and USB labels just inside the connector side, over their sockets. They shrink if two
  sockets are too close for their labels to stay 1 mm apart;
- the switch labels just inside the switch side, beside their holes: RESET and BOOT centred on
  theirs, and ON/OFF and SLV/MST at the two ends of each slide's hole, with a bracket on their
  left joining the two;
- the logo at the top left, 1.5 mm in from the side, and "MSeq" 3 mm after it, its capitals
  level with the logo's hexagon. The two are centred in the strip between the connector labels
  and the screen module, so nothing engraved sits over the screen. The module's outline is taken
  as 3 mm round its holes (`SCREEN_PCB_MARGIN`).

On the connector and switch sides, the same labels sit in one row under the holes, each under
its socket or switch, and a slide's two at the ends of its hole, joined by a bracket underneath.
They are as large as on the top plate when there's room: the row and the brackets have to fit
under the lowest hole, with neighbours 1 mm apart.

The brackets show which two labels belong to the same slide switch. They are drawn with the
labels' stroke and scale with them (`BRACKET`).

The logo comes from `../res/mfroom_logo_square.svg`. On the side opposite the connectors, it is
centred along the panel and over the board.

It also checks the result:

- at least 2 mm of acrylic next to every hole and slot;
- air round everything that shows through a side: 0.5 mm for the plugs, 1 mm for the switches
  and buttons;
- a slot for every tab;
- the standoffs clear of the sides, and the parts under the top plate;
- on the top plate, labels at least 1 mm apart, and clear of the slots, the screws and the
  screen module;
- on the side panels, the engraving at least 1.5 mm inside the edges, and 1 mm clear of the
  holes and of each other;
- each bracket clear of its own two labels, and 1 mm from everything else.

```sh
python3 case/mseq_case.py  # Python 3, no packages: writes case/out/
```

## 3D view

`out/3d/` holds a copy of the project with the case on its board, for KiCad's 3D viewer:

1. Open `out/3d/mseq_in_case.kicad_pro` in KiCad, then its board.
2. Press Alt+3 (View > 3D Viewer).

The case is 3 models on an extra footprint, CASE1. It is on the board only, with no pads, and
draws the plates' outline on F.Fab, so you can click it there.

| Model | What |
|---|---|
| `case_body.wrl` | The bottom plate, the 4 sides with their engraving, the standoffs, the screen standoffs' nuts under the board, and the screws under the bottom plate |
| `case_top.wrl` | The top plate, its engraving and its screws. To look inside, untick it in CASE1's properties, on the 3D Models tab. |
| `stand_ins.wrl` | A plain block for the screen module, which isn't on the board: its circuit board and its glass, 12 mm above the board, its 4 screws, and its male header in J1 |

- **The screen module** is only approximate: its holes come from the board, its glass from
  `SCREEN_PIXELS`. The board's parts are the board's own models: see
  [3D models](../README.md#3d-models) for the 5 that KiCad's library lacks.
- **After a board change,** rerun the script, then reopen the copy.
- **The copy is only for looking:** make changes in `../mseq.kicad_pcb`. The script overwrites the
  copy, and git ignores `out/3d/`.

**To export it as one file,** with the copy's board open in KiCad, use File > Export:

| Format | For | How |
|---|---|---|
| STEP | CAD tools | Tick "Substitute similarly named models" |
| GLB | 3D viewers | The same |
| VRML | Viewers that read it | Nothing to set |

- **Why the option:** KiCad's STEP and GLB exports only take STEP models. So the script also writes
  each model as a STEP file of the same name (`case_body.step`, `case_top.step`,
  `stand_ins.step`), and the option has KiCad use them in place of the `.wrl` files. Without it,
  the case is left out.
- **In the STEP files,** each piece is its own solid, named: the plates, the 4 sides, each
  engraved label, the standoffs, the nuts, the screws and the screen module.

## Heights

z is the height above the bottom plate.

| Piece | z (mm) |
|---|---|
| Top plate | 32.6 to 35.6 |
| 25 mm standoffs | 7.6 to 32.6 |
| The board | 6 to 7.6 |
| 6 mm standoffs | 0 to 6 |
| Bottom plate | -3 to 0 |

- **Outside:** 127.7 × 82.6 × 38.6 mm, plus feet.
- **The side panels** are 32.3 mm tall, 0.3 mm short of the gap, so the standoffs set the
  height.
- **The MIDI sockets** are 19.5 mm tall, which leaves 5.5 mm under the top plate.
- **The screen** plugs into J1, an 8.5 mm socket, with a classic male header under the module
  (2.5 mm of plastic, 6 mm of pin).
  - The plastic stops 1 mm above the socket on the 12 mm standoffs, so the screws press the
    module onto the standoffs, not onto the header. The pins go 5 mm into the socket.
  - The glass is about 10 mm under the top plate.
  - The script checks that the plastic clears the socket, that the pins go at least 4.5 mm in,
    and that the module and its screws stay under the top plate. If you change the socket or
    the standoffs, set `SCREEN_SOCKET` and `SCREEN_GAP`.
- **The panels** sit 0.5 mm clear of the board's edges.
  - The connector side and the side opposite it run the full length. The two short sides fit
    between them.
  - The top tabs sit 3 mm off the bottom ones, so each panel fits only one way round.

## Holes in the sides

| Side | Hole | Size | Air round the part |
|---|---|---|---|
| Connector side | One slot for MIDI IN 1, MIDI IN 2, MIDI OUT and MIDI THRU | 18 mm tall, round ends | 1 mm above and below a plug's moulded body (about Ø16 on the ESI MIDIMATE eX) |
| Connector side | USB-C | 13.5 × 8 mm | 0.6 mm across and 0.75 mm up and down, round the largest plug body the USB-C spec recommends (12.35 × 6.5 mm) |
| Switch side | ON/OFF and MST/SLV | 6 × 4 mm | 1 mm round the actuator and its travel |
| Switch side | RESET and BOOT | 9.1 × 9 mm | 1 mm round the button's case, which reaches into the panel |

- **The MIDI slot lets the plugs' moulded bodies through,** not only their metal sleeves. On the
  ESI MIDIMATE eX, only about 8 mm of metal sticks out of the body: a plug stopped by the panel
  would go only 4.5 mm into its socket, and hold loosely.
  - That's why the top plate sits on 25 mm standoffs: with 20 mm ones, the acrylic over the
    slot would be 0.7 mm, and the script wants at least 2.
  - The script checks the slot leaves at least 0.5 mm round each Ø16 body (`DIN_PLUG`). If your
    cables' bodies are taller than 17 mm, raise `DIN_PLUG` and `DIN_HOLE`: a slot taller than
    19 mm shows a gap above the sockets.
- **One slot, not 4 holes:** the sockets clip into each other, about 19.5 mm apart, which leaves
  no room for acrylic between the plugs. Two plugs fit side by side only if their bodies are
  narrower than that.
- **The slot's top edge sits 0.5 mm under the sockets' top,** so no gap shows above them, even
  with the sockets' and the cut's tolerances.
- The air is set by `CLEARANCE` (the plugs, and the gap between the board and the sides),
  `DIN_HOLE`, `SWITCH_CLEARANCE` and `USB_HOLE`.

**The switches sit inside their holes:**

- The slide actuators end about flush with the outside of the panel, so you move them with a
  fingernail.
- The RESET and BOOT plungers sit 2.35 mm inside their holes (their footprint's fabrication
  outline puts the tip 0.65 mm into the panel): press them with a fingertip or a pen.

| Part | Source |
|---|---|
| MIDI socket: 19.5 mm tall, Ø14 opening centred 10 mm above the board | DIN-504 drawing (LCSC C23689428) |
| MIDI plug: moulded body about Ø16, with about 8 mm of metal sleeve past it | ESI's photo of the MIDIMATE eX, measured against the standard 13.2 mm sleeve |
| Button: case 7.0 mm tall, plunger Ø3.51 centred 4.0 mm above the board | TE customer drawing C-1825027 |
| J1, the screen's socket: 8.5 mm tall | XFCN PM254V-11-04-H85 (LCSC C541851) |
| Slide actuator: 1.6 to 3.6 mm above the board | KiCad's 3D model of the C&K OS102011MA1Q |

## Cutting

| File | What |
|---|---|
| `out/sheet.svg`, `out/sheet.dxf` | All 6 pieces on one 267 × 175 mm sheet of 3 mm clear cast acrylic |
| `out/top.svg`, `out/bottom.svg`, `out/side_*.svg` | One piece each; the sides as you face them from outside |
| `out/print_check.svg` | The two plates and the two sides with holes at 1:1 on A4, with the board |
| `out/preview.svg` | The views above |
| `out/3d/` | The board in its case, for KiCad's 3D viewer and its 3D exports: see [3D view](#3d-view). Not in git. |

- **Colours:** in the SVGs, red hairlines are cuts and black fills are engraving. If your cutter
  uses other colours, change `CUT` and `ENGRAVE` in the script.
- **Engraving faces:** the top plate's labels and logo go on its top face. On the side panels, the
  labels and the logo go on the outer face. Each piece is drawn with that face up.
- **The DXF** is R12 in millimetres. The cuts are on the `CUT` layer, and the outlines of the
  engraving are on the `ENGRAVE` layer, to fill in the laser software. Fill them even-odd: an
  outline inside another is a hole, like the logo's ring or the inside of an O.
- **Sheet thickness:** set `SHEET` to your sheet's measured thickness, then rerun. The slots
  follow it, 0.1 mm wider than the sheet.
- **Kerf:** holes and slots are drawn at their nominal size (3.4 mm for M3); allowing for the
  kerf is up to the cutter.

**Before cutting,** print `out/print_check.svg` at 100 % (its bar measures 50 mm):

- lay the plates on the board: the screw holes should sit on the board's corner holes;
- hold the two sides against the board's edges: the holes should sit over the sockets, the
  USB-C and the switches.

## Hardware

| Use | Parts |
|---|---|
| Case and board | 4 × M3 6 mm male-female standoffs, 4 × M3 25 mm female-female standoffs, 8 × M3 × 6 screws |
| Screen | 4 × M3 12 mm male-female standoffs, 4 × M3 nuts, 4 screws for the module (M2.5 if its holes are smaller), and a 4-pin classic 2.54 mm male header soldered under the module, its long pins down |
| Feet | 4 rubber feet, taller than the screw heads under the bottom plate |

The board needs no nuts: each 6 mm standoff's thread goes up through the board into a 25 mm
standoff, which clamps it.

## Assembly

The slide switches stick out 3.6 mm past the board's edge, so the switch side goes on first and
the board slides into it.

1. **Screen onto the board:** the 12 mm standoffs go male end down through the board's screen
   holes, with nuts underneath. Plug the screen's header into J1 and screw the module on.
2. **Standoffs onto the board:** a 6 mm standoff goes up through each corner hole, and a 25 mm
   standoff screws onto its thread on top.
3. **The switch side** into the bottom plate's slots, its holes facing the board's switches.
4. **The board:** set it on the bottom plate about 4 mm short of its place, then slide it across
   until the switches come through their holes. Screw it on from underneath with 4 M3 × 6 screws.
5. **The other 3 sides** into their slots.
6. **The top plate** onto all the top tabs, screwed into the 25 mm standoffs with 4 M3 × 6
   screws. Stick the feet under the bottom plate.
