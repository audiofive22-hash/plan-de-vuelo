// Puente de NOTAM para la app Plan de vuelo.
// Consulta la página pública de NOTAM de la ANAC (ais.anac.gob.ar) y devuelve los datos en JSON,
// con permiso para que la app los lea desde el teléfono. Solo consulta la ANAC: no es un proxy abierto.
//
//   /notam?ind=PAL,AER,-EF   NOTAM activos de esos lugares (códigos de 3 letras de la ANAC; -EF = FIR Ezeiza)
//   /lugares                 lugares con NOTAM activos y hora de la última actualización de la ANAC

const ANAC = 'https://ais.anac.gob.ar';
const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, OPTIONS',
  'Access-Control-Allow-Headers': '*',
};
const ENT = { aacute: 'á', eacute: 'é', iacute: 'í', oacute: 'ó', uacute: 'ú', Aacute: 'Á', Eacute: 'É', Iacute: 'Í', Oacute: 'Ó', Uacute: 'Ú',
  ntilde: 'ñ', Ntilde: 'Ñ', uuml: 'ü', Uuml: 'Ü', nbsp: ' ', amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", ordm: 'º', deg: '°' };
const ent = (s) => s.replace(/&#(\d+);/g, (_, n) => String.fromCharCode(+n)).replace(/&([a-zA-Z]+);/g, (m, n) => ENT[n] ?? m);
const clean = (s) => ent(String(s || '').replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim();
const json = (o, status = 200) => new Response(JSON.stringify(o), {
  status, headers: { ...CORS, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'public, max-age=300' },
});

async function pib(ind) {
  const r = await fetch(ANAC + '/notam/pib', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8', 'X-Requested-With': 'XMLHttpRequest' },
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
  return out;
}

async function actualizacion() {
  const h = await (await fetch(ANAC + '/notam')).text();
  const act = (h.match(/ltima actualizaci[^:<]{0,12}:\s*(\d[^<]*)/) || [])[1] || '';
  const lugares = [...h.matchAll(/<option value="([^"]+)">([^<]*)<\/option>/g)].map((x) => ({ c: x[1], n: clean(x[2]) })).filter((x) => x.c.length === 3);
  return { act: act.trim(), lugares };
}

export default {
  async fetch(req) {
    if (req.method === 'OPTIONS') return new Response(null, { headers: CORS });
    const u = new URL(req.url);
    try {
      if (u.pathname === '/lugares') {
        const a = await actualizacion();
        return json({ actualizacion: a.act, lugares: a.lugares });
      }
      if (u.pathname === '/notam') {
        const inds = (u.searchParams.get('ind') || '').toUpperCase().split(',').filter((x) => /^[A-Z-]{3}$/.test(x)).slice(0, 20);
        if (!inds.length) return json({ error: 'Falta ind (ej. ?ind=PAL,AER)' }, 400);
        const a = await actualizacion();
        const activos = new Set(a.lugares.map((x) => x.c));
        const notam = {};
        await Promise.all(inds.map(async (i) => {
          if (!activos.has(i)) { notam[i] = []; return; } // sin NOTAM activos según la ANAC
          try { notam[i] = await pib(i); } catch (_) { notam[i] = null; }
        }));
        return json({ consultado: new Date().toISOString(), actualizacion: a.act, notam });
      }
      return json({ ok: true, uso: '/notam?ind=PAL,AER,-EF  |  /lugares' });
    } catch (e) {
      return json({ error: 'No se pudo consultar la ANAC', detalle: String(e && e.message || e) }, 502);
    }
  },
};
