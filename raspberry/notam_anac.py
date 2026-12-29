#!/usr/bin/env python3
"""Envía los NOTAM vigentes de la ANAC al puente de la app Plan de vuelo.

Corre en la Raspberry (conexión domiciliaria, a la que la ANAC sí responde) cada 15 minutos:
  1. Lee la página pública de NOTAM de la ANAC: hora de la última actualización y lugares con NOTAM activos.
  2. Si la ANAC actualizó (o pasaron 3 horas), descarga los NOTAM de cada lugar.
  3. Manda todo al puente de Cloudflare, que lo guarda para la app.

Va despacio a propósito (una consulta cada 7 segundos) para no saturar a la ANAC.
Solo usa la biblioteca estándar de Python 3. Configuración en config.json, en la misma carpeta:
  {"url": "https://notam-plan-de-vuelo.audiofive22.workers.dev", "clave": "..."}
"""
import html
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.error
import urllib.request
import fcntl
from datetime import datetime, timezone

ANAC = 'https://ais.anac.gob.ar'
AQUI = os.path.dirname(os.path.abspath(__file__))
ESTADO = os.path.join(AQUI, 'estado.json')
UA = 'Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
REFRESCO_COMPLETO = 3 * 3600  # aunque la ANAC no cambie la hora, se vuelve a bajar todo cada 3 h
PAUSA = 12                    # segundos entre consultas: la ANAC corta (error 429) o bloquea si le llegan muchas seguidas
REINTENTOS = 3
REFRESCO_CARTAS = 6 * 3600     # la lista de cartas de la AIP se vuelve a leer cada 6 h
MIN_COMPLETO = 3600            # aunque la ANAC cambie la hora, no bajar todo más de una vez por hora
ESPERA_BASE = 30 * 60          # si la ANAC no contesta: esperar 30 min, después 1 h, 2 h, 4 h... (máximo 6 h)
ESPERA_MAX = 6 * 3600
CORTES_SEGUIDOS = 3            # si fallan 3 lugares seguidos por red, se corta la descarga para no insistir
MESES = {'Jan':1,'Feb':2,'Mar':3,'Apr':4,'May':5,'Jun':6,'Jul':7,'Aug':8,'Sep':9,'Oct':10,'Nov':11,'Dec':12}

opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def log(*a):
    print(datetime.now().strftime('%Y-%m-%d %H:%M:%S'), *a, flush=True)


def pedir(url, data=None, headers=None, timeout=30):
    h = {'User-Agent': UA, 'Accept-Language': 'es-AR,es;q=0.9'}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with opener.open(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')


def limpiar(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()


def pagina():
    h = pedir(ANAC + '/notam', headers={'Accept': 'text/html,*/*;q=0.8'})
    act = re.search(r'ltima actualizaci[^:<]{0,12}:\s*(\d[^<]*)', h)
    lugares = [(c, limpiar(n)) for c, n in re.findall(r'<option value="([^"]+)">([^<]*)</option>', h) if len(c) == 3]
    if not lugares:
        raise RuntimeError('la página de NOTAM no trajo la lista de lugares')
    return (act.group(1).strip() if act else ''), lugares


def pib(cod):
    for intento in range(REINTENTOS + 1):
        try:
            return _pib(cod)
        except urllib.error.HTTPError as e:
            if e.code != 429 or intento == REINTENTOS:
                raise
            espera = int(e.headers.get('Retry-After') or 0) or 60
            log(f'la ANAC pide esperar ({cod}): {espera} s')
            time.sleep(min(max(espera, 10), 180))


def _pib(cod):
    h = pedir(ANAC + '/notam/pib', data=('indicador=' + urllib.parse.quote(cod)).encode(), headers={
        'Accept': 'text/html, */*; q=0.01',
        'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
        'X-Requested-With': 'XMLHttpRequest',
        'Origin': ANAC, 'Referer': ANAC + '/notam',
    })
    out = []
    for place, info in re.findall(r'<td id="place">([\s\S]*?)</td>\s*<td id="info">([\s\S]*?)</td>', h):
        P = [limpiar(x) for x in re.findall(r'<p>([\s\S]*?)</p>', place)]
        I = re.findall(r'<p>([\s\S]*?)</p>', info)
        partes = re.split(r'<span id="versionbreak">[\s\S]*?</span>', I[2] if len(I) > 2 else '')
        es = [limpiar(x) for x in partes[1:] if limpiar(x)]
        out.append({
            'id': P[0] if P else '',
            'lugar': P[1] if len(P) > 1 else '',
            'desde': re.sub(r'^Desde:\s*', '', limpiar(I[0] if I else '')),
            'hasta': re.sub(r'^Hasta:\s*', '', limpiar(I[1] if len(I) > 1 else '')),
            'texto': limpiar(partes[0]),
            'es': es[-1] if es else '',
        })
    if not out and 'pibdata' not in h:
        raise RuntimeError('respuesta inesperada para ' + cod)
    return out


def catalogo():
    """Lista de cartas AD 2 de la AIP: {OACI: [{s: '2.0', n: nombre, v: [[fecha_vigencia, id], ...]}]}."""
    h = pedir(ANAC + '/aip/ad', headers={'Accept': 'text/html, */*; q=0.01', 'X-Requested-With': 'XMLHttpRequest', 'Referer': ANAC + '/aip'}, timeout=90)
    out = {}
    for tr in re.findall(r'<tr[\s\S]*?</tr>', h):
        t = limpiar(tr)
        m = re.match(r'(SA[A-Z]{2})-AD-2\.(\w+)\s+(.*?)\s+(\d{2}/\d{2}\s+\d{2}-\w{3}-\d{2}.*)$', t)
        if not m:
            continue
        fechas = re.findall(r'\d{2}/\d{2}\s+(\d{2})-(\w{3})-(\d{2})', m.group(4))
        ids = re.findall(r'/descarga/(aip-[0-9a-f]+)', tr)
        v = [[f'20{a}-{MESES.get(b, 1):02d}-{d}', i] for (d, b, a), i in zip(fechas, ids)]
        if v:
            out.setdefault(m.group(1), []).append({'s': m.group(2), 'n': m.group(3).replace('Cartas relativas al aeródromo - ', ''), 'v': v})
    if len(out) < 10:
        raise RuntimeError('la lista de cartas de la AIP vino incompleta')
    return out


def main():
    # Una sola ejecución a la vez (la descarga completa tarda unos 8 minutos y cron corre cada 15).
    candado = open(os.path.join(AQUI, '.candado'), 'w')
    try:
        fcntl.flock(candado, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log('ya hay otra consulta en curso')
        return
    with open(os.path.join(AQUI, 'config.json')) as f:
        cfg = json.load(f)
    try:
        with open(ESTADO) as f:
            est = json.load(f)
    except Exception:
        est = {}

    ahora = time.time()
    forzar = '--forzar' in sys.argv
    if not forzar and ahora < est.get('espera_hasta', 0):
        return  # la ANAC no contestaba: se espera sin insistir (ver «sin respuesta» en el registro)
    try:
        act, lugares = pagina()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        n = est.get('fallas_red', 0) + 1
        espera = min(ESPERA_MAX, ESPERA_BASE * 2 ** (n - 1))
        est.update({'fallas_red': n, 'espera_hasta': ahora + espera})
        with open(ESTADO, 'w') as f:
            json.dump(est, f, ensure_ascii=False)
        log(f'sin respuesta de la ANAC ({e}); intento {n}, se vuelve a probar en {espera // 60} min')
        return
    if est.pop('fallas_red', 0):
        log('la ANAC volvió a contestar')
    est.pop('espera_hasta', None)
    completo = forzar or ahora - est.get('ts', 0) > REFRESCO_COMPLETO or (
        act != est.get('act') and ahora - est.get('ts', 0) > MIN_COMPLETO)
    if completo:
        notam, fallas, seguidas = {}, 0, 0
        for cod, _ in lugares:
            try:
                notam[cod] = pib(cod); seguidas = 0
            except Exception as e:  # ese lugar queda como "no se pudo consultar"
                notam[cod] = None
                fallas += 1
                log('error en', cod, e)
                if isinstance(e, (urllib.error.URLError, TimeoutError, OSError)) and not isinstance(e, urllib.error.HTTPError):
                    seguidas += 1
                    if seguidas >= CORTES_SEGUIDOS:
                        est.update({'fallas_red': 1, 'espera_hasta': ahora + ESPERA_BASE})
                        with open(ESTADO, 'w') as f:
                            json.dump(est, f, ensure_ascii=False)
                        raise RuntimeError('la ANAC dejó de contestar en medio de la descarga; se reintenta en 30 min')
            time.sleep(PAUSA)
        if fallas > len(lugares) // 2:
            raise RuntimeError(f'fallaron {fallas} de {len(lugares)} lugares; no se envía nada')
        est.update({'act': act, 'ts': ahora, 'lugares': [c for c, _ in lugares], 'notam': notam})
        with open(ESTADO, 'w') as f:
            json.dump(est, f, ensure_ascii=False)
        log(f'ANAC {act}: {len(lugares)} lugares, {sum(len(v or []) for v in notam.values())} NOTAM')
    else:
        log(f'ANAC sin cambios ({act})' if act == est.get('act') else f'ANAC cambió ({act}); se baja completo a la hora de la última descarga')

    if time.time() - est.get('cat_ts', 0) > REFRESCO_CARTAS or '--forzar' in sys.argv:
        try:
            est['cartas'] = catalogo(); est['cat_ts'] = time.time()
            with open(ESTADO, 'w') as f:
                json.dump(est, f, ensure_ascii=False)
            log(f"cartas AIP: {len(est['cartas'])} aeródromos")
        except Exception as e:
            log('no se pudo leer la lista de cartas:', e)

    cuerpo = json.dumps({
        'act': est['act'],
        'verificado': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'lugares': est['lugares'],
        'notam': est['notam'],
        'cartas': est.get('cartas') or {},
    }, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(cfg['url'].rstrip('/') + '/subir', data=cuerpo, method='POST', headers={
        'Content-Type': 'application/json; charset=utf-8', 'X-Clave': cfg['clave'], 'User-Agent': 'notam-anac-raspberry',
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        log('enviado al puente:', r.read().decode()[:200])


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        log('ERROR:', e)
        sys.exit(1)
