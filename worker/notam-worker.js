// Puente de NOTAM para la app Plan de vuelo.
//
// La ANAC no responde a servidores de datacenter (como Cloudflare). Por eso una Raspberry con conexión
// domiciliaria consulta la página pública de NOTAM de la ANAC cada 15 minutos y sube el resultado acá
// (/subir, protegido con clave). El puente lo guarda en KV y la app lo lee desde el teléfono.
//
//   /notam?ind=MOR:SADM,PAL,-EF   NOTAM activos de esos lugares (códigos de 3 letras de la ANAC; lo que va después de ":" se ignora)
//   /diag                         estado: cuándo se verificó la ANAC por última vez y cuántos lugares hay
//   /cartas?ad=SADM,SADP           lista de cartas AD 2 de la AIP de esos aeródromos (la arma la Raspberry)
//   /pdf?id=aip-xxxxxxxx           PDF de la AIP (carta o documento), bajado por el túnel de la Raspberry
//   /metar?ids=SADM,SADF          último METAR de esos aeródromos (fuente: aviationweather.gov), con el QNH en hPa
//   POST /subir                   lo usa la Raspberry (encabezado X-Clave)
//
// Requiere un espacio KV vinculado con el nombre NOTAM.
// Si los datos tienen más de 6 horas, el puente responde con error: nunca informa "sin NOTAM" con datos viejos.

const CLAVE_SHA256 = '3a886e3327941d8f7f974bf7c34cd003e5ab5f90a6401d7e9439d3eb69c3e48c';
const VIEJO_MS = 6 * 3600 * 1000;
const TUNEL = 'https://anac.officestore.com.ar'; // túnel de la Raspberry hacia ais.anac.gob.ar (solo /aip, /descarga y /notam)
const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, OPTIONS',
  'Access-Control-Allow-Headers': '*',
};
const json = (o, status = 200, cache = 60) => new Response(JSON.stringify(o), {
  status, headers: { ...CORS, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': status === 200 && cache ? 'public, max-age=' + cache : 'no-store' },
});

async function sha256(s) {
  const b = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, '0')).join('');
}

async function datos(env) {
  const d = await env.NOTAM.get('anac', { type: 'json', cacheTtl: 60 });
  if (!d) throw new Error('todavía no llegaron datos de la Raspberry');
  const edad = Date.now() - Date.parse(d.verificado);
  return { d, edad };
}

export default {
  async fetch(req, env) {
    if (req.method === 'OPTIONS') return new Response(null, { headers: CORS });
    const u = new URL(req.url);
    try {
      if (!env.NOTAM) throw new Error('falta vincular el espacio KV con el nombre NOTAM');

      if (u.pathname === '/subir' && req.method === 'POST') {
        if ((await sha256(req.headers.get('X-Clave') || '')) !== CLAVE_SHA256) return json({ error: 'clave incorrecta' }, 403);
        const d = await req.json();
        if (!d || typeof d.notam !== 'object' || !Array.isArray(d.lugares) || !d.verificado) return json({ error: 'datos incompletos' }, 400);
        await env.NOTAM.put('anac', JSON.stringify(d));
        return json({ ok: true, lugares: d.lugares.length, act: d.act }, 200, 0);
      }

      if (u.pathname === '/pdf') {
        const id = u.searchParams.get('id') || '';
        if (!/^aip-[0-9a-f]{8,20}$/.test(id)) return json({ error: 'id inválido' }, 400);
        const cache = caches.default, key = new Request('https://cache.local/pdf/' + id);
        let r = await cache.match(key);
        if (!r) {
          const o = await fetch(TUNEL + '/descarga/' + id, { headers: { 'User-Agent': 'Mozilla/5.0 (plan-de-vuelo)' } });
          const tipo = o.headers.get('content-type') || '';
          if (!o.ok || !/pdf|octet/i.test(tipo)) return json({ error: 'La ANAC no entregó el PDF', estado: o.status }, 502);
          r = new Response(o.body, { headers: { ...CORS, 'Content-Type': 'application/pdf', 'Cache-Control': 'public, max-age=604800' } });
          await cache.put(key, r.clone());
        }
        return r;
      }

      if (u.pathname === '/metar') {
        const ids = (u.searchParams.get('ids') || '').toUpperCase().split(',').filter((x) => /^[A-Z]{4}$/.test(x)).slice(0, 12);
        if (!ids.length) return json({ error: 'Falta ids (ej. ?ids=SADM,SADF)' }, 400);
        const cache = caches.default, key = new Request('https://cache.local/metar/' + ids.slice().sort().join(','));
        let r = await cache.match(key);
        if (!r) {
          const o = await fetch('https://aviationweather.gov/api/data/metar?format=json&hours=3&ids=' + ids.join(','), { headers: { 'User-Agent': 'plan-de-vuelo (audiofive22)' } });
          if (!o.ok) throw new Error('aviationweather ' + o.status);
          const a = o.status === 204 ? [] : await o.json();
          const ult = {};
          for (const m of a) { const id = m.icaoId; if (!ult[id] || (m.obsTime || 0) > (ult[id].obsTime || 0)) ult[id] = m; }
          const metar = {};
          for (const id of ids) { const m = ult[id]; metar[id] = m ? { raw: m.rawOb, obs: m.obsTime ? new Date(m.obsTime * 1000).toISOString() : (m.reportTime || ''), qnh: typeof m.altim === 'number' ? m.altim : null } : null; }
          r = json({ fuente: 'aviationweather.gov', consultado: new Date().toISOString(), metar }, 200, 300);
          await cache.put(key, r.clone());
        }
        return r;
      }

      if (u.pathname === '/cartas') {
        const ads = (u.searchParams.get('ad') || '').toUpperCase().split(',').filter((x) => /^SA[A-Z]{2}$/.test(x)).slice(0, 10);
        const { d } = await datos(env);
        const c = d.cartas || {};
        const out = {};
        for (const a of ads) out[a] = c[a] || [];
        return json({ fuente: 'AIP Argentina (ANAC) AD 2', verificado: d.verificado, cartas: out }, 200, 300);
      }

      if (u.pathname === '/diag') {
        const { d, edad } = await datos(env);
        return json({ fuente: 'ANAC vía Raspberry', actualizacion: d.act, verificado: d.verificado, minutos: Math.round(edad / 60000), lugares: d.lugares.length }, 200, 0);
      }

      if (u.pathname === '/notam') {
        const inds = (u.searchParams.get('ind') || '').toUpperCase().split(',').map((x) => x.split(':')[0]).filter((x) => /^[A-Z-]{3}$/.test(x)).slice(0, 30);
        if (!inds.length) return json({ error: 'Falta ind (ej. ?ind=PAL,AER,-EF)' }, 400);
        const { d, edad } = await datos(env);
        if (!(edad < VIEJO_MS)) throw new Error(`la ANAC no actualiza desde ${d.act || 'hace más de 6 horas'} (hora local): su sitio puede estar caído o la Raspberry sin conexión`);
        const activos = new Set(d.lugares);
        const notam = {};
        for (const i of inds) notam[i] = activos.has(i) ? (d.notam[i] === undefined ? null : d.notam[i]) : []; // no listado por la ANAC = sin NOTAM activos
        return json({ fuente: 'ANAC', actualizacion: d.act, verificado: d.verificado, notam });
      }

      return json({ ok: true, uso: '/notam?ind=PAL,AER,-EF  |  /diag' }, 200, 0);
    } catch (e) {
      return json({ error: 'No se pudo consultar los NOTAM', detalle: String(e && e.message || e) }, 503);
    }
  },
};
