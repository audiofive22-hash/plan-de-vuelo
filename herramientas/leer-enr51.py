import pymupdf as f, re, json, sys
d=f.open(sys.argv[1])
rows=[]  # (orden, col, texto)
order=0
for pn,p in enumerate(d):
    ws=p.get_text('words')
    hdr=[w for w in ws if w[4]=='Observaciones']
    if not hdr: continue
    y0=hdr[0][1]+70
    foot=min([w[1] for w in ws if w[4]=='DEPARTAMENTO']+[p.rect.height-30])
    ws=[w for w in ws if y0<w[1]<foot-2]
    lines={}
    for w in ws:
        col=0 if w[0]<280 else (1 if w[0]<360 else 2)
        key=(round(w[1]/3),col); lines.setdefault(key,[]).append(w)
    for (yk,col),L in sorted(lines.items()):
        L.sort(key=lambda w:w[0]); rows.append((pn,yk,col,' '.join(w[4] for w in L),L[0][0]))
zones=[];cur=None
for pn,yk,col,t,x in rows:
    m=re.match(r'^(SAP|SAR|SAD)\s+(\d+[A-Z]?)\s*(.*)$',t) if col==0 and x<60 else None
    if m:
        cur={'id':m.group(1)+' '+m.group(2),'tipo':m.group(1),'nombre':m.group(3).strip(),'c0':[],'c1':[],'c2':[]};zones.append(cur);continue
    if cur: cur['c%d'%col].append(t)
C=r'(\d{4,6}(?:\.\d+)?)\s*([SN])\s*[-–]?\s*(\d{5,7}(?:\.\d+)?)\s*([WE])'
def dms(v,h):
    ip,_,fr=v.partition('.')
    if h in 'SN': dd,mm,ss=ip[0:2],ip[2:4],ip[4:6]
    else: dd,mm,ss=ip[0:3],ip[3:5],ip[5:7]
    x=int(dd)+int(mm)/60+(float(ss+('.'+fr if fr else '')) if ss else 0)/3600
    return -x if h in 'SW' else x
out=[]
for z in zones:
    t=' '.join(z['c0'])
    # cortar la parte en inglés
    es=re.split(r'\b(From|Circle|Following|Area|The area|Zone|Starting|Closed|Arc of|Polygon)\b',t)[0]
    if z['nombre']=='' and z['c0']: pass
    mm=re.match(r'^([A-ZÁÉÍÓÚÑ0-9().,\-– ]+?)\s+(?=Desde|Círculo|Circunferencia|Arco|Polígono|Limitada|➔)',es)
    if mm: z['nombre']=(z['nombre']+' '+mm.group(1)).strip(); es=es[mm.end():]
    rem=' '.join(z['c2']); rem_es=re.split(r'\b(Overflight|Densely|Military|Thermoelectric|Uranium|High|Activity|Flight|It may|May be|Upper|SAR Upper|Permanent|Prohibited)\b',rem)[0].strip()
    lim=[x for x in z['c1'] if not re.fullmatch(r'\d|/.*|[A-Z ]*AREAS?',x.strip())][:3]
    circ=None
    if re.match(r'\W*([Cc]írculo|Circunferencia|Arco de|Desde Estación Campana)',es):
        rr=re.search(r'(\d+[.,]?\d*)\s*(metros|M|m|NM|km|KM)\b',es); cc=re.search(C,es)
        if rr and cc: circ=(rr,cc)
    pts=[[round(dms(a,b),5),round(dms(c,e),5)] for a,b,c,e in re.findall(C,es)]
    g={}
    if circ:
        rr,cc=circ; r=float(rr.group(1).replace(',','.')); u=rr.group(2)
        rm=r*1852 if u=='NM' else (r*1000 if u.lower()=='km' else r)
        g={'circ':[round(dms(cc.group(1),cc.group(2)),5),round(dms(cc.group(3),cc.group(4)),5)],'r':round(rm)}
    else:
        seen=[]
        for p in pts:
            if p in seen: break
            seen.append(p)
        pts=seen
        g={'pg':pts}
    complejo=bool(re.search(r'[Aa]rco|costa|siguiendo|límite|limite|frontera|Ruta|Avenida|vías|Arroyo',es))
    out.append({'id':z['id'],'tipo':z['tipo'],'nombre':z['nombre'],'lim':lim,'obs':rem_es,'es':es.strip(),**g,'aprox':complejo})
json.dump(out,open(sys.argv[2],'w'),ensure_ascii=False,indent=1)
for o in out: print(o['id'],'|',o['nombre'][:35],'|',o['lim'],'|','circ' if 'circ' in o else len(o.get('pg',[])),'APROX' if o['aprox'] else '')

# ---- salida compacta para la app: data/zonas.json ----
# Uso: python3 herramientas/leer-enr51.py ENR-5.1.pdf /tmp/zonas-crudo.json data/zonas.json "AMDT AIRAC 1/2026, vigente desde el 11-jun-2026"
if len(sys.argv) > 3:
    Z = []
    for o in out:
        lim = [x for x in o['lim'] if not x.startswith('Límite')]
        z = {'id': o['id'], 't': o['tipo'][2], 'n': o['nombre'], 'sup': lim[0] if lim else '', 'inf': ' / '.join(lim[1:]),
             'obs': o['obs'][:600]}
        if 'circ' in o:
            z['c'] = o['circ']; z['r'] = o['r']
        elif len(o.get('pg', [])) >= 3:
            z['pg'] = o['pg']
        else:
            z['sin'] = True  # sin geometría dibujable: solo se lista
        if o['aprox']:
            z['aprox'] = re.sub(r'\s+', ' ', o['es'])[:700]
        Z.append(z)
    json.dump({'fuente': 'AIP Argentina ENR 5.1 «Zonas prohibidas, restringidas y peligrosas», ' + sys.argv[4], 'z': Z},
              open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(len(Z), 'zonas ->', sys.argv[3])
