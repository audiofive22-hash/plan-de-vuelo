// Puente de NOTAM para la app Plan de vuelo.
//
// La página de NOTAM de la ANAC no responde a servidores de datacenter (como Cloudflare), así que el puente
// consulta la base internacional de NOTAM de la FAA (notams.aim.faa.gov), que recibe los NOTAM argentinos
// por la red aeronáutica (AFTN) con la misma numeración que publica la ANAC.
// Devuelve los datos en JSON, con permiso para que la app los lea desde el teléfono. No es un proxy abierto.
//
//   /notam?ind=MOR:SADM,PAL:SADP,-EF:SAEF   NOTAM activos; cada lugar es CLAVE:OACI (la clave vuelve tal cual en la respuesta)
//   /diag                                   diagnóstico: qué contesta la fuente al puente
//
// Si la fuente no contesta como corresponde, ese lugar vuelve como null (la app lo muestra como "no se pudo consultar"):
// nunca se informa "sin NOTAM" sin haberlo verificado.

const FAA = 'https://notams.aim.faa.gov/notamSearch';
const TIMEOUT_MS = 15000;
const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, OPTIONS',
  'Access-Control-Allow-Headers': '*',
};
const NAV = {
  'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36',
  'Accept': 'application/json, text/javascript, */*; q=0.01',
  'Accept-Language': 'es-AR,es;q=0.9,en;q=0.5',
};
const json = (o, status = 200, cache = 300) => new Response(JSON.stringify(o), {
  status, headers: { ...CORS, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': status === 200 && cache ? 'public, max-age=' + cache : 'no-store' },
});

async function post(path, body) {
  const ac = new AbortController();
  const t = setTimeout(() => ac.abort(), TIMEOUT_MS);
  try {
    return await fetch(FAA + path, {
      method: 'POST', signal: ac.signal,
      headers: { ...NAV, 'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8', 'Origin': 'https://notams.aim.faa.gov', 'Referer': FAA + '/' },
      body,
    });
  } catch (e) {
    throw new Error(e && e.name === 'AbortError' ? 'la fuente no respondió en ' + TIMEOUT_MS / 1000 + ' s' : String(e && e.message || e));
  } finally { clearTimeout(t); }
}

// "2407191722" -> "2024-07-19 17:22"
const fecha = (s) => { const m = String(s || '').match(/^(\d\d)(\d\d)(\d\d)(\d\d)(\d\d)/); return m ? `20${m[1]}-${m[2]}-${m[3]} ${m[4]}:${m[5]}` : ''; };

function parse(n) {
  const msg = String(n.icaoMessage || n.traditionalMessage || '').replace(/\r/g, '');
  const b = (msg.match(/\bB\)\s*(\d{10})/) || [])[1];
  const c = (msg.match(/\bC\)\s*(\d{10}|PERM)/) || [])[1];
  const est = /\bC\)\s*\d{10}\s*EST/.test(msg);
  const cuerpo = (msg.match(/\b([DE]\)[\s\S]*)$/) || [])[1] || msg;
  return {
    id: n.notamNumber || '',
    lugar: n.icaoId || n.facilityDesignator || '',
    desde: fecha(b),
    hasta: c === 'PERM' ? 'PERM' : (fecha(c) + (est ? ' EST' : '')),
    texto: cuerpo.replace(/\s+/g, ' ').trim(),
    es: '',
  };
}

async function notamDe(icao) {
  const out = [];
  let total = Infinity;
  for (let offset = 0; offset < total && offset < 150; offset += 30) {
    const r = await post('/search', `searchType=0&designatorsForLocation=${icao}&notamsOnly=false&offset=${offset}`);
    if (!r.ok) throw new Error('FAA ' + r.status);
    const j = await r.json();
    if (typeof j.totalNotamCount !== 'number' || !Array.isArray(j.notamList)) throw new Error('respuesta inesperada');
    total = j.totalNotamCount;
    for (const n of j.notamList) if (!n.cancelledOrExpired) out.push(parse(n));
    if (!j.notamList.length) break;
  }
  return out;
}

export default {
  async fetch(req) {
    if (req.method === 'OPTIONS') return new Response(null, { headers: CORS });
    const u = new URL(req.url);
    try {
      if (u.pathname === '/diag') {
        const t0 = Date.now();
        let r;
        try { const l = await notamDe('SADF'); r = { ok: true, SADF: l.length, ejemplo: l[0] || null }; } catch (e) { r = { ok: false, error: String(e && e.message || e) }; }
        return json({ cf: req.cf && { colo: req.cf.colo, pais: req.cf.country }, ms: Date.now() - t0, fuente: r }, 200, 0);
      }
      if (u.pathname === '/notam') {
        const pares = (u.searchParams.get('ind') || '').toUpperCase().split(',')
          .map((x) => x.split(':')).filter(([k, i]) => /^[A-Z0-9-]{2,5}$/.test(k || '')).slice(0, 20);
        if (!pares.length) return json({ error: 'Falta ind (ej. ?ind=MOR:SADM,-EF:SAEF)' }, 400);
        const notam = {};
        await Promise.all(pares.map(async ([k, icao]) => {
          if (!/^[A-Z]{4}$/.test(icao || '')) { notam[k] = null; return; } // sin código OACI: no se puede consultar
          try { notam[k] = await notamDe(icao); } catch (_) { notam[k] = null; }
        }));
        if (pares.every(([k]) => notam[k] === null)) throw new Error('la fuente de NOTAM no respondió');
        return json({ consultado: new Date().toISOString(), fuente: 'FAA (red AFTN)', actualizacion: '', notam });
      }
      return json({ ok: true, uso: '/notam?ind=MOR:SADM,-EF:SAEF  |  /diag' }, 200, 0);
    } catch (e) {
      return json({ error: 'No se pudo consultar los NOTAM', detalle: String(e && e.message || e) }, 502);
    }
  },
};
