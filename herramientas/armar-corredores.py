# Arma data/vfr.json: puntos significativos VFR, corredores visuales (con su ancho real) y sectores VFR.
# Fuente: AIP Argentina ENR 3.3 «Corredores VFR», enmienda AIRAC 01/2027 (vigente desde el 21-ene-2027).
# Los textos de límites y observaciones se transcriben de las tablas de ENR 3.3.
import json, math, os
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

AQUI = os.path.dirname(os.path.abspath(__file__))
SAL = os.path.join(AQUI, '..', 'data', 'vfr.json')
prev = json.load(open(SAL, encoding='utf-8'))

def dms(s):
    # '310018S' o '0643158W'
    s = s.strip()
    if s[-1] in 'SN':
        v = int(s[0:2]) + int(s[2:4]) / 60 + int(s[4:6]) / 3600
    else:
        v = int(s[0:3]) + int(s[3:5]) / 60 + int(s[5:7]) / 3600
    return round(-v if s[-1] in 'SW' else v, 5)

PTS = {p['c']: p for p in prev['pts']}
NUEVOS = """V0101 AD La Cumbre 310018S 0643158W
V0102 AD Cosquín / Santa María 311709S 0642720W
V0201 Ascochinga 305733S 0641626W
V0301 AD Jesús María 305915S 0640439W
V0401 Río Primero 311945S 0633735W
V0501 Monte Cristo 312031S 0635650W
V0701 AD Coronel Olmedo 312916S 0640831W
V0801 Río Segundo 313920S 0635445W
V0802 Toledo 313330S 0640030W
V0901 AD Alta Gracia 313904S 0642338W
V1001 Carlos Paz 312527S 0642952W
V1201 San Ambrosio 331404S 0640940W
V1202 La Gilda 331227S 0641602W
V1301 Sur de La Gilda 331532S 0641514W
V1302 ATZ CUA 331026S 0641842W
V1401 Límite sur ATZ CUA 331113S 0642042W
V1402 Autódromo Río Cuarto 331042S 0642156W
V1403 Arroyo Santa Catalina 330908S 0642523W
V1404 Berta Polo 330619S 0642605W
V1601 Aeroclub Concordia 311814S 0580054W
V1602 Loc. La Criolla 311609S 0580632W
V1603 Loc. Los Charrúas 311012S 0581121W
V1701 Estación Escalante 454454S 0674710W
V1702 Ruta 39 454458S 0675157W
V1801 Club de Planeadores Paraná 314354S 0601313W
V1802 La Picada 314334S 0601733W
V1803 Aeroclub Paraná 314527S 0602225W"""
for l in NUEVOS.splitlines():
    t = l.split()
    c, la, lo, n = t[0], t[-2], t[-1], ' '.join(t[1:-2])
    PTS[c] = {'c': c, 'n': n, 'lat': dms(la), 'lon': dms(lo)}

BA = {'ancho': 'Dentro de CTR: 2500 m (1250 m a cada lado del eje). Fuera de CTR: 5000 m (2500 m a cada lado).',
      'techo': 'Dentro de CTR: 1000 FT AMSL. Fuera de CTR: 2000 FT AMSL.', 'piso': 'GND', 'clase': 'G',
      'm_in': 1250, 'm_out': 2500, 'reg': 'Baires'}
CBA = {'ancho': 'Dentro de CTR: 2000 m (1000 m a cada lado del eje). Fuera de CTR: 2500 m (1250 m a cada lado).',
       'techo': 'Dentro de CTR: 1000 FT AGL. Fuera de CTR: 1500 FT AGL.', 'piso': 'GND', 'clase': 'G',
       'obs': 'Velocidad indicada (IAS) máxima 150 kt.', 'm_in': 1000, 'm_out': 1250, 'reg': 'Córdoba'}
RC = {'ancho': '2000 m (1000 m a cada lado del eje).', 'techo': '2000 FT AMSL', 'piso': 'GND · mínimo 500 FT AGL',
      'clase': 'G', 'obs': 'QNH del AD SAOC (METAR). Mantener transpondedor apagado.', 'm_in': 1000, 'm_out': 1000,
      'reg': 'Río Cuarto'}

COR = [
    ('V19', 'Palmas', ['V1901', 'V1902', 'V1903'], BA),
    ('V20', 'García', ['V2001', 'V1903'], dict(BA, ancho='Dentro de CTR: 1250 m al norte del eje y 300 m al sur. Fuera de CTR: 5000 m (2500 m a cada lado).')),
    ('V21', 'Plata', ['V2101', 'V2102', 'V2103', 'V2104', 'V2105', 'V2106'], dict(BA, obs='Entre las estaciones Agustín de Elía y J. M. Gutiérrez, volar paralelo a las vías del ferrocarril por el costado derecho según el sentido del vuelo.')),
    ('V22', 'Brandsen', ['V2201', 'V2105'], BA),
    ('V23', 'Cañuelas', ['V2301', 'V2302'], BA),
    ('V24', 'Heras', ['V2401', 'V2402'], BA),
    ('V25', 'Villars', ['V2501', 'V2402'], BA),
    ('V26', 'Luján', ['V2601', 'V1902'], BA),
    ('V27', 'Belgrano', ['V2201', 'V2302', 'V2402', 'V2701'], BA),
    ('V28', 'Etcheverry', ['V2302', 'V2801'], BA),
    ('V29', 'Benavídez', ['V1903', 'V2901'], BA),
    ('V30', 'Virrey', ['V3001', 'V3002', 'V2402'], dict(BA, techo='700 FT AMSL', obs='QNH del AD SAEZ (METAR). Mantener transpondedor apagado.')),
    ('V31', 'Pino', ['V3001', 'V3101', 'V2302'], dict(BA, techo='700 FT AMSL', obs='QNH del AD SAEZ (METAR). Mantener transpondedor apagado.')),
    ('V01', 'Cumbre', ['V0101', 'V0102'], CBA),
    ('V02', 'Ascochinga', ['V0201', 'V0101'], CBA),
    ('V03', 'María', ['V0301', 'V0201'], CBA),
    ('V04', 'Río Primero', ['V0401', 'V0301'], CBA),
    ('V05', 'Cristo', ['V0501', 'V0301'], CBA),
    ('V06', 'Monte', ['V0401', 'V0501'], CBA),
    ('V07', 'Olmedo', ['V0701', 'V0501'], CBA),
    ('V08', 'Toledo', ['V0801', 'V0802', 'V0701'], CBA),
    ('V09', 'Gracia', ['V0901', 'V0701'], dict(CBA, clase='G / D (con las SAR activadas)')),
    ('V10', 'Paz', ['V1001', 'V0901'], dict(CBA, clase='G / D (con las SAR activadas)')),
    ('V11', 'Cosquín', ['V0102', 'V1001'], CBA),
    ('V12', 'Ambrosio', ['V1201', 'V1202'], RC),
    ('V13', 'Gilda', ['V1301', 'V1202', 'V1302'], RC),
    ('V14', 'Berta', ['V1401', 'V1402', 'V1403', 'V1404'], dict(RC, techo='2100 FT AMSL', obs='Volar sobre el arroyo Santa Catalina. QNH del AD SAOC (METAR). Mantener transpondedor apagado.')),
    ('V16', 'Concordia', ['V1601', 'V1602', 'V1603'], {'ancho': 'Dentro de CTR: 2000 m (1000 m a cada lado del eje). Fuera de CTR: 2500 m (1250 m a cada lado).', 'techo': '2000 FT AMSL', 'piso': 'GND', 'clase': 'D', 'obs': 'Concordia TWR 118.30 / 122.10. Altura 500, 1000 o 1500 FT según indique la TWR DIA en el permiso.', 'm_in': 1000, 'm_out': 1250, 'reg': 'Concordia'}),
    ('V17', 'Escalante', ['V1701', 'V1702'], {'ancho': '600 m (300 m a cada lado del eje).', 'techo': '2300 FT AMSL', 'piso': 'GND', 'clase': 'G', 'obs': 'Volar sobre el valle, entre las laderas.', 'm_in': 300, 'm_out': 300, 'reg': 'Comodoro Rivadavia'}),
    ('V18', 'Paraná', ['V1801', 'V1802', 'V1803'], {'ancho': '2000 m (1000 m a cada lado del eje).', 'techo': '1000 FT AGL', 'piso': 'GND · mínimo 500 FT AGL', 'clase': 'G', 'obs': 'Entre el Aeroclub Paraná (ANA) y el Club de Planeadores (PNA). Volar a 500 FT de altura.', 'm_in': 1000, 'm_out': 1000, 'reg': 'Paraná'}),
]

def banda(coords, m):
    # buffer en metros con proyección local equirectangular
    la0 = sum(c[0] for c in coords) / len(coords)
    kx = 111320 * math.cos(math.radians(la0)); ky = 110540
    ls = LineString([(c[1] * kx, c[0] * ky) for c in coords])
    pg = ls.buffer(m, cap_style='flat', join_style='round', quad_segs=4).simplify(30)
    return [[round(y / ky, 5), round(x / kx, 5)] for x, y in pg.exterior.coords]

cor = []
for d, nom, seq, info in COR:
    for c in seq:
        assert c in PTS, (d, c)
    ll = [[PTS[c]['lat'], PTS[c]['lon']] for c in seq]
    o = {'d': d, 'n': nom, 'p': seq, 'reg': info['reg'], 'ancho': info['ancho'], 'techo': info['techo'],
         'piso': info['piso'], 'clase': info['clase'], 'obs': info.get('obs', ''),
         'banda': banda(ll, info['m_out'])}
    cor.append(o)

def poli(txt):
    return [[dms(a), dms(b)] for a, b in (x.split() for x in txt.strip().splitlines())]

SEC = [
    {'n': 'Sector VFR Escuela de Morón', 'lim': 'GND / 2000 FT AGL', 'clase': 'G',
     'obs': 'Área no poblada próxima a Morón, conectada por corredores visuales. Servicio de información de vuelo y alerta: ACC EZE.',
     'pg': poli("""343936S 0584522W
344346S 0584834W
344451S 0584756W
344517S 0584956W
344653S 0585748W
344503S 0590005W
344315S 0590036W
343954S 0590214W
343519S 0590215W""")},
    {'n': 'Sector VFR Escuela de San Fernando', 'lim': 'GND / 1000 FT AGL', 'clase': 'G',
     'obs': 'Al norte de la ATZ San Fernando, dentro de la CTR AER y debajo de la TMA Baires; conectado por los corredores V19, V20, V26 y V29. Servicio de información de vuelo y alerta: TWR AER.',
     'pg': poli("""342418S 0584756W
342538S 0584519W
342453S 0584037W
342409S 0584057W
341845S 0583022W
341440S 0584443W""")},
    {'n': 'Sector VFR Aeroclub Concordia', 'lim': 'GND / 2000 FT MSL · altitud máxima de vuelo 1500 FT MSL', 'clase': 'G',
     'obs': 'Avisar a la TWR DIA al entrar al sector y pedir permiso antes de volver al corredor V16.',
     'pg': poli("""310900S 0581200W
311800S 0581200W
311800S 0582000W
310900S 0582000W""")},
]

out = {'fuente': 'AIP Argentina ENR 3.3 «Corredores VFR», ENR 6.9 y ENR 6.10, enmienda AIRAC 01/2027 (vigente desde el 21-ene-2027). Coordenadas oficiales.',
       'desde': prev['desde'], 'pts': sorted(PTS.values(), key=lambda p: p['c']), 'cor': cor, 'sec': SEC}
json.dump(out, open(SAL, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(out['pts']), 'puntos,', len(cor), 'corredores,', len(SEC), 'sectores,', os.path.getsize(SAL), 'bytes')
