import { Bot, CheckCircle2, Paperclip, Plus, SendHorizontal, XCircle } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { api, ErrorApi } from '../api/cliente'
import type { Conversacion, TicketResumen } from '../api/tipos'
import { useSesion } from '../auth/Sesion'
import { Aviso, Boton, Cargando, InsigniaEstado } from '../componentes/ui'
import { esAbierto, hora, iniciales } from '../utilidades'

const CLAVE_CONVERSACION = 'udi.conversacion'

const SUGERENCIAS = [
  'No puedo entrar a mi correo institucional',
  'Quiero pedir prestada una laptop',
  'No hay internet en el laboratorio',
  '¿Qué necesito para recuperar mi correo?',
]
// Con cuenta personal solo está disponible el trámite de correo
const SUGERENCIAS_CUENTA_PERSONAL = [
  'No puedo entrar a mi correo institucional',
  'Olvidé la contraseña de mi correo del IPN',
  'Soy de nuevo ingreso y no tengo correo institucional',
]

export default function Asistente() {
  const { usuario } = useSesion()
  const [conv, setConv] = useState<Conversacion | null>(null)
  const [activas, setActivas] = useState<TicketResumen[]>([])
  const [texto, setTexto] = useState('')
  const [enEspera, setEnEspera] = useState<string | null>(null) // mensaje enviado, esperando respuesta
  const [subiendo, setSubiendo] = useState(false)
  const [error, setError] = useState('')
  const entrada = useRef<HTMLTextAreaElement>(null)
  const selectorArchivo = useRef<HTMLInputElement>(null)
  const final = useRef<HTMLDivElement>(null)

  const cargarActivas = useCallback(() => {
    api.get<TicketResumen[]>('/tickets/mios').then((t) => setActivas(t.filter((x) => esAbierto(x.estado)))).catch(() => {})
  }, [])

  // El estado se actualiza solo al llegar la respuesta, así que puede llamarse desde un efecto
  const nueva = useCallback(() => {
    api.post<Conversacion>('/conversaciones')
      .then((c) => {
        localStorage.setItem(CLAVE_CONVERSACION, String(c.id))
        setError('')
        setConv(c)
        setTexto('')
        entrada.current?.focus()
      })
      .catch((err) => setError(err instanceof ErrorApi ? err.message : 'No se pudo iniciar la conversación'))
  }, [])

  // Retoma la conversación guardada o abre una nueva
  useEffect(() => {
    cargarActivas()
    const id = localStorage.getItem(CLAVE_CONVERSACION)
    if (!id) return void nueva()
    api.get<Conversacion>(`/conversaciones/${id}`).then(setConv).catch(nueva)
  }, [nueva, cargarActivas])

  useEffect(() => {
    final.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [conv?.mensajes.length, enEspera])

  async function enviar(mensaje: string) {
    const limpio = mensaje.trim()
    if (!conv || !limpio || enEspera) return
    setError('')
    setTexto('')
    setEnEspera(limpio)
    try {
      const c = await api.post<Conversacion>(`/conversaciones/${conv.id}/mensajes`, { texto: limpio })
      setConv(c)
      if (c.ticket_folio) cargarActivas()
    } catch (err) {
      setTexto(limpio) // se conserva para reintentar
      setError(err instanceof ErrorApi ? err.message : 'No se pudo enviar el mensaje')
    } finally {
      setEnEspera(null)
      entrada.current?.focus()
    }
  }

  async function subir(archivo: File) {
    if (!conv) return
    setError('')
    setSubiendo(true)
    const datos = new FormData()
    datos.append('archivo', archivo)
    try {
      setConv(await api.post<Conversacion>(`/conversaciones/${conv.id}/evidencias`, datos))
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : 'No se pudo subir el archivo')
    } finally {
      setSubiendo(false)
      if (selectorArchivo.current) selectorArchivo.current.value = ''
    }
  }

  function alEnviar(e: FormEvent) {
    e.preventDefault()
    void enviar(texto)
  }

  if (!conv) return error ? <div className="p-6"><Aviso>{error}</Aviso></div> : <Cargando texto="Preparando al asistente…" />

  const activa = conv.estado === 'activa'
  const soloSaludo = conv.mensajes.length === 1

  return (
    <div className="mx-auto flex h-full max-w-7xl gap-4 p-0 sm:p-4">
      {/* Panel lateral (escritorio) */}
      <aside className="hidden w-72 shrink-0 flex-col gap-4 lg:flex">
        <div className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-escom-100">
          <div className="flex items-center gap-3">
            <div className="grid size-10 place-items-center rounded-full bg-escom-700 text-sm font-bold text-white">
              {iniciales(usuario?.nombre ?? '')}
            </div>
            <div className="min-w-0">
              <div className="truncate font-semibold text-escom-700">{usuario?.nombre}</div>
              <div className="truncate text-xs text-slate-500">{usuario?.correo}</div>
            </div>
          </div>
          <div className="mt-3 inline-block rounded-full bg-escom-50 px-2.5 py-0.5 text-xs text-slate-600 ring-1 ring-escom-100">
            Boleta: {usuario?.boleta_empleado}
          </div>
          <Boton onClick={nueva} className="mt-4 w-full"><Plus className="size-4" /> Nueva solicitud</Boton>
        </div>

        <div className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-escom-100">
          <h2 className="text-xs font-semibold tracking-wide text-slate-500 uppercase">Solicitudes activas</h2>
          <div className="mt-3 space-y-2">
            {activas.length === 0 && <p className="text-sm text-slate-400">No tienes solicitudes en curso.</p>}
            {activas.slice(0, 5).map((t) => (
              <Link key={t.folio} to={`/solicitudes/${t.folio}`} className="block rounded-xl p-2.5 ring-1 ring-escom-100 hover:bg-escom-50">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] text-slate-500">{t.folio}</span>
                  <InsigniaEstado estado={t.estado} />
                </div>
                <div className="mt-1 truncate text-sm font-medium text-escom-700">{t.servicio.nombre}</div>
              </Link>
            ))}
          </div>
        </div>
      </aside>

      {/* Conversación */}
      <section className="flex min-w-0 flex-1 flex-col overflow-hidden bg-white shadow-sm ring-escom-100 sm:rounded-2xl sm:ring-1">
        <header className="flex items-center gap-3 border-b border-escom-100 px-4 py-3">
          <div className="grid size-9 place-items-center rounded-full bg-turquesa-500 text-white"><Bot className="size-5" /></div>
          <div className="min-w-0 flex-1">
            <div className="font-semibold text-escom-700">Asistente UDI</div>
            <div className="flex items-center gap-1.5 text-xs text-slate-500">
              <span className="size-1.5 rounded-full bg-emerald-500" />
              {conv.servicio ? conv.servicio.nombre : 'En línea'}
            </div>
          </div>
          <Boton variante="secundario" onClick={nueva} className="lg:hidden" aria-label="Nueva solicitud"><Plus className="size-4" /></Boton>
        </header>

        <div className="flex-1 space-y-4 overflow-y-auto px-4 py-5" aria-live="polite">
          {conv.mensajes.map((m) =>
            m.emisor === 'asistente' ? (
              <div key={m.id} className="flex max-w-[85%] gap-2.5">
                <div className="mt-0.5 grid size-7 shrink-0 place-items-center rounded-full bg-turquesa-50 text-turquesa-600"><Bot className="size-4" /></div>
                <div>
                  <div className="rounded-2xl rounded-tl-sm bg-escom-50 px-4 py-2.5 text-sm whitespace-pre-line text-slate-700 ring-1 ring-escom-100">
                    {m.contenido}
                  </div>
                  <div className="mt-1 text-[11px] text-slate-400">{hora(m.creado_en)}</div>
                </div>
              </div>
            ) : (
              <div key={m.id} className="ml-auto flex max-w-[85%] flex-col items-end">
                <div className="rounded-2xl rounded-tr-sm bg-escom-700 px-4 py-2.5 text-sm whitespace-pre-line text-white">{m.contenido}</div>
                <div className="mt-1 text-[11px] text-slate-400">{hora(m.creado_en)}</div>
              </div>
            ),
          )}

          {enEspera && (
            <>
              <div className="ml-auto max-w-[85%] rounded-2xl rounded-tr-sm bg-escom-700/80 px-4 py-2.5 text-sm text-white">{enEspera}</div>
              <div className="flex gap-2.5">
                <div className="grid size-7 place-items-center rounded-full bg-turquesa-50 text-turquesa-600"><Bot className="size-4" /></div>
                <div className="flex items-center gap-1 rounded-2xl bg-escom-50 px-4 py-3 ring-1 ring-escom-100" aria-label="El asistente está escribiendo">
                  {[0, 150, 300].map((d) => (
                    <span key={d} className="size-1.5 animate-bounce rounded-full bg-turquesa-500" style={{ animationDelay: `${d}ms` }} />
                  ))}
                </div>
              </div>
            </>
          )}

          {conv.estado === 'ticket_generado' && conv.ticket_folio && (
            <div className="mx-auto max-w-md rounded-2xl bg-emerald-50 p-4 text-center ring-1 ring-emerald-200">
              <CheckCircle2 className="mx-auto size-8 text-emerald-600" />
              <div className="mt-2 font-semibold text-emerald-800">Solicitud registrada</div>
              <div className="font-mono text-sm text-emerald-700">{conv.ticket_folio}</div>
              <div className="mt-3 flex justify-center gap-2">
                <Link to={`/solicitudes/${conv.ticket_folio}`}><Boton variante="secundario">Ver seguimiento</Boton></Link>
                <Boton onClick={nueva}>Nueva solicitud</Boton>
              </div>
            </div>
          )}
          {conv.estado === 'abandonada' && (
            <div className="mx-auto max-w-md rounded-2xl bg-slate-50 p-4 text-center ring-1 ring-slate-200">
              <XCircle className="mx-auto size-7 text-slate-400" />
              <div className="mt-2 text-sm text-slate-600">Esta solicitud se canceló.</div>
              <Boton onClick={nueva} className="mt-3">Nueva solicitud</Boton>
            </div>
          )}
          <div ref={final} />
        </div>

        {activa && (
          <footer className="border-t border-escom-100 p-3">
            {error && <div className="mb-2"><Aviso>{error}</Aviso></div>}

            {soloSaludo && !enEspera && (
              <div className="mb-2 flex flex-wrap gap-2">
                {(usuario?.cuenta_verificada ? SUGERENCIAS : SUGERENCIAS_CUENTA_PERSONAL).map((s) => (
                  <button key={s} onClick={() => enviar(s)}
                    className="rounded-full bg-white px-3 py-1.5 text-xs text-escom-700 ring-1 ring-escom-100 hover:bg-turquesa-50 hover:ring-turquesa-500">
                    {s}
                  </button>
                ))}
              </div>
            )}

            {conv.esperando_confirmacion && !enEspera && (
              <div className="mb-2 flex flex-wrap gap-2">
                <Boton variante="acento" onClick={() => enviar('Sí, envíala')}><CheckCircle2 className="size-4" /> Sí, enviar solicitud</Boton>
                <Boton variante="secundario" onClick={() => entrada.current?.focus()}>Quiero cambiar algo</Boton>
              </div>
            )}

            <form onSubmit={alEnviar} className="flex items-end gap-2">
              <input ref={selectorArchivo} type="file" accept=".pdf,.jpg,.jpeg,.png" hidden
                onChange={(e) => e.target.files?.[0] && subir(e.target.files[0])} />
              <button type="button" onClick={() => selectorArchivo.current?.click()}
                disabled={!conv.servicio || subiendo || !!enEspera}
                title={conv.servicio ? 'Adjuntar documento (PDF, JPG o PNG)' : 'Primero cuéntame qué necesitas'}
                className="grid size-11 shrink-0 place-items-center rounded-xl text-slate-500 ring-1 ring-escom-100 hover:bg-escom-50 disabled:opacity-40"
                aria-label="Adjuntar documento">
                <Paperclip className={`size-5 ${subiendo ? 'animate-pulse' : ''}`} />
              </button>
              <textarea ref={entrada} value={texto} onChange={(e) => setTexto(e.target.value)} rows={1} maxLength={2000}
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void enviar(texto) } }}
                placeholder="Describe tu problema o solicitud…" disabled={!!enEspera}
                className="max-h-32 min-h-11 flex-1 resize-none rounded-xl border-0 bg-escom-50 px-3.5 py-2.5 text-sm ring-1 ring-escom-100 focus:bg-white focus:ring-2 focus:ring-turquesa-500 focus:outline-none" />
              <button type="submit" disabled={!texto.trim() || !!enEspera}
                className="grid size-11 shrink-0 place-items-center rounded-xl bg-turquesa-500 text-white hover:bg-turquesa-600 disabled:opacity-40"
                aria-label="Enviar">
                <SendHorizontal className="size-5" />
              </button>
            </form>
          </footer>
        )}
      </section>
    </div>
  )
}
