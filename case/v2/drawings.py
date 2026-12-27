from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pathlib import Path
import os,ezdxf
os.chdir(Path(__file__).resolve().parent)
for face,n in [('Arial','arial'),('Bold','arialbd')]:
    pdfmetrics.registerFont(TTFont(face,'C:/Windows/Fonts/'+n+'.ttf'))
pdf=canvas.Canvas('Fit and assembly.pdf',pagesize=(792,612))
pdf.setTitle('PC Display V2   /   Fit templates and assembly')
ink='#172B40'; teal='#007772'; gray='#4B6175'; fog='#E9F2F6'; blue='#265B9A'; copper='#AB521F'
def txt(x,y,t,size=9,c=ink,w=False,align='left'):
    pdf.setFillColor(HexColor(c))
    pdf.setFont('Bold' if w else 'Arial',size/mm)
    {'left':pdf.drawString,'center':pdf.drawCentredString,'right':pdf.drawRightString}[align](x,y,t)
def line(x,y,X,Y,c=gray,l=.23):
    pdf.setStrokeColor(HexColor(c));pdf.setLineWidth(l);pdf.line(x,y,X,Y)
def rect(x,y,w,h,c=ink,f=None,r=0,l=.28):
    pdf.setStrokeColor(HexColor(c));pdf.setLineWidth(l)
    if f:pdf.setFillColor(HexColor(f))
    pdf.roundRect(x,y,w,h,r,stroke=1,fill=int(bool(f)))
def circle(x,y,r,c=ink,l=.28):
    pdf.setLineWidth(l);pdf.setStrokeColor(HexColor(c));pdf.circle(x,y,r)
def dim(x,X,y,t):
    line(x,y,X,y,teal)
    for z in (x,X):line(z,y-1.5,z,y+1.5,teal)
    txt((x+X)/2,y+1.4,t,8.5,teal,True,'center')
def vdim(x,y,Y,t):
    pdf.saveState();pdf.translate(x,y);pdf.rotate(90);dim(0,Y-y,0,t);pdf.restoreState()
def page(n,title,right):
    pdf.scale(mm,mm)
    txt(14,200,'PC DISPLAY    /    ENCLOSURE  02                                        MECHANICAL     •     '+str(n)+'  /  3',9,teal,True)
    txt(14,188,title,19,ink,True)
    txt(265,189,right,9,gray,True,'right')
    line(14,182,265,182)
    line(14,17,265,17)
    if n!=3:
        txt(14,10,'US LETTER    /    LANDSCAPE      •      Print at 100% or Actual Size. Disable Fit to Page.',8.3,gray)
        dim(215,265,10,'Check 50 mm')
    else:txt(14,10,'Illustrations show the nominal hardware. Housing and fit test are separate print jobs.',8.5,gray)
def lines(x,y,arr,dy=5.2,size=9):
    for i,t in enumerate(arr):txt(x,y-i*dy,t,size,gray)
def label(x,y,s):txt(x,y,s,9,teal,True)
def img(f,x,y,w,h):pdf.drawImage(f+'.png',x,y,w,h,preserveAspectRatio=True,mask='auto')
page(1,'Front and side elevations','01    /    FULL SIZE     •     MILLIMETRES')
x=33.5;y=94
rect(x,y,212,73,r=7,l=.5)
for u in (46,106,166):
    circle(x+u,y+36.5,15.9,ink,.48)
    circle(x+u,y+36.5,17.15,gray,.19)
    line(x+u-3,y+36.5,x+u+3,y+36.5)
    line(x+u,y+33.5,x+u,y+39.5)
    txt(x+u,y+26,'Ø31.8',8,gray,False,'center')
dim(x,x+212,173,'212')
vdim(27,94,167,'73')
for a,b in ((0,46),(46,106),(106,166),(166,212)):dim(x+a,x+b,88,str(b-a))
label(14,77,'SIDE SECTION    /    DEPTH')
rect(14,25,82,48.9,gray,fog)
# plan section below and true side view on next sheet
rect(14,25,82,48.9,gray,'#FFFFFF')
for a,b,t,c in [(0,2.4,'',ink),(4.6,1.6,'',blue),(36,10,'',gray),(46,3.175,'',copper),(49.175,1.6,'',teal),(79.4,2.6,'',ink)]:
    rect(14+a,25,b,48.9,c,c)
rect(14+2.5,31.65,2.1,35.6,blue,'#BDDCFF')
rect(14+50.775,42,10,13,teal,'#B8E7DB')
dim(14,96,20,'82')
dim(20.2,50,57,'29.8')
txt(35,46,'WIRES',8,gray,True,'center')
txt(83,46,'R4',8,teal,True,'center')
label(110,74,'STACK    /    FROM THE SCREEN FACE TOWARD THE BACK')
lines(110,66,['The screens sit parallel to the breadboard holes. The Uno faces the rear.',
'The orange strip is the existing 1/8-inch plastic plate (3.175 mm).',
'The section at left shows full-size depth with the height cropped.',
'The nominal 29.8 mm wiring gap includes the screen headers and plugs.',
'Allow 18.6 mm behind the modeled Uno headers for jumper plugs and bends.'])
label(110,36,'UNDER THE DESK')
lines(110,29,['Allow 212 × 73 × 82 mm upright, plus cable and service clearance. At the 8°',
'angle shown in the assembly, allow about 212 × 84 × 92 mm. Mount separately.'])
pdf.showPage()
page(2,'Check the attached board','02    /    FULL SIZE     •     MILLIMETRES')
x=24;y=109
label(x,174,'FRONT VIEW    /    HOLES TOWARD YOU     •     DASHED OUTLINE SHOWS THE R4 BEHIND')
rect(x,y,172,58,ink,fog,l=.45)
rect(x+1,y+1.5,170,55,blue,'#FFFFFF')
for yy in (y+5,y+53):line(x+2,yy,x+170,yy,blue)
pdf.setDash(2,1.2)
rect(x+102.42,y+2.33,68.58,53.34,teal,r=2,l=.46)
pdf.setDash()
rect(x+172,y+35,16,11,teal,'#DBF4ED')
txt(x+180,y+39,'USB',8,teal,True,'center')
txt(x+136.71,y+29,'UNO R4 MINIMA',10,teal,True,'center')
txt(x+136.71,y+23,'68.58 × 53.34',9,teal,False,'center')
txt(x+52,y+29,'830 POINTS',10,blue,True,'center')
txt(x+52,y+23,'170 × 55 reference',9,blue,False,'center')
dim(x,x+172,103,'172 clear')
vdim(18,y,y+58,'58')
lines(218,163,['Align the USB end','to the right. Include','plastic tabs. Check','both dimensions.','','The HW-131 sits','beyond the left','end of the board.'],5.5)
rect(24,23,82,73,ink,l=.45)
line(60,23,60,96)
rect(60,35,29,49,teal,'#E0F4EF')
txt(74.5,61,'USB-C',9,teal,True,'center')
txt(74.5,55,'29 × 49',9,teal,False,'center')
txt(42,59,'FRONT',8,gray,True,'center')
vdim(18,23,96,'73')
dim(24,60,28,'36')
dim(60,106,28,'46')
label(118,92,'RIGHT END    /    CABLE EXIT')
lines(118,84,['Compare the plug with the green opening at left. The screen face is',
'at the left edge of this side view. The cable exits 36–65 mm behind it.',
'The HW-131 has a separate 25 × 51.4 mm cutout on the opposite end.'])
label(118,61,'BEFORE PRINTING THE HOUSING')
lines(118,53,['Check where the Uno is attached. Four rear pads sit behind the blank',
'part of the plate, 46–58 and 101–113 mm from the left end of the case.',
'The pads must clear the Uno, solder joints and wires. Use thin insulating',
'foam on the blank plate if the assembly shifts. Leave plastic tabs intact.',
'If the stack exceeds 13.5 mm before the Uno, the case needs adjustment.'])
pdf.showPage()
page(3,'Fit and assembly sequence','03    /    PRINT GUIDE     •     ILLUSTRATIONS NOT TO SCALE')
img('Exploded',12,69,119,109)
img('Mounted R4',15,22,116,50)
label(14,70,'REAR VIEW    /    USB APPEARS ON THE LEFT FROM BEHIND')
def block(y,title,arr):
    label(136,y,title)
    lines(136,y-6,arr,4.7,8.65)
block(173,'01    TEST ONE SCREEN FIRST',[
'Print 00 flat, as exported. Check the Ø36.3 seat and Ø31.8 window',
'with one unplugged screen. The nominal glass is Ø35.6. The PCB',
'must sit flat. Keep the flex tail clear. Stop if the glass needs force.'])
block(146,'02    PRINT THE TWO HALVES',[
'Use 01 and 02 at 100%. Both exterior faces are already down.',
'P1S check used PLA, a 0.4 mm nozzle, 0.20 mm layers, three walls,',
'12% infill and no supports. Clear any strings from the holes.'])
block(119,'03    SECURE THE THREE DISPLAYS',[
'With power disconnected, seat each display from the inside. Use',
'six M2.5 × 6 mm screws suitable for plastic with Ø11 × 1 mm nylon',
'washers. Dry-fit first. Each washer should overlap only a clear PCB',
'edge. Leave the glass and flex cable free of clamping pressure.'])
block(87,'04    LOWER IN THE ATTACHED STACK',[
'Keep the breadboard, spacer and R4 together. Face the holes toward',
'the screens. Route wires through the gaps between the supports.',
'Check USB on the right, supply on the left and clearance at all pads.',
'Keep the rear vents clear. Do not enclose a supply that runs hot.'])
block(55,'05    CLOSE FROM THE REAR',[
'Seat both halves by hand. Never pull a gap shut with screws.',
'Use four M3 × 50 mm screws for plastic with heads up to Ø6.5 × 2.5.',
'Test the 2.6 mm pilots and hand-tighten lightly. To reopen, unplug',
'power, remove the four screws and lift the rear shell straight off.'])
pdf.showPage();pdf.save()
doc=ezdxf.new('R2010')
doc.units=4
m=doc.modelspace()
for lay,c in [('OUTLINE',7),('OPENING',4),('REFERENCE',8),('TEXT',3)]:doc.layers.add(lay,color=c)
def rect2(x,y,w,h,lay='OUTLINE'):
    m.add_lwpolyline([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],close=True,dxfattribs={'layer':lay})
def note(x,y,t):m.add_text(t,dxfattribs={'height':2.8,'layer':'TEXT'}).set_placement((x,y))
for x,y,a,b in [(7,7,180,270),(205,7,270,360),(205,66,0,90),(7,66,90,180)]:
    m.add_arc((x,y),7,a,b,dxfattribs={'layer':'OUTLINE'})
for p,q in [((7,0),(205,0)),((212,7),(212,66)),((205,73),(7,73)),((0,66),(0,7))]:m.add_line(p,q,dxfattribs={'layer':'OUTLINE'})
for x in (46,106,166):
    for r,lay in [(15.9,'OPENING'),(17.15,'REFERENCE'),(18.15,'REFERENCE')]:m.add_circle((x,36.5),r,dxfattribs={'layer':lay})
    for u in (x-22.6,x+22.6):m.add_circle((u,36.5),1.05,dxfattribs={'layer':'REFERENCE'})
note(0,79,'FRONT   212 x 73 mm     3x DIA 31.8     60 mm pitch')
rect2(231,0,82,73)
rect2(267,12,29,49,'OPENING')
note(231,79,'RIGHT   USB-C   29 x 49')
rect2(0,-90,172,58)
rect2(1,-88.5,170,55,'REFERENCE')
rect2(102.42,-87.67,68.58,53.34,'REFERENCE')
note(0,-26,'BOARD CLEARANCE   172 x 58     R4 on rear at right')
doc.saveas('Front and side.dxf')
