/**
 * Contrato general de errores (errores_frontend.json).
 * Se decide por category, nunca por error.code.
 * El refresh JWT sigue en auth.js (parche de window.fetch).
 */
import CONTRATO_ERRORES from './contratos/errores_frontend.json';

export class ApiError extends Error {
  constructor(info) {
    super(info.referencia ? `${info.mensaje} (Referencia: ${info.referencia})` : info.mensaje);
    this.name = 'ApiError';
    Object.assign(this, info);
  }
}

export function categoriaPorEstado(status) {
  for (const [nombre, categoria] of Object.entries(CONTRATO_ERRORES.categorias)) {
    if (categoria.http.includes(status)) return nombre;
  }
  return status >= 500 ? 'INTERNO' : 'VALIDACION';
}

function mensajeDeDrf(data) {
  if (typeof data === 'string') return data;
  if (!data || typeof data !== 'object') return '';
  if (typeof data.detail === 'string') return data.detail;
  if (Array.isArray(data.detail)) return data.detail.map(String).join(' ');
  if (typeof data.error === 'string') return data.error;
  return Object.entries(data)
    .filter(([clave]) => clave !== 'status' && clave !== 'error' && clave !== 'codigo')
    .flatMap(([, valor]) => (Array.isArray(valor) ? valor : [valor]))
    .filter((valor) => typeof valor === 'string' && valor)
    .join(' ');
}

/** Mensaje legible desde un cuerpo de error (legado string o contrato con category). */
export function mensajeDeRespuesta(data, fallback = '') {
  if (!data || typeof data !== 'object') return fallback;
  if (data.error && typeof data.error === 'object' && data.error.message) {
    return data.error.message;
  }
  if (typeof data.error === 'string' && data.error) return data.error;
  if (typeof data.detail === 'string' && data.detail) return data.detail;
  if (typeof data.mensaje === 'string' && data.mensaje) return data.mensaje;
  return fallback;
}

export function interpretarError({status = 0, data = null, headers = null} = {}) {
  const error = data && typeof data === 'object' && data.error && typeof data.error === 'object'
    ? data.error
    : null;
  let categoria = 'SIN_CONEXION';
  if (status) {
    categoria = error && CONTRATO_ERRORES.categorias[error.category]
      ? error.category
      : categoriaPorEstado(status);
  }
  const def = CONTRATO_ERRORES.categorias[categoria];
  const details = (error && error.details) || {};
  const campo = details.campo || null;
  const errores = Array.isArray(details.errors)
    ? details.errors.map((e) => ({
      campo: Array.isArray(e.loc) ? e.loc[e.loc.length - 1] : null,
      mensaje: e.msg,
    }))
    : [];
  const delServidor = (error && error.message) || mensajeDeDrf(data);
  const mensaje = delServidor && (campo || def.usar_mensaje_del_servidor) ? delServidor : def.mensaje;
  const referencia = def.mostrar_referencia
    ? (headers && headers.get && headers.get('X-Request-ID')) || details.referencia || null
    : null;
  return {
    status,
    categoria,
    titulo: def.titulo,
    mensaje,
    presentacion: def.presentacion,
    accion: def.accion,
    reintentar: def.reintentar,
    esperaSegundos: details.espera_segundos || def.espera_segundos || null,
    campo,
    errores,
    referencia,
    code: (error && error.code) || null,
  };
}

export async function leerCuerpo(res) {
  const text = await res.text();
  try {
    return text ? JSON.parse(text) : null;
  } catch {
    return {detail: text};
  }
}

/**
 * Interpreta una Response fallida o un fallo de red.
 * Uso: const info = await errorDesdeRespuesta(res)  |  errorDesdeRespuesta(null, err)
 */
export async function errorDesdeRespuesta(res, networkError = null) {
  if (!res) {
    return interpretarError();
  }
  const data = await leerCuerpo(res);
  return interpretarError({status: res.status, data, headers: res.headers});
}
