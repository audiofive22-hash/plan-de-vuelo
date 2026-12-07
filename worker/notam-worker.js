// Puente de NOTAM para la app Plan de vuelo.
// Consulta la página pública de NOTAM de la ANAC (ais.anac.gob.ar) y devuelve los datos en JSON,
// con permiso para que la app los lea desde el teléfono. Solo consulta la ANAC: no es un proxy abierto.
//
//   /notam?ind=PAL,AER,-EF   NOTAM activos de esos lugares (códigos de 3 letras de la ANAC; -EF = FIR Ezeiza)
//   /lugares                 lugares con NOTAM activos y hora de la última actualización de la ANAC
//   /diag                    diagnóstico: qué contesta la ANAC al puente (estado, demora, comienzo de la respuesta)
//
// Si la ANAC no contesta como corresponde, el puente devuelve un error: nunca informa "sin NOTAM" sin haberlo verificado.

const ANAC = 'https://ais.anac.gob.ar';
const TIMEOUT_MS = 20000;
const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, OPTIONS',
  'Access-Control-Allow-Headers': '*',
};
const NAV = {
  'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36',
  'Accept-Language': 'es-AR,es;q=0.9,en;q=0.5',
};
const ENT = { aacute: 'á', eacute: 'é', iacute: 'í', oacute: 'ó', uacute: 'ú', Aacute: 'Á', Eacute: 'É', Iacute: 'Í', Oacute: 'Ó', Uacute: 'Ú',
  ntilde: 'ñ', Ntilde: 'Ñ', uuml: 'ü', Uuml: 'Ü', nbsp: ' ', amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", ordm: 'º', deg: '°' };
const ent = (s) => s.replace(/&#(\d+);/g, (_, n) => String.fromCharCode(+n)).replace(/&([a-zA-Z]+);/g, (m, n) => ENT[n] ?? m);
const clean = (s) => ent(String(s || '').replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim();
const json = (o, status = 200, cache = 300) => new Response(JSON.stringify(o), {
  status, headers: { ...CORS, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': status === 200 ? 'public, max-age=' + cache : 'no-store' },
});

async function get(path, init = {}) {
  const ac = new AbortController();
  const t = setTimeout(() => ac.abort(), TIMEOUT_MS);
  try {
    return await fetch(ANAC + path, { ...init, headers: { ...NAV, ...(init.headers || {}) }, signal: ac.signal, redirect: 'follow' });
  } catch (e) {
    throw new Error(e && e.name === 'AbortError' ? 'la ANAC no respondió en ' + TIMEOUT_MS / 1000 + ' s' : String(e && e.message || e));
  } finally { clearTimeout(t); }
}

async function pib(ind) {
  const r = await get('/notam/pib', {
    method: 'POST',
    headers: {
      'Accept': 'text/html, */*; q=0.01',
      'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
      'X-Requested-With': 'XMLHttpRequest',
      'Origin': ANAC,
      'Referer': ANAC + '/notam',
    },
    body: 'indicador=' + encodeURIComponent(ind),
  });
  if (!r.ok) throw new Error('ANAC ' + r.status);
  const h = await r.text();
  const out = [];
  const re = /<td id="place">([\s\S]*?)<\/td>\s*<td id="info">([\s\S]*?)<\/td>/g;
  let m;
  while ((m = re.exec(h))) {
    const P = [...m[1].matchAll(/<p>([\s\S]*?)<\/p>/g)].map((x) => clean(x[1]));
    const I = [...m[2].matchAll(/<p>([\s\S]*?)<\/p>/g)].map((x) => x[1]);
    const parts = (I[2] || '').split(/<span id="versionbreak">[\s\S]*?<\/span>/);
    out.push({
      id: P[0] || '',
      lugar: P[1] || '',
      desde: clean(I[0]).replace(/^Desde:\s*/, ''),
      hasta: clean(I[1]).replace(/^Hasta:\s*/, ''),
      texto: clean(parts[0]),
      es: clean(parts.slice(1).filter((x) => clean(x)).pop() || ''),
    });
  }
  // Una respuesta sin tabla de NOTAM ni mensaje de "sin NOTAM" no es una respuesta válida de la ANAC.
  if (!out.length && !/notam/i.test(h)) throw new Error('respuesta inesperada de la ANAC');
  return out;
}

async function actualizacion() {
  const r = await get('/notam', { headers: { 'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8' } });
  if (!r.ok) throw new Error('ANAC ' + r.status);
  const h = await r.text();
  const act = (h.match(/ltima actualizaci[^:<]{0,12}:\s*(\d[^<]*)/) || [])[1] || '';
  const lugares = [...h.matchAll(/<option value="([^"]+)">([^<]*)<\/option>/g)].map((x) => ({ c: x[1], n: clean(x[2]) })).filter((x) => x.c.length === 3);
  if (!lugares.length) throw new Error('la página de NOTAM de la ANAC no trajo la lista de lugares');
  return { act: act.trim(), lugares };
}

async function diag() {
  const t0 = Date.now();
  try {
    const r = await get('/notam', { headers: { 'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8' } });
    const h = await r.text();
    return {
      estado: r.status, ms: Date.now() - t0, bytes: h.length, url: r.url,
      server: r.headers.get('server'), tipo: r.headers.get('content-type'),
      lugares: (h.match(/<option value="[^"]{3}">/g) || []).length,
      inicio: h.replace(/\s+/g, ' ').slice(0, 600),
    };
  } catch (e) {
    return { error: String(e && e.message || e), ms: Date.now() - t0 };
  }
}

export default {
  async fetch(req, env, ctx) {
    if (req.method === 'OPTIONS') return new Response(null, { headers: CORS });
    const u = new URL(req.url);
    try {
      if (u.pathname === '/diag') return json({ cf: req.cf && { colo: req.cf.colo, pais: req.cf.country }, anac: await diag() }, 200, 0);
      if (u.pathname === '/lugares') {
        const a = await actualizacion();
        return json({ actualizacion: a.act, lugares: a.lugares });
      }
      if (u.pathname === '/notam') {
        const inds = (u.searchParams.get('ind') || '').toUpperCase().split(',').filter((x) => /^[A-Z-]{3}$/.test(x)).slice(0, 20);
        if (!inds.length) return json({ error: 'Falta ind (ej. ?ind=PAL,AER)' }, 400);
        let a = null, aviso = '';
        try { a = await actualizacion(); } catch (e) { aviso = String(e && e.message || e); }
        const activos = a ? new Set(a.lugares.map((x) => x.c)) : null;
        const notam = {};
        await Promise.all(inds.map(async (i) => {
          if (activos && !activos.has(i)) { notam[i] = []; return; } // la ANAC no lista NOTAM activos para ese lugar
          try { notam[i] = await pib(i); } catch (_) { notam[i] = null; }
        }));
        if (!a && inds.every((i) => notam[i] === null)) throw new Error(aviso || 'sin respuesta de la ANAC');
        return json({ consultado: new Date().toISOString(), actualizacion: a ? a.act : '', aviso, notam });
      }
      return json({ ok: true, uso: '/notam?ind=PAL,AER,-EF  |  /lugares  |  /diag' }, 200, 0);
    } catch (e) {
      return json({ error: 'No se pudo consultar la ANAC', detalle: String(e && e.message || e) }, 502);
    }
  },
};
