import json, unicodedata, re
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
norm=lambda s: re.sub(r'[^a-z0-9 ]','',unicodedata.normalize('NFD',s.lower()).encode('ascii','ignore').decode()).strip()
loc=json.load(open('/tmp/geo/localidades-georef.json'))['localidades']
# nombres con acentos de departamentos/partidos, por provincia
depname={}
for l in loc:
    d=l.get('departamento') or {}; p=l['provincia']['nombre']
    if d.get('nombre'): depname[(norm(p),norm(d['nombre']))]=d['nombre']
fc=json.load(open('/tmp/geo/departamentos-argentina.json'))
TOL=0.004
lines=[];labels=[];miss=0;cab=set()
segs={}
def key(a,b): return (a,b) if a<b else (b,a)
for f in fc['features']:
    pr=f['properties']; g=shape(f['geometry'])
    if not g.is_valid: g=g.buffer(0)
    name=depname.get((norm(pr['provincia']),norm(pr['departamento'])))
    if not name:
        miss+=1; name=pr['departamento'].title()
    p=g.representative_point()
    area=g.area
    labels.append([name,round(p.y,3),round(p.x,3),round(area,4)])
    cab.add((norm(pr['provincia']),norm(pr.get('cabecera') or '')))
    gs=g.simplify(TOL,preserve_topology=True)
    polys=[gs] if gs.geom_type=='Polygon' else list(gs.geoms)
    for po in polys:
        for ring in [po.exterior,*po.interiors]:
            cs=[(round(x,3),round(y,3)) for x,y in ring.coords]
            for a,b in zip(cs,cs[1:]):
                if a!=b: segs[key(a,b)]=1
# armar polilíneas a partir de segmentos únicos (bordes compartidos una sola vez)
from collections import defaultdict
adj=defaultdict(list)
for a,b in segs: adj[a].append(b); adj[b].append(a)
used=set(); out=[]
def take(a,b): used.add(key(a,b))
for a,b in list(segs):
    if key(a,b) in used: continue
    take(a,b); line=[a,b]
    for end in (1,0):
        while True:
            cur=line[-1] if end else line[0]; prev=line[-2] if end else line[1]
            nx=[n for n in adj[cur] if key(cur,n) not in used]
            if len(adj[cur])!=2 or not nx: break
            n=nx[0]; take(cur,n)
            if end: line.append(n)
            else: line.insert(0,n)
    out.append([c for xy in line for c in (xy[1],xy[0])])
# localidades: [nombre, lat, lon, rango] rango 1 = cabecera de partido
L=[]
for l in loc:
    c=l['centroide']; k=(norm(l['provincia']['nombre']),norm(l['nombre']))
    L.append([l['nombre'],round(c['lat'],4),round(c['lon'],4),1 if k in cab else (3 if re.match(r'(?i)(barrio|country|club|parque industrial|complejo|loteo|villa .*ruta|paraje)',l['nombre']) else 2),(l.get('departamento') or {}).get('nombre','')])
json.dump({'fuente':'Partidos/departamentos: IGN (límites 2010). Localidades: INDEC vía Georef (datos.gob.ar).','lin':out,'lbl':labels,'loc':L},open('/home/claude/plan-de-vuelo/data/partidos.json','w'),ensure_ascii=False,separators=(',',':'))
print('sin acento:',miss,'lineas',len(out),'pts',sum(len(x) for x in out)//2,'loc',len(L),'cabeceras',sum(1 for x in L if x[3]==1))
