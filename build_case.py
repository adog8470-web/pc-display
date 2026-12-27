"""Generate the PC Display enclosure and a reference assembly in Blender, in mm."""

import math
from pathlib import Path
import struct
import sys

import bpy
import bmesh
from mathutils import Vector


OUT = Path(sys.argv[sys.argv.index("--") + 1])
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.name = "Assembled"
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 0.001


def material(name, rgb, metallic=0):
    item = bpy.data.materials.new(name)
    item.diffuse_color = (*rgb, 1)
    item.use_nodes = True
    bsdf = item.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = 0.43
    return item


shell = material("Graphite case", (0.055, 0.073, 0.088))
lid_mat = material("Slate lid", (0.105, 0.145, 0.165))
pcb = material("PCB", (0.035, 0.26, 0.233))
white = material("Breadboard", (0.76, 0.78, 0.72))
ports = material("Metal", (0.36, 0.45, 0.49), 0.65)
glass = material("Screen glass", (0.012, 0.024, 0.039), 0.3)
cyan = material("Display cyan", (0.12, 0.79, 0.91))
green = material("Display green", (0.17, 0.85, 0.55))
red = material("Power rail red", (0.69, 0.12, 0.12))
blue = material("Ground rail blue", (0.09, 0.28, 0.67))


def active(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def finish(obj, name, mat):
    obj.name = name
    if mat:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return obj


def box(name, lo, hi, mat=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=[(a + b) / 2 for a, b in zip(lo, hi)])
    obj = bpy.context.object
    obj.dimensions = [b - a for a, b in zip(lo, hi)]
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(obj, name, mat)


def cylinder(name, radius, start, end, mat=None, axis="Z"):
    rotation = (math.pi / 2, 0, 0) if axis == "Y" else (0, 0, 0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=radius, depth=(Vector(end) - Vector(start)).length,
                                      location=(Vector(start) + Vector(end)) / 2, rotation=rotation)
    obj = bpy.context.object
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return finish(obj, name, mat)


def boolean(obj, cutter, operation="DIFFERENCE"):
    active(obj)
    mod = obj.modifiers.new(operation, "BOOLEAN")
    mod.operation = operation
    mod.solver = "EXACT"
    mod.object = cutter
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def bevel(obj, width):
    active(obj)
    mod = obj.modifiers.new("Edge softening", "BEVEL")
    mod.width, mod.segments = width, 3
    bpy.ops.object.modifier_apply(modifier=mod.name)


def groups(name):
    collection = bpy.data.collections.new(name)
    scene.collection.children.link(collection)
    return collection


body_group = groups("01 Enclosure")
lid_group = groups("02 Removable lid")
tray_group = groups("03 Breadboard platform")
display_group = groups("04 Display module references")
electronics_group = groups("05 Board and wire references")


def place(obj, collection):
    for previous in tuple(obj.users_collection):
        previous.objects.unlink(obj)
    collection.objects.link(obj)
    return obj


W, D, H = 204, 88, 60
windows = (41, 102, 163)
bosses = ((8, 8), (196, 8), (8, 80), (196, 80))

body = box("Enclosure", (0, 0, 0), (W, D, 57), shell)
bevel(body, 1.3)
boolean(body, box("Interior", (2.8, 2.8, 3), (201.2, 85.2, 61)))
for x in windows:
    boolean(body, cylinder("Front aperture", 15.9, (x, -2, 30), (x, 4, 30), axis="Y"))
    for side in (-1, 1):
        center = x + side * 19.1
        boolean(body, box("PCB guide wall", (center - 0.75, 2.5, 11),
                          (center + 0.75, 8.3, 55)), "UNION")
        lip_center = x + side * 17.7
        boolean(body, box("PCB edge retaining lip", (lip_center - 0.75, 6.9, 11),
                          (lip_center + 0.75, 8.6, 55)), "UNION")
    boolean(body, box("Lower PCB seat", (x - 19.1, 2.5, 9.3), (x + 19.1, 7.6, 12)), "UNION")

# USB-C lead exits to the left. The rear slit is for the supply lead.
boolean(body, box("USB opening", (-1, 31, 5), (4.3, 58, 17)))
boolean(body, box("Rear cable exit", (181, 84, 24), (198, 89, 43)))
for x, y in bosses:
    cylinder_boss = cylinder("Lid boss", 4.2, (x, y, 48), (x, y, 57))
    # Corner bridges attach the bosses to both adjacent walls.
    bridge_x = 2.5 if x < W / 2 else 201.5
    bridge_y = 2.5 if y < D / 2 else 85.5
    boolean(cylinder_boss, box("Boss tie", (min(x, bridge_x) - .2, min(y, bridge_y) - .2, 48.1),
                                (max(x, bridge_x) + .2, max(y, bridge_y) + .2, 56.9)), "UNION")
    boolean(body, cylinder_boss, "UNION")
    boolean(body, cylinder("Screw pilot", 1.3, (x, y, 48.8), (x, y, 59)))

for x in (9.5, 98, 194):
    for y in (23, 80):
        boolean(body, box("Tray ledge", (x - 3.5, y - 2.5, 2.8), (x + 3.5, y + 2.5, 20)), "UNION")
place(body, body_group)

lid = box("Lift-off vented lid", (0.15, 0.15, 57), (203.85, 87.85, 60), lid_mat)
bevel(lid, 0.8)
# Center tabs locate the lid but leave the corners clear of the screw bosses.
for x in (60, 144):
    for y in (3.3, 84.3):
        boolean(lid, box("Locating tab", (x - 9, y - .25, 55.2), (x + 9, y + .75, 57.4)), "UNION")
for x, y in bosses:
    boolean(lid, cylinder("M3 clearance", 1.65, (x, y, 55), (x, y, 62)))
for x in range(39, 168, 16):
    boolean(lid, box("Vent slot", (x, 65, 55), (x + 10, 68.2, 62)))
    boolean(lid, box("Vent slot", (x, 72, 55), (x + 10, 75.2, 62)))
place(lid, lid_group)

tray = box("Lift-out breadboard tray", (5.5, 20.5, 20), (198.5, 83, 22), lid_mat)
for y in (22.3, 79.3):
    boolean(tray, box("Retaining rail", (13, y, 21.8), (183, y + 1.5, 25)), "UNION")
boolean(tray, box("Left stop", (11.5, 23.2, 21.8), (13, 78.9, 25)), "UNION")
boolean(tray, box("Right stop", (183.7, 23.2, 21.8), (185.2, 78.9, 25)), "UNION")
place(tray, tray_group)

place(box("MB102 maximum reference envelope", (13.3, 24, 22), (183.3, 79, 32), white), electronics_group)
for y, shade in ((26, blue), (30, red), (73, red), (77, blue)):
    place(box("Breadboard rail", (18, y - .3, 32), (179, y + .3, 32.15), shade), electronics_group)
place(box("HW-131 reference envelope", (180, 25, 31.8), (198, 77, 47), pcb), electronics_group)
place(box("Uno R4 nominal PCB", (5, 22, 6), (73.6, 75.4, 7.6), pcb), electronics_group)
place(box("USB-C reference", (3.3, 41, 7.6), (12.3, 51, 11.8), ports), electronics_group)
for x in (13, 65):
    for y in (26, 71):
        place(box("Insulating spacer reference", (x - 3, y - 2, 3), (x + 3, y + 2, 6), shell), electronics_group)

for x, value in zip(windows, (0.44, 0.72, 0.58)):
    place(box("Display PCB envelope", (x - 18, 4, 12), (x + 18, 5.6, 55.8), pcb), display_group)
    place(cylinder("1.28-inch display glass", 16.2, (x, 3.2, 30), (x, 4.2, 30),
                   glass, axis="Y"), display_group)
    for i in range(24):
        angle = math.pi + math.pi * i / 23
        dx, dz = x + 11 * math.cos(angle), 27 + 11 * math.sin(angle)
        place(cylinder("Display pixel reference", .48, (dx, 3.1, dz), (dx, 3.2, dz),
                       cyan if i < int(24 * value) else glass, axis="Y"), display_group)
    for i in range(7):
        lo = x - 7.5 + i * 2.5
        place(box("Display header pin", (lo, 5.6, 51.8), (lo + .52, 11, 52.35), ports), display_group)


def cable(name, path, mat):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 0.75
    curve.bevel_resolution = 2
    line = curve.splines.new("POLY")
    line.points.add(len(path) - 1)
    for pt, xyz in zip(line.points, path):
        pt.co = (*xyz, 1)
    obj = bpy.data.objects.new(name, curve)
    obj.data.materials.append(mat)
    electronics_group.objects.link(obj)


for x in windows:
    cable("Signal bundle route", [(x, 11, 52), (x, 18, 47), (x, 31, 40), (x + 5, 43, 32)], cyan)
cable("USB-C lead route", [(6, 46, 9), (-5, 46, 9), (-17, 46, 9)], glass)
cable("Supply lead route", [(187, 59, 37), (190, 80, 34), (190, 96, 34)], glass)


def export_stl(obj, filename):
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    failures = sum(not edge.is_manifold for edge in bm.edges)
    assert failures == 0, f"{obj.name}: {failures} non-manifold edges"
    bm.free()
    mesh.calc_loop_triangles()
    corners = [obj.matrix_world @ v.co for v in mesh.vertices]
    low = [min(p[axis] for p in corners) for axis in range(3)]
    with (OUT / filename).open("wb") as handle:
        handle.write(b"PC Display enclosure, mm".ljust(80, bytes(1)))
        handle.write(struct.pack("<I", len(mesh.loop_triangles)))
        for triangle in mesh.loop_triangles:
            coordinates = [corners[i] for i in triangle.vertices]
            shifted = [p[axis] - low[axis] for p in coordinates for axis in range(3)]
            handle.write(struct.pack("<12fH", *triangle.normal, *shifted, 0))
    print(f"Verified manifold: {obj.name}, {len(mesh.loop_triangles)} triangles")


export_stl(body, "PC Display - Body.stl")
export_stl(lid, "PC Display - Lid.stl")
export_stl(tray, "PC Display - Tray.stl")

exploded = bpy.data.scenes.new("Exploded assembly")
exploded.unit_settings.system = "METRIC"
exploded.unit_settings.scale_length = 0.001
for collection, offset in ((body_group, (0, 0, 0)), (lid_group, (0, 0, 78)),
                           (tray_group, (0, 0, 28)), (display_group, (0, 0, 38)),
                           (electronics_group, (0, 0, 28))):
    duplicate_group = bpy.data.collections.new(collection.name + " • Exploded")
    exploded.collection.children.link(duplicate_group)
    for original in collection.objects:
        copy = original.copy()
        copy.location += Vector(offset if "Uno" not in original.name and "USB" not in original.name
                                and "spacer" not in original.name else (0, 0, 0))
        duplicate_group.objects.link(copy)


def render_setup(target, at, aim, size):
    target.world = bpy.data.worlds.new(target.name + " world")
    target.world.use_nodes = True
    target.world.node_tree.nodes["Background"].inputs[0].default_value = (0.34, 0.40, 0.50, 1)
    target.world.node_tree.nodes["Background"].inputs[1].default_value = 0.48
    camera_data = bpy.data.cameras.new(target.name + " camera")
    camera = bpy.data.objects.new(camera_data.name, camera_data)
    target.collection.objects.link(camera)
    camera.location = at
    camera.rotation_euler = (Vector(aim) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera_data.type, camera_data.ortho_scale, camera_data.clip_end = "ORTHO", size, 2000
    target.camera = camera
    for label, position, power, width in (
        ("Softbox", (35, -145, 240), 1600000, 180),
        ("Fill", (252, 135, 185), 1100000, 150),
    ):
        data = bpy.data.lights.new(label, "AREA")
        light = bpy.data.objects.new(label, data)
        target.collection.objects.link(light)
        light.location = position
        light.rotation_euler = (Vector(aim) - light.location).to_track_quat("-Z", "Y").to_euler()
        data.energy, data.shape, data.size = power, "DISK", width
    target.render.engine = "CYCLES"
    target.cycles.samples = 16
    target.cycles.use_denoising = True
    target.render.resolution_x = 1240
    target.render.resolution_y = 850
    target.render.resolution_percentage = 100


render_setup(scene, (-101, -310, 206), (102, 40, 31), 264)
render_setup(exploded, (-93, -331, 233), (102, 33, 73), 305)
active(body)
for workspace in bpy.data.workspaces:
    for screen in workspace.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_distance = 303
                area.spaces.active.region_3d.view_location = (102, 42, 35)
                area.spaces.active.region_3d.view_rotation = scene.camera.rotation_euler.to_quaternion()
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "PC Display Case.blend"))
for target, filename in ((scene, "Case - Assembled.png"), (exploded, "Case - Exploded.png")):
    target.render.filepath = str(OUT / filename)
    bpy.ops.render.render(write_still=True, scene=target.name)
