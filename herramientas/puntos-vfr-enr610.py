import numpy as np, json, math
from PIL import Image
from scipy import ndimage
from georef import toll
im=np.asarray(Image.open('amdt-1.png').convert('RGB')).astype(int);S=2
C=json.load(open('cand.json'))['tri']
def refine(x,y,r=10):
    X0,Y0=int((x-r)*S),int((y-r)*S); sub=im[Y0:Y0+2*r*S,X0:X0+2*r*S]
    m=sub.sum(axis=2)<200; lab,n=ndimage.label(m)
    if not n: return x,y
    best=None
    for k in range(1,n+1):
        cy,cx=ndimage.center_of_mass(lab==k); sz=(lab==k).sum()
        if sz<20: continue
        d=math.hypot(X0+cx-x*S,Y0+cy-y*S)
        if best is None or d<best[0]: best=(d,(X0+cx)/S,(Y0+cy)/S,sz)
    return (best[1],best[2]) if best else (x,y)
T=lambda k:tuple(C[k])
P=[('V1901','Paraná de las Palmas',T(0)),('V1902','Dique Luján',T(3)),('V1903','Benavídez',T(4)),
 ('V2001','Isla Martín García',refine(1089,263.5)),('V2101','Est. A. de Elía',refine(957.5,597.5)),('V2102','ATZ Matanza',T(6)),
 ('V2103','Santa Catalina',T(8)),('V2104','Est. Zeballos',T(11)),('V2105','Est. J. M. Gutiérrez',T(12)),('V2106','ATZ La Plata',refine(1221.7,745.8)),
 ('V2201','Brandsen',T(19)),('V2301','Uribelarrea',T(18)),('V2302','Cañuelas',T(17)),('V2401','Gral. Las Heras',T(15)),('V2402','Marcos Paz',T(9)),
 ('V2501','Villars',T(13)),('V2601','Capilla del Señor',T(2)),('V2701','FFCC Gral. Belgrano',T(7)),('V2801','Etcheverry',T(16)),
 ('V2901','ATZ Moreno',T(5)),('V3001','Virrey del Pino',refine(871,667.5)),('V3002','Au. Pte. Perón',T(10)),('V3101','Transener Ruta Nac. 3',T(14))]
DLAT=-0.52/60; DLON=-0.08/60/math.cos(math.radians(34.7))   # calibración con los VOR EZE y PTA
out=[]
for c,n,(x,y) in P:
    la,lo=toll(x,y); out.append({'c':c,'n':n,'lat':round(la+DLAT,4),'lon':round(lo+DLON,4)})
    print(c,n,round(x,1),round(y,1),out[-1]['lat'],out[-1]['lon'])
json.dump({'fuente':'AIP Argentina ENR 6.10 «Carta para vuelos VFR por debajo del TMA BAIRES», AMDT 01/2027 (vigente desde el 21-ene-2027). Posiciones leídas de la carta: aproximadas (±0,3 NM).','desde':'2027-01-21','pts':out},open('/home/claude/plan-de-vuelo/data/vfr.json','w'),ensure_ascii=False,indent=0)
