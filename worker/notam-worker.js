// Puente de NOTAM para la app Plan de vuelo.
//
// La ANAC no responde a servidores de datacenter (como Cloudflare). Por eso una Raspberry con conexión
// domiciliaria consulta la página pública de NOTAM de la ANAC cada 15 minutos y sube el resultado acá
// (/subir, protegido con clave). El puente lo guarda en KV y la app lo lee desde el teléfono.
//
//   /notam?ind=MOR:SADM,PAL,-EF   NOTAM activos de esos lugares (códigos de 3 letras de la ANAC; lo que va después de ":" se ignora)
//   /diag                         estado: cuándo se verificó la ANAC por última vez y cuántos lugares hay
//   POST /subir                   lo usa la Raspberry (encabezado X-Clave)
//
// Requiere un espacio KV vinculado con el nombre NOTAM.
// Si los datos tienen más de 6 horas, el puente responde con error: nunca informa "sin NOTAM" con datos viejos.

const CLAVE_SHA256 = '3a886e3327941d8f7f974bf7c34cd003e5ab5f90a6401d7e9439d3eb69c3e48c';
const VIEJO_MS = 6 * 3600 * 1000;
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

      if (u.pathname === '/diag') {
        const { d, edad } = await datos(env);
        return json({ fuente: 'ANAC vía Raspberry', actualizacion: d.act, verificado: d.verificado, minutos: Math.round(edad / 60000), lugares: d.lugares.length }, 200, 0);
      }

      if (u.pathname === '/notam') {
        const inds = (u.searchParams.get('ind') || '').toUpperCase().split(',').map((x) => x.split(':')[0]).filter((x) => /^[A-Z-]{3}$/.test(x)).slice(0, 30);
        if (!inds.length) return json({ error: 'Falta ind (ej. ?ind=PAL,AER,-EF)' }, 400);
        const { d, edad } = await datos(env);
        if (!(edad < VIEJO_MS)) throw new Error('los datos de la ANAC tienen más de 6 horas (¿la Raspberry está apagada?)');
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
