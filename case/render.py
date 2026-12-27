"""Render the MSeq board in its case: stills and a turntable loop, for the website.

Run it with Blender, from anywhere:

    blender -b -P case/render.py                      # the 3 stills and the turntable
    blender -b -P case/render.py -- --quick           # small and noisy, to try light and angles
    blender -b -P case/render.py -- --only hero top   # some of: hero top connectors turntable
    blender -b -P case/render.py -- --samples 64      # fewer samples than the finished pictures'
    blender -b -P case/render.py -- --quick --only turntable --frames 1   # the turntable's light
    blender -b -P case/render.py -- --only turntable --frames 55-66      # some frames, full size

It runs case/mseq_case.py (the case, and its copy of the project in case/out/3d/), downloads the
3D models of KiCad's library that the board names (only those, once, into case/.render/3dmodels/),
exports the board in its case as glTF with kicad-cli, and renders it with Cycles, on the GPU if
there is one. ffmpeg puts the pictures on the website's paper colour and makes the turntable an
MP4 and a WebM. Everything is written in case/.render/ (not in git), the results in
case/.render/out/.

Needs Blender (5.x), KiCad 10's kicad-cli and ffmpeg. The screen shows text in Geist Pixel and the
board's silkscreen uses Geist (github.com/vercel/geist-font): installed, they are used.
"""

import math
import os
import re
import shutil
import subprocess
import sys
import urllib.request

import bpy
import mathutils

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mseq_case as mc  # noqa: E402

WORK = os.path.join(HERE, ".render")
MODELS = os.path.join(WORK, "3dmodels")
GLB = os.path.join(WORK, "mseq.glb")
FRAMES = os.path.join(WORK, "frames")
OUT = os.path.join(WORK, "out")
# KiCad's 3D library, at the release of the KiCad the board is drawn with.
LIBRARY = "https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/10.0.9/"
PAPER = "f8f9fa"  # the website's background (--paper in web_page's style.css)

# The pictures: camera azimuth (0 from the side opposite the connectors, the front; positive to
# the right), elevation, and size. The turntable turns the board once under a fixed camera.
SHOTS = {
    "hero": dict(azimuth=28, elevation=30, size=(2400, 1600)),
    # Straight down, the board would mirror the softboxes through the top plate, and the shadow
    # would grey the picture's edges: the lights move out of the reflection, the shadow goes.
    "top": dict(azimuth=0, elevation=89.9, size=(2400, 1600), spread=2.0, shadow=False),
    "connectors": dict(azimuth=200, elevation=14, size=(2400, 1600)),
    # Turning, each flat face of acrylic would catch the softboxes for a few frames and flash: the
    # turntable is lit by a smooth dome instead, whose reflections come and go gradually.
    "turntable": dict(azimuth=0, elevation=26, size=(1200, 800), light="dome"),
}
STILL_SAMPLES, TURNTABLE_SAMPLES = 512, 96
TURNTABLE_SECONDS, FPS = 12, 30

# The screen, 128 x 64 pixels: what an app might show. Steps with a note are filled. In the
# turntable, the playhead runs at the tempo: a turn must last whole bars, for the loop to close.
SCREEN_STEPS = "x..x..x.x..x.x.."
SCREEN_PLAYHEAD = 4  # in the stills
SCREEN_BPM = 120


def run(cmd, **kw):
    print("$ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


# --- The board in its case, as glTF -----------------------------------------------------------

def export_glb():
    if mc.main() != 0:
        sys.exit("case/mseq_case.py failed")
    with open(mc.BOARD, encoding="utf-8") as f:
        names = sorted(set(re.findall(r"\$\{KICAD10_3DMODEL_DIR\}/([^\"]+)", f.read())))
    for name in names:
        path = os.path.join(MODELS, name)
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            print(f"downloading {name}", flush=True)
            urllib.request.urlretrieve(LIBRARY + name, path + ".part")
            os.replace(path + ".part", path)
    copy = os.path.join(mc.OUT_3D, f"{mc.COPY_NAME}.kicad_pcb")
    run(["kicad-cli", "pcb", "export", "glb", "--subst-models", "--include-tracks", "--include-pads",
         "--include-zones", "--include-silkscreen", "--include-soldermask", "-o", GLB, copy],
        env={**os.environ, "KICAD10_3DMODEL_DIR": MODELS})


# --- Scene ------------------------------------------------------------------------------------

def linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


# The solder masks that KiCad's stackup names rather than gives in hex: as they look, not KiCad's
# own colours. White is JLCPCB's, a little off white, so that the light still models it.
MASKS = {"White": "E6E6E2"}
SCREEN_BLUE = "002C6B"  # the screen module's own circuit board, bought as it is
ENIG = (0.83, 0.60, 0.27)  # the pads' gold, linear


def from_hex(hex_):
    return tuple(linear(int(hex_[i:i + 2], 16) / 255) for i in (0, 2, 4))


def mask_colour():
    """The top solder mask's colour in the board file's stackup, linear."""
    with open(mc.BOARD) as f:
        board = f.read()
    name = re.search(r'\(type "Top Solder Mask"\)\s*\(color "([^"]+)"', board).group(1)
    if not name.startswith("#") and name not in MASKS:
        sys.exit(f"render.py: no colour for a {name} solder mask, add it to MASKS")
    return from_hex(MASKS.get(name, name.lstrip("#")))


def to_scene(x, y, z):
    """A point of mseq_case.py (mm, y down, z up from the bottom plate's top) in the glTF (m)."""
    return mathutils.Vector((x / 1000, -y / 1000, (z - mc.BOARD_TOP + mc.BOARD_T) / 1000))


def bsdf(material):
    return next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def restyle():
    """The case's materials, told apart by the colours mseq_case.py gives them, become clear
    acrylic, frosted engraving, brass and steel; the board's solder mask gets the stackup's colour
    and a gloss, its pads the gold of ENIG, and the screen module's board its blue."""
    def colour(c):
        return tuple(linear(v) for v in c[0])

    kinds = {"acrylic": colour(mc.ACRYLIC), "frosted": colour(mc.FROSTED),
             "brass": colour(mc.BRASS), "steel": colour(mc.STEEL), "black": colour(mc.BLACK),
             "screen module": colour(mc.BLUE_PCB)}
    # The board's own materials are told apart by the names of the meshes that KiCad puts them on.
    board = {part: {m.name for o in bpy.data.objects if o.type == "MESH" and part in o.data.name
                    for m in o.data.materials if m} for part in ("_soldermask", "_pad")}
    found, masks = set(), []
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        p = bsdf(m)
        base = tuple(p.inputs["Base Color"].default_value)[:3]
        kind = next((k for k, c in kinds.items() if all(abs(a - b) < 0.01 for a, b in zip(base, c))), None)
        if m.name in board["_soldermask"]:
            kind = "solder mask"
        elif m.name in board["_pad"]:
            kind = "pads"
        if kind == "acrylic":
            acrylic = m
            p.inputs["Base Color"].default_value = (0.94, 0.97, 1.0, 1)
            p.inputs["Alpha"].default_value = 1.0
            p.inputs["Transmission Weight"].default_value = 1.0
            p.inputs["Roughness"].default_value = 0.0
            p.inputs["IOR"].default_value = 1.49
        elif kind == "frosted":
            frosted = m
            p.inputs["Base Color"].default_value = (0.92, 0.94, 0.95, 1)
            p.inputs["Transmission Weight"].default_value = 0.35
            p.inputs["Roughness"].default_value = 0.55
            p.inputs["IOR"].default_value = 1.49
        elif kind == "brass":
            p.inputs["Base Color"].default_value = (0.80, 0.58, 0.26, 1)
            p.inputs["Metallic"].default_value = 1.0
            p.inputs["Roughness"].default_value = 0.28
        elif kind == "steel":
            p.inputs["Base Color"].default_value = (0.72, 0.72, 0.74, 1)
            p.inputs["Metallic"].default_value = 1.0
            p.inputs["Roughness"].default_value = 0.3
        elif kind == "black":
            p.inputs["Roughness"].default_value = 0.12
        elif kind == "screen module":  # its circuit board, with a solder mask's gloss
            p.inputs["Base Color"].default_value = (*from_hex(SCREEN_BLUE), 1)
            p.inputs["Metallic"].default_value = 0.0  # the export makes it metal: a bright, tinted mirror
            p.inputs["Roughness"].default_value = 0.22
            p.inputs["Coat Weight"].default_value = 0.4
        elif kind == "pads":
            p.inputs["Base Color"].default_value = (*ENIG, 1)
            p.inputs["Metallic"].default_value = 1.0
            p.inputs["Roughness"].default_value = 0.3
        elif kind == "solder mask":
            # KiCad's glTF doesn't keep the mask's colour as the board file has it, and lets the
            # board's olive core show through: the colour comes from the stackup, a little more opaque.
            p.inputs["Base Color"].default_value = (*mask_colour(), 1)
            p.inputs["Alpha"].default_value = 1.0
            p.inputs["Roughness"].default_value = 0.22
            p.inputs["Coat Weight"].default_value = 0.4
            masks.append(m.name)
        if kind:
            found.add(kind)
    print("solder mask: " + ", ".join(masks), flush=True)
    missing = {"acrylic", "frosted", "brass", "steel", "screen module", "solder mask", "pads"} - found
    if missing:
        sys.exit(f"render.py: no material for {', '.join(sorted(missing))} in {GLB}")
    let_light_in(acrylic)
    unfight(acrylic, frosted)
    cut_edges(acrylic)


def let_light_in(acrylic):
    """Without caustics, clear acrylic would shade the board like a solid lid, and a white board
    would look dark grey: to the light that falls on things, it is see-through, less the 4 % that
    each face reflects. The camera and reflections still see acrylic."""
    nodes, links = acrylic.node_tree.nodes, acrylic.node_tree.links
    output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
    path = nodes.new("ShaderNodeLightPath")
    either = nodes.new("ShaderNodeMath")
    either.operation = "MAXIMUM"
    links.new(path.outputs["Is Shadow Ray"], either.inputs[0])
    links.new(path.outputs["Is Diffuse Ray"], either.inputs[1])
    clear = nodes.new("ShaderNodeBsdfTransparent")
    clear.inputs["Color"].default_value = (0.96, 0.96, 0.96, 1)
    mix = nodes.new("ShaderNodeMixShader")
    links.new(either.outputs[0], mix.inputs["Fac"])
    links.new(bsdf(acrylic).outputs[0], mix.inputs[1])
    links.new(clear.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], output.inputs["Surface"])


def pieces(me, keep):
    """The polygons that keep() takes, by connected piece of the mesh. The importer splits the
    vertices at sharp edges: they are joined again by position."""
    parent = list(range(len(me.vertices)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    seen = {}
    for v in me.vertices:
        k = tuple(round(c * 1e6) for c in v.co)
        if k in seen:
            parent[find(v.index)] = find(seen[k])
        else:
            seen[k] = v.index
    for poly in me.polygons:
        for a in poly.vertices[1:]:
            parent[find(a)] = find(poly.vertices[0])
    out = {}
    for poly in me.polygons:
        if keep(poly):
            out.setdefault(find(poly.vertices[0]), []).append(poly)
    return list(out.values())


def main_axis(polys):
    """The axis that the piece's largest faces are square to."""
    area = {}
    for poly in polys:
        axis = max(range(3), key=lambda i: abs(poly.normal[i]))
        area[axis] = area.get(axis, 0) + poly.area
    return max(area, key=area.get)


def move(o, polys, offset):
    """Moves these polygons of o by a world-space offset."""
    local = o.matrix_world.inverted().to_3x3() @ mathutils.Vector(offset)
    for i in {i for poly in polys for i in poly.vertices}:
        o.data.vertices[i].co += local


def unfight(acrylic, frosted):
    """Faces that coincide flicker in the turntable: the renderer sees one or the other at random
    ("z-fighting"). The model has some in view; each is moved apart by a few hundredths of a
    millimetre, which no picture shows."""
    # The MIDI sockets' model is 21 mm wide, on a 19.5 mm pitch: neighbours overlap by 1.5 mm with
    # their fronts and tops level, behind the panel's opening. Every other one goes back and down.
    sockets = sorted((o for o in bpy.data.objects
                      if o.type == "MESH" and o.parent and o.parent.name.startswith("MIDI_")),
                     key=lambda o: (o.matrix_world @ mathutils.Vector(o.bound_box[0])).x)
    for o in sockets[1::2]:
        o.matrix_world = mathutils.Matrix.Translation((0, -5e-5, -5e-5)) @ o.matrix_world
    # In the slide switches' model, the shell's front and the body's front are one plane: the
    # darker one, the body, goes back into the shell.
    for o in bpy.data.objects:
        if o.type != "MESH" or not (o.parent and o.parent.name.startswith("SW")):
            continue
        planes = {}
        for poly in o.data.polygons:
            axis = max(range(3), key=lambda i: abs(poly.normal[i]))
            if abs(poly.normal[axis]) > 0.9999:
                key = (axis, poly.normal[axis] > 0, round(poly.center[axis] * 1e5))
                planes.setdefault(key, {}).setdefault(poly.material_index, []).append(poly)
        for (axis, _, _), by_mat in planes.items():
            if len(by_mat) < 2:
                continue
            dark = min(by_mat, key=lambda m: sum(bsdf(o.data.materials[m]).inputs["Base Color"].default_value[:3]))
            polys = by_mat[dark]
            normal = o.matrix_world.to_3x3() @ polys[0].normal
            move(o, polys, -5e-5 * normal.normalized())
    # The clear plates rest on the panels' edges and the standoffs, and the screws on them: the
    # bottom plate goes down a little, the top one (and its engraving) up, clear of them all.
    plates, engraving = [], []
    for o in bpy.data.objects:
        for m, out in ((acrylic, plates), (frosted, engraving)):
            if o.type != "MESH" or m.name not in o.data.materials:
                continue
            index = list(o.data.materials).index(m)
            for polys in pieces(o.data, lambda poly: poly.material_index == index):
                if main_axis(polys) == 2:
                    z = sum((o.matrix_world @ poly.center).z for poly in polys) / len(polys)
                    out.append((z, o, polys))
    plates.sort(key=lambda p: p[0])
    (_, o, polys), (top, *_) = plates[0], plates[-1]
    move(o, polys, (0, 0, -2e-5))
    for z, o, polys in [plates[-1]] + [e for e in engraving if e[0] > top]:
        move(o, polys, (0, 0, 2e-5))


def cut_edges(acrylic, roughness=0.25):
    """The laser-cut edges of the acrylic, outside and round every hole, get a little roughness:
    a cut edge isn't a perfect mirror, and polished, each of its facets would catch the light for
    one frame of the turntable and sparkle. An edge is a face across its piece: each piece is one
    connected part of the mesh, and its main faces are those with most of its area."""
    edge = acrylic.copy()
    edge.name = "acrylic edge"
    bsdf(edge).inputs["Roughness"].default_value = roughness
    for o in bpy.data.objects:
        if o.type != "MESH" or acrylic.name not in o.data.materials:
            continue
        me = o.data
        me.materials.append(edge)
        own, cut = list(me.materials).index(acrylic), len(me.materials) - 1
        for polys in pieces(me, lambda poly: poly.material_index == own):
            main = main_axis(polys)
            for poly in polys:
                if abs(poly.normal[main]) < 0.5:
                    poly.material_index = cut


def font(pattern, file_part):
    """A font file from fontconfig, or None when it isn't installed."""
    try:
        path = subprocess.run(["fc-match", "-f", "%{file}", pattern], capture_output=True, text=True).stdout
    except OSError:
        return None
    return bpy.data.fonts.load(path) if file_part in os.path.basename(path) else None


def screen(case):
    """The OLED's 128 x 64 pixels, lit, on the screen module's glass: the app's name and tempo,
    its 16 steps, the playhead under one, whose note swells as it plays."""
    mx0, my0, mx1, my1 = case.screen_module
    sx, sy = (mx0 + mx1) / 2, (my0 + my1) / 2
    w, h = mc.SCREEN_PIXELS
    z = mc.BOARD_TOP + mc.SCREEN_GAP + mc.SCREEN_PCB_T + mc.SCREEN_GLASS_T + 0.02
    pitch = w / 128

    lit = bpy.data.materials.new("OLED")
    lit.use_nodes = True
    p = bsdf(lit)
    p.inputs["Base Color"].default_value = (0, 0, 0, 1)
    p.inputs["Emission Color"].default_value = (0.82, 0.9, 1.0, 1)
    p.inputs["Emission Strength"].default_value = 6.0

    def at(px, py):  # pixel (0, 0) top left, as the screen reads from the front
        return to_scene(sx - w / 2 + px * pitch, sy - h / 2 + py * pitch, z)

    verts, faces = [], []

    def lit_pixels(name):
        """The rectangles so far as an object, and a clean slate for the next."""
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(v) for v in verts], [], faces)
        mesh.materials.append(lit)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        verts.clear()
        faces.clear()
        return obj

    def rect(px0, py0, px1, py1):
        n = len(verts)
        verts.extend([at(px0, py0), at(px1, py0), at(px1, py1), at(px0, py1)])
        faces.append((n, n + 3, n + 2, n + 1))

    step, size, left, top = 7, 6, (128 - 16 * 7 + 1) / 2, 30
    for i, note in enumerate(SCREEN_STEPS):
        x = left + i * step
        if note == "x":
            rect(x, top, x + size, top + size)
        else:
            for r in ((x, top, x + size, top + 1), (x, top + size - 1, x + size, top + size),
                      (x, top, x + 1, top + size), (x + size - 1, top, x + size, top + size)):
                rect(*r)
    lit_pixels("OLED steps")
    for i, note in enumerate(SCREEN_STEPS):  # what the screen adds while it plays step i
        x = left + i * step
        rect(x, top + size + 2, x + size, top + size + 4)
        if note == "x":  # a pixel larger all round, as a frame: no faces over the step's own
            for r in ((x - 1, top - 1, x + size + 1, top), (x - 1, top + size, x + size + 1, top + size + 1),
                      (x - 1, top, x, top + size), (x + size, top, x + size + 1, top + size)):
                rect(*r)
        lit_pixels(f"OLED playing {i}").hide_render = i != SCREEN_PLAYHEAD

    pixel_font = font("Geist Pixel:style=Square", "GeistPixel")
    for text, px, py, pixels, align in (("MSeq", 4, 4, 16, "LEFT"), (f"{SCREEN_BPM} BPM", 124, 6, 8, "RIGHT"),
                                        ("PATTERN 1", 4, 50, 8, "LEFT"), ("CH 1", 124, 50, 8, "RIGHT")):
        curve = bpy.data.curves.new(text, "FONT")
        curve.body = text
        if pixel_font:
            curve.font = pixel_font
        curve.size = pixels * pitch / 1000
        curve.align_x = align
        curve.align_y = "TOP"
        obj = bpy.data.objects.new(text, curve)
        obj.location = at(px, py)
        obj.data.materials.append(lit)
        bpy.context.collection.objects.link(obj)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=GLB)
    restyle()
    case = mc.Case(mc.Board(mc.BOARD))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]

    # The case's box, to aim the camera and the lights, and to turn the board round its middle.
    corners = [o.matrix_world @ mathutils.Vector(c) for o in meshes for c in o.bound_box]
    lo = mathutils.Vector([min(c[i] for c in corners) for i in range(3)])
    hi = mathutils.Vector([max(c[i] for c in corners) for i in range(3)])
    centre = (lo + hi) / 2

    pivot = bpy.data.objects.new("turntable", None)
    pivot.location = (centre.x, centre.y, lo.z)
    bpy.context.collection.objects.link(pivot)
    screen(case)
    bpy.context.view_layer.update()
    for o in list(bpy.data.objects):
        if o.parent is None and o is not pivot:
            o.parent = pivot
            o.matrix_parent_inverse = pivot.matrix_world.inverted()

    target = bpy.data.objects.new("target", None)
    target.location = centre
    bpy.context.collection.objects.link(target)

    # The ground catches only the shadows: the pictures are put on the site's colour afterwards.
    # 0.1 mm under the case: level with the bottom plate, the two faces would fight and flicker.
    bpy.ops.mesh.primitive_plane_add(size=4, location=(centre.x, centre.y, lo.z - 0.0001))
    bpy.context.object.is_shadow_catcher = True
    bpy.context.object.name = "ground"

    # Light: a soft studio, and three large softboxes high above, for the acrylic to reflect and
    # for short shadows: the pictures' edges stay the site's colour.
    world = bpy.data.worlds.new("studio")
    bpy.context.scene.world = world
    world.use_nodes = True
    env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(os.path.join(
        bpy.utils.system_resource("DATAFILES", path="studiolights/world"), "interior.exr"))
    background = world.node_tree.nodes["Background"]
    background.inputs["Strength"].default_value = 0.35
    world.node_tree.links.new(env.outputs["Color"], background.inputs["Color"])
    # The dome, two of them in one. What the acrylic mirrors: white overhead, light grey at the
    # horizon and below, no edges to flash. What lights the board and the ground: mostly from
    # overhead, so the shadow stays close under the case instead of greying the picture's edges.
    dome = bpy.data.worlds.new("dome")
    dome.use_nodes = True
    nodes, links = dome.node_tree.nodes, dome.node_tree.links
    direction = nodes.new("ShaderNodeTexCoord")
    xyz = nodes.new("ShaderNodeSeparateXYZ")
    links.new(direction.outputs["Generated"], xyz.inputs[0])

    def sky(stops_):
        ramp = nodes.new("ShaderNodeValToRGB")
        links.new(xyz.outputs["Z"], ramp.inputs["Fac"])
        stops = ramp.color_ramp.elements
        (p0, v0), (p1, v1), *middle = stops_
        stops[0].position, stops[0].color = p0, (v0, v0, v0, 1)
        stops[1].position, stops[1].color = p1, (v1, v1, v1, 1)
        for p, v in middle:
            stops.new(p).color = (v, v, v, 1)
        background = nodes.new("ShaderNodeBackground")
        links.new(ramp.outputs["Color"], background.inputs["Color"])
        return background

    mirrored = sky([(0.0, 0.5), (1.0, 2.2), (0.15, 0.9)])
    lighting = sky([(0.0, 0.0), (1.0, 3.2), (0.4, 0.05)])
    path = nodes.new("ShaderNodeLightPath")
    either = nodes.new("ShaderNodeMath")
    either.operation = "MAXIMUM"
    links.new(path.outputs["Is Glossy Ray"], either.inputs[0])
    links.new(path.outputs["Is Transmission Ray"], either.inputs[1])
    mix = nodes.new("ShaderNodeMixShader")
    links.new(either.outputs[0], mix.inputs["Fac"])
    links.new(lighting.outputs[0], mix.inputs[1])
    links.new(mirrored.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes["World Output"].inputs["Surface"])
    for name, offset, size, power in (("key", (-0.14, -0.20, 0.55), 0.5, 10.0),
                                      ("fill", (0.30, -0.12, 0.45), 0.5, 4.0),
                                      ("rim", (0.08, 0.30, 0.50), 0.4, 4.0)):
        data = bpy.data.lights.new(name, "AREA")
        data.shape, data.size, data.energy = "DISK", size, power
        light = bpy.data.objects.new(name, data)
        light.location = centre + mathutils.Vector(offset)
        light["offset"] = offset
        bpy.context.collection.objects.link(light)
        aim = light.constraints.new("TRACK_TO")
        aim.target, aim.track_axis, aim.up_axis = target, "TRACK_NEGATIVE_Z", "UP_Y"

    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    cam.data.lens, cam.data.sensor_width = 85, 36
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam, pivot, centre, corners


def aim(cam, centre, corners, azimuth, elevation, size, margin=1.06):
    """The camera at an azimuth and elevation, as close as fits every corner, with a margin."""
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = size
    a, e = math.radians(azimuth), math.radians(elevation)
    away = mathutils.Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.rotation_euler = (-away).to_track_quat("-Z", "Y").to_euler()
    cam.location = centre + away
    bpy.context.view_layer.update()
    flat = [v for c in corners for v in c]
    location, _ = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), flat)
    cam.location = location + away * ((location - centre).length * (margin - 1))


def turntable_corners(corners, centre, steps=24):
    """The corners at every angle of a turn round the middle, so the board stays in the frame."""
    out = []
    for i in range(steps):
        r = mathutils.Matrix.Rotation(2 * math.pi * i / steps, 4, "Z")
        out += [centre + (r @ (c - centre).to_4d()).to_3d() for c in corners]
    return out


def setup_render(samples, quick):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            print(f"rendering on {kind}", flush=True)
            break
    else:
        print("rendering on the CPU", flush=True)
    scene.cycles.samples = samples
    scene.render.use_persistent_data = True  # the turntable: the scene is loaded once, not each frame
    scene.cycles.use_denoising = True
    scene.cycles.adaptive_threshold = 0.02
    # Light runs along a 3 mm plate by bouncing between its faces, dozens of times: cut short, the
    # plates' edges turn black, and flicker as the board turns.
    scene.cycles.max_bounces = 96
    scene.cycles.transmission_bounces = 96
    scene.cycles.transparent_max_bounces = 96
    scene.cycles.glossy_bounces = 96
    scene.cycles.caustics_reflective = scene.cycles.caustics_refractive = False
    scene.render.film_transparent = True
    scene.cycles.film_transparent_glass = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_percentage = 50 if quick else 100


# --- Pictures ---------------------------------------------------------------------------------

# The turntable's soft shadow would run off the frame and grey the video's edges on the page: in
# the outer 15 % of the frame, the ground's shadow (black and see-through, unlike the case) fades
# out. An ffmpeg filter, for the frames before they are put on the paper colour.
FADE_SHADOW = ("format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='alpha(X,Y)*(1-lt(r(X,Y)+g(X,Y)+b(X,Y),6)"
               "*(1-st(0,clip(min(min(X,W-1-X),min(Y,H-1-Y))/(0.15*H),0,1))*ld(0)*(3-2*ld(0))))'")


def on_paper(src, dst, size, fade=False):
    """A render with transparency, on the website's colour."""
    graph = f"[1]{FADE_SHADOW}[f];[0][f]overlay=format=auto" if fade else "[0][1]overlay=format=auto"
    run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x{PAPER}:s={size[0]}x{size[1]}",
         "-i", src, "-filter_complex", graph, "-frames:v", "1", dst])


def stage(shot):
    """The studio or the dome, the lights as far out as the shot asks, the ground shadow or not."""
    dome = shot.get("light") == "dome"
    bpy.context.scene.world = bpy.data.worlds["dome" if dome else "studio"]
    centre = bpy.data.objects["target"].location
    for light in (o for o in bpy.data.objects if o.type == "LIGHT"):
        light.hide_render = dome
        x, y, z = light["offset"]
        f = shot.get("spread", 1.0)
        light.location = centre + mathutils.Vector((x * f, y * f, z))
    bpy.data.objects["ground"].hide_render = not shot.get("shadow", True)


def still(name, cam, centre, corners, quick):
    shot = SHOTS[name]
    stage(shot)
    aim(cam, centre, corners, shot["azimuth"], shot["elevation"], shot["size"])
    scene = bpy.context.scene
    raw = os.path.join(FRAMES, f"{name}.png")
    scene.render.filepath = raw
    bpy.ops.render.render(write_still=True)
    size = (scene.render.resolution_x * scene.render.resolution_percentage // 100,
            scene.render.resolution_y * scene.render.resolution_percentage // 100)
    on_paper(raw, os.path.join(OUT, f"{name}.png"), size)


def play(frames):
    """The playhead over the turntable's frames, a sixteenth note a step, from the first step."""
    steps = frames / FPS * SCREEN_BPM / 60 * 4
    if steps % len(SCREEN_STEPS):
        sys.exit(f"render.py: a turn of {frames / FPS:g} s isn't whole bars at {SCREEN_BPM} BPM")
    for k in range(int(steps)):
        for i in range(len(SCREEN_STEPS)):
            o = bpy.data.objects[f"OLED playing {i}"]
            o.hide_render = i != k % len(SCREEN_STEPS)
            o.keyframe_insert("hide_render", frame=1 + round(k * frames / steps))


def turntable(cam, pivot, centre, corners, quick, only_frames=None):
    shot = SHOTS["turntable"]
    stage(shot)
    aim(cam, centre, turntable_corners(corners, centre), shot["azimuth"], shot["elevation"], shot["size"],
        margin=1.1)
    scene = bpy.context.scene
    frames = TURNTABLE_SECONDS * FPS  # every frame, even quick: flicker shows only in motion
    scene.frame_start, scene.frame_end, scene.render.fps = 1, frames, FPS
    pivot.rotation_euler = (0, 0, 0)
    pivot.keyframe_insert("rotation_euler", index=2, frame=1)
    pivot.rotation_euler = (0, 0, 2 * math.pi)
    pivot.keyframe_insert("rotation_euler", index=2, frame=frames + 1)  # so the loop closes
    _linear_keys(pivot)
    play(frames)
    folder = os.path.join(FRAMES, "turntable")
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    scene.render.filepath = os.path.join(folder, "")
    if only_frames:  # a preview: some of the frames, no video
        scene.frame_start, scene.frame_end = only_frames
        bpy.ops.render.render(animation=True)
        return
    bpy.ops.render.render(animation=True)
    w = scene.render.resolution_x * scene.render.resolution_percentage // 100
    h = scene.render.resolution_y * scene.render.resolution_percentage // 100
    w, h = w - w % 2, h - h % 2
    inputs = ["-f", "lavfi", "-i", f"color=c=0x{PAPER}:s={w}x{h}:r={FPS}", "-framerate", str(FPS),
              "-i", os.path.join(folder, "%04d.png")]
    # Colours tagged as what they are (BT.709), so that browsers show the paper colour as the page's.
    TAGS = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
    graph = ["-filter_complex", f"[1]crop={w}:{h}:0:0,{FADE_SHADOW}[f];[0][f]overlay=shortest=1:format=auto,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
             "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv"]
    run(["ffmpeg", "-loglevel", "error", "-y", *inputs, *graph, *TAGS, "-c:v", "libx264", "-crf", "26", "-preset",
         "slow", "-movflags", "+faststart", "-an", os.path.join(OUT, "turntable.mp4")])
    run(["ffmpeg", "-loglevel", "error", "-y", *inputs, *graph, *TAGS, "-c:v", "libvpx-vp9", "-crf", "38", "-b:v", "0",
         "-row-mt", "1", "-an", os.path.join(OUT, "turntable.webm")])
    on_paper(os.path.join(folder, "0001.png"), os.path.join(OUT, "turntable_poster.png"), (w, h), fade=True)


def _linear_keys(obj):
    """Keyframes in a straight line, so the turn has a steady speed and loops without a jolt."""
    action = obj.animation_data.action
    curves = []
    if hasattr(action, "fcurves"):
        curves = list(action.fcurves)
    for layer in getattr(action, "layers", []):  # Blender 4.4+: slotted actions
        for strip in layer.strips:
            for bag in strip.channelbags:
                curves += list(bag.fcurves)
    for fcurve in curves:
        for k in fcurve.keyframe_points:
            k.interpolation = "LINEAR"


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    quick = "--quick" in args
    samples = int(args[args.index("--samples") + 1]) if "--samples" in args else None
    only_frames = None
    if "--frames" in args:  # N: the first N frames; A-B: frames A to B
        a, _, b = args[args.index("--frames") + 1].partition("-")
        only_frames = (int(a), int(b)) if b else (1, int(a))
    only = [a for a in args if a in SHOTS] if "--only" in args else list(SHOTS)
    os.makedirs(FRAMES, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    export_glb()
    cam, pivot, centre, corners = build()
    for name in only:
        if name == "turntable":
            setup_render(samples or (32 if quick else TURNTABLE_SAMPLES), quick)
            turntable(cam, pivot, centre, corners, quick, only_frames)
        else:
            setup_render(samples or (64 if quick else STILL_SAMPLES), quick)
            still(name, cam, centre, corners, quick)
    print("wrote " + ", ".join(sorted(os.listdir(OUT))) + " in case/.render/out/", flush=True)


main()
