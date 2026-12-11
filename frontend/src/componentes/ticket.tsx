// Piezas del detalle de un ticket compartidas por el solicitante y el personal.

import { Check, FileText, MessageSquare, X } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { abrirArchivo, api, ErrorApi } from '../api/cliente'
import type { Comentario, EstadoTicket, Evidencia, Historial } from '../api/tipos'
import { ESTADOS, fecha, fechaHora, ORDEN_ESTADOS, tamano } from '../utilidades'
import { Aviso, Boton, Tarjeta } from './ui'

export function Dato({ nombre, valor }: { nombre: string; valor: string }) {
  return (
    <div>
      <dt className="text-xs text-slate-500">{nombre}</dt>
      <dd className="font-medium break-words text-slate-800">{valor}</dd>
    </div>
  )
}

/** Avance del ticket; una cancelación se muestra en el punto donde ocurrió. */
export function LineaEstados({ estado, historial }: { estado: EstadoTicket; historial: Historial[] }) {
  const alcanzados = new Set(historial.map((h) => h.estado_nuevo))
  const pasos: EstadoTicket[] = estado === 'cancelada'
    ? [...ORDEN_ESTADOS.filter((e) => alcanzados.has(e)), 'cancelada']
    : ORDEN_ESTADOS
  const actual = pasos.indexOf(estado)

  return (
    <ol className="mt-5 flex items-start">
      {pasos.map((e, i) => {
        const hecho = i < actual || (i === actual && (e === 'concluida' || e === 'cancelada'))
        const enCurso = i === actual && !hecho
        const cancel = e === 'cancelada'
        return (
          <li key={e} className="relative flex flex-1 flex-col items-center text-center">
            {i > 0 && <span className={`absolute top-4 right-1/2 h-0.5 w-full ${i <= actual ? 'bg-turquesa-500' : 'bg-escom-100'}`} />}
            <span className={`relative grid size-8 place-items-center rounded-full ring-4 ring-white ${
              cancel ? 'bg-red-500 text-white' : hecho ? 'bg-turquesa-500 text-white' : enCurso ? 'bg-white text-turquesa-600' : 'bg-escom-50 text-slate-400'
            } ${enCurso ? 'outline-2 outline-turquesa-500' : ''}`}>
              {cancel ? <X className="size-4" /> : hecho ? <Check className="size-4" /> : <span className="text-xs font-bold">{i + 1}</span>}
            </span>
            <span className={`mt-1.5 text-[11px] font-semibold sm:text-xs ${enCurso || hecho ? 'text-escom-700' : 'text-slate-400'}`}>
              {ESTADOS[e].nombre}
            </span>
            <span className="hidden text-[10px] text-slate-400 sm:block">{ESTADOS[e].descripcion}</span>
          </li>
        )
      })}
    </ol>
  )
}

export function Documentos({ evidencias, onError }: { evidencias: Evidencia[]; onError: (m: string) => void }) {
  if (evidencias.length === 0) return null
  return (
    <div className="mt-4 space-y-2">
      <div className="text-xs font-semibold tracking-wide text-slate-500 uppercase">Documentos</div>
      {evidencias.map((ev) => (
        <button key={ev.id} onClick={() => abrirArchivo(`/evidencias/${ev.id}/archivo`).catch((e) => onError(e.message))}
          className="flex w-full items-center gap-2 rounded-xl p-2.5 text-left text-sm ring-1 ring-escom-100 hover:bg-escom-50">
          <FileText className="size-4 shrink-0 text-turquesa-600" />
          <span className="min-w-0 flex-1">
            <span className="block truncate">{ev.nombre_archivo}</span>
            {ev.requisito && <span className="block text-xs text-slate-400">{ev.requisito.nombre}</span>}
          </span>
          <span className="text-xs text-slate-400">{tamano(ev.tamano_bytes)}</span>
        </button>
      ))}
    </div>
  )
}

function textoHistorial(h: Historial) {
  if (h.estado_anterior === null) return 'Solicitud recibida y registrada en el sistema'
  if (h.estado_anterior === h.estado_nuevo) return `Actualización${h.usuario ? ` · ${h.usuario.nombre}` : ''}`
  return `${ESTADOS[h.estado_nuevo].nombre}${h.usuario ? ` · ${h.usuario.nombre}` : ''}`
}

export function HistorialActividad({ historial }: { historial: Historial[] }) {
  return (
    <Tarjeta className="p-5">
      <h3 className="font-semibold text-escom-700">Historial de actividad</h3>
      <ol className="mt-3 space-y-3 border-l-2 border-escom-100 pl-4">
        {[...historial].reverse().map((h, i) => (
          <li key={i} className="relative text-sm">
            <span className="absolute top-1.5 -left-[21px] size-2.5 rounded-full bg-turquesa-500 ring-4 ring-white" />
            <div className="text-[11px] text-slate-400">{fechaHora(h.creado_en)}</div>
            <div className="text-slate-700">{textoHistorial(h)}</div>
            {h.nota && <div className="text-slate-500">{h.nota}</div>}
          </li>
        ))}
      </ol>
    </Tarjeta>
  )
}

export function Comentarios({
  folio, comentarios, alEnviar, vacio,
}: { folio: string; comentarios: Comentario[]; alEnviar: () => void; vacio: string }) {
  const [texto, setTexto] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')

  async function enviar(e: FormEvent) {
    e.preventDefault()
    if (!texto.trim()) return
    setEnviando(true)
    setError('')
    try {
      await api.post(`/tickets/${folio}/comentarios`, { texto })
      setTexto('')
      alEnviar()
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : 'No se pudo enviar el comentario')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <Tarjeta className="p-5">
      <h3 className="flex items-center gap-2 font-semibold text-escom-700"><MessageSquare className="size-4" /> Comentarios</h3>
      <div className="mt-3 space-y-3">
        {comentarios.length === 0 && <p className="text-sm text-slate-400">{vacio}</p>}
        {comentarios.map((c) => (
          <div key={c.id} className="rounded-xl bg-escom-50 px-3.5 py-2.5 text-sm ring-1 ring-escom-100">
            <div className="flex justify-between gap-2 text-xs">
              <span className="font-semibold text-escom-700">{c.autor.nombre}</span>
              <span className="text-slate-400">{fecha(c.creado_en)}</span>
            </div>
            <p className="mt-1 whitespace-pre-line text-slate-700">{c.texto}</p>
          </div>
        ))}
      </div>
      {error && <div className="mt-3"><Aviso>{error}</Aviso></div>}
      <form onSubmit={enviar} className="mt-3 flex gap-2">
        <input value={texto} onChange={(e) => setTexto(e.target.value)} maxLength={2000} placeholder="Agregar comentario…"
          className="min-w-0 flex-1 rounded-xl border-0 bg-escom-50 px-3.5 py-2.5 text-sm ring-1 ring-escom-100 focus:bg-white focus:ring-2 focus:ring-turquesa-500 focus:outline-none" />
        <Boton type="submit" cargando={enviando} disabled={!texto.trim()}>Enviar</Boton>
      </form>
    </Tarjeta>
  )
}
