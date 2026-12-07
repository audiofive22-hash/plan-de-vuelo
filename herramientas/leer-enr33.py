import re,json
L=open('/tmp/enr33.txt').read().split('\n')
CO=re.compile(r'(\d{2})(\d{2})(\d{2})S\s*[-–]\s*(\d{3})(\d{2})(\d{2})W')
codes=[];corr=[]
for i,l in enumerate(L):
    for m in re.finditer(r'\bV(\d{4})\b',l):
        col=m.start();name=[];ll=None
        for j in range(i+1,min(i+9,len(L))):
            seg=L[j][max(0,col-2):col+24]
            c=CO.search(L[j])
            if c and abs(c.start()-col)<12:
                g=list(map(int,c.groups()));ll=(-(g[0]+g[1]/60+g[2]/3600),-(g[3]+g[4]/60+g[5]/3600));break
            if re.search(r'\bV\d{4}\b',seg): break
            t=seg.strip()
            if t and re.fullmatch(r"[A-ZÁÉÍÓÚÑÜ0-9 .\-/()'’,]+",t) and not re.search(r'\d+\s*NM|\d+°',t): name.append(t)
        if ll: codes.append((i,'V'+m.group(1),' '.join(name).strip(),ll))
    m=re.search(r'VISUAL\s+V\s*(\d{1,2})\b',l[:30])
    if m: corr.append((i,'V'+m.group(1)))
pts={};blocks={}
for i,c,n,ll in codes:
    if c not in pts or (n and not pts[c]['n']): pts[c]={'c':c,'n':n,'lat':round(ll[0],5),'lon':round(ll[1],5)}
    near=min(corr,key=lambda x:abs(x[0]-i)) if corr else None
    if near and abs(near[0]-i)<16: blocks.setdefault(near[1],[]).append(c)
lines=[]
for k,seq in blocks.items():
    s=[];[s.append(x) for x in seq if not s or s[-1]!=x]
    lines.append({'d':k,'p':s})
json.dump({'pts':list(pts.values()),'cor':lines},open('/tmp/enr33.json','w'),ensure_ascii=False,indent=0)
for p in pts.values(): print(p['c'],p['n'])
for l in sorted(lines,key=lambda x:int(x['d'][1:])): print(l['d'],l['p'])
