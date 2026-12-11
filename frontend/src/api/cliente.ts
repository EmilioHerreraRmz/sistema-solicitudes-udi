// Cliente HTTP de la API. Agrega el token de sesión y traduce los errores a mensajes legibles.

const BASE = '/api'
const CLAVE_TOKEN = 'udi.token'

export class ErrorApi extends Error {
  readonly estado: number

  constructor(estado: number, mensaje: string) {
    super(mensaje)
    this.estado = estado
  }
}

export const sesion = {
  token: () => localStorage.getItem(CLAVE_TOKEN),
  guardar: (token: string) => localStorage.setItem(CLAVE_TOKEN, token),
  cerrar: () => localStorage.removeItem(CLAVE_TOKEN),
}

// Se ejecuta cuando la API responde 401 (token vencido o cuenta desactivada)
let alExpirar: () => void = () => {}
export function cuandoExpire(accion: () => void) {
  alExpirar = accion
}

async function mensajeDeError(r: Response): Promise<string> {
  try {
    const cuerpo = await r.json()
    if (typeof cuerpo.detail === 'string') return cuerpo.detail
    // Errores de validación de FastAPI: lista de {loc, msg}
    if (Array.isArray(cuerpo.detail)) return cuerpo.detail.map((d: { msg: string }) => d.msg).join('. ')
  } catch {
    // respuesta sin JSON
  }
  return r.status >= 500 ? 'El servidor no respondió. Intenta de nuevo.' : `Error ${r.status}`
}

async function solicitar<T>(metodo: string, ruta: string, cuerpo?: unknown): Promise<T> {
  const encabezados: Record<string, string> = {}
  const token = sesion.token()
  if (token) encabezados.Authorization = `Bearer ${token}`

  let body: BodyInit | undefined
  if (cuerpo instanceof FormData) {
    body = cuerpo
  } else if (cuerpo !== undefined) {
    encabezados['Content-Type'] = 'application/json'
    body = JSON.stringify(cuerpo)
  }

  let r: Response
  try {
    r = await fetch(BASE + ruta, { method: metodo, headers: encabezados, body })
  } catch {
    throw new ErrorApi(0, 'No hay conexión con el servidor.')
  }
  if (r.status === 401 && token) alExpirar()
  if (!r.ok) throw new ErrorApi(r.status, await mensajeDeError(r))
  return r.status === 204 ? (undefined as T) : r.json()
}

export const api = {
  get: <T>(ruta: string) => solicitar<T>('GET', ruta),
  post: <T>(ruta: string, cuerpo?: unknown) => solicitar<T>('POST', ruta, cuerpo),
  put: <T>(ruta: string, cuerpo?: unknown) => solicitar<T>('PUT', ruta, cuerpo),
  patch: <T>(ruta: string, cuerpo?: unknown) => solicitar<T>('PATCH', ruta, cuerpo),
  delete: (ruta: string) => solicitar<void>('DELETE', ruta),
}

/** Descarga un archivo protegido (las evidencias requieren el token). */
export async function abrirArchivo(ruta: string) {
  const r = await fetch(BASE + ruta, { headers: { Authorization: `Bearer ${sesion.token()}` } })
  if (!r.ok) throw new ErrorApi(r.status, await mensajeDeError(r))
  const url = URL.createObjectURL(await r.blob())
  window.open(url, '_blank', 'noopener')
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}
