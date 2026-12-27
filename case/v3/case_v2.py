"""Run with Python + cadquery-ocp 7.9. Coordinates in mm: X right, Y down, Z rear."""
from pathlib import Path
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox as Box, BRepPrimAPI_MakeCylinder as Cylinder, BRepPrimAPI_MakeCone as Cone
from OCP.gp import gp_Pnt as P, gp_Dir as Dir, gp_Ax2, gp_Ax1, gp_Trsf, gp_Vec
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut,BRepAlgoAPI_Fuse,BRepAlgoAPI_Common
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRep import BRep_Tool
from OCP.TopoDS import TopoDS
from OCP.TopAbs import TopAbs_EDGE,TopAbs_VERTEX,TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.StlAPI import StlAPI_Writer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.XCAFDoc import XCAFDoc_DocumentTool,XCAFDoc_ColorGen
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString as S
from OCP.TDataStd import TDataStd_Name
from OCP.Quantity import Quantity_Color,Quantity_TOC_sRGB
from OCP.TopLoc import TopLoc_Location
from OCP.IFSelect import IFSelect_RetDone
import json,math,os
root=Path(__file__).resolve().parent
os.chdir(root)
tmp=Path('preview_parts')
tmp.mkdir(exist_ok=True)
W,H,D=212,73,82
seam,wall=36,2.6
cy=H/2
centers=(46,106,166)
spacer=25.4/8
glass_d=35.6
aperture=31.8
recess=38.8
screws=[(x,y) for x in (6,206) for y in (5.2,67.8)]
def box(x,y,z,X,Y,Z):
    assert X>x and Y>y and Z>z
    return Box(P(x,y,z),X-x,Y-y,Z-z).Shape()
def axis(x,y,z):return gp_Ax2(P(x,y,z),Dir(0,0,1))
def cyl(x,y,z,Z,r):return Cylinder(axis(x,y,z),r,Z-z).Shape()
def loop(a,kind):
    exp=TopExp_Explorer(a,kind)
    while exp.More():
        yield exp.Current()
        exp.Next()
def rounded(x,y,z,X,Y,Z,r):
    a=box(x,y,z,X,Y,Z)
    f=BRepFilletAPI_MakeFillet(a)
    for edge in loop(a,TopAbs_EDGE):
        v=[BRep_Tool.Pnt_s(TopoDS.Vertex_s(i)).Z() for i in loop(edge,TopAbs_VERTEX)]
        if abs(v[1]-v[0])>.01:f.Add(r,TopoDS.Edge_s(edge))
    return f.Shape()
def cut(a,b):return BRepAlgoAPI_Cut(a,b).Shape()
def add(a,b):return BRepAlgoAPI_Fuse(a,b).Shape()
def common(a,b):return BRepAlgoAPI_Common(a,b).Shape()
def vol(a):
    pr=GProp_GProps()
    BRepGProp.VolumeProperties_s(a,pr)
    return pr.Mass()
def rigid(a,angle=0,shift=(0,0,0)):
    t=gp_Trsf()
    t.SetRotation(gp_Ax1(P(0,0,0),Dir(1,0,0)),math.radians(angle))
    t.SetTranslationPart(gp_Vec(*shift))
    return BRepBuilderAPI_Transform(a,t,True).Shape()
def stl(a,path):
    BRepMesh_IncrementalMesh(a,.012,False,.12,False)
    w=StlAPI_Writer()
    w.ASCIIMode=False
    assert w.Write(a,str(path))
def solid(a):
    pieces=list(loop(a,TopAbs_SOLID))
    assert len(pieces)==1,len(pieces)
    a=pieces[0]
    assert BRepCheck_Analyzer(a).IsValid()
    return a
def screen(a,x):
    # Restrict contact to perimeter. Two notches keep either flex-tail orientation clear.
    a=add(a,rounded(x-20.4,cy-20.4,2,x+20.4,cy+20.4,4.6,6))
    for s in (-1,1):
        u=x+s*22.6
        a=add(a,cyl(u,cy,2,6.2,3.2))
        a=cut(a,cyl(u,cy,1.6,8,1.05))
    a=cut(a,cyl(x,cy,-1,6,aperture/2))
    a=cut(a,Cone(axis(x,cy,-.1),17.25,15.9,1.35).Shape())
    a=cut(a,cyl(x,cy,2.4,7,recess/2))
    a=cut(a,box(x-10.4,cy-22,2.4,x+10.4,cy+22,7))
    return a
front=cut(rounded(0,0,0,W,H,seam,7),rounded(wall,wall,2.4,W-wall,H-wall,38,4.4))
back=cut(rounded(0,0,seam,W,H,D,7),rounded(wall,wall,35,W-wall,H-wall,D-wall,4.4))
for x in centers:front=screen(front,x)
for x,y in screws:
    front=add(front,cyl(x,y,2,36,4.6))
    front=add(front,cyl(x,y,35.9,37.4,2.8))
    front=cut(front,cyl(x,y,23.4,38,1.3))
    back=add(back,cyl(x,y,36,80,4.6))
    back=cut(back,cyl(x,y,35,83,1.75))
    back=cut(back,cyl(x,y,35,37.8,3.15))
    back=cut(back,cyl(x,y,79.4,83,3.45))
# The USB-C opening runs to the joint so the cover can slide over the cable.
back=cut(back,box(208,12,35,213,61,65))
# Locate the assembly by the breadboard perimeter. Leave channels between supports.
for x in (60,120,180):
    for y,Y in ((2,7.5),(65.5,71)):
        back=add(back,box(x,y,36,x+12,Y,80))
    for y,Y in ((2,10.1),(62.9,71)):
        front=add(front,box(x,y,2,x+12,Y,36))
for x in (46,101):
    for y in (14,51):back=add(back,box(x,y,49.5,x+12,y+8,80))
for x,X in ((27,31),(203,207)):
    for y in (12,55):back=add(back,box(x,y,36,X,y+6,80))
for x in range(17,196,9):
    for y in (26,40):
        back=cut(back,rounded(x,y,78,x+3.6,y+9,83,1.75))
front=solid(front)
back=solid(back)
coupon=solid(rigid(common(front,box(78,11,-1,134,62,8)),shift=(-78,-11,0)))
print('Case solids valid')
stl(front,'01 Face.stl')
stl(rigid(back,180,(0,H,D)),'02 Rear.stl')
stl(coupon,'00 Test one screen.stl')
parts=[]
def ref(name,shape,color,group):
    parts.append((name,shape,color,group))
ref('Front bezel',front,'27333F','face')
ref('Rear cover',back,'425365','rear')
ref('830 point board',box(32,9,36,202,64,46),'E8E6DB','board')
ref('One eighth inch plate',box(32,9,46,202,64,46+spacer),'A6B9BE','board')
rz=46+spacer
ref('UNO R4 Minima',rounded(133.42,9.83,rz,202,63.17,rz+1.6,2),'008D88','board')
for n,y in enumerate([12.6,57.7]):
    ref('R4 header '+str(n),box(139,y,rz+1.6,185,y+2.8,rz+10.6),'222831','board')
ref('USB C',box(193,21,rz+1.6,203,30,rz+5.2),'B3BECE','board')
ref('Right USB plug',box(203,19.5,49.5,221,31.5,56.5),'1D2630','lead')
ref('Microcontroller',box(157,29,rz+1.6,170,42,rz+3),'26323D','board')
ref('DC barrel',box(188,46,rz+1.6,202.8,55,rz+12.6),'131E2B','board')
for i,x in enumerate(centers):
    tag=str(i+1)
    ref('Glass '+tag,cyl(x,cy,2.4,4.6,glass_d/2),'08161F','display')
    panel=add(cyl(x,cy,4.6,6.2,19),box(x-11,cy+14,4.6,x+11,cy+26.5,6.2))
    ref('GC9A01 board '+tag,panel,'114B7A','display')
    ref('7 pin socket '+tag,box(x-9,cy+22,6.2,x+9,cy+24.6,16.5),'16212D','display')
    for s in (-1,1):
        u=x+s*22.6
        washer=cut(cyl(u,cy,6.2,7.2,5.5),cyl(u,cy,6,8,1.4))
        ref('Nylon washer '+tag+str(s),washer,'B4C1CC','fixings')
        assert vol(common(rigid(washer,shift=(0,0,-.05)),panel))>.2
        ref('Retainer screw '+tag+str(s),cyl(u,cy,7.2,8.8,2.3),'475468','fixings')
for i,(x,y) in enumerate(screws):ref('Rear screw head '+str(i),cyl(x,y,79.4,81.9,3),'242B30','fixings')
for x in centers:
    # Pass the same maximum backlight envelope through all three pockets.
    assert vol(common(front,cyl(x,cy,2.4,4.6,19.10)))<.0001
    # Sample the sightline and check that a wall still masks the outside edge.
    assert vol(common(front,cyl(x,cy,0,2.4,aperture/2)))<.0001
    assert vol(common(front,cyl(x,cy,0,2.4,16.2)))>0
assert vol(common(front,box(0,11,5,2.6,62,33)))>3700
# The rear cover pulls straight back along the direction of the USB slot.
for delta in (1,5,12,20,36,50):
    translated=rigid(back,shift=(0,0,delta))
    for name,a,color,group in parts:
        if group in ('rear','fixings'):
            continue
        assert vol(common(translated,a))<.0001,(delta,name)
print('Checking solid intersections')
for i,(name,a,col,group) in enumerate(parts):
    for name2,b,_,group2 in parts[:i]:
        if group not in ('face','rear') and group2 not in ('face','rear') and group==group2:continue
        overlap=vol(common(a,b))
        assert overlap<.0001,(name,name2,overlap)
    stl(a,tmp/f'{i}.stl')
(tmp/'parts.json').write_text(json.dumps([(a,c,g) for a,b,c,g in parts]))
def step(file,items,tilt):
    doc=TDocStd_Document(S('BinXCAF'))
    tool=XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    colors=XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    parent=tool.NewShape()
    TDataStd_Name.Set_s(parent,S('PC Display V3'))
    for name,a,hexval,group in items:
        # Application orientation +Y rear and +Z up. The rear normal tips upward.
        shape=rigid(a,-90+tilt,(0,0,H))
        label=tool.AddShape(shape,False)
        TDataStd_Name.Set_s(label,S(name))
        colors.SetColor(label,Quantity_Color(*(int(hexval[j:j+2],16)/255 for j in (0,2,4)),Quantity_TOC_sRGB),XCAFDoc_ColorGen)
        inst=tool.AddComponent(parent,label,TopLoc_Location())
        TDataStd_Name.Set_s(inst,S(name))
    tool.UpdateAssemblies()
    writer=STEPCAFControl_Writer()
    writer.SetNameMode(True)
    writer.SetColorMode(True)
    assert writer.Transfer(doc)
    assert writer.Write(file)==IFSelect_RetDone
step('Case only.step',parts[:2],0)
step('Assembly.step',parts,8)
print('STEP exported. No case interference in nominal layout.')



