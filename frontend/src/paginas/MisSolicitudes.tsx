import { ArrowLeft, Inbox } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { api } from '../api/cliente'
import type { TicketResumen } from '../api/tipos'
import { Comentarios, Dato, Documentos, HistorialActividad, LineaEstados } from '../componentes/ticket'
import { useDatosLegibles, useTicket } from '../componentes/useTicket'
import { Aviso, Boton, Cargando, InsigniaEstado, Tarjeta } from '../componentes/ui'
import { fechaHora } from '../utilidades'

export default function MisSolicitudes() {
  const { folio } = useParams()
  const [tickets, setTickets] = useState<TicketResumen[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.get<TicketResumen[]>('/tickets/mios').then(setTickets).catch((e) => setError(e.message))
  }, [folio])

  return (
    <div className="mx-auto flex h-full max-w-7xl gap-4 p-4">
      <section className={`w-full shrink-0 flex-col lg:flex lg:w-80 ${folio ? 'hidden' : 'flex'}`}>
        <h1 className="text-xl font-bold text-escom-700">Mis solicitudes</h1>
        <p className="text-sm text-slate-500">Seguimiento de tus tickets de servicio</p>
        <div className="mt-4 min-h-0 flex-1 space-y-2 overflow-y-auto pb-4">
          {error && <Aviso>{error}</Aviso>}
          {!tickets && !error && <Cargando />}
          {tickets?.length === 0 && (
            <Tarjeta className="p-6 text-center">
              <Inbox className="mx-auto size-8 text-slate-300" />
              <p className="mt-2 text-sm text-slate-500">Aún no tienes solicitudes.</p>
              <Link to="/asistente"><Boton className="mt-3">Hablar con el asistente</Boton></Link>
            </Tarjeta>
          )}
          {tickets?.map((t) => (
            <Link key={t.folio} to={`/solicitudes/${t.folio}`}
              className={`block rounded-2xl bg-white p-3.5 shadow-sm ring-1 transition ${
                t.folio === folio ? 'ring-2 ring-turquesa-500' : 'ring-escom-100 hover:ring-turquesa-500/50'
              }`}>
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[11px] text-slate-500">{t.folio}</span>
                <InsigniaEstado estado={t.estado} />
              </div>
              <div className="mt-1.5 font-semibold text-escom-700">{t.servicio.nombre}</div>
              <div className="line-clamp-2 text-sm text-slate-500">{t.descripcion}</div>
              <div className="mt-2 text-[11px] text-slate-400">{fechaHora(t.creado_en)}</div>
            </Link>
          ))}
        </div>
      </section>

      <section className={`min-w-0 flex-1 overflow-y-auto pb-4 ${folio ? 'block' : 'hidden lg:block'}`}>
        {folio ? <Detalle key={folio} folio={folio} /> : (
          <Tarjeta className="grid h-64 place-items-center text-sm text-slate-400">Selecciona una solicitud para ver su avance</Tarjeta>
        )}
      </section>
    </div>
  )
}

function Detalle({ folio }: { folio: string }) {
  const navegar = useNavigate()
  const { ticket, error, cargar } = useTicket(folio)
  const datos = useDatosLegibles(ticket)
  const [errorArchivo, setErrorArchivo] = useState('')

  if (error) return <Aviso>{error}</Aviso>
  if (!ticket) return <Cargando />

  return (
    <div className="space-y-4">
      <button onClick={() => navegar('/solicitudes')} className="flex items-center gap-1 text-sm text-escom-700 lg:hidden">
        <ArrowLeft className="size-4" /> Mis solicitudes
      </button>

      <Tarjeta className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="font-mono text-xs text-slate-500">{ticket.folio}</div>
            <h2 className="text-lg font-bold text-escom-700">{ticket.servicio.nombre}</h2>
          </div>
          <InsigniaEstado estado={ticket.estado} />
        </div>
        <LineaEstados estado={ticket.estado} historial={ticket.historial} />
      </Tarjeta>

      <div className="grid gap-4 xl:grid-cols-2">
        <Tarjeta className="p-5">
          <h3 className="font-semibold text-escom-700">Detalles</h3>
          <dl className="mt-3 space-y-3 text-sm">
            <Dato nombre="Área" valor={ticket.area.nombre} />
            <Dato nombre="Atiende" valor={ticket.asignado?.nombre ?? 'Aún sin asignar'} />
            <Dato nombre="Fecha de registro" valor={fechaHora(ticket.creado_en)} />
            {datos.map((d) => <Dato key={d.etiqueta} nombre={d.etiqueta} valor={d.valor} />)}
            <Dato nombre="Descripción" valor={ticket.descripcion} />
          </dl>
          {errorArchivo && <div className="mt-3"><Aviso>{errorArchivo}</Aviso></div>}
          <Documentos evidencias={ticket.evidencias} onError={setErrorArchivo} />
        </Tarjeta>
        <HistorialActividad historial={ticket.historial} />
      </div>

      <Comentarios folio={folio} comentarios={ticket.comentarios} alEnviar={cargar}
        vacio="Sin comentarios. Escribe si necesitas aclarar algo con la UDI." />
    </div>
  )
}
