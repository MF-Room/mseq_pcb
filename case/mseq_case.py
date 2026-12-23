#!/usr/bin/env python3
"""Generate the laser-cut case of the MSeq board from mseq.kicad_pcb.

The case is a box of 3 mm acrylic: a bottom plate and a top plate, held apart by the board's
standoffs (6 mm under the board, 25 mm over it), and 4 side panels whose tabs sit in slots in the
plates. Everything is read from the board file where it can be (outline, holes, parts); the
engraved labels' outlines are in labels.json, and the rest is in the constants below, each with its
source.

Run it from anywhere: `python3 case/mseq_case.py`. It writes case/out/ and fails if a check fails.
case/out/3d/ is a copy of the project with the case on its board, for KiCad's 3D viewer, and the
case's models as STEP too, for KiCad's STEP and GLB exports.
Standard library only.
"""

import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(HERE, "..", "mseq.kicad_pcb")
LABELS = os.path.join(HERE, "labels.json")
OUT = os.path.join(HERE, "out")

# KiCad coordinates throughout: x to the right, y towards the back (the connector side is at the
# smallest y). z is up, 0 at the top face of the bottom plate.

SHEET = 3.0  # acrylic thickness: set it to your sheet's measured thickness, the slots follow it
SLOT_PLAY = 0.1  # the slots are this much wider and longer than the tabs
GAP_BELOW = 6.0  # M3 male-female standoffs, bottom plate to board
BOARD_T = 1.6  # board thickness
GAP_ABOVE = 25.0  # M3 female-female standoffs, board to top plate: tall enough for DIN_HOLE
BOARD_TOP = GAP_BELOW + BOARD_T  # z of the board's top face
INSIDE = BOARD_TOP + GAP_ABOVE  # z of the top plate's lower face
PANEL_SLACK = 0.3  # the side panels are this much shorter than INSIDE: the standoffs set the height
PANEL_H = INSIDE - PANEL_SLACK

CLEARANCE = 0.5  # air between the board and the panels, and round the MIDI and USB-C plugs
PLATE_MARGIN = 3.0  # how far the plates reach past the panels: the acrylic outside each slot
PLATE_RADIUS = 3.0  # the plates' corners
TAB_LENGTH = 10.0
KEY_SHIFT = 3.0  # the top tabs sit this much off the bottom ones, so a panel fits one way round
MIN_LIGAMENT = 2.0  # acrylic left next to every hole and slot
MIN_AIR = 0.3  # under the top plate, over the tallest part
SCREW_HOLE = 3.4  # M3 clearance
STANDOFF_RADIUS = 3.2  # M3 hex standoff, 5.5 mm across flats: 6.35 mm across corners
ARC_STEPS = 24  # segments per quarter circle

# The MIDI sockets: DIN-504 drawing (Legion/Haoyu, LCSC C23689428). The front face is 21.0 wide
# and 19.5 tall; the socket's opening is 14.0 across, centred 10.0 above the board. The sockets
# clip into each other, about 19.5 mm apart, which leaves no room for acrylic between the plugs.
DIN_WIDTH = 21.0
DIN_HEIGHT = 19.5
DIN_CENTRE = 10.0
DIN_OPENING = 14.0
# A MIDI plug's moulded body, just behind its metal sleeve: about 16 mm across on the ESI MIDIMATE eX
# (measured on ESI's photo, against the standard 13.2 mm sleeve). Only 8 mm of metal sticks out of
# it, so the body must go through the panel, or the plug barely enters the socket.
DIN_PLUG = 16.0
# In the panel, one slot over the 4 sockets with round ends, this tall and centred on their
# openings: room for that body, and its top edge 0.5 mm under the sockets' top, so no gap shows
# over them.
DIN_HOLE = 18.0
DINS = [("MIDI_IN1", "MIDI IN 1"), ("MIDI_IN2", "MIDI IN 2"), ("MIDI_OUT1", "MIDI OUT"), ("MIDI_THRU1", "MIDI THRU")]

USB_HEIGHT = 3.2  # HRO TYPE-C-31-M-12: about 3.2 mm tall; its opening is centred at half that
USB_PLUG = (12.35, 6.5)  # the largest USB-C plug body the USB Type-C spec recommends (width, height)
USB_HOLE = (13.5, 8.0)  # in the panel: room for that plug body, and more up and down
USB_RADIUS = 0.75
# The USB-C sockets, and their engraved labels: USB1 powers the board and talks to a computer, USB2
# is the host port a USB MIDI keyboard or controller plugs into.
USBS = [("USB1", "PC / PWR"), ("USB2", "USB MIDI")]

# Parts that reach past a panel's inner face, by footprint: the height range above the board of
# what crosses it. The x/y extent comes from the footprint's fabrication outline.
CROSSING_Z = {
    # C&K OS102011MA1Q slide: only the actuator crosses, 1.6 to 3.6 mm up (KiCad's 3D model).
    "Button_Switch_THT:SW_Slide_SPDT_Angled_CK_OS102011MA1Q": (1.6, 3.6),
    # TE 1825027-5 button: its case reaches the panel, 7.0 mm tall (TE customer drawing C-1825027).
    "mseq_lib:SW2_1825027-A_TEC": (0.0, 7.0),
}
# The slide's fabrication outline shows the actuator at one end of its travel; the other end is
# its mirror image about the middle of the body.
SLIDES = {"Button_Switch_THT:SW_Slide_SPDT_Angled_CK_OS102011MA1Q"}
SWITCH_CLEARANCE = 1.0  # air round the switches and buttons in their holes
HOLE_RADIUS = 0.5  # corners of the switch holes; under SWITCH_CLEARANCE, so the corners stay clear
# Each switch, its name, and its engraved labels: one is centred on the hole; a slide's two sit at
# the ends of its hole, the first at the end nearer the connector side.
SWITCHES = [("SW2", "ON/OFF", ("ON", "OFF")), ("SW1", "RESET", ("RESET",)), ("SW3", "MST/SLV", ("SLV", "MST")),
            ("SW4", "BOOT", ("BOOT",))]
SLIDE_BODY = 4.7  # the slide's body height, KiCad's 3D model (preview only)
BUTTON_BODY = 7.0  # the button's case height, TE drawing (preview, and the 3D model in fps/)
BUTTON_PLUNGER = (4.0, 3.51)  # its plunger: centre height and diameter, TE drawing (the same)

# The screen: a 2.42" 128 x 64 OLED (SSD1309) on 12 mm standoffs, seen through the clear top
# plate. Its pixel area, plus a margin, is kept free of engraving.
SCREEN_PIXELS = (55.0, 27.5)
SCREEN_MARGIN = 3.0
SCREEN_GAP = 12.0  # its M3 female-female standoffs, board to module, screwed at both ends
# It plugs into J1, an 8.5 mm female socket (XFCN PM254V-11-04-H85, LCSC C541851), with a classic
# male header soldered under the module: 2.5 mm of plastic, and 6 mm of pin below it. The plastic
# must clear the socket, so the screws press the module onto its standoffs, and the pins must go
# this far into the socket.
SCREEN_SOCKET = 8.5
MALE_HEADER = (2.5, 6.0)
MIN_INSERTION = 4.5
PITCH, PIN = 2.54, 0.64  # the header's pitch and square pins (3D view only)
# The module, approximate: a circuit board this much larger than its holes all round. Nothing on
# the top plate is engraved over it. Its stand-in in the 3D view is that board with black glass
# over the pixel area plus a border (these three: 3D view only).
SCREEN_PCB_MARGIN = 3.0
SCREEN_PCB_T = 1.6
SCREEN_BEZEL = 2.0
SCREEN_GLASS_T = 1.5
SCREW_HEAD = (5.5, 2.0)  # M3 screw head: diameter, height (3D view only)

# Engraving: the outlines in labels.json (Geist Bold, upright and centred), at the size the board's
# silkscreen had them: 1.5 mm text, and 4 mm for "MSeq". These scale them.
# Every label, the connectors' and the switches', on the top plate and on the sides: this size,
# the largest that fits under the switch side's holes, so they all match. Less only where two
# labels would come closer than LABEL_GAP, or a side has no room (in steps of 0.05).
LABEL_SCALE = 1.2
LABEL_INSET = 1.5  # from the panels' inner faces, and from the side panels' edges
LABEL_GAP = 1.0  # at least this much between two labels, and between a label and a hole
NAME_SCALE = 1.4  # "MSeq", after the logo
NAME_GAP = 3.0  # between the logo and "MSeq"
# A slide's two labels are joined by a bracket on their far side from the switch's other labels:
# under them on the side panel, beside them on the top plate. Its gap from the labels, how far its
# ends turn back towards them, and its line, at the labels' silkscreen size (it scales with them);
# the line is as thick as the letters' stems.
BRACKET = (0.4, 0.8, 0.32)
# The MF Room logo: on the top plate, at the top left with "MSeq" after it, the two centred in the
# strip between the connector labels and the screen module; and centred on one side panel.
LOGO = os.path.join(HERE, "..", "res", "mfroom_logo_square.svg")
LOGO_HEIGHT = 10.0  # on the top plate
SIDE_LOGO = "long"  # the side opposite the connectors: centred along it, and over the board
SIDE_LOGO_HEIGHT = 16.0

WRL_UNIT = 2.54  # KiCad reads .wrl models in tenths of an inch, like the ones in its own library
OUT_3D = os.path.join(OUT, "3d")
COPY_NAME = "mseq_in_case"  # the copy of the project with the case in it, in OUT_3D

CUT = "#ff0000"  # cut: red hairline
ENGRAVE = "#000000"  # engrave: black fill
SPACING = 4.0  # between the pieces on the sheet
SHEET_WIDTH = 285.0  # the widest row of pieces on the sheet: the two plates side by side


class CheckFailed(Exception):
    pass


def check(ok, message):
    if not ok:
        raise CheckFailed(message)


# --- The board file -------------------------------------------------------------------------


def parse_sexpr(text):
    """Parse a KiCad s-expression into nested lists of strings."""
    stack = [[]]
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "(":
            stack.append([])
            i += 1
        elif c == ")":
            done = stack.pop()
            stack[-1].append(done)
            i += 1
        elif c == '"':
            j = i + 1
            chars = []
            while text[j] != '"':
                if text[j] == "\\":
                    j += 1
                chars.append(text[j])
                j += 1
            stack[-1].append("".join(chars))
            i = j + 1
        elif c.isspace():
            i += 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in '()"':
                j += 1
            stack[-1].append(text[i:j])
            i = j
    return stack[0][0]


def children(node, head):
    return [c for c in node if isinstance(c, list) and c and c[0] == head]


def child(node, head):
    found = children(node, head)
    return found[0] if found else None


def xy(node):
    return float(node[1]), float(node[2])


class Footprint:
    def __init__(self, node):
        self.lib = node[1]
        at = child(node, "at")
        self.x, self.y = xy(at)
        self.rot = float(at[3]) if len(at) > 3 else 0.0
        self.ref = next(p[2] for p in children(node, "property") if p[1] == "Reference")
        outlines = {"F.CrtYd": [], "F.Fab": []}
        for item in node:
            if isinstance(item, list) and item[0] in ("fp_line", "fp_rect", "fp_poly", "fp_circle", "fp_arc"):
                layer = child(item, "layer")
                if layer and layer[1] in outlines:
                    outlines[layer[1]] += self.segments(item)
        crtyd = [p for seg in outlines["F.CrtYd"] for p in seg]
        self.courtyard = bbox(crtyd) if crtyd else None
        self.fab = outlines["F.Fab"]  # segments, in board coordinates
        self.pads = [self.place(*xy(child(pad, "at"))) for pad in children(node, "pad")]  # their centres, the same

    def segments(self, item):
        """A graphic item as straight segments, in board coordinates (arcs through their middle,
        circles as their bounding square)."""
        kind = item[0]
        if kind == "fp_line":
            local = [xy(child(item, "start")), xy(child(item, "end"))]
            closed = False
        elif kind == "fp_arc":
            local = [xy(child(item, k)) for k in ("start", "mid", "end")]
            closed = False
        elif kind == "fp_poly":
            local = [xy(p) for p in children(child(item, "pts"), "xy")]
            closed = True
        else:
            if kind == "fp_rect":
                (x0, y0), (x1, y1) = xy(child(item, "start")), xy(child(item, "end"))
            else:
                (cx, cy), end = xy(child(item, "center")), xy(child(item, "end"))
                r = math.dist((cx, cy), end)
                x0, y0, x1, y1 = cx - r, cy - r, cx + r, cy + r
            local = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            closed = True
        pts = [self.place(*p) for p in local]
        segs = list(zip(pts, pts[1:]))
        return segs + [(pts[-1], pts[0])] if closed else segs

    def place(self, x, y):
        t = math.radians(self.rot)
        return (self.x + x * math.cos(t) + y * math.sin(t), self.y - x * math.sin(t) + y * math.cos(t))


class Board:
    def __init__(self, path):
        root = parse_sexpr(open(path, encoding="utf-8").read())
        rects = [r for r in children(root, "gr_rect") if child(r, "layer")[1] == "Edge.Cuts"]
        check(len(rects) == 1, f"expected one Edge.Cuts rectangle, found {len(rects)}")
        (x0, y0), (x1, y1) = xy(child(rects[0], "start")), xy(child(rects[0], "end"))
        self.outline = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        self.radius = float(child(rects[0], "radius")[1])
        self.footprints = {}
        holes = []
        for node in children(root, "footprint"):
            fp = Footprint(node)
            if fp.lib.startswith("MountingHole:"):
                holes.append((fp.x, fp.y))
            else:
                self.footprints[fp.ref] = fp
        self.screen_holes, self.case_holes = split_holes(holes, self.footprints["J1"])


def split_holes(holes, j1):
    """The screen's holes are the 4 that make a rectangle around its header, J1."""
    from itertools import combinations

    for four in combinations(holes, 4):
        xs = sorted({round(x, 3) for x, _ in four})
        ys = sorted({round(y, 3) for _, y in four})
        if len(xs) == 2 and len(ys) == 2 and xs[0] < j1.x < xs[1] and ys[0] < j1.y < ys[1]:
            rest = [h for h in holes if h not in four]
            return list(four), rest
    raise CheckFailed("no 4 holes make a rectangle around J1")


def screen_pin_depth():
    """How far the screen's male pins go into J1's socket, its plastic SCREEN_GAP above the board."""
    plastic, pin = MALE_HEADER
    return pin - (SCREEN_GAP - plastic - SCREEN_SOCKET)


# --- Geometry --------------------------------------------------------------------------------


def bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def rounded_rect(x0, y0, x1, y1, r):
    """A closed polyline, clockwise on screen, from the middle of the left side."""
    pts = [(x0, (y0 + y1) / 2)]
    for cx, cy, a0 in ((x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90)):
        for k in range(ARC_STEPS + 1):
            a = math.radians(a0 + 90 * k / ARC_STEPS)
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if math.dist(p, pts[-1]) > 1e-9:  # with r at half a side, two arcs meet
                pts.append(p)
    if math.dist(pts[-1], pts[0]) <= 1e-9:
        pts.pop()
    return pts


def rect_loop(x0, y0, x1, y1):
    """A closed rectangle, anticlockwise on screen (the way round of a hole)."""
    return [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]


def circle_pts(cx, cy, r, steps=64):
    return [(cx + r * math.cos(2 * math.pi * k / steps), cy + r * math.sin(2 * math.pi * k / steps)) for k in range(steps)]


def svg_path_loops(d, steps=10):
    """The closed loops of an SVG path (M, L, H, V, C, S and Z, absolute or relative), each curve
    cut into `steps` straight segments."""
    tokens = re.findall(r"[MmLlHhVvCcSsZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d)
    loops, loop, i = [], [], 0
    x = y = 0.0
    start, ctrl, cmd = (0.0, 0.0), None, None

    def num():
        nonlocal i
        i += 1
        return float(tokens[i - 1])

    def close():
        if len(loop) > 1 and math.dist(loop[0], loop[-1]) < 1e-9:
            loop.pop()
        if len(loop) > 2:
            loops.append(loop[:])
        loop.clear()

    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
            if cmd in "Zz":
                close()
                x, y = start
                ctrl = None
                continue
        ox, oy = (x, y) if cmd.islower() else (0.0, 0.0)
        c = cmd.upper()
        if c == "M":
            close()
            x, y = ox + num(), oy + num()
            start = (x, y)
            loop.append(start)
            cmd = "l" if cmd == "m" else "L"  # coordinates after a move are lines
        elif c == "L":
            x, y = ox + num(), oy + num()
            loop.append((x, y))
        elif c == "H":
            x = ox + num()
            loop.append((x, y))
        elif c == "V":
            y = oy + num()
            loop.append((x, y))
        elif c in "CS":
            if c == "C":
                c1 = (ox + num(), oy + num())
            else:  # the previous curve's second control point, mirrored
                c1 = (2 * x - ctrl[0], 2 * y - ctrl[1]) if ctrl else (x, y)
            c2 = (ox + num(), oy + num())
            end = (ox + num(), oy + num())
            for k in range(1, steps + 1):
                t = k / steps
                a, b, cc, e = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
                loop.append((a * x + b * c1[0] + cc * c2[0] + e * end[0], a * y + b * c1[1] + cc * c2[1] + e * end[1]))
            x, y = end
            ctrl = c2
            continue
        else:
            raise ValueError(f"SVG path command {cmd!r} isn't handled")
        ctrl = None
    close()
    return loops


def load_logo():
    """The logo's filled shapes, each a list of loops (even-odd), centred on (0, 0) and 1 tall."""
    with open(LOGO, encoding="utf-8") as f:
        shapes = [svg_path_loops(d) for d in re.findall(r'<path\b[^>]*?\sd="([^"]+)"', f.read())]
    check(shapes, f"{LOGO} has no paths")
    x0, y0, x1, y1 = bbox([p for shape in shapes for loop in shape for p in loop])
    cx, cy, h = (x0 + x1) / 2, (y0 + y1) / 2, y1 - y0
    return [[[((x - cx) / h, (y - cy) / h) for x, y in loop] for loop in shape] for shape in shapes]


def logo_at(shapes, cx, cy, size):
    """Shapes from load_logo, centred on (cx, cy) and `size` tall."""
    return [[[(cx + x * size, cy + y * size) for x, y in loop] for loop in shape] for shape in shapes]


def load_glyphs():
    with open(LABELS, encoding="utf-8") as f:
        return json.load(f)


def label_at(glyphs, text, x, y, scale, top=None, right=None, left=None):
    """A label's shapes, one per outline in labels.json: centred on (x, y), or with its top,
    right or left edge there."""
    check(text in glyphs, f"labels.json has no outline for {text!r}")
    out = [[(x + px * scale, y + py * scale) for px, py in poly] for poly in glyphs[text]]
    bx0, by0, bx1, by1 = bbox([p for poly in out for p in poly])
    dx = right - bx1 if right is not None else left - bx0 if left is not None else 0.0
    dy = 0.0 if top is None else top - by0
    return [[[(px + dx, py + dy) for px, py in poly]] for poly in out]


def shapes_bbox(shapes):
    return bbox([p for shape in shapes for loop in shape for p in loop])


def bracket(s0, s1, scale, to_xy):
    """The bracket joining a slide's two labels, as a label's shapes: a line along them from s0 to
    s1, BRACKET's gap away, its two ends turning back towards them. to_xy maps (s, d) to the
    drawing, d being the distance from the labels' edge."""
    gap, reach, line = (v * scale for v in BRACKET)
    d0, d1 = gap, gap + reach
    pts = [(s0, d0), (s0 + line, d0), (s0 + line, d1 - line), (s1 - line, d1 - line), (s1 - line, d0), (s1, d0), (s1, d1), (s0, d1)]
    return [[[to_xy(s, d) for s, d in pts]]]


def slide_pairs():
    """The two labels of each slide."""
    return [texts for _, _, texts in SWITCHES if len(texts) == 2]


def fit_scale(glyphs, row, largest):
    """The largest scale, up to `largest` and in steps of 0.05, at which a row of labels centred at
    these positions keeps LABEL_GAP between neighbours. row: [(position, text)]."""
    width = {}
    for _, text in row:
        check(text in glyphs, f"labels.json has no outline for {text!r}")
        xs = [x for poly in glyphs[text] for x, _ in poly]
        width[text] = max(xs) - min(xs)
    scale = largest
    ordered = sorted(row)
    for (a, ta), (b, tb) in zip(ordered, ordered[1:]):
        scale = min(scale, (b - a - LABEL_GAP) / ((width[ta] + width[tb]) / 2))
    return math.floor(scale * 20 + 1e-9) / 20


def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def edge_dist(p, poly):
    return min(seg_dist(p, a, b) for a, b in zip(poly, poly[1:] + poly[:1]))


def inside(p, poly):
    x, y = p
    hit = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


def segs_cross(a, b, c, d):
    def turn(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])

    return (turn(c, d, a) > 0) != (turn(c, d, b) > 0) and (turn(a, b, c) > 0) != (turn(a, b, d) > 0)


def edges_dist(a, b):
    """The distance between the edges of two closed polylines (0 if they cross)."""
    (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = bbox(a), bbox(b)
    gap = max(bx0 - ax1, ax0 - bx1, by0 - ay1, ay0 - by1)
    if gap > 10.0:
        return gap  # a lower bound, and far more than any ligament we check
    ea, eb = list(zip(a, a[1:] + a[:1])), list(zip(b, b[1:] + b[:1]))
    if any(segs_cross(p, q, r, s) for p, q in ea for r, s in eb):
        return 0.0
    return min(min(edge_dist(p, b) for p in a), min(edge_dist(p, a) for p in b))


# --- The case --------------------------------------------------------------------------------


class Piece:
    """One laser-cut piece: its outline, the loops cut out of it, round holes, engraved shapes."""

    def __init__(self, name, loops, holes=(), engrave=()):
        self.name = name
        self.loops = loops  # closed polylines: the outline first, then the holes in it
        self.holes = list(holes)  # (x, y, diameter)
        # filled shapes, each a list of closed polylines filled even-odd: the inner ones are holes
        self.engrave = list(engrave)

    def bbox(self):
        return bbox(self.loops[0])

    def cutouts(self):
        """Every hole as a closed polyline, the round ones too."""
        return self.loops[1:] + [circle_pts(x, y, d / 2, 96) for x, y, d in self.holes]


class Side:
    """One side panel. It runs along x (axis 0) or y (axis 1); u is the distance along it from its
    left end as you face it from outside, `outward` the sign of the way out across it."""

    def __init__(self, name, title, axis, start, sign, plane, inner, outward, length):
        self.name, self.title = name, title
        self.axis, self.start, self.sign = axis, start, sign
        self.plane = plane  # the panel's two faces, across the side
        self.inner, self.outward = inner, outward
        self.length = length

    def u(self, a):
        return self.sign * (a - self.start)

    def along(self, u):
        return self.start + self.sign * u

    def rect(self, u0, u1):
        """The board-coordinate rectangle the panel covers from u0 to u1, seen from above."""
        a0, a1 = sorted((self.along(u0), self.along(u1)))
        p0, p1 = self.plane
        return (a0, p0, a1, p1) if self.axis == 0 else (p0, a0, p1, a1)

    def tabs(self, edge):
        """The tabs on the top or bottom edge, as (u0, u1). The top ones are shifted, so the panel
        fits neither back to front nor upside down."""
        n = 3 if self.length > 100 else 2
        shift = KEY_SHIFT if edge == "top" else 0.0
        centres = [self.length * (k + 1) / (n + 1) + shift for k in range(n)]
        return [(c - TAB_LENGTH / 2, c + TAB_LENGTH / 2) for c in centres]

    def beyond(self, segs):
        """How far along the side the parts of these segments past the panel's inner face reach,
        as (min, max) in board coordinates, or None."""
        k = 1 - self.axis
        vals = []
        for a, b in segs:
            da, db = self.outward * (a[k] - self.inner), self.outward * (b[k] - self.inner)
            vals += [p[self.axis] for p, d in ((a, da), (b, db)) if d > 0]
            if (da > 0) != (db > 0):
                t = da / (da - db)
                vals.append(a[self.axis] + t * (b[self.axis] - a[self.axis]))
        return (min(vals), max(vals)) if vals else None


class Case:
    def __init__(self, board):
        self.board = board
        bx0, by0, bx1, by1 = board.outline
        c, s, p, m = CLEARANCE, SHEET, SLOT_PLAY, PLATE_MARGIN
        self.inner = ix0, iy0, ix1, iy1 = (bx0 - c, by0 - c, bx1 + c, by1 + c)  # the panels' inner faces
        self.walls = wx0, wy0, wx1, wy1 = (ix0 - s, iy0 - s, ix1 + s, iy1 + s)  # their outer faces
        self.plate_box = (wx0 - m, wy0 - m, wx1 + m, wy1 + m)
        # The connector side and the one opposite run the full length; the other two fit between
        # them, a slot's play short at each end.
        self.sides = [
            Side("connectors", "the connector side", 0, wx1, -1, (wy0, iy0), iy0, -1, wx1 - wx0),
            Side("long", "the side opposite the connectors", 0, wx0, 1, (iy1, wy1), iy1, 1, wx1 - wx0),
            Side("switches", "the switch side", 1, iy1 - p, -1, (ix1, wx1), ix1, 1, iy1 - iy0 - 2 * p),
            Side("short", "the side opposite the switches", 1, iy0 + p, 1, (wx0, ix0), ix0, -1, iy1 - iy0 - 2 * p),
        ]
        self.make_holes()
        self.panel_boxes, self.side_scales, self.panel_joined = {}, {}, {}  # filled by panel(): each engraved item's box, the label sizes, the brackets
        sx = sum(x for x, _ in board.screen_holes) / 4
        sy = sum(y for _, y in board.screen_holes) / 4
        w, h = SCREEN_PIXELS[0] / 2 + SCREEN_MARGIN, SCREEN_PIXELS[1] / 2 + SCREEN_MARGIN
        self.screen = (sx - w, sy - h, sx + w, sy + h)
        hx0, hy0, hx1, hy1 = bbox(board.screen_holes)
        m = SCREEN_PCB_MARGIN
        self.screen_module = (hx0 - m, hy0 - m, hx1 + m, hy1 + m)

    def side(self, name):
        return next(s for s in self.sides if s.name == name)

    def make_holes(self):
        """The holes in each panel, as (name, "circle", (u, z, diameter)) or
        (name, "rect", (u0, z0, u1, z1, corner radius)). Also what must show through them, for the
        checks: self.access, as (name, side, "circle", (u, z, diameter), air) or
        (name, side, "rect", (u0, z0, u1, z1), air). And where each side's labels go: self.spots, as
        [(u, text)]."""
        fps = self.board.footprints
        c = CLEARANCE
        self.holes = {s.name: [] for s in self.sides}
        self.access = []
        self.spots = {s.name: [] for s in self.sides}
        conn = self.side("connectors")
        z, us = BOARD_TOP + DIN_CENTRE, []
        for ref, label in DINS:
            fp = fps[ref]
            u = conn.u((fp.courtyard[0] + fp.courtyard[2]) / 2)
            us.append(u)
            self.access.append((f"{label} plug", conn, "circle", (u, z, DIN_PLUG), c))
            self.spots["connectors"].append((u, label))
        r = DIN_HOLE / 2
        self.holes["connectors"].append(("MIDI slot", "rect", (min(us) - r, z - r, max(us) + r, z + r, r)))
        for ref, label in USBS:
            usb = fps[ref]
            uc, zc = conn.u((usb.courtyard[0] + usb.courtyard[2]) / 2), BOARD_TOP + USB_HEIGHT / 2
            self.spots["connectors"].append((uc, label))
            w, h = USB_HOLE
            self.holes["connectors"].append((f"{ref} USB-C", "rect",
                                             (uc - w / 2, zc - h / 2, uc + w / 2, zc + h / 2, USB_RADIUS)))
            w, h = USB_PLUG
            self.access.append((f"{ref} USB-C plug", conn, "rect", (uc - w / 2, zc - h / 2, uc + w / 2, zc + h / 2), c))
            u0, u1 = sorted((conn.u(usb.courtyard[0]), conn.u(usb.courtyard[2])))
            self.access.append((f"{ref} USB-C", conn, "rect", (u0, BOARD_TOP, u1, BOARD_TOP + USB_HEIGHT), c))

        for ref, fp in sorted(fps.items()):
            for side in self.sides:
                span = side.beyond(fp.fab)
                if span is None:
                    continue
                check(fp.lib in CROSSING_Z, f"{ref} ({fp.lib}) reaches past {side.title}, and CROSSING_Z has no height for it")
                if fp.lib in SLIDES:
                    along = [p[side.axis] for seg in fp.fab for p in seg]
                    mid = (min(along) + max(along)) / 2
                    span = (min(span[0], 2 * mid - span[1]), max(span[1], 2 * mid - span[0]))
                u0, u1 = sorted((side.u(span[0]), side.u(span[1])))
                z0, z1 = (BOARD_TOP + z for z in CROSSING_Z[fp.lib])
                a = SWITCH_CLEARANCE
                self.holes[side.name].append((ref, "rect", (u0 - a, z0 - a, u1 + a, z1 + a, HOLE_RADIUS)))
                self.access.append((ref, side, "rect", (u0, z0, u1, z1), a))

        # A switch's label is centred on its hole; a slide's two sit at the ends of its hole, the
        # first at the end nearer the connector side.
        side = self.side("switches")
        holes = {ref: data for ref, _, data in self.holes["switches"]}
        for ref, _, texts in SWITCHES:
            check(ref in holes, f"{ref} has no hole in {side.title}")
            u0, u1 = holes[ref][0], holes[ref][2]
            ends = [(u0 + u1) / 2] if len(texts) == 1 else sorted((u0, u1), key=side.along)
            self.spots["switches"] += list(zip(ends, texts))

    # --- The pieces ---

    def pieces(self):
        glyphs = load_glyphs()
        pieces = [self.plate("top", self.labels(glyphs)), self.plate("bottom")]
        pieces += [self.panel(s, glyphs) for s in self.sides]
        return pieces

    def plate(self, edge, labels=()):
        """The top or bottom plate, seen from above: screw holes into the standoffs, and a slot for
        each tab on that edge of the panels."""
        loops = [rounded_rect(*self.plate_box, PLATE_RADIUS)]
        h = SLOT_PLAY / 2
        for side in self.sides:
            for u0, u1 in side.tabs(edge):
                x0, y0, x1, y1 = side.rect(u0, u1)
                loops.append(rect_loop(x0 - h, y0 - h, x1 + h, y1 + h))
        holes = [(x, y, SCREW_HOLE) for x, y in self.board.case_holes]
        return Piece(edge, loops, holes, labels)

    @staticmethod
    def panel_xy(u, z):
        """A side panel's drawing coordinates: u across, z up, its top tabs at y = 0."""
        return (u, PANEL_H + SHEET - z)

    def panel(self, side, glyphs):
        """A side panel as you face it from outside, with its tabs, holes and engraving."""
        d, L, H, S = self.panel_xy, side.length, PANEL_H, SHEET
        outline = [d(0, 0)]
        for u0, u1 in side.tabs("bottom"):
            outline += [d(u0, 0), d(u0, -S), d(u1, -S), d(u1, 0)]
        outline += [d(L, 0), d(L, H)]
        for u0, u1 in reversed(side.tabs("top")):
            outline += [d(u1, H), d(u1, H + S), d(u0, H + S), d(u0, H)]
        outline.append(d(0, H))
        loops, circles = [outline], []
        for _, kind, data in self.holes[side.name]:
            if kind == "circle":
                u, z, dia = data
                circles.append((*d(u, z), dia))
            else:
                u0, z0, u1, z1, r = data
                (x0, y0), (x1, y1) = d(u0, z1), d(u1, z0)
                loops.append(rounded_rect(x0, y0, x1, y1, r))
        engraving = self.side_labels(side, glyphs)
        if side.name == SIDE_LOGO:
            engraving.append(logo_at(load_logo(), *d(L / 2, (BOARD_TOP + H) / 2), SIDE_LOGO_HEIGHT))
        self.panel_boxes[side.name] = [shapes_bbox(item) for item in engraving]
        return Piece(f"side_{side.name}", loops, circles, [shape for item in engraving for shape in item])

    # --- Engraving ---

    def side_labels(self, side, glyphs):
        """A side panel's labels, one list of shapes each: one row under its holes, each label
        under its part, at LABEL_SCALE or as large as the row has room for, and a bracket
        under each slide's two. Also self.panel_joined[side.name]: the indexes of each bracket and
        its labels, which may be closer than LABEL_GAP."""
        row = self.spots[side.name]
        self.panel_joined[side.name] = set()
        if not row:
            return []
        texts = [t for _, t in row]
        pairs = [p for p in slide_pairs() if p[0] in texts]
        lowest = min(data[1] if kind == "rect" else data[1] - data[2] / 2 for _, kind, data in self.holes[side.name])
        height = max(max(y for poly in glyphs[t] for _, y in poly) - min(y for poly in glyphs[t] for _, y in poly) for t in texts)
        if pairs:
            height += BRACKET[0] + BRACKET[1]
        room = lowest - LABEL_GAP - LABEL_INSET
        scale = min(fit_scale(glyphs, row, LABEL_SCALE), math.floor(room / height * 20 + 1e-9) / 20)
        self.side_scales[side.name] = scale
        top = self.panel_xy(0.0, lowest - LABEL_GAP)[1]
        placed = [label_at(glyphs, text, u, 0.0, scale, top=top) for u, text in row]
        for a, b in pairs:
            i, k = texts.index(a), texts.index(b)
            (ax0, _, ax1, ay1), (bx0, _, bx1, by1) = shapes_bbox(placed[i]), shapes_bbox(placed[k])
            edge = max(ay1, by1)
            placed.append(bracket(min(ax0, bx0), max(ax1, bx1), scale, lambda s, d: (s, edge + d)))
            self.panel_joined[side.name] |= {frozenset((i, len(placed) - 1)), frozenset((k, len(placed) - 1))}
        return placed

    def labels(self, glyphs):
        """The top plate's engraving."""
        fps = self.board.footprints
        ix0, iy0, ix1, iy1 = self.inner
        placed = []

        # The connector labels, each centred over its socket: at LABEL_SCALE, or as large as the
        # closest two allow.
        row = [(fps[ref].x, text) for ref, text in DINS + USBS]
        self.connector_scale = fit_scale(glyphs, row, LABEL_SCALE)
        placed += [label_at(glyphs, text, x, 0.0, self.connector_scale, top=iy0 + LABEL_INSET) for x, text in row]
        side = self.side("switches")
        spots = self.spots["switches"]
        first = len(placed)
        placed += [label_at(glyphs, text, 0.0, side.along(u), LABEL_SCALE, right=ix1 - LABEL_INSET)
                   for u, text in spots]

        # Each slide's two labels share the left edge of the wider one, and a bracket on that edge,
        # away from the switch side, joins them.
        texts = [t for _, t in spots]
        self.label_joined = set()
        for a, b in slide_pairs():
            i, k = first + texts.index(a), first + texts.index(b)
            edge = min(shapes_bbox(placed[i])[0], shapes_bbox(placed[k])[0])
            for j in (i, k):
                u, text = spots[j - first]
                placed[j] = label_at(glyphs, text, 0.0, side.along(u), LABEL_SCALE, left=edge)
            (_, ay0, _, ay1), (_, by0, _, by1) = shapes_bbox(placed[i]), shapes_bbox(placed[k])
            placed.append(bracket(min(ay0, by0), max(ay1, by1), LABEL_SCALE, lambda s, d: (edge - d, s)))
            self.label_joined |= {frozenset((i, len(placed) - 1)), frozenset((k, len(placed) - 1))}

        # The logo at the top left, LABEL_INSET from the side, centred in the strip between the
        # connector labels and the screen module, so nothing is engraved over the screen.
        top = max(shapes_bbox(label)[3] for label in placed[:len(row)]) + LABEL_GAP
        bottom = self.screen_module[1] - LABEL_GAP
        check(LOGO_HEIGHT <= bottom - top,
              f"the logo is {LOGO_HEIGHT} mm tall, and the connector labels and the screen module leave {bottom - top:.1f} mm")
        logo = load_logo()
        lb = shapes_bbox(logo)
        lw = LOGO_HEIGHT * (lb[2] - lb[0])
        placed.append(logo_at(logo, ix0 + LABEL_INSET + lw / 2, (top + bottom) / 2, LOGO_HEIGHT))

        # "MSeq" NAME_GAP after it, its capitals centred on the logo's hexagon (its largest shape).
        hexagon = max(placed[-1], key=lambda shape: (lambda b: (b[2] - b[0]) * (b[3] - b[1]))(bbox(shape[0])))
        _, hy0, _, hy1 = bbox(hexagon[0])
        name = label_at(glyphs, "MSeq", 0.0, 0.0, NAME_SCALE, left=shapes_bbox(placed[-1])[2] + NAME_GAP)
        first = min(name, key=lambda shape: bbox(shape[0])[0])  # the M: its top and bottom are the capitals'
        _, cy0, _, cy1 = bbox(first[0])
        dy = (hy0 + hy1) / 2 - (cy0 + cy1) / 2
        placed.append([[[(x, y + dy) for x, y in loop] for loop in shape] for shape in name])

        self.label_boxes = [shapes_bbox(label) for label in placed]
        return [shape for label in placed for shape in label]

    # --- Checks ---

    def run_checks(self, pieces):
        """Fail on anything that would make a bad cut or a case that doesn't close. Returns the
        thinnest acrylic next to a hole or slot."""
        thinnest = math.inf
        for piece in pieces:
            outline, cutouts = piece.loops[0], piece.cutouts()
            for i, hole in enumerate(cutouts):
                x0, y0, x1, y1 = bbox(hole)
                where = f"{piece.name}: the hole at ({(x0 + x1) / 2:.1f}, {(y0 + y1) / 2:.1f})"
                check(inside(hole[0], outline), f"{where} is outside the piece")
                margin = edges_dist(hole, outline)
                for j, other in enumerate(cutouts):
                    if j != i:
                        check(not inside(hole[0], other), f"{where} is inside another hole")
                        margin = min(margin, edges_dist(hole, other))
                check(margin >= MIN_LIGAMENT, f"{where} has only {margin:.2f} mm of acrylic next to it")
                thinnest = min(thinnest, margin)

        # Whatever must show through a side panel does, with its air all round.
        panels = {p.name: p for p in pieces}
        d = self.panel_xy
        for name, side, kind, data, air in self.access:
            panel = panels[f"side_{side.name}"]
            if kind == "circle":
                u, z, dia = data
                x, y = d(u, z)
                ok = any(math.dist((x, y), (hx, hy)) + dia / 2 + air <= hd / 2 + 1e-9 for hx, hy, hd in panel.holes)
                part = circle_pts(x, y, dia / 2 / math.cos(math.pi / 96), 96)  # just outside the circle
                ok = ok or any(all(inside(p, hole) for p in part) and edges_dist(part, hole) >= air - 1e-9 for hole in panel.loops[1:])
            else:
                u0, z0, u1, z1 = data
                (x0, y0), (x1, y1) = d(u0, z1), d(u1, z0)
                part = rect_loop(x0, y0, x1, y1)
                ok = any(all(inside(p, hole) for p in part) and edges_dist(part, hole) >= air - 1e-9 for hole in panel.loops[1:])
            check(ok, f"{name}: no hole in {side.title} leaves {air} mm round it")

        # Every tab has a slot that fits it, and every slot a tab.
        for edge in ("top", "bottom"):
            slots = [bbox(loop) for loop in panels[edge].loops[1:]]
            tabs = [(side, side.rect(u0, u1)) for side in self.sides for u0, u1 in side.tabs(edge)]
            for side, t in tabs:
                fits = [s for s in slots if s[0] <= t[0] and s[1] <= t[1] and t[2] <= s[2] and t[3] <= s[3]]
                check(any(s[2] - s[0] - (t[2] - t[0]) <= SLOT_PLAY + 1e-9 and s[3] - s[1] - (t[3] - t[1]) <= SLOT_PLAY + 1e-9 for s in fits),
                      f"{edge} plate: no slot fits the tab of {side.title} at ({t[0]:.1f}, {t[1]:.1f})")
            check(len(slots) == len(tabs), f"{edge} plate: {len(slots)} slots for {len(tabs)} tabs")

        # The standoffs clear the panels, and the parts clear the top plate.
        ix0, iy0, ix1, iy1 = self.inner
        for x, y in self.board.case_holes:
            room = min(x - ix0, ix1 - x, y - iy0, iy1 - y)
            check(room >= STANDOFF_RADIUS, f"the standoff at ({x}, {y}) is only {room:.2f} mm from a side panel")
        check(BOARD_TOP + DIN_HEIGHT + MIN_AIR <= INSIDE,
              f"the MIDI sockets ({DIN_HEIGHT} mm tall) don't fit under the top plate, {GAP_ABOVE} mm above the board")
        plastic = MALE_HEADER[0]
        check(SCREEN_SOCKET + plastic <= SCREEN_GAP,
              f"the screen's male header ({plastic} mm of plastic) on J1's {SCREEN_SOCKET} mm socket holds the module "
              f"above its {SCREEN_GAP:g} mm standoffs")
        check(screen_pin_depth() >= MIN_INSERTION,
              f"the screen's pins go only {screen_pin_depth():.1f} mm into J1, less than {MIN_INSERTION}")
        screen_top = SCREEN_GAP + SCREEN_PCB_T + max(SCREEN_GLASS_T, SCREW_HEAD[1])
        check(BOARD_TOP + screen_top + MIN_AIR <= INSIDE,
              f"the screen module ({screen_top:g} mm up with its screws) doesn't fit under the top plate, "
              f"{GAP_ABOVE} mm above the board")

        # The labels stay on the plate, clear of each other, the slots, the screws and the screen.
        def apart(a, b, gap=0.0):
            return a[2] + gap < b[0] or b[2] + gap < a[0] or a[3] + gap < b[1] or b[3] + gap < a[1]

        keep_out = [("the screen", self.screen), ("the screen module", self.screen_module)]
        keep_out += [("a slot", (s[0] - 0.5, s[1] - 0.5, s[2] + 0.5, s[3] + 0.5)) for s in map(bbox, panels["top"].loops[1:])]
        keep_out += [("a screw", (x - SCREW_HOLE, y - SCREW_HOLE, x + SCREW_HOLE, y + SCREW_HOLE)) for x, y in self.board.case_holes]
        boxes = self.label_boxes
        for i, a in enumerate(boxes):
            for k, b in enumerate(boxes[i + 1:], i + 1):
                if frozenset((i, k)) in self.label_joined:  # a bracket and one of its labels
                    check(apart(a, b), f"a bracket runs into its label: {a} {b}")
                else:
                    check(apart(a, b, LABEL_GAP), f"two labels are less than {LABEL_GAP} mm apart: {a} {b}")
            for what, box in keep_out:
                check(apart(a, box), f"a label runs into {what}: {a}")
            corners = ((a[0], a[1]), (a[2], a[1]), (a[0], a[3]), (a[2], a[3]))
            check(all(inside(p, panels["top"].loops[0]) for p in corners), f"a label runs off the plate: {a}")

        # On the side panels, the labels and the logo stay LABEL_INSET inside the panel, LABEL_GAP
        # clear of its holes and of each other.
        gap = LABEL_GAP - 1e-9  # the side labels sit exactly LABEL_GAP under the lowest hole
        for side in self.sides:
            panel = panels[f"side_{side.name}"]
            boxes = self.panel_boxes[side.name]
            (px0, py0), (px1, py1) = self.panel_xy(LABEL_INSET, PANEL_H - LABEL_INSET), self.panel_xy(side.length - LABEL_INSET, LABEL_INSET)
            for i, e in enumerate(boxes):
                check(px0 - 1e-9 <= e[0] and e[2] <= px1 + 1e-9 and py0 - 1e-9 <= e[1] and e[3] <= py1 + 1e-9,
                      f"the engraving runs off {side.title}: {e}")
                for hole in panel.cutouts():
                    check(apart(e, bbox(hole), gap), f"the engraving on {side.title} runs into a hole: {e}")
                for k, f in enumerate(boxes[i + 1:], i + 1):
                    if frozenset((i, k)) in self.panel_joined[side.name]:  # a bracket and one of its labels
                        check(apart(e, f), f"a bracket on {side.title} runs into its label: {e} {f}")
                    else:
                        check(apart(e, f, gap), f"two labels on {side.title} are less than {LABEL_GAP} mm apart: {e} {f}")
        return thinnest


# --- Output ----------------------------------------------------------------------------------


def fmt(v):
    return f"{v:.3f}".rstrip("0").rstrip(".")


def path_d(loop, dx=0.0, dy=0.0):
    return "M" + " L".join(f"{fmt(x + dx)},{fmt(y + dy)}" for x, y in loop) + " Z"


def piece_svg(piece, dx, dy, stroke=0.01):
    out = []
    for shape in piece.engrave:
        d = " ".join(path_d(loop, dx, dy) for loop in shape)
        out.append(f'<path d="{d}" fill="{ENGRAVE}" fill-rule="evenodd" stroke="none"/>')
    for loop in piece.loops:
        out.append(f'<path d="{path_d(loop, dx, dy)}" fill="none" stroke="{CUT}" stroke-width="{fmt(stroke)}"/>')
    for x, y, d in piece.holes:
        out.append(f'<circle cx="{fmt(x + dx)}" cy="{fmt(y + dy)}" r="{fmt(d / 2)}" fill="none" stroke="{CUT}" stroke-width="{fmt(stroke)}"/>')
    return out


def svg_doc(width, height, body, title, scale=1.0):
    """An SVG of `width` x `height` user units, printed at `scale` mm per unit."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{fmt(width * scale)}mm" height="{fmt(height * scale)}mm" '
        f'viewBox="0 0 {fmt(width)} {fmt(height)}">\n<title>{title}</title>\n' + "\n".join(body) + "\n</svg>\n"
    )


def layout(pieces):
    """Every piece on one sheet, tallest first, in rows up to SHEET_WIDTH wide.
    Returns (placements, width, height)."""
    placed, x, y, row_h, width = [], SPACING, SPACING, 0.0, 0.0
    for p in sorted(pieces, key=lambda p: -(p.bbox()[3] - p.bbox()[1])):
        x0, y0, x1, y1 = p.bbox()
        if x > SPACING and x + (x1 - x0) + SPACING > SHEET_WIDTH:
            x, y, row_h = SPACING, y + row_h + SPACING, 0.0
        placed.append((p, x - x0, y - y0))
        x += x1 - x0 + SPACING
        row_h = max(row_h, y1 - y0)
        width = max(width, x)
    return placed, width, y + row_h + SPACING


def write_dxf(path, placed, height):
    """R12 DXF, millimetres, y up: closed polylines and circles on CUT, outlines to fill on ENGRAVE."""
    lines = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$INSUNITS", "70", "4",
             "9", "$MEASUREMENT", "70", "1", "0", "ENDSEC",
             "0", "SECTION", "2", "TABLES",
             "0", "TABLE", "2", "LTYPE", "70", "1",
             "0", "LTYPE", "2", "CONTINUOUS", "70", "0", "3", "Solid line", "72", "65", "73", "0", "40", "0.0",
             "0", "ENDTAB",
             "0", "TABLE", "2", "LAYER", "70", "2",
             "0", "LAYER", "2", "CUT", "70", "0", "62", "1", "6", "CONTINUOUS",
             "0", "LAYER", "2", "ENGRAVE", "70", "0", "62", "7", "6", "CONTINUOUS",
             "0", "ENDTAB", "0", "ENDSEC",
             "0", "SECTION", "2", "ENTITIES"]

    def poly(layer, loop, dx, dy):
        lines.extend(["0", "POLYLINE", "8", layer, "66", "1", "70", "1", "10", "0.0", "20", "0.0", "30", "0.0"])
        for x, y in loop:
            lines.extend(["0", "VERTEX", "8", layer, "10", fmt(x + dx), "20", fmt(height - (y + dy)), "30", "0.0"])
        lines.extend(["0", "SEQEND", "8", layer])

    for piece, dx, dy in placed:
        for loop in piece.loops:
            poly("CUT", loop, dx, dy)
        for x, y, d in piece.holes:
            lines.extend(["0", "CIRCLE", "8", "CUT", "10", fmt(x + dx), "20", fmt(height - (y + dy)), "30", "0.0", "40", fmt(d / 2)])
        for shape in piece.engrave:
            for loop in shape:
                poly("ENGRAVE", loop, dx, dy)
    lines.extend(["0", "ENDSEC", "0", "EOF"])
    with open(path, "w", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")


def write_outputs(case, pieces):
    os.makedirs(OUT, exist_ok=True)
    written = []

    def save(name, text):
        with open(os.path.join(OUT, name), "w") as f:
            f.write(text)
        written.append(name)

    for piece in pieces:
        x0, y0, x1, y1 = piece.bbox()
        body = piece_svg(piece, SPACING - x0, SPACING - y0)
        save(f"{piece.name}.svg", svg_doc(x1 - x0 + 2 * SPACING, y1 - y0 + 2 * SPACING, body, f"MSeq case: {piece.name}"))

    placed, w, h = layout(pieces)
    body = [line for piece, dx, dy in placed for line in piece_svg(piece, dx, dy)]
    save("sheet.svg", svg_doc(w, h, body, "MSeq case: every piece, 3 mm acrylic"))
    write_dxf(os.path.join(OUT, "sheet.dxf"), placed, h)
    written.append("sheet.dxf")

    save("print_check.svg", print_check(case, pieces))
    save("preview.svg", preview(case, pieces))
    return written, (w, h)


def text_svg(x, y, t, size, anchor="start", weight="normal"):
    return f'<text x="{fmt(x)}" y="{fmt(y)}" font-family="sans-serif" font-size="{fmt(size)}" text-anchor="{anchor}" font-weight="{weight}">{t}</text>'


def board_overlay(case, dx, dy):
    """The board's outline, parts and holes, in green and grey, under a plate drawing."""
    b = case.board
    x0, y0, x1, y1 = b.outline
    out = [f'<path d="{path_d(rounded_rect(x0, y0, x1, y1, b.radius), dx, dy)}" fill="none" stroke="#2a7" stroke-width="0.3" stroke-dasharray="2 1"/>']
    for ref, fp in b.footprints.items():
        if fp.courtyard and ref.startswith(("MIDI", "SW", "USB", "J")):
            cx0, cy0, cx1, cy1 = fp.courtyard
            out.append(f'<rect x="{fmt(cx0 + dx)}" y="{fmt(cy0 + dy)}" width="{fmt(cx1 - cx0)}" height="{fmt(cy1 - cy0)}" fill="none" stroke="#999" stroke-width="0.2"/>')
    for hx, hy in b.case_holes + b.screen_holes:
        out.append(f'<circle cx="{fmt(hx + dx)}" cy="{fmt(hy + dy)}" r="1.6" fill="none" stroke="#2a7" stroke-width="0.3"/>')
    return out


def side_view(case, pieces, side, ox, oy, s, label_size):
    """`side` as you face it from outside, at s drawing units per mm, its top left corner at
    (ox, oy): the plates' edges, the board and its parts behind, then the panel with its holes.
    Returns (svg lines, width, height)."""
    b = case.board
    m = PLATE_MARGIN
    out = []

    def pt(u, z):
        return ox + (u + m) * s, oy + (INSIDE + SHEET - z) * s

    def box(u0, z0, u1, z1, fill, op=1.0):
        x0, y0 = pt(min(u0, u1), max(z0, z1))
        x1, y1 = pt(max(u0, u1), min(z0, z1))
        out.append(f'<rect x="{fmt(x0)}" y="{fmt(y0)}" width="{fmt(x1 - x0)}" height="{fmt(y1 - y0)}" fill="{fill}" fill-opacity="{op}"/>')

    def under(u, t):
        out.append(text_svg(pt(u, 0)[0], oy + (INSIDE + 2 * SHEET) * s + 1.6 * label_size, t, label_size, "middle"))

    a = side.axis
    pu = (side.u(case.plate_box[a]), side.u(case.plate_box[a + 2]))
    for z in (-SHEET, INSIDE):
        box(pu[0], z, pu[1], z + SHEET, "#9bd")
    box(side.u(b.outline[a]), BOARD_TOP - BOARD_T, side.u(b.outline[a + 2]), BOARD_TOP, "#2a7")
    if side.name == "connectors":
        for ref, label in DINS:
            fp = b.footprints[ref]
            u = side.u((fp.courtyard[0] + fp.courtyard[2]) / 2)
            box(u - DIN_WIDTH / 2, BOARD_TOP, u + DIN_WIDTH / 2, BOARD_TOP + DIN_HEIGHT, "#333")
            cx, cy = pt(u, BOARD_TOP + DIN_CENTRE)
            out.append(f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(DIN_OPENING / 2 * s)}" fill="#777"/>')
            under(u, label)
        for ref, _ in USBS:
            usb = b.footprints[ref]
            u0, u1 = side.u(usb.courtyard[0]), side.u(usb.courtyard[2])
            box(u0, BOARD_TOP, u1, BOARD_TOP + USB_HEIGHT, "#333")
            under((u0 + u1) / 2, "USB-C")
    if side.name == "switches":
        for ref, label, _ in SWITCHES:
            fp = b.footprints[ref]
            along = [p[a] for seg in fp.fab for p in seg]
            u0, u1 = side.u(min(along)), side.u(max(along))
            slide = fp.lib in SLIDES
            box(u0, BOARD_TOP, u1, BOARD_TOP + (SLIDE_BODY if slide else BUTTON_BODY), "#555")
            if slide:
                lo, hi = side.beyond(fp.fab)
                z0, z1 = CROSSING_Z[fp.lib]
                box(side.u(lo), BOARD_TOP + z0, side.u(hi), BOARD_TOP + z1, "#bbb")
            else:
                cx, cy = pt((u0 + u1) / 2, BOARD_TOP + BUTTON_PLUNGER[0])
                out.append(f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(BUTTON_PLUNGER[1] / 2 * s)}" fill="#bbb"/>')
            under((u0 + u1) / 2, label)

    panel = next(p for p in pieces if p.name == f"side_{side.name}")
    d = " ".join(path_d(loop) for loop in panel.loops + [circle_pts(x, y, dia / 2) for x, y, dia in panel.holes])
    engraving = "".join(f'<path d="{" ".join(path_d(loop) for loop in shape)}" fill="{ENGRAVE}" fill-rule="evenodd"/>'
                        for shape in panel.engrave)
    out.append(f'<g transform="translate({fmt(ox + m * s)},{fmt(oy + PANEL_SLACK * s)}) scale({fmt(s)})">'
               f'<path d="{d}" fill="#bde" fill-opacity="0.55" fill-rule="evenodd" stroke="#357" stroke-width="0.25"/>{engraving}</g>')
    return out, abs(pu[1] - pu[0]) * s, (INSIDE + 2 * SHEET) * s + 2.2 * label_size


def print_check(case, pieces):
    """The two plates and the two sides with holes at 1:1 on A4 landscape, with the board."""
    plates = [(next(p for p in pieces if p.name == n), t) for n, t in (("top", "Top plate, seen from above"), ("bottom", "Bottom plate, seen from above"))]
    x0, y0, x1, y1 = plates[0][0].bbox()
    w, h = x1 - x0, y1 - y0
    gap = (297 - 2 * w) / 3  # the two plates spread evenly across the page
    check(gap >= 5, f"the print check's two plates don't fit side by side on A4: {gap:.1f} mm between them")
    body = ['<rect width="297" height="210" fill="#fff"/>']
    body.append(text_svg(12, 12, "MSeq case: print at 100 %, then lay it on the board", 6, weight="bold"))
    for i, (piece, label) in enumerate(plates):
        dx, dy = gap + i * (w + gap) - x0, 30 - y0
        body += board_overlay(case, dx, dy)
        body += piece_svg(piece, dx, dy, stroke=0.2)
        body.append(text_svg(gap + i * (w + gap), 25, label, 4.5))
    x, y = 12.0, 30 + h + 14
    for name, label in (("connectors", "The connector side, as you face it"), ("switches", "The switch side, as you face it")):
        lines, vw, _ = side_view(case, pieces, case.side(name), x, y, 1.0, 2.5)
        body.append(text_svg(x, y - 3, label, 4.5))
        body += lines
        x += vw + 18
    body.append('<path d="M12,196 h50 M12,194 v4 M62,194 v4" stroke="#000" stroke-width="0.4" fill="none"/>')
    body.append(text_svg(12, 203, "This bar measures 50 mm when the scale is right. Green: the board and its holes. Hold the sides against the board's edges.", 3.5))
    return svg_doc(297, 210, body, "MSeq case: 1:1 check")


def preview(case, pieces):
    """The connector side, the switch side and the side opposite the connectors as you face them,
    with the parts behind, and the top plate over the board."""
    px0, py0, px1, py1 = case.plate_box
    s = 3.0  # drawing scale
    pad = 30
    body = ['<rect width="100%" height="100%" fill="#fff"/>']
    y = pad + 10
    for name, title in (("connectors", "The connector side, as you face it"), ("switches", "The switch side, as you face it"),
                        ("long", "The side opposite the connectors, as you face it")):
        body.append(text_svg(pad, y - 12, title, 6))
        lines, _, vh = side_view(case, pieces, case.side(name), pad, y, s, 4.0)
        body += lines
        y += vh + 26

    body.append(text_svg(pad, y - 12, "From above: the top plate over the board (green), the connector side at the top", 6))
    top = next(p for p in pieces if p.name == "top")
    g = [f'<g transform="translate({fmt(pad)},{fmt(y)}) scale({fmt(s)}) translate({fmt(-px0)},{fmt(-py0)})">']
    for side in case.sides:
        x0, y0, x1, y1 = side.rect(0, side.length)
        g.append(f'<rect x="{fmt(x0)}" y="{fmt(y0)}" width="{fmt(x1 - x0)}" height="{fmt(y1 - y0)}" fill="#bde" stroke="#357" stroke-width="0.2"/>')
    g += board_overlay(case, 0, 0)
    x0, y0, x1, y1 = case.screen
    g.append(f'<rect x="{fmt(x0)}" y="{fmt(y0)}" width="{fmt(x1 - x0)}" height="{fmt(y1 - y0)}" fill="none" stroke="#357" stroke-width="0.3" stroke-dasharray="1.5 1"/>')
    g += piece_svg(top, 0, 0, stroke=0.3)
    g.append("</g>")
    body += g
    width = 2 * pad + (px1 - px0) * s
    height = y + (py1 - py0) * s + pad
    return svg_doc(width, height, body, "MSeq case: preview", scale=1 / s)


# --- 3D view ---------------------------------------------------------------------------------
# The case as VRML models on a copy of the board, for KiCad's 3D viewer.

ACRYLIC = ((0.80, 0.90, 0.95), 0.6)  # (colour, transparency)
FROSTED = ((0.96, 0.96, 0.96), 0.0)
BRASS = ((0.80, 0.65, 0.30), 0.0)
STEEL = ((0.62, 0.62, 0.65), 0.0)
BLACK = ((0.08, 0.08, 0.08), 0.0)
BLUE_PCB = ((0.10, 0.28, 0.55), 0.0)


def y_at(a, b, x):
    """The y of segment a-b at x, the same whichever way round it is given."""
    lo, hi = (a, b) if a[0] < b[0] else (b, a)
    return lo[1] + (x - lo[0]) * (hi[1] - lo[1]) / (hi[0] - lo[0])


def region_quads(loops):
    """A flat region, holes included (even-odd), cut into strips across x: quads, some with two
    corners at the same point."""
    edges = [(a, b) for loop in loops for a, b in zip(loop, loop[1:] + loop[:1]) if a[0] != b[0]]
    xs = sorted({p[0] for loop in loops for p in loop})
    quads = []
    for x0, x1 in zip(xs, xs[1:]):
        cuts = sorted((y_at(a, b, x0) + y_at(a, b, x1), y_at(a, b, x0), y_at(a, b, x1))
                      for a, b in edges if min(a[0], b[0]) <= x0 and max(a[0], b[0]) >= x1)
        for (_, a0, a1), (_, b0, b1) in zip(cuts[0::2], cuts[1::2]):
            quads.append([(x0, a0), (x1, a1), (x1, b1), (x0, b0)])
    return quads


def loop_area(loop):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1])) / 2


def sub(p, q):
    return tuple(a - b for a, b in zip(p, q))


class Mesh:
    """Triangles in KiCad's frame for a footprint at the board's centre: x along the board's x,
    y up the screen (the board's y reversed), z up from the board's top face; in mm."""

    def __init__(self, colour, name):
        self.colour, self.name = colour, name
        self.points, self.index, self.triangles = [], {}, []
        self.prisms = []  # what prism() was given, for the STEP files: (name, loops, to3d, t0, t1)

    def point(self, p):
        key = tuple(round(v, 4) + 0.0 for v in p)
        if key not in self.index:
            self.index[key] = len(self.points)
            self.points.append(key)
        return self.index[key]

    def face(self, pts, outward):
        """A flat convex face, turned to look along `outward`."""
        n = [0.0, 0.0, 0.0]
        for (x0, y0, z0), (x1, y1, z1) in zip(pts, pts[1:] + pts[:1]):
            n[0] += (y0 - y1) * (z0 + z1)
            n[1] += (z0 - z1) * (x0 + x1)
            n[2] += (x0 - x1) * (y0 + y1)
        if sum(a * b for a, b in zip(n, outward)) < 0:
            pts = pts[::-1]
        ids = []
        for i in map(self.point, pts):
            if i not in ids:
                ids.append(i)
        for k in range(1, len(ids) - 1):
            self.triangles.append((ids[0], ids[k], ids[k + 1]))

    def prism(self, loops, to3d, t0, t1, name=None):
        """The solid between two copies of a flat region (holes included, even-odd), at t0 and t1:
        to3d(a, b, t) places a point (a, b) of the region at level t."""
        self.prisms.append((name or self.name, loops, to3d, t0, t1))
        xs = sorted({p[0] for loop in loops for p in loop})
        up = sub(to3d(0.0, 0.0, t1), to3d(0.0, 0.0, t0))
        for q in region_quads(loops):
            self.face([to3d(a, b, t1) for a, b in q], up)
            self.face([to3d(a, b, t0) for a, b in q], tuple(-v for v in up))
        for i, loop in enumerate(loops):
            hole = sum(inside(loop[0], other) for j, other in enumerate(loops) if j != i) % 2 == 1
            solid_left = (loop_area(loop) > 0) != hole  # the solid lies left of each edge
            for a, b in zip(loop, loop[1:] + loop[:1]):
                # Split the wall where the faces' strips meet it, so its edges match theirs.
                cuts = [x for x in xs if min(a[0], b[0]) < x < max(a[0], b[0])]
                mids = [(x, y_at(a, b, x)) for x in (cuts if a[0] < b[0] else cuts[::-1])]
                for p, q in zip([a] + mids, mids + [b]):
                    dx, dy = q[0] - p[0], q[1] - p[1]
                    n = (dy, -dx) if solid_left else (-dy, dx)
                    out = sub(to3d(p[0] + n[0], p[1] + n[1], t0), to3d(p[0], p[1], t0))
                    self.face([to3d(*p, t0), to3d(*q, t0), to3d(*q, t1), to3d(*p, t1)], out)


def write_wrl(path, meshes, title, source="case/mseq_case.py"):
    """VRML 2.0, one Shape per mesh, in KiCad's units."""
    lines = ["#VRML V2.0 utf8", f"# {title}: written by {source}. Units: {WRL_UNIT} mm, as KiCad reads .wrl files."]
    for mesh in meshes:
        (r, g, b), transparency = mesh.colour
        pts = ",\n".join(" ".join(fmt(v / WRL_UNIT) for v in p) for p in mesh.points)
        tris = ",\n".join(f"{a},{b},{c},-1" for a, b, c in mesh.triangles)
        lines.append(
            "Shape {\n  appearance Appearance {\n    material Material {\n"
            f"      diffuseColor {r} {g} {b}\n      specularColor 0.3 0.3 0.3\n      shininess 0.4\n"
            f"      transparency {transparency}\n    }}\n  }}\n"
            "  geometry IndexedFaceSet {\n    creaseAngle 0.5\n"
            f"    coord Coordinate {{ point [\n{pts}\n    ] }}\n    coordIndex [\n{tris}\n    ]\n  }}\n}}")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def unbridge(loop):
    """A polygon whose holes hang on it by zero-width cuts (A to B, round the hole, B back to A),
    as the text outlines from KiCad do, split back into its outline and holes."""
    out, todo = [], [loop]
    while todo:
        p = todo.pop()
        n = len(p)
        cut = next(((i, j) for i in range(n) for j in range(n)
                    if j != i and p[j] == p[(i + 1) % n] and p[(j + 1) % n] == p[i]), None)
        if cut is None:
            out.append(p)
            continue
        i, j = cut
        q = p[i:] + p[:i]  # from A: A, B, ..., B (at j - i), A, ...
        j = (j - i) % n
        todo += [part for part in (q[1:j], q[j + 1:]) if len(part) >= 3]
    return out


def region_faces(loops):
    """A flat region (even-odd) as faces: (outline, [holes])."""
    clean = []
    for loop in loops:
        loop = [p for k, p in enumerate(loop) if p != loop[k - 1]]
        clean += [part for part in unbridge(loop) if abs(loop_area(part)) > 1e-9]
    depth = [sum(inside(a[0], b) for b in clean if b is not a) for a in clean]
    faces = {i: (a, []) for i, a in enumerate(clean) if depth[i] % 2 == 0}
    for i, a in enumerate(clean):
        if depth[i] % 2:
            parents = [j for j in faces if depth[j] == depth[i] - 1 and inside(a[0], clean[j])]
            check(len(parents) == 1, f"a hole at {a[0]} lies in {len(parents)} outlines")
            faces[parents[0]][1].append(a)
    return list(faces.values())


def unit(v):
    n = math.sqrt(sum(a * a for a in v))
    return tuple(a / n for a in v)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


class Step:
    """An ISO 10303-21 file (AP214): solids made of flat faces, coloured."""

    def __init__(self):
        self.lines, self.dirs = [], {}

    def add(self, entity):
        self.lines.append(entity)
        return f"#{len(self.lines)}"

    @staticmethod
    def real(v):
        s = f"{v:.6f}".rstrip("0")
        return "0." if s in ("0.", "-0.") else s

    def point(self, p):
        return self.add(f"CARTESIAN_POINT('',({','.join(map(self.real, p))}))")

    def direction(self, d):
        key = tuple(round(v, 9) + 0.0 for v in d)
        if key not in self.dirs:
            self.dirs[key] = self.add(f"DIRECTION('',({','.join(map(self.real, key))}))")
        return self.dirs[key]

    def plane(self, at, normal, ref):
        return self.add(f"PLANE('',{self.add(f'AXIS2_PLACEMENT_3D({chr(39) * 2},{at},{self.direction(normal)},{self.direction(ref)})')})")

    def prism(self, name, outline, holes, to3d, t0, t1):
        """One face of a region, from t0 to t1, as a closed solid: its two flat faces and a wall
        on each edge. Returns the solid's id."""
        up = unit(sub(to3d(0.0, 0.0, t1), to3d(0.0, 0.0, t0)))

        def turn(loop):  # how the loop turns, seen from `up`
            pts = [to3d(a, b, t1) for a, b in loop]
            return sum(sum(x * y for x, y in zip(cross(p, q), up)) for p, q in zip(pts, pts[1:] + pts[:1]))

        # The outline anticlockwise seen from `up`, the holes clockwise: the solid on their left.
        loops = [loop if (turn(loop) > 0) == (k == 0) else loop[::-1] for k, loop in enumerate([outline] + holes)]
        coords, vertex, edges = {}, {}, {}

        def v(a, b, t):
            p = tuple(round(c, 6) + 0.0 for c in to3d(a, b, t))
            if p not in vertex:
                coords[p] = self.point(p)
                vertex[p] = self.add(f"VERTEX_POINT('',{coords[p]})")
            return p

        def oriented(p, q):
            key = (p, q) if p < q else (q, p)
            if key not in edges:
                a, b = key
                d = sub(b, a)
                length = math.sqrt(sum(c * c for c in d))
                line = self.add(f"LINE('',{coords[a]},{self.add(f'VECTOR({chr(39) * 2},{self.direction(unit(d))},{self.real(length)})')})")
                edges[key] = self.add(f"EDGE_CURVE('',{vertex[a]},{vertex[b]},{line},.T.)")
            return self.add(f"ORIENTED_EDGE('',*,*,{edges[key]},{'.T.' if key == (p, q) else '.F.'})")

        def face(bounds, normal, ref):
            ids = []
            for k, ring in enumerate(bounds):
                loop = self.add(f"EDGE_LOOP('',({','.join(oriented(p, q) for p, q in zip(ring, ring[1:] + ring[:1]))}))")
                ids.append(self.add(f"{'FACE_OUTER_BOUND' if k == 0 else 'FACE_BOUND'}('',{loop},.T.)"))
            return self.add(f"ADVANCED_FACE('',({','.join(ids)}),{self.plane(coords[bounds[0][0]], normal, ref)},.T.)")

        tops = [[v(a, b, t1) for a, b in loop] for loop in loops]
        bottoms = [[v(a, b, t0) for a, b in loop] for loop in loops]
        ref = unit(sub(tops[0][1], tops[0][0]))
        faces = [face(tops, up, ref), face([ring[::-1] for ring in bottoms], tuple(-c for c in up), ref)]
        for top, bottom in zip(tops, bottoms):
            for k in range(len(top)):
                p0, q0, q1, p1 = bottom[k], bottom[(k + 1) % len(top)], top[(k + 1) % len(top)], top[k]
                along = unit(sub(q0, p0))
                faces.append(face([[p0, q0, q1, p1]], unit(cross(along, up)), along))
        shell = self.add(f"CLOSED_SHELL('',({','.join(faces)}))")
        return self.add(f"MANIFOLD_SOLID_BREP('{name}',{shell})")


def write_step(path, meshes, title, source="case/mseq_case.py"):
    """The meshes' solids as a STEP file in mm, each mesh's colour on its solids: for KiCad's STEP
    and GLB exports, which take a .step of the same name in place of a .wrl."""
    s = Step()
    ac = s.add("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
    s.add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,{ac})")
    product = s.add(f"PRODUCT('{title}','{title}','',({s.add(f'PRODUCT_CONTEXT({chr(39) * 2},{ac},{chr(39)}mechanical{chr(39)})')}))")
    s.add(f"PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,({product}))")
    formation = s.add(f"PRODUCT_DEFINITION_FORMATION('','',{product})")
    definition = s.add(f"PRODUCT_DEFINITION('design','',{formation},{s.add(f'PRODUCT_DEFINITION_CONTEXT({chr(39)}part definition{chr(39)},{ac},{chr(39)}design{chr(39)})')})")
    shape = s.add(f"PRODUCT_DEFINITION_SHAPE('','',{definition})")
    mm = s.add("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))")
    rad = s.add("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))")
    sr = s.add("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
    tol = s.add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-05),{mm},'distance_accuracy_value','confusion accuracy')")
    ctx = s.add(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT(({tol}))"
                f"GLOBAL_UNIT_ASSIGNED_CONTEXT(({mm},{rad},{sr}))REPRESENTATION_CONTEXT('',''))")
    origin = s.add(f"AXIS2_PLACEMENT_3D('',{s.point((0.0, 0.0, 0.0))},{s.direction((0.0, 0.0, 1.0))},{s.direction((1.0, 0.0, 0.0))})")
    solids, styled = [], []
    for mesh in meshes:
        (r, g, b), transparency = mesh.colour
        colour = s.add(f"COLOUR_RGB('',{s.real(r)},{s.real(g)},{s.real(b)})")
        fill = s.add(f"SURFACE_STYLE_FILL_AREA({s.add(f'FILL_AREA_STYLE({chr(39) * 2},({s.add(f'FILL_AREA_STYLE_COLOUR({chr(39) * 2},{colour})')}))')})")
        sides = [fill]
        if transparency:
            sides.append(s.add(f"SURFACE_STYLE_RENDERING_WITH_PROPERTIES(.NORMAL_SHADING.,{colour},"
                               f"({s.add(f'SURFACE_STYLE_TRANSPARENT({s.real(transparency)})')}))"))
        side = s.add(f"SURFACE_SIDE_STYLE('',({','.join(sides)}))")
        style = s.add(f"PRESENTATION_STYLE_ASSIGNMENT(({s.add(f'SURFACE_STYLE_USAGE(.BOTH.,{side})')}))")
        for name, loops, to3d, t0, t1 in mesh.prisms:
            for outline, holes in region_faces(loops):
                solids.append(s.prism(name, outline, holes, to3d, t0, t1))
                styled.append(s.add(f"STYLED_ITEM('color',({style}),{solids[-1]})"))
    rep = s.add(f"ADVANCED_BREP_SHAPE_REPRESENTATION('{title}',({','.join([origin] + solids)}),{ctx})")
    s.add(f"SHAPE_DEFINITION_REPRESENTATION({shape},{rep})")
    s.add(f"MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',({','.join(styled)}),{ctx})")
    name = os.path.basename(path)
    head = ["ISO-10303-21;", "HEADER;", f"FILE_DESCRIPTION(('{title}'),'2;1');",
            f"FILE_NAME('{name}','',(''),(''),'{source}','{source}','');",
            "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));", "ENDSEC;", "DATA;"]
    body = [f"#{k}={line};" for k, line in enumerate(s.lines, 1)]
    with open(path, "w", newline="\n") as f:
        f.write("\n".join(head + body + ["ENDSEC;", "END-ISO-10303-21;"]) + "\n")


def case_models(case, pieces):
    """The 3 models CASE1 carries, as {file name: [meshes]}: the case without its top plate, the
    top plate, and a stand-in for the screen module, which isn't on the board, with its screws and
    its male header."""
    b = case.board
    bx0, by0, bx1, by1 = b.outline
    cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
    panels = {p.name: p for p in pieces}

    def k(x, y, z):
        return (x - cx, cy - y, z - BOARD_TOP)

    def flat(a, b_, t):  # a region seen from above, t up
        return k(a, b_, t)

    def solid(mesh, loops, z0, z1, name=None):
        mesh.prism(loops, flat, z0, z1, name)

    def box(mesh, x0, y0, x1, y1, z0, z1):
        solid(mesh, [rect_loop(x0, y0, x1, y1)], z0, z1)

    def region(piece):
        return [piece.loops[0]] + piece.cutouts()

    body, top, top_engraving = Mesh(ACRYLIC, "acrylic"), Mesh(ACRYLIC, "top plate"), Mesh(FROSTED, "engraving")
    solid(body, region(panels["bottom"]), -SHEET, 0.0, "bottom plate")
    solid(top, region(panels["top"]), INSIDE, INSIDE + SHEET)
    for shape in panels["top"].engrave:
        solid(top_engraving, shape, INSIDE + SHEET - 0.2, INSIDE + SHEET + 0.02)
    side_engraving = Mesh(FROSTED, "engraving")
    for side in case.sides:
        def panel_3d(u, y, t, side=side):  # u along, y down the panel's drawing, t across
            along, z = side.along(u), PANEL_H + SHEET - y
            return k(along, t, z) if side.axis == 0 else k(t, along, z)
        panel = panels[f"side_{side.name}"]
        body.prism(region(panel), panel_3d, *side.plane, side.title.removeprefix("the "))
        outer = max(side.plane) if side.outward > 0 else min(side.plane)
        for shape in panel.engrave:  # on the outer face
            side_engraving.prism(shape, panel_3d, *sorted((outer - 0.2 * side.outward, outer + 0.02 * side.outward)))

    standoffs, screws = Mesh(BRASS, "standoff"), Mesh(STEEL, "screw")
    top_screws = Mesh(STEEL, "screw")
    d, h = SCREW_HEAD
    for x, y in b.case_holes:
        hexagon = circle_pts(x, y, STANDOFF_RADIUS, 6)
        solid(standoffs, [hexagon], 0.0, GAP_BELOW)
        solid(standoffs, [hexagon], BOARD_TOP, INSIDE)
        solid(screws, [circle_pts(x, y, d / 2, 24)], -SHEET - h, -SHEET)
        solid(top_screws, [circle_pts(x, y, d / 2, 24)], INSIDE + SHEET, INSIDE + SHEET + h)

    # The screen module on its standoffs, screwed under the board and on top of the module: the
    # board's parts carry their own models.
    glass, pcb = Mesh(BLACK, "screen glass"), Mesh(BLUE_PCB, "screen module")
    screen_screws = Mesh(STEEL, "screen screw")
    mx0, my0, mx1, my1 = case.screen_module
    z = BOARD_TOP + SCREEN_GAP
    for x, y in b.screen_holes:
        hexagon = circle_pts(x, y, STANDOFF_RADIUS, 6)
        solid(standoffs, [hexagon], BOARD_TOP, z)
        solid(screws, [circle_pts(x, y, d / 2, 24)], GAP_BELOW - h, GAP_BELOW)
        solid(screen_screws, [circle_pts(x, y, d / 2, 24)], z + SCREEN_PCB_T, z + SCREEN_PCB_T + h)
    box(pcb, mx0, my0, mx1, my1, z, z + SCREEN_PCB_T)
    sx, sy = (mx0 + mx1) / 2, (my0 + my1) / 2
    w, h2 = SCREEN_PIXELS[0] / 2 + SCREEN_BEZEL, SCREEN_PIXELS[1] / 2 + SCREEN_BEZEL
    box(glass, sx - w, sy - h2, sx + w, sy + h2, z + SCREEN_PCB_T, z + SCREEN_PCB_T + SCREEN_GLASS_T)

    # Its male header, in J1: the plastic under the module, the pins from its tip in the socket up
    # through the module (the classic header's 3 mm tail).
    plastic, pin = MALE_HEADER
    header, pins = Mesh(BLACK, "screen header"), Mesh(BRASS, "screen header pin")
    j1 = b.footprints["J1"].pads
    hx0, hy0, hx1, hy1 = bbox(j1)
    box(header, hx0 - PITCH / 2, hy0 - PITCH / 2, hx1 + PITCH / 2, hy1 + PITCH / 2, z - plastic, z)
    for x, y in j1:
        box(pins, x - PIN / 2, y - PIN / 2, x + PIN / 2, y + PIN / 2, z - plastic - pin, z + 3.0)

    return {
        "case_body.wrl": [body, side_engraving, standoffs, screws],
        "case_top.wrl": [top, top_engraving, top_screws],
        "stand_ins.wrl": [glass, pcb, screen_screws, header, pins],
    }, (cx, cy)


def case_footprint(case, centre, models):
    """CASE1: no pads, only on the board, carrying the case's models; the plates' outline on F.Fab."""
    import uuid

    ids = iter(str(uuid.uuid5(uuid.NAMESPACE_URL, f"mseq_case/CASE1/{n}")) for n in range(10))
    cx, cy = centre
    x0, y0, x1, y1 = case.plate_box

    def prop(name, value):
        return (f'\t\t(property "{name}" "{value}"\n\t\t\t(at 0 0 0)\n\t\t\t(layer "F.Fab")\n\t\t\t(hide yes)\n'
                f'\t\t\t(uuid "{next(ids)}")\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1 1)\n'
                f'\t\t\t\t\t(thickness 0.15)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n')

    text = (f'\t(footprint "mseq_case:Case"\n\t\t(layer "F.Cu")\n\t\t(uuid "{next(ids)}")\n\t\t(at {fmt(cx)} {fmt(cy)})\n'
            '\t\t(descr "The MSeq case, for the 3D viewer: written by case/mseq_case.py")\n')
    text += prop("Reference", "CASE1") + prop("Value", "Case") + prop("Datasheet", "") + prop("Description", "")
    text += ('\t\t(attr board_only exclude_from_pos_files exclude_from_bom)\n'
             f'\t\t(fp_rect\n\t\t\t(start {fmt(x0 - cx)} {fmt(y0 - cy)})\n\t\t\t(end {fmt(x1 - cx)} {fmt(y1 - cy)})\n'
             '\t\t\t(stroke\n\t\t\t\t(width 0.1)\n\t\t\t\t(type solid)\n\t\t\t)\n\t\t\t(fill no)\n'
             f'\t\t\t(layer "F.Fab")\n\t\t\t(uuid "{next(ids)}")\n\t\t)\n\t\t(embedded_fonts no)\n')
    for name in models:
        text += (f'\t\t(model "${{KIPRJMOD}}/{name}"\n\t\t\t(offset\n\t\t\t\t(xyz 0 0 0)\n\t\t\t)\n'
                 '\t\t\t(scale\n\t\t\t\t(xyz 1 1 1)\n\t\t\t)\n\t\t\t(rotate\n\t\t\t\t(xyz 0 0 0)\n\t\t\t)\n\t\t)\n')
    return text + "\t)\n"


def write_3d(case, pieces):
    """The case's models, and a copy of the project whose board carries them on CASE1."""
    os.makedirs(OUT_3D, exist_ok=True)
    models, centre = case_models(case, pieces)
    for name, meshes in models.items():
        title = f"MSeq case, {name.removesuffix('.wrl').replace('_', ' ')}"
        write_wrl(os.path.join(OUT_3D, name), meshes, title)
        write_step(os.path.join(OUT_3D, name.replace(".wrl", ".step")), meshes, title)
    with open(BOARD, encoding="utf-8") as f:
        board = f.read()
    # Model paths from the project's folder still point there, from the copy's.
    rel = os.path.relpath(os.path.dirname(os.path.abspath(BOARD)), OUT_3D).replace(os.sep, "/")
    board = board.replace("${KIPRJMOD}/", "${KIPRJMOD}/" + rel + "/")
    at = board.find("\n\t(footprint ")
    check(at >= 0, "the board has no footprints")
    with open(os.path.join(OUT_3D, f"{COPY_NAME}.kicad_pcb"), "w", encoding="utf-8") as f:
        f.write(board[:at + 1] + case_footprint(case, centre, models) + board[at + 1:])
    pro_path = os.path.splitext(BOARD)[0] + ".kicad_pro"
    with open(pro_path, encoding="utf-8") as f:
        pro = json.load(f)
    pro.setdefault("meta", {})["filename"] = f"{COPY_NAME}.kicad_pro"
    with open(os.path.join(OUT_3D, f"{COPY_NAME}.kicad_pro"), "w", encoding="utf-8") as f:
        f.write(json.dumps(pro, indent=2) + "\n")
    return ([f"3d/{n}" for n in models] + [f"3d/{n.replace('.wrl', '.step')}" for n in models]
            + [f"3d/{COPY_NAME}.kicad_pro", f"3d/{COPY_NAME}.kicad_pcb"])


def main():
    try:
        case = Case(Board(BOARD))
        pieces = case.pieces()
        thinnest = case.run_checks(pieces)
    except CheckFailed as e:
        print(f"check failed: {e}", file=sys.stderr)
        return 1
    written, (w, h) = write_outputs(case, pieces)
    written += write_3d(case, pieces)
    x0, y0, x1, y1 = case.plate_box
    print(f"case: {x1 - x0:.1f} x {y1 - y0:.1f} x {INSIDE + 2 * SHEET:.1f} mm; "
          f"the board on {GAP_BELOW:g} mm standoffs, the top plate on {GAP_ABOVE:g} mm ones")
    print(f"the screen on {SCREEN_GAP:g} mm standoffs, its pins {screen_pin_depth():g} mm into J1's "
          f"{SCREEN_SOCKET:g} mm socket")
    for piece in pieces:
        px0, py0, px1, py1 = piece.bbox()
        if piece.name in ("top", "bottom"):
            what = f"{len(piece.holes)} screw holes, {len(piece.loops) - 1} slots" + (", engraved labels and logo" if piece.engrave else "")
        else:
            name = piece.name.removeprefix("side_")
            what = ", ".join(n for n, _, _ in case.holes[name]) or "no holes"
            if name in case.side_scales:
                what += f", labels engraved at {case.side_scales[name]:g} times their silkscreen size"
            if name == SIDE_LOGO:
                what += ", the logo engraved"
        print(f"  {piece.name:16} {px1 - px0:5.1f} x {py1 - py0:4.1f} mm: {what}")
    if case.connector_scale < LABEL_SCALE:
        print(f"the connector labels are at {case.connector_scale:g} times their silkscreen size, not {LABEL_SCALE:g}: "
              "the sockets are too close for larger ones")
    print(f"sheet: {w:.0f} x {h:.0f} mm, {len(pieces)} pieces; at least {thinnest:.1f} mm of acrylic next to every hole and slot")
    print("wrote " + ", ".join(written))
    return 0


if __name__ == "__main__":
    sys.exit(main())
