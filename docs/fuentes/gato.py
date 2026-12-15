import sys
from fontTools.svgLib import SVGPath
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
base=sys.argv[1]
fs=[f"{base}/active/sprite-{i}-symbolic.svg" for i in range(5)]+[f"{base}/idle/sprite-0-symbolic.svg"]
recs=[];ys=[]
for f in fs:
    r=RecordingPen(); SVGPath(f).draw(r); b=BoundsPen(None); r.replay(b); print(f[-30:],b.bounds); recs.append(r); ys+=[b.bounds[1],b.bounds[3]]
k=1000/388; top,bot=min(ys),max(ys); alto=round((bot-top)*k); print('alto',alto)
n=['.notdef','space']+[f'gato{i}' for i in range(6)]
cs={}
for g in n[:2]:
    cs[g]=T2CharStringPen(1000,None).getCharString()
for i,r in enumerate(recs):
    p=T2CharStringPen(1000,None); r.replay(TransformPen(p,(k,0,0,-k,0,bot*k))); cs[f'gato{i}']=p.getCharString()
fb=FontBuilder(1000,isTTF=False); fb.setupGlyphOrder(n)
fb.setupCharacterMap({32:'space',**{0xE900+i:f'gato{i}' for i in range(6)}})
fb.setupCFF('GatoCPU',{'FullName':'Gato CPU'},cs,{})
fb.setupHorizontalMetrics({g:(1000,0) for g in n}); fb.setupHorizontalHeader(ascent=alto,descent=0)
fb.setupNameTable({'familyName':'Gato CPU','styleName':'Regular'}); fb.setupOS2(sTypoAscender=alto,sTypoDescender=0,usWinAscent=alto,usWinDescent=0); fb.setupPost(); fb.save('GatoCPU.otf')
