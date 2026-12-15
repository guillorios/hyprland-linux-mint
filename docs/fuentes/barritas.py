import sys
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
K=6/7
o=subset.Options(layout_features=[],hinting=False,notdef_outline=True,name_IDs=[1,2,4,6])
f=TTFont(sys.argv[1]); s=subset.Subsetter(o); s.populate(unicodes=[32,*range(0x2581,0x2589)]); s.subset(f)
gs=f.getGlyphSet(); nuevos={}
for g in f.getGlyphOrder():
    p=TTGlyphPen(None); q=f['glyf'][g]; w=f['hmtx'][g][0]
    if g!='.notdef' and q.numberOfContours:
        k=K*w/(q.xMax-q.xMin); gs[g].draw(TransformPen(p,(k,0,0,1,-q.xMin*k,0)))   # barrita de 6/7 y hueco de 1/7
    nuevos[g]=p.glyph()
for g,x in nuevos.items():
    f['glyf'][g]=x; x.recalcBounds(f['glyf']); f['hmtx'][g]=(f['hmtx'][g][0],getattr(x,'xMin',0))
n=f['name']; n.names=[]
for i,v in ((1,'Barritas'),(2,'Bold'),(4,'Barritas Bold'),(6,'Barritas-Bold')): n.setName(v,i,3,1,0x409)
f.save(sys.argv[2])
