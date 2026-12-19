import json, sys
from shapely.geometry import Polygon, MultiPolygon
from shapely import clip_by_rect, make_valid
from shapely.ops import unary_union
W,S,E,N = -1.16, 50.66, -0.44, 50.90
d = json.load(open(sys.argv[1]))
feats = d["features"] if "features" in d else [d]
parts=[]
def walk(g):
    if g["type"]=="GeometryCollection":
        for h in g["geometries"]: yield from walk(h)
    elif g["type"]=="MultiPolygon":
        yield from g["coordinates"]
    elif g["type"]=="Polygon":
        yield g["coordinates"]
for f in feats:
    g = f.get("geometry", f)
    polys = walk(g)
    for rings in polys:
        ext = rings[0]
        xs=[p[0] for p in ext]; ys=[p[1] for p in ext]
        if max(xs)<W or min(xs)>E or max(ys)<S or min(ys)>N: continue
        poly = Polygon(ext, rings[1:])
        c = clip_by_rect(poly, W,S,E,N)
        if not c.is_empty: parts.append(make_valid(c))
land = unary_union(parts).simplify(0.00012, preserve_topology=True)
geoms = list(land.geoms) if hasattr(land,"geoms") else [land]
out=[]
for p in geoms:
    if p.geom_type!="Polygon" or p.area<2e-7: continue
    out.append([[[round(x,4),round(y,4)] for x,y in r.coords] for r in [p.exterior,*[i for i in p.interiors if Polygon(i).area>1.5e-6]]])
s=json.dumps(out,separators=(",",":")); open("/tmp/land.json","w").write(s)
print(len(parts),"parts",len(out),"polys",len(s),"chars")
