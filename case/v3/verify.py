from pathlib import Path
from collections import Counter,defaultdict
from struct import iter_unpack,unpack_from
from math import dist
import os,zipfile,xml.etree.ElementTree as ET
from OCP.STEPControl import STEPControl_Reader
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.IFSelect import IFSelect_RetDone
os.chdir(Path(__file__).resolve().parent)
for p in sorted(Path('.').glob('*.stl')):
    data=p.read_bytes()
    n=unpack_from('<I',data,80)[0]
    assert len(data)==84+50*n
    edges=Counter()
    graph=defaultdict(set)
    v=0
    for t in iter_unpack('<12fH',data[84:]):
        a,b,c=t[3:6],t[6:9],t[9:12]
        x,y,z=[b[i]-a[i] for i in range(3)]
        X,Y,Z=[c[i]-a[i] for i in range(3)]
        cross=(y*Z-z*Y,z*X-x*Z,x*Y-y*X)
        assert dist(cross,(0,0,0))>1e-10,(p,a,b,c)
        v+=sum(u*w for u,w in zip(cross,a))/6
        for e,f in ((a,b),(b,c),(c,a)):
            edges[(e,f)]+=1
            graph[e].add(f)
    assert v>0
    assert all(q==1 and edges[(b,a)]==1 for (a,b),q in edges.items())
    seen=set()
    todo=[next(iter(graph))]
    while todo:
        x=todo.pop()
        if x not in seen:
            seen.add(x)
            todo.extend(graph[x]-seen)
    assert len(seen)==len(graph)
    print(p,n,'triangles, one closed oriented mesh, mm bounds',[(round(min(d),3),round(max(d),3)) for d in zip(*seen)])
for file in Path('.').glob('*.step'):
    r=STEPControl_Reader()
    assert r.ReadFile(str(file))==IFSelect_RetDone
    r.TransferRoots()
    a=r.OneShape()
    assert BRepCheck_Analyzer(a).IsValid()
    it=TopExp_Explorer(a,TopAbs_SOLID)
    count=0
    while it.More():
        count+=1
        it.Next()
    print(file,count,'valid solids')
    assert count==(2 if 'only' in file.name else 36)
for f in Path('.').glob('P1S - *.3mf'):
    z=zipfile.ZipFile(f)
    assert z.testzip()==None
    root=ET.fromstring(z.read('Metadata/slice_info.config'))
    assert len(root.findall('plate'))==1
    m={i.get('key'):i.get('value') for i in root.findall('plate/metadata')}
    assert m['outside']==m['support_used']=='false'
    items=root.findall('plate/object')
    assert all(i.get('skipped')=='false' for i in items)
    print(f,[i.get('name') for i in items],m['weight'],'g',m['prediction'],'s, support off')
    print(z.read('Metadata/plate_1.gcode')[:350].decode())
