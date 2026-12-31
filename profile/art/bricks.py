"""Models and renders the bricks: each brick (or group that moves together) becomes one transparent PNG in sprites/.

Run: blender -b --factory-startup --python bricks.py -- [scene ...]     then: python make.py
One stud is 1 unit wide and a brick is 1.2 tall. Groups are listed in the order they land. Whatever already stands in
front of a brick is cut out of its picture, so painting the pictures in that order gives the right result.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

HERE = Path(__file__).parent
SCALE = 2  # rendered pixels per SVG unit
COLORS = {'yellow': '#FFEC17', 'burgundy': '#7E0E2B', 'black': '#1A1916', 'dark': '#12120F', 'bone': '#E2DED2',
          'grey': '#8E8B81', 'blue': '#1F57E0', 'red': '#D3202F', 'glass': '#7FB6D9', 'purple': '#7A2BD6', 'green': '#22A447'}
H = 1.2


def linear(color):
    return [((c / 12.92) if c <= .04045 else ((c + .055) / 1.055) ** 2.4)
            for c in (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))]


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*linear(COLORS[name]), 1)
    p.inputs['Roughness'].default_value = .28
    return m


def add(mesh, color, matrix=None, bevel=0.0):
    o = bpy.data.objects.new('part', mesh)
    bpy.context.collection.objects.link(o)
    o.matrix_world = matrix or Matrix()
    o.data.materials.append(material(color))
    if bevel:
        b = o.modifiers.new('b', 'BEVEL')
        b.width, b.segments = bevel, 3
    return o


def cylinder(x, y, z, r, depth, color, axis='z', bevel=.035, sides=40):
    """x, y, z is the centre."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r, radius2=r, depth=depth)
    mesh = bpy.data.meshes.new('c')
    bm.to_mesh(mesh)
    bm.free()
    for f in mesh.polygons:
        f.use_smooth = len(f.vertices) == 4
    turn = Matrix.Rotation(math.pi / 2, 4, 'X') if axis == 'y' else Matrix.Rotation(math.pi / 2, 4, 'Y') if axis == 'x' else Matrix()
    return [add(mesh, color, Matrix.Translation((x, y, z)) @ turn, bevel)]


def ball(x, y, z, r, color):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=r)
    mesh = bpy.data.meshes.new('s')
    bm.to_mesh(mesh)
    bm.free()
    for f in mesh.polygons:
        f.use_smooth = True
    return [add(mesh, color, Matrix.Translation((x, y, z)))]


def brick(x, y, z, w, d=1, h=H, color='black', studs=True, label=None, ink='dark', size=None, lift=.47):
    """x, y, z is the front left bottom corner; the front faces -y."""
    g = .006  # wider gaps let the yellow bricks glow through the wall
    x0, x1, y0, y1, z0, z1 = x + g, x + w - g, y + g, y + d - g, z + g / 2, z + h - g / 2
    mesh = bpy.data.meshes.new('b')
    mesh.from_pydata([(a, b, c) for a in (x0, x1) for b in (y0, y1) for c in (z0, z1)], [],
                     [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    parts = [add(mesh, color, bevel=.045)]
    if studs:
        for i in range(int(w)):
            for j in range(int(d)):
                parts += cylinder(x + i + .5, y + j + .5, z + h + .09, .3, .22, color, sides=28)
    if label:
        c = bpy.data.curves.new('t', 'FONT')
        c.body, c.size, c.extrude = label, size or h * .62, .012
        c.font = bpy.data.fonts.load(str(HERE / 'AnekLatin-Wide.ttf'), check_existing=True)
        c.align_x, c.align_y = 'CENTER', 'CENTER'
        t = bpy.data.objects.new('t', c)
        bpy.context.collection.objects.link(t)
        t.matrix_world = Matrix.Translation((x + w / 2, y + g - .012, z + h * lift)) @ Matrix.Rotation(math.pi / 2, 4, 'X')
        c.materials.append(material(ink))
        parts.append(t)
    return parts


# --- Models ------------------------------------------------------------------------------------------------
LETTERS = {
    'B': '1111. 11.11 11.11 1111. 11.11 11.11 1111.', 'R': '1111. 11.11 11.11 1111. 11.11 11.11 11.11',
    'I': '11 11 11 11 11 11 11', 'C': '.1111 11... 11... 11... 11... 11... .1111',
    'K': '11.11 11.11 1111. 111.. 1111. 11.11 11.11', 'O': '.111. 11.11 11.11 11.11 11.11 11.11 .111.',
    'T': '111111 111111 ..11.. ..11.. ..11.. ..11.. ..11..',
}


def wall():
    """11 courses, one per season. The name is in courses 3 to 9."""
    rows = ['.'.join(LETTERS[c].split()[r] for c in 'BRICKBOT') for r in range(7)]
    left, right = 9, 30  # past both edges of the picture
    wide = left + len(rows[0]) + right
    rows = ['.' * wide] * 2 + ['.' * left + r + '.' * right for r in rows] + ['.' * wide] * 2
    groups = []
    for course, row in enumerate(reversed(rows)):
        x = 0
        while x < wide:
            end = x
            while end < wide and row[end] == row[x]:
                end += 1
            # bond the bricks: each course starts with a different length, and none is longer than 4
            first = (2, 4, 3)[course % 3] if row[x] == '.' and x == 0 else 4
            w = min(first, end - x)
            if end - x - w == 1:
                w = max(1, w - 1)
            color = 'yellow' if row[x] == '1' else 'burgundy' if course in (0, 10) else 'black'
            out = 1 if color == 'yellow' else 0  # the letters stand out from the wall
            groups.append((course, brick(x, -out, course * H, w, 2 + out, color=color)))
            x += w
    return groups


def stack():
    """brick-web: what each app stands on."""
    h = 2
    return [(0, brick(0, 0, 0, 18, 3, h, 'yellow', label='One database')),
            (1, brick(0, 0, h, 10, 3, h, 'burgundy', label='Accounts', ink='bone')),
            (2, brick(0, 0, 2 * h, 5, 3, h, 'black', label='CMS', ink='bone')),
            (3, brick(5, 0, 2 * h, 5, 3, h, 'black', label='Stock', ink='bone')),
            (4, brick(10, 0, h, 5, 3, 2 * h, 'bone', label='Website', size=1.1)),
            (5, brick(15, 0, h, 3, 3, 2 * h, 'bone', label='Links', size=1.0))]


def commands():
    """Quickstart: left to right is time, and stacked bricks run together."""
    h = 2
    return [(0, brick(-1, -1, -.4, 18, 5, .4, 'black')),
            (1, brick(0, 0, 0, 6, 3, h, 'yellow', label='drive')),
            (1, brick(0, 0, h, 6, 3, h, 'burgundy', label='spinUp', ink='bone')),
            (2, brick(6, 0, 0, 4, 3, 2 * h, 'bone', label='shoot', size=1.24)),
            (3, brick(10, 0, 0, 6, 3, h, 'yellow', label='goBack')),
            (3, brick(10, 0, h, 6, 3, h, 'burgundy', label='intake', ink='bone'))]


def wheel(x, y, z, r=1.05, w=.9):
    return cylinder(x, y, z, r, w, 'dark', 'y', .1) + cylinder(x, y, z, r * .55, w + .06, 'yellow', 'y') + cylinder(x, y, z, r * .2, w + .14, 'dark', 'y')


def robot(x=0, y=0, z=0):
    """Our DECODE robot: drivetrain, plates, intake, then the turret with its shooter. Groups in building order."""
    t = 1.75
    return [wheel(x + 1.9, y + 6.1, z + 1.05) + wheel(x + 7.1, y + 6.1, z + 1.05) + brick(x, y + .5, z + .8, 9, 5, .5, 'black')
            + wheel(x + 1.9, y - .1, z + 1.05) + wheel(x + 7.1, y - .1, z + 1.05),
            brick(x + 1, y + 4.5, z + 1.3, 8, 1, 2.2, 'yellow') + brick(x + 8, y + 1.5, z + 1.3, 1, 3, 2.2, 'black')
            + brick(x + 1, y + .5, z + 1.3, 8, 1, 2.2, 'yellow', label='15996', size=1.3, lift=.7),
            cylinder(x - .2, y + 3, z + 1.25, .62, 4.6, 'purple', 'y', .08) + cylinder(x + .6, y + 3, z + 2.3, .5, 4.4, 'purple', 'y', .08)
            + brick(x - .3, y + 5.3, z + .8, 2, 1, 1.9, 'grey', studs=False) + brick(x - .3, y - .1 + .3, z + .8, 1.2, .4, 1.9, 'grey', studs=False),
            brick(x + 2, y + .5, z + 3.5, 7, 5, .4, 'black') + cylinder(x + 5.3, y + 3, z + 4.1, 2.1, .4, 'grey'),
            brick(x + 4, y + 4, z + 4.3, 3, 1, 1.2 + t, 'black') + cylinder(x + 5, y + 3, z + 5.4, .95, 1.6, 'yellow', 'y', .08)
            + brick(x + 6, y + 2, z + 4.3, 1, 2, 2.6, 'burgundy') + brick(x + 4, y + 1, z + 4.3, 3, 1, 1.2, 'black')]


def laptop():
    lines = [(.6, 3.6, 2, 'yellow'), (2.9, 3.6, 2.6, 'bone'), (1.2, 2.8, 3, 'bone'), (4.5, 2.8, 1.4, 'burgundy'),
             (1.2, 2.0, 1.6, 'burgundy'), (3.1, 2.0, 3, 'bone'), (.6, 1.2, 1.4, 'yellow')]
    screen = brick(0, 4, .5, 8, 1, 4.6, 'dark')
    code = [part for x, z, w, c in lines for part in brick(x, 3.8, z + .1, w, .2, .5, c, studs=False)]
    return [(0, brick(0, 0, 0, 8, 5, .5, 'grey')), (1, screen), (2, code)]


def book():
    pages = brick(.2, .2, .3, 4.3, 5.6, .7, 'bone', studs=False) + brick(4.5, .2, .3, 4.3, 5.6, .7, 'bone', studs=False)
    text = []
    for x, y, w in ((.8, 4.8, 3), (.8, 4.0, 3), (.8, 3.2, 2.2), (5.1, 1.6, 3), (5.1, .8, 2.2)):
        text += brick(x, y, 1, w, .42, .12, 'grey', studs=False)
    pictures = brick(1, .8, 1, 3, 2, .4, 'yellow') + brick(5, 3, 1, 3, 2, .4, 'burgundy')
    return [(0, brick(0, 0, 0, 9, 6, .3, 'burgundy', studs=False)), (0, pages), (1, text), (2, pictures)]


def talk():
    def dots(xs, z, y, color):
        return [p for x in xs for p in cylinder(x, y, z, .42, .3, color, 'y', .06)]
    return [(0, brick(3, 2, 4.6, 6, 1, 3.2, 'burgundy') + brick(7, 2, 3.6, 1, 1, 1, 'burgundy', studs=False) + dots((4.6, 6, 7.4), 6.2, 1.9, 'bone')),
            (1, brick(0, 0, 1.2, 6, 1, 3.2, 'yellow') + brick(1, 0, .2, 1, 1, 1, 'yellow', studs=False) + dots((1.6, 3, 4.4), 2.8, -.1, 'dark'))]


STEP, RISE = 10, 2


def stairs():
    names = 'East League', 'Nationals', 'Houston', 'Top 10'
    groups = []
    for i, name in enumerate(names):
        for j in range(i + 1):
            top = j == i
            groups.append((i, brick(i * STEP, 0, j * RISE, STEP, 8, RISE, 'yellow' if top else 'black', label=name if top else None)))
    return groups + [('robot', [p for part in robot(3 * STEP + .7, .8, 4 * RISE) for p in part])]


def small_robot(x, y, z, color):
    return (wheel(x + .8, y + 2.1, z + .55, .55, .5) + wheel(x + 2.2, y + 2.1, z + .55, .55, .5) + brick(x, y, z + .5, 3, 2, 1, color)
            + brick(x + 1, y, z + 1.5, 1, 2, .8, 'black') + wheel(x + .8, y - .1, z + .55, .55, .5) + wheel(x + 2.2, y - .1, z + .55, .55, .5))


def field():
    wall_ = lambda *a: brick(*a, 1.3, 'bone', studs=False)
    return [(0, brick(0, 0, 0, 12, 9, .5, 'grey')),
            (1, brick(9, 6, .5, 3, 3, 4, 'blue') + brick(0, 6, .5, 3, 3, 4, 'red')),
            (2, small_robot(2.2, 2.4, .7, 'red')), (3, small_robot(7.2, 1.2, .7, 'blue')),
            (4, ball(6.1, 4.2, 1.2, .5, 'purple') + ball(5.3, 1.2, 1.2, .5, 'green') + ball(1.2, 1.4, 1.2, .5, 'purple'))]


def van():
    road = brick(-1, -1.5, -.5, 14, 7, .5, 'grey') + [p for x in (0, 4, 8) for p in brick(x + .5, -1.1, 0, 2, .4, .23, 'bone', studs=False)]
    body = (wheel(2.6, 4.1, 1.1, 1.1, .8) + wheel(9, 4.1, 1.1, 1.1, .8) + brick(0, 0, .8, 12, 4, .5, 'black', studs=False)
            + brick(0, 0, 1.3, 12, 4, 1.5, 'yellow', studs=False) + brick(3, 0, 2.8, 9, 4, 2, 'yellow', studs=False, label='BRICKBOT', size=1.45)
            + brick(1, .2, 2.8, 2, 3.6, 1.9, 'glass', studs=False) + brick(1, 0, 4.8, 11, 4, .5, 'burgundy')
            + brick(-.15, .4, 1.6, .3, .8, .6, 'bone', studs=False) + brick(-.15, 2.8, 1.6, .3, .8, .6, 'bone', studs=False)
            + wheel(2.6, -.1, 1.1, 1.1, .8) + wheel(9, -.1, 1.1, 1.1, .8))
    return [(0, road), ('van', body)]


def school():
    window = lambda x: brick(x, .85, 2, 1.5, .3, 1.5, 'glass', studs=False)
    walls = brick(1, 1, .5, 10, 5, 1.2, 'bone') + brick(1, 1, 1.7, 10, 5, 1.2, 'bone') + brick(1, 1, 2.9, 10, 5, 1.2, 'bone')
    roof = [p for i in range(3) for p in brick(.5 + i, .5 + i, 4.1 + i, 11 - 2 * i, 6 - 2 * i, 1, 'burgundy')]
    flag = cylinder(11.6, .6, 3.5, .1, 6, 'grey') + [p for i, c in enumerate(('blue', 'yellow', 'red')) for p in brick(11.7 + i * .7, .5, 5, .7, .2, 1.4, c, studs=False)]
    return [(0, brick(0, -1, 0, 14, 8, .5, 'green')), (1, walls + window(2) + window(8.5) + brick(5, .8, .5, 2, .3, 2.6, 'yellow', studs=False)), (2, roof), (3, flag)]


tag = lambda parts: list(enumerate(parts))
SCENES = {
    # name: (model, canvas width, height, look at, yaw, pitch, lens or None for no perspective, width of the view)
    'wall': (wall, 1200, 600, (31, 0, 11.3), -27, 17, 34, 55),
    'stack': (stack, 720, 460, (9, 1.5, 3), -24, 20, None, 21.5),
    'commands': (commands, 720, 460, (8, 1.5, 2), -24, 20, None, 21.5),
    'stairs': (stairs, 1200, 600, (20, 4, 6.9), -16, 14, None, 43.5),
    'd_robot': (lambda: tag(robot()), 270, 270, (4.4, 3, 3), -36, 24, None, 13),
    'd_laptop': (laptop, 270, 270, (4, 2.5, 2.2), -32, 26, None, 13),
    'd_book': (book, 270, 270, (4.5, 3, .5), -32, 38, None, 13),
    'd_talk': (talk, 270, 270, (4.5, 1.5, 4), -28, 16, None, 12.5),
    'field': (field, 360, 270, (6, 4.5, 1.6), -30, 28, None, 17),
    'van': (van, 360, 270, (6, 2, 2), -30, 20, None, 17),
    'school': (school, 360, 270, (7, 3, 3), -30, 20, None, 17),
}


# --- Rendering ---------------------------------------------------------------------------------------------
def light(name, at, target, size, power):
    d = bpy.data.lights.new(name, 'AREA')
    d.size, d.energy = size, power
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location = at
    o.rotation_euler = (Vector(target) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()


def setup(w, h, target, yaw, pitch, lens, view):
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    s.cycles.device, s.cycles.samples, s.cycles.use_denoising = 'GPU', 48, True
    s.render.film_transparent = True
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w * SCALE, h * SCALE, 100
    s.render.image_settings.file_format, s.render.image_settings.color_mode = 'PNG', 'RGBA'
    s.view_settings.view_transform = 'Standard'
    s.render.use_persistent_data = True
    s.world = bpy.data.worlds.new('w')
    s.world.use_nodes = True
    s.world.node_tree.nodes['Background'].inputs[0].default_value = (1, .97, .9, 1)
    s.world.node_tree.nodes['Background'].inputs[1].default_value = .22
    cam = bpy.data.cameras.new('c')
    o = bpy.data.objects.new('c', cam)
    bpy.context.collection.objects.link(o)
    s.camera = o
    a, b = math.radians(yaw), math.radians(pitch)
    way = Vector((math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b)))
    cam.clip_end = 2000
    if lens:
        cam.lens = lens
        away = view * lens / cam.sensor_width
    else:
        cam.type, cam.ortho_scale, away = 'ORTHO', view, 200
    o.location = Vector(target) + way * away
    o.rotation_euler = (-way).to_track_quat('-Z', 'Y').to_euler()
    t, k = Vector(target), view
    light('key', t + Vector((-.55, -.8, .95)) * k, t, k * .35, 17 * k * k)
    light('rim', t + Vector((.8, -.25, .6)) * k, t, k * .3, 7 * k * k)


def render(name):
    for block in (bpy.data.objects, bpy.data.meshes, bpy.data.lights, bpy.data.worlds):
        for item in list(block):
            block.remove(item)
    build, w, h, *view = SCENES[name]
    setup(w, h, *view)
    groups = build()
    out = HERE / 'sprites' / name
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob('*.png'):
        old.unlink()
    for _, parts in groups:
        for p in parts:
            p.hide_render = True
    s, sprites = bpy.context.scene, []
    s.render.use_border = s.render.use_crop_to_border = True
    bpy.context.view_layer.update()  # or the camera is still at the origin when the first group is measured
    for i, (tag, parts) in enumerate(groups):
        for p in parts:
            p.hide_render = False
        # render only the part of the picture the group covers, on whole SVG units
        seen = [world_to_camera_view(s, s.camera, p.matrix_world @ Vector(c)) for p in parts for c in p.bound_box]
        x0, x1 = (min(max(f(v.x for v in seen) * w + pad, 0), w) // 1 for f, pad in ((min, -3), (max, 4)))
        y0, y1 = (min(max(f(v.y for v in seen) * h + pad, 0), h) // 1 for f, pad in ((min, -3), (max, 4)))
        if x1 > x0 and y1 > y0:
            r = s.render
            r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0 / w, x1 / w, y0 / h, y1 / h
            r.filepath = str(out / f'{i:03}.png')
            bpy.ops.render.render(write_still=True)
            sprites.append({'file': f'{i:03}.png', 'tag': tag, 'x': x0, 'y': h - y1, 'w': x1 - x0, 'h': y1 - y0})
        for p in parts:
            p.is_holdout = True  # still there for shadows and reflections
    (out / 'sprites.json').write_text(json.dumps(sprites))


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    for name in args or SCENES:
        render(name)
