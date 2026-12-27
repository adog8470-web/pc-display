from pathlib import Path
import bpy, math, json, sys
from mathutils import Vector,Matrix
from math import radians,sin,cos
out=Path(__file__).resolve().parent
directory=out/'preview_parts'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.001
scene.name='Housing'
scene.world=bpy.data.worlds.new('Studio')
scene.world.use_nodes=True
world=scene.world.node_tree.nodes['Background']
world.inputs[0].default_value=(.67,.77,.93,1)
world.inputs[1].default_value=.68
scene.render.engine='CYCLES'
scene.cycles.samples=7
scene.cycles.use_denoising=True
scene.cycles.max_bounces=4
scene.render.film_transparent=True
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.render.resolution_percentage=100
mats={}
groups={}
def material(color,lit=False):
    key=color,lit
    if key in mats:return mats[key]
    m=bpy.data.materials.new(color)
    m.use_nodes=True
    rgb=tuple((int(color[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1,)
    m.diffuse_color=rgb
    b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=rgb
    b.inputs['Roughness'].default_value=.38
    if lit:
        b.inputs['Emission Color'].default_value=rgb
        b.inputs['Emission Strength'].default_value=1.7
    mats[key]=m
    return m
def place(o,n,col,g,lit=False):
    o.name=n
    o.data.materials.append(material(col,lit))
    if g not in groups:
        coll=bpy.data.collections.new(g)
        scene.collection.children.link(coll)
        groups[g]=coll
    for orig in list(o.users_collection):orig.objects.unlink(o)
    groups[g].objects.link(o)
    return o
for i,(n,col,g) in enumerate(json.loads((directory/'parts.json').read_text())):
    bpy.ops.wm.stl_import(filepath=str(directory/(str(i)+'.stl')))
    o=bpy.context.object
    o.data.transform(Matrix.Rotation(radians(-90),4,'X'))
    o.data.transform(Matrix.Translation((0,0,73)))
    if g=='fixings':g='rear' if 'Rear' in n else 'display'
    place(o,n,col,g)
    if g in ('face','rear'):
        mod=o.modifiers.new('Edge highlights','BEVEL')
        mod.width=.28
        mod.segments=3
        mod.harden_normals=True
def box(n,x,y,z,w,d,h,col,g='board',angle=0,lit=False):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z))
    o=bpy.context.object
    o.scale=(w,d,h)
    o.rotation_euler[1]=angle
    return place(o,n,col,g,lit)
def label(n,x,y,z,size,color,g='display'):
    data=bpy.data.curves.new('text','FONT')
    data.body=n
    data.align_x='CENTER'
    data.align_y='CENTER'
    data.size=size
    data.font=font
    o=bpy.data.objects.new(n,data)
    o.rotation_euler[0]=radians(90)
    o.location=(x,y,z)
    return place(o,n,color,g,True)
font=bpy.data.fonts.load('C:/Windows/Fonts/arialbd.ttf')
for x,title,value,col in [(46,'CPU',38,'20D9FF'),(106,'GPU',62,'89F68F'),(166,'RAM',54,'FFAA55')]:
    for j in range(44):
        t=radians(-134+268*j/43)
        hi=j<value*.44
        box('Tick',x+12.5*sin(t),2.43,36.5+12.5*cos(t),.84,.06,2.6,col if hi else '364859','display',t,hi)
    label(str(value)+'%',x,2.41,36.7,7,'F1FFFF')
    label(title,x,2.41,29.35,3.8,col)
for z,c in [(11,'D45143'),(17,'297AC5'),(56,'D45143'),(62,'297AC5')]:
    box('Rail',117,35.94,z,155,.06,.46,c)
box('Center',117,35.96,36.5,162,.05,2.8,'AFB8BC')
# Breadboard socket pattern as a single mesh
v=[];f=[]
for j in range(63):
    for k in [4,5,7,8,9,10,11,14,15,16,17,18,20,21]:
        if k in (4,5,20,21) and (j%6==5 or j>=60):continue
        x=117+(j-31)*2.54
        z=36.5+(k-12.5)*2.54
        if k in (4,5,20,21):z+=(-1.4 if k<10 else 1.4)
        idx=len(v)
        v.extend([(x+a,35.89,z+b) for a,b in [(-.58,-.58),(.58,-.58),(.58,.58),(-.58,.58)]])
        f.append(tuple(range(idx,idx+4)))
mesh=bpy.data.meshes.new('Holes')
mesh.from_pydata(v,[],f)
place(bpy.data.objects.new('Breadboard sockets',mesh),'Breadboard sockets','3B434A','board')
for y in (13.9,59):
    for x in range(140,185,3):box('Header',x,59.82,73-y,1.45,.05,1.35,'0C0F12')
for i in range(9):
    box('Chip',144+i*4,51.3,25,2.7,1,1.4,'D0B470')
for i in range(7):
    box('Pin',26,26,23+i*4,3,6,2.3,'FFCA33')
for i in range(3):
    box('Cap',178+i*4,52,41,2.7,2,2.2,'D0B470')
text=label('UNO R4',175,51.05,48,4.8,'ECEEEE','board')
text.rotation_euler=(radians(90),0,radians(180))
def wire(coords,col,g,r):
    data=bpy.data.curves.new('Cable','CURVE')
    data.dimensions='3D'
    data.bevel_depth=r
    data.bevel_resolution=3
    s=data.splines.new('BEZIER')
    s.bezier_points.add(len(coords)-1)
    for pt,co in zip(s.bezier_points,coords):
        pt.co=co
        pt.handle_left_type=pt.handle_right_type='AUTO'
    place(bpy.data.objects.new('Lead',data),'Lead',col,g)
wire([(220,53,47.5),(230,53,47.5),(244,61,45),(251,73,42)],'1A222B','lead',2.2)
for x in (46,106,166):
    for j,col in enumerate(('15698C','E36140','20262D','E9B14B')):
        wire([(x+j*2,16,13),(x+j*2,24,16),(x+9+j*2,27,30),(x+8+j*2,36,30)],col,'wires',.65)
def light(pos,power,width):
    d=bpy.data.lights.new('Softbox','AREA')
    o=bpy.data.objects.new('Softbox',d)
    scene.collection.objects.link(o)
    d.energy=power;d.size=width
    o.location=pos
    o.rotation_euler=(Vector((106,60,34))-o.location).to_track_quat('-Z','Y').to_euler()
light((100,-125,325),1850000,200)
light((360,245,160),1550000,140)
light((-150,80,80),900000,160)
cd=bpy.data.cameras.new('CAD')
cam=bpy.data.objects.new('Camera',cd)
scene.collection.objects.link(cam)
cd.type='ORTHO'
cd.clip_end=2000
scene.camera=cam
def shot(name,direction,aim,w,h,ortho,deltas={},hide=()):
    for g,coll in groups.items():
        coll.hide_render=g in hide
        for o in coll.objects:o.location.y+=deltas.get(g,0)
    cam.location=Vector(aim)+Vector(direction)
    cam.rotation_euler=(Vector(aim)-cam.location).to_track_quat('-Z','Y').to_euler()
    cd.ortho_scale=ortho
    scene.render.resolution_x=w
    scene.render.resolution_y=h
    scene.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
    for g,coll in groups.items():
        for o in coll.objects:o.location.y-=deltas.get(g,0)
shot('Closed',(145,-375,134),(116,38,35),1600,780,282)
shot('Exploded',(185,-410,355),(114,155,35),1600,1470,380,{'display':96,'board':147,'rear':223,'lead':147},('wires',))
shot('Mounted R4',(136,340,135),(122,50,35),1500,700,267,{},('rear','face','display','wires'))
shot('Inside face',(-110,290,165),(106,18,36),1500,760,257,{},('rear','board','lead','wires'))
