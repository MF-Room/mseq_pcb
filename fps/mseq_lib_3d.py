#!/usr/bin/env python3
"""Draw the 3D models of the board's parts that KiCad's 3D library has none for:
- the MIDI sockets (footprint mseq_lib:DIN-504) and the RESET and BOOT buttons
  (mseq_lib:SW2_1825027-A_TEC), the project's own footprints;
- the STM32F413 (U4), the CP2102N (U5), the TPS25821 (U9) and the USB-C sockets (USB1, USB2).
  Their KiCad footprints name a model that KiCad's library doesn't have; the board's copies of them
  name these instead.

Each is drawn from its maker's drawing, simplified to blocks, cylinders and pins:
- the DIN-504, from Haoyu's drawing "DIN SOCKET, DIN-504" (rev A), the datasheet of LCSC C23689428;
- TE's 1825027-5, sold as FSMRA2JH, from TE's customer drawing C-1825027 (rev G4);
- the STM32F413CHU6, from ST's datasheet DocID029162 (rev 6): UFQFPN48, table 105;
- the CP2102N-A02-GQFN20, from Silicon Labs' datasheet (rev 1.5): QFN20, table 8.1;
- the TPS25821DSS, from TI's datasheet SLVSE24C: WSON-12, drawing DSS0012B;
- HRO's TYPE-C-31-M-12, from HRO's drawing (2020-12-08), the datasheet of LCSC C165948.
The pins sit on the pads of the footprint's first copy on the board. The sizes the case also needs
(`DIN_*`, `BUTTON_*`) come from case/mseq_case.py, which also writes the files.

Each model is in its footprint's frame: x as in the footprint, y reversed (KiCad's 3D frame), z
up from the board's top face, in mm.

Run it from anywhere: `python3 fps/mseq_lib_3d.py`. It writes fps/mseq_lib.3dshapes/: a .step
file for each footprint, which the footprint names, and a .wrl file of the same model for viewers
that read only VRML. Standard library only.
"""

import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "case"))

from mseq_case import (BLACK, BUTTON_BODY, BUTTON_PLUNGER, DIN_CENTRE, DIN_HEIGHT,  # noqa: E402
                       DIN_OPENING, DIN_WIDTH, STEEL, Mesh, circle_pts, rect_loop, write_step, write_wrl)

BOARD = os.path.join(HERE, "..", "mseq.kicad_pcb")
OUT = os.path.join(HERE, "mseq_lib.3dshapes")
SOURCE = "fps/mseq_lib_3d.py"

TIN = ((0.80, 0.80, 0.82), 0.0)  # tin plating: the socket's contacts, the button's frame and pins
GOLD = ((0.83, 0.69, 0.33), 0.0)  # the USB-C socket's contacts
MARK = ((0.30, 0.30, 0.32), 0.0)  # a chip's pin-1 dot

# The DIN-504. Its face looks towards -x. Measured on the drawing where it gives no figure; assumed
# where it doesn't show the part. Neighbours 19.5 mm apart overlap by 1.5 mm at the face: the real
# parts clip together there, which the drawing doesn't show.
DIN_GROUND_LEGS = 2.5  # the ground legs (pads G1, G2) behind the face
DIN_FLANGE = 1.8  # the face plate's thickness
DIN_DEPTH = 19.0  # face to back
DIN_HOUSING = (13.5, 18.0, 20.0)  # behind the face plate: depth from the face, height, width (measured)
DIN_BASE = 4.0  # the low part behind the housing, out to DIN_DEPTH: its height (measured)
DIN_KEY = 2.7  # the key, at the top of the opening: its width (measured)
DIN_INSERT = 9.3  # the insert in the opening, which holds the contacts: diameter (measured)
DIN_INSERT_BACK = 3.0  # its face, set back from the socket's face (assumed)
DIN_BORE = 10.0  # the opening's depth (assumed: about a plug's metal sleeve)
DIN_CIRCLE = 7.0  # the contacts' circle (DIN 41524), centred on the opening
DIN_CONTACT_HOLE = 1.4  # (assumed)
# Each contact's angle on the circle from straight down, towards its pad's side.
DIN_ANGLES = {"2": 0, "4": 45, "5": 45, "1": 90, "3": 90}
DIN_LEG = (1.0, 0.6, 3.5)  # the legs: along the depth, across, below the board (the 0.6 measured)
DIN_REAR_CONTACTS = ("4", "5")  # behind the housing, they rise from the base to here, then turn in
DIN_REAR_Z = 12.0  # (assumed)

# TE 1825027-5 (FSMRA2JH). Its plunger looks towards +y. Pads 1 and 2 are the fixed contacts, 3 and
# 4 the frame's legs.
BUTTON_TIP = 3.86  # DIM L: the plunger's tip, in front of the fixed contacts
BUTTON_OUT = 1.24  # DIM A: how far it sticks out past the face
BUTTON_CASE = (5.99, 3.68)  # the case: width, depth behind the face
BUTTON_FRAME = (7.11, 0.30, 4.01)  # the steel frame: width, sheet, its back behind the contacts
BUTTON_FACE_TOP = 1.93  # the face is only the case's width for this much at its top (measured)
BUTTON_HOLES = (2.0, 0.92)  # the face's 4 holes: off the plunger's axis each way, diameter (measured)
BUTTON_PLUNGER_HOLE = 3.7  # in the face, round the plunger (assumed)
# The frame's sides, seen from the side (measured): as high as the face's lower part as far back as
# the case, then this high, out to this far behind the contacts, then sloping down to this high at
# the frame's back.
BUTTON_SIDE = (2.86, 2.6, 1.84)
BUTTON_PIN = (0.76, 0.30, 3.5)  # the fixed contacts: across, along the depth, below the board
BUTTON_LEG = (0.41, 0.99, 3.2)  # the frame's legs: the same

# The two QFN chips, by footprint: the body's side (D = E) and height (A, typical), the terminals'
# width (b), length under the body (L) and thickness (A3, or T for ST), and the pin-1 dot's inset
# from the corner and diameter (assumed).
QFNS = {
    "Package_DFN_QFN:QFN-48-1EP_7x7mm_P0.5mm_EP5.6x5.6mm": (7.0, 0.55, 0.25, 0.40, 0.152, (0.9, 0.6)),
    "Package_DFN_QFN:SiliconLabs_QFN-20-1EP_3x3mm_P0.5mm_EP1.8x1.8mm": (3.0, 0.75, 0.25, 0.40, 0.20, (0.5, 0.3)),
}
QFN_CORNER = 0.30  # the CP2102N's 4 corner pads, under the body: their side (c)
# The TPS25821's WSON-12, terminals on its two long sides, by footprint: the body's width across
# the two rows and length along them, its height (0.8 max; the typical assumed), the terminals'
# width (b), length under the body (L) and thickness (A3), and the pin-1 dot's inset from the
# corner and diameter (assumed).
SONS = {
    "Package_SON:WSON-12-1EP_3x2mm_P0.5mm_EP1x2.65": ((2.0, 3.0), 0.75, 0.25, 0.30, 0.20, (0.4, 0.3)),
}
PROUD = 0.02  # the terminals show this much past the body's sides, so a viewer draws them

# HRO TYPE-C-31-M-12. Its opening looks towards +y, and the shell is centred on the footprint's
# origin, as KiCad's footprint draws it. Pads "SH" are the shell's 4 legs.
USB_SHELL = (8.94, 3.26, 7.35)  # the shell, a rounded tube: width, height, length
USB_OPENING = (8.34, 2.56)  # inside it, centred: width, height
USB_CAVITY = 6.2  # the opening's depth, to the insulator at the back (assumed)
USB_TONGUE = (6.6, 0.70, 4.45)  # width (assumed), thickness, length from the insulator (assumed)
# The contacts behind the shell: width, how far past its back, thickness (assumed), and the gap
# between the two that share a wide pad (assumed).
USB_TAIL = (0.20, 0.40, 0.15, 0.10)
# The legs, down the shell's sides from its middle: the front pair's width, the back pair's, how far
# below the board.
USB_LEGS = (0.80, 1.10, 1.01)


def pads(footprint):
    """The pads of the footprint's first copy on the board, in its frame: [(number, (x, y))]."""
    with open(BOARD, encoding="utf-8") as f:
        text = f.read()
    start = text.index(f'\n\t(footprint "{footprint}"\n')
    block = text[start:text.index("\n\t)\n", start)]
    return [(n, (float(x), float(y))) for n, x, y in
            re.findall(r'\(pad "([^"]*)" \w+ \w+\n\t+\(at ([-\d.]+) ([-\d.]+)', block)]


def along_x(mesh, loops, x0, x1, name=None):
    """A region across y and z (y as in the footprint), from x0 to x1."""
    mesh.prism(loops, lambda y, z, x: (x, -y, z), x0, x1, name)


def along_y(mesh, loops, y0, y1, name=None):
    """A region across x and z, from y0 to y1 (as in the footprint)."""
    mesh.prism(loops, lambda x, z, y: (x, -y, z), y0, y1, name)


def upright(mesh, loops, z0, z1, name=None):
    """A region across x and y (as in the footprint), from z0 to z1."""
    mesh.prism(loops, lambda x, y, z: (x, -y, z), z0, z1, name)


def box(mesh, x0, y0, z0, x1, y1, z1, name=None):
    """A block between two corners, given in either order across x and y."""
    upright(mesh, [rect_loop(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))], z0, z1, name)


def stadium(cx, cz, width, height, steps=16):
    """A rounded slot across x and z: straight top and bottom, half circles at its ends."""
    r = height / 2
    ends = [(cx + width / 2 - r, -90), (cx - width / 2 + r, 90)]  # each end's centre, its first angle
    return [(x + r * math.cos(math.radians(a + 180 * k / steps)), cz + r * math.sin(math.radians(a + 180 * k / steps)))
            for x, a in ends for k in range(steps + 1)]


def din_opening():
    """The opening seen from the front, across y and z: a circle less the key, which hangs from its
    top down to the insert."""
    r, w = DIN_OPENING / 2, DIN_KEY / 2
    edge = math.degrees(math.acos(w / r))  # where the key's right side meets the circle
    steps = 64
    # from the key's left side, the long way round to its right side
    arc = [180 - edge + (2 * edge + 180) * k / steps for k in range(steps + 1)]
    loop = [(r * math.cos(math.radians(a)), DIN_CENTRE + r * math.sin(math.radians(a))) for a in arc]
    bottom = DIN_CENTRE + DIN_INSERT / 2
    return loop + [(w, bottom), (-w, bottom)]


def din_504(footprint):
    p = dict(pads(footprint))
    face = p["G1"][0] - DIN_GROUND_LEGS
    body, metal = Mesh(BLACK, "housing"), Mesh(TIN, "contact")
    half, opening = DIN_WIDTH / 2, din_opening()
    depth, height, width = DIN_HOUSING
    along_x(body, [rect_loop(-half, 0.0, half, DIN_HEIGHT), opening], face, face + DIN_FLANGE, "face")
    housing = rect_loop(-width / 2, 0.0, width / 2, height)
    along_x(body, [housing, opening], face + DIN_FLANGE, face + DIN_BORE)
    along_x(body, [housing], face + DIN_BORE, face + depth)
    along_x(body, [rect_loop(-width / 2, 0.0, width / 2, DIN_BASE)], face + depth, face + DIN_DEPTH)
    holes = []
    for n, a in DIN_ANGLES.items():
        side = math.copysign(1, p[n][1]) if a else 0
        y = side * DIN_CIRCLE / 2 * math.sin(math.radians(a))
        z = DIN_CENTRE - DIN_CIRCLE / 2 * math.cos(math.radians(a))
        holes.append(circle_pts(y, z, DIN_CONTACT_HOLE / 2, 16))
    insert = circle_pts(0.0, DIN_CENTRE, DIN_INSERT / 2, 48)
    along_x(body, [insert] + holes, face + DIN_INSERT_BACK, face + DIN_BORE, "insert")
    d, w, below = DIN_LEG
    for n, (x, y) in p.items():
        box(metal, x - d / 2, y - w / 2, -below, x + d / 2, y + w / 2, 0.0)
        if n in DIN_REAR_CONTACTS:
            box(metal, x - d / 2, y - w / 2, DIN_BASE, x + d / 2, y + w / 2, DIN_REAR_Z)
            box(metal, face + depth, y - w / 2, DIN_REAR_Z - d, x - d / 2, y + w / 2, DIN_REAR_Z)
    return [body, metal]


def button(footprint):
    p = dict(pads(footprint))
    cx = (p["1"][0] + p["2"][0]) / 2
    front = p["1"][1] + BUTTON_TIP - BUTTON_OUT  # the face
    width, sheet, back = BUTTON_FRAME
    case_w, case_d = BUTTON_CASE
    z, dia = BUTTON_PLUNGER
    lower = BUTTON_BODY - BUTTON_FACE_TOP
    case, frame, plunger = Mesh(BLACK, "case"), Mesh(TIN, "frame"), Mesh(BLACK, "plunger")

    outline = [(cx - width / 2, 0.0), (cx + width / 2, 0.0), (cx + width / 2, lower), (cx + case_w / 2, lower),
               (cx + case_w / 2, BUTTON_BODY), (cx - case_w / 2, BUTTON_BODY), (cx - case_w / 2, lower),
               (cx - width / 2, lower)]
    off, hole = BUTTON_HOLES
    holes = [circle_pts(cx + i * off, z + j * off, hole / 2, 16) for i in (-1, 1) for j in (-1, 1)]
    along_y(frame, [outline, circle_pts(cx, z, BUTTON_PLUNGER_HOLE / 2, 48)] + holes, front - sheet, front, "face")
    contacts = p["1"][1]
    high, out, low = BUTTON_SIDE
    side = [(front - sheet, 0.0), (front - sheet, lower), (front - case_d, lower), (front - case_d, high),
            (contacts - out, high), (contacts - back, low), (contacts - back, 0.0)]
    for x0 in (cx - width / 2, cx + width / 2 - sheet):
        along_x(frame, [side], x0, x0 + sheet, "frame")
    box(case, cx - case_w / 2, front - case_d, 0.0, cx + case_w / 2, front - sheet, BUTTON_BODY)
    along_y(plunger, [circle_pts(cx, z, dia / 2, 48)], front - sheet, front + BUTTON_OUT)
    for n, (a, d, below) in (("1", BUTTON_PIN), ("2", BUTTON_PIN), ("3", BUTTON_LEG), ("4", BUTTON_LEG)):
        x, y = p[n]
        box(frame, x - a / 2, y - d / 2, -below, x + a / 2, y + d / 2, 0.0, "pin")
    return [case, frame, plunger]


def qfn(footprint):
    size, height, b, length, thick, (inset, dot) = QFNS[footprint]
    half = size / 2
    body, metal, mark = Mesh(BLACK, "body"), Mesh(TIN, "terminal"), Mesh(MARK, "pin 1")
    box(body, -half, -half, 0.0, half, half, height, "body")
    p = pads(footprint)
    for n, (x, y) in p:
        if not n or max(abs(x), abs(y)) < half / 2:  # the paste openings, the exposed pad
            continue
        if abs(abs(x) - abs(y)) < 1e-6:  # a corner pad
            c = QFN_CORNER / 2
            box(metal, x - c, y - c, 0.0, x + c, y + c, thick, "terminal")
        elif abs(x) > abs(y):  # on the left or right side
            box(metal, math.copysign(half + PROUD, x), y - b / 2, 0.0, math.copysign(half - length, x), y + b / 2,
                thick, "terminal")
        else:  # on the top or bottom side
            box(metal, x - b / 2, math.copysign(half + PROUD, y), 0.0, x + b / 2, math.copysign(half - length, y),
                thick, "terminal")
    x1, y1 = dict(p)["1"]
    centre = (math.copysign(half - inset, x1), math.copysign(half - inset, y1))
    upright(mark, [circle_pts(*centre, dot / 2, 24)], height, height + 0.01, "pin 1")
    return [body, metal, mark]


def son(footprint):
    (width, length), height, b, lead, thick, (inset, dot) = SONS[footprint]
    hx, hy = width / 2, length / 2
    body, metal, mark = Mesh(BLACK, "body"), Mesh(TIN, "terminal"), Mesh(MARK, "pin 1")
    box(body, -hx, -hy, 0.0, hx, hy, height, "body")
    p = pads(footprint)
    for n, (x, y) in p:
        if not n or abs(x) < hx / 2:  # the paste openings, the exposed pad
            continue
        box(metal, math.copysign(hx + PROUD, x), y - b / 2, 0.0, math.copysign(hx - lead, x), y + b / 2, thick,
            "terminal")
    x1, y1 = dict(p)["1"]
    centre = (math.copysign(hx - inset, x1), math.copysign(hy - inset, y1))
    upright(mark, [circle_pts(*centre, dot / 2, 24)], height, height + 0.01, "pin 1")
    return [body, metal, mark]


def usb_c(footprint):
    width, height, length = USB_SHELL
    gap_w, gap_h = USB_OPENING
    front, back = length / 2, -length / 2
    shell, plastic, metal = Mesh(STEEL, "shell"), Mesh(BLACK, "insulator"), Mesh(GOLD, "contact")
    along_y(shell, [stadium(0.0, height / 2, width, height), stadium(0.0, height / 2, gap_w, gap_h)], back, front, "shell")
    inside = front - USB_CAVITY
    along_y(plastic, [stadium(0.0, height / 2, gap_w, gap_h)], back, inside, "insulator")
    tongue_w, tongue_t, tongue_l = USB_TONGUE
    box(plastic, -tongue_w / 2, inside, height / 2 - tongue_t / 2, tongue_w / 2, inside + tongue_l,
        height / 2 + tongue_t / 2, "tongue")
    sheet = (width - gap_w) / 2
    front_leg, back_leg, below = USB_LEGS
    tail, past, thick, apart = USB_TAIL
    spots = {}  # each contact pad's x: the contacts on it
    for n, (x, y) in pads(footprint):
        if n == "SH":  # a leg, down the shell's side
            d = front_leg if y > 0 else back_leg
            box(shell, math.copysign(width / 2, x), y - d / 2, -below, math.copysign(width / 2 - sheet, x), y + d / 2,
                height / 2, "leg")
        elif n:
            spots.setdefault(x, []).append(n)
    for x, names in spots.items():
        offsets = (-(tail + apart) / 2, (tail + apart) / 2) if len(names) == 2 else (0.0,)
        for dx in offsets:
            box(metal, x + dx - tail / 2, back - past, 0.0, x + dx + tail / 2, back, thick, "contact")
    return [shell, plastic, metal]


MODELS = {
    "mseq_lib:DIN-504": din_504,
    "mseq_lib:SW2_1825027-A_TEC": button,
    "Package_DFN_QFN:QFN-48-1EP_7x7mm_P0.5mm_EP5.6x5.6mm": qfn,
    "Package_DFN_QFN:SiliconLabs_QFN-20-1EP_3x3mm_P0.5mm_EP1.8x1.8mm": qfn,
    "Package_SON:WSON-12-1EP_3x2mm_P0.5mm_EP1x2.65": son,
    "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12": usb_c,
}


def main():
    os.makedirs(OUT, exist_ok=True)
    names = []
    for footprint, draw in MODELS.items():
        name = footprint.split(":")[1]
        meshes = draw(footprint)
        write_step(os.path.join(OUT, f"{name}.step"), meshes, name, SOURCE)
        write_wrl(os.path.join(OUT, f"{name}.wrl"), meshes, name, SOURCE)
        pts = [q for mesh in meshes for q in mesh.points]
        lo = [min(q[i] for q in pts) for i in range(3)]
        hi = [max(q[i] for q in pts) for i in range(3)]
        # the extent in the footprint's frame: y back as in the footprint
        print(f"{name}: x {lo[0]:.2f} to {hi[0]:.2f}, y {-hi[1]:.2f} to {-lo[1]:.2f}, z {lo[2]:.2f} to {hi[2]:.2f}")
        names.append(name)
    print(f"wrote {len(names)} models, a .step and a .wrl each, in {os.path.relpath(OUT)}")


if __name__ == "__main__":
    main()
