import { ArrowLeft, ArrowRightLeft, CheckCircle2, Hand, Mail, Phone, PlayCircle, ShieldAlert, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { api, ErrorApi } from '../../api/cliente'
import type { Area, EstadoTicket, TicketDetalle } from '../../api/tipos'
import { useSesion } from '../../auth/Sesion'
import { Comentarios, Dato, Documentos, HistorialActividad, LineaEstados } from '../../componentes/ticket'
import { useDatosLegibles, useTicket } from '../../componentes/useTicket'
import { Aviso, Boton, Cargando, claseEntrada, InsigniaEstado, Tarjeta } from '../../componentes/ui'
import { esAbierto, fechaHora } from '../../utilidades'

// Siguiente paso del ciclo de vida (la API valida las transiciones)
const SIGUIENTE: Partial<Record<EstadoTicket, { estado: EstadoTicket; texto: string; icono: typeof PlayCircle }>> = {
  en_revision: { estado: 'en_proceso', texto: 'Iniciar atención', icono: PlayCircle },
  en_proceso: { estado: 'concluida', texto: 'Marcar como concluida', icono: CheckCircle2 },
}

type Panel = 'ninguno' | 'cancelar' | 'reasignar'

export default function DetalleTicket() {
  const { folio = '' } = useParams()
  const { usuario } = useSesion()
  const { ticket, setTicket, error, cargar } = useTicket(folio)
  const datos = useDatosLegibles(ticket)
  const [nota, setNota] = useState('')
  const [panel, setPanel] = useState<Panel>('ninguno')
  const [areas, setAreas] = useState<Area[]>([])
  const [areaDestino, setAreaDestino] = useState('')
  const [enCurso, setEnCurso] = useState(false)
  const [errorAccion, setErrorAccion] = useState('')

  useEffect(() => {
    api.get<Area[]>('/areas').then(setAreas).catch(() => {})
  }, [])

  async function ejecutar(ruta: string, cuerpo?: unknown) {
    setEnCurso(true)
    setErrorAccion('')
    try {
      setTicket(await api.post<TicketDetalle>(`/tickets/${folio}${ruta}`, cuerpo))
      setNota('')
      setPanel('ninguno')
    } catch (e) {
      setErrorAccion(e instanceof ErrorApi ? e.message : 'No se pudo completar la acción')
    } finally {
      setEnCurso(false)
    }
  }

  if (error) return <div className="mx-auto max-w-5xl p-4"><Aviso>{error}</Aviso></div>
  if (!ticket) return <Cargando />

  const abierto = esAbierto(ticket.estado)
  const esMio = ticket.asignado?.id === usuario?.id
  const siguiente = SIGUIENTE[ticket.estado]
  const s = ticket.solicitante

  return (
    <div className="mx-auto max-w-5xl space-y-4 p-4">
      <Link to="/panel" className="inline-flex items-center gap-1 text-sm text-escom-700 hover:underline">
        <ArrowLeft className="size-4" /> Panel de operaciones
      </Link>

      <Tarjeta className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="font-mono text-xs text-slate-500">{ticket.folio} · {ticket.area.nombre}</div>
            <h1 className="text-lg font-bold text-escom-700">{ticket.servicio.nombre}</h1>
            <p className="mt-0.5 text-sm text-slate-600">{ticket.descripcion}</p>
          </div>
          <InsigniaEstado estado={ticket.estado} />
        </div>
        <LineaEstados estado={ticket.estado} historial={ticket.historial} />
      </Tarjeta>

      {/* Acciones (RF-11) */}
      {abierto && (
        <Tarjeta className="space-y-3 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-semibold text-escom-700">Atención</h2>
            <span className="text-xs text-slate-500">
              {ticket.asignado ? <>Atiende: <b className="text-slate-700">{esMio ? 'tú' : ticket.asignado.nombre}</b></> : 'Sin asignar'}
            </span>
          </div>

          {(ticket.estado !== 'recibida' || ticket.asignado) && (
            <textarea value={nota} onChange={(e) => setNota(e.target.value)} rows={2} maxLength={1000}
              placeholder={panel === 'cancelar' ? 'Motivo de la cancelación (obligatorio; se envía al solicitante)' : 'Nota para el solicitante (opcional; se incluye en el correo)'}
              className={`${claseEntrada} resize-none`} />
          )}

          {panel === 'reasignar' && (
            <div className="flex flex-wrap gap-2">
              <select value={areaDestino} onChange={(e) => setAreaDestino(e.target.value)} className={`${claseEntrada} w-auto flex-1`} aria-label="Área destino">
                <option value="">Elige el área destino…</option>
                {areas.filter((a) => a.id !== ticket.area.id).map((a) => <option key={a.clave} value={a.clave}>{a.nombre}</option>)}
              </select>
              <Boton disabled={!areaDestino} cargando={enCurso} onClick={() => ejecutar('/area', { area: areaDestino, nota: nota || null })}>
                Reasignar
              </Boton>
              <Boton variante="fantasma" onClick={() => setPanel('ninguno')}>Volver</Boton>
            </div>
          )}

          {panel === 'cancelar' && (
            <div className="flex flex-wrap gap-2">
              <Boton variante="peligro" disabled={!nota.trim()} cargando={enCurso}
                onClick={() => ejecutar('/estado', { estado: 'cancelada', nota })}>
                <XCircle className="size-4" /> Confirmar cancelación
              </Boton>
              <Boton variante="fantasma" onClick={() => setPanel('ninguno')}>Volver</Boton>
            </div>
          )}

          {panel === 'ninguno' && (
            <div className="flex flex-wrap gap-2">
              {!esMio && (
                <Boton cargando={enCurso} onClick={() => ejecutar('/tomar')}>
                  <Hand className="size-4" /> {ticket.estado === 'recibida' ? 'Tomar y revisar' : 'Tomar ticket'}
                </Boton>
              )}
              {siguiente && esMio && (
                <Boton variante="acento" cargando={enCurso} onClick={() => ejecutar('/estado', { estado: siguiente.estado, nota: nota || null })}>
                  <siguiente.icono className="size-4" /> {siguiente.texto}
                </Boton>
              )}
              <Boton variante="secundario" onClick={() => setPanel('reasignar')}><ArrowRightLeft className="size-4" /> Reasignar área</Boton>
              <Boton variante="peligro" onClick={() => setPanel('cancelar')}><XCircle className="size-4" /> Cancelar</Boton>
            </div>
          )}

          {errorAccion && <Aviso>{errorAccion}</Aviso>}
        </Tarjeta>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <Tarjeta className="p-5">
          <h2 className="font-semibold text-escom-700">Solicitante</h2>
          {!s.cuenta_verificada && (
            <div className="mt-3 flex items-start gap-2 rounded-xl bg-amber-50 px-3 py-2.5 text-xs text-amber-800 ring-1 ring-amber-200">
              <ShieldAlert className="mt-0.5 size-4 shrink-0" />
              <span><b>Cuenta personal: verificar identidad.</b> Entró sin su cuenta del IPN; confirma con la credencial o INE que sea el titular.</span>
            </div>
          )}
          <dl className="mt-3 space-y-3 text-sm">
            <Dato nombre="Nombre" valor={s.nombre} />
            <Dato nombre="Boleta o número de empleado" valor={s.boleta_empleado ?? '—'} />
            <Dato nombre="Correo institucional" valor={s.correo_ipn ?? 'Aún no tiene (nuevo ingreso)'} />
          </dl>
          <div className="mt-3 flex flex-wrap gap-2">
            <a href={`mailto:${s.correo}?subject=${encodeURIComponent(ticket.folio)}`}
              className="flex items-center gap-1.5 rounded-xl px-3 py-2 text-sm text-escom-700 ring-1 ring-escom-100 hover:bg-escom-50">
              <Mail className="size-4" /> {s.correo}
            </a>
            {s.telefono && (
              <a href={`tel:${s.telefono}`} className="flex items-center gap-1.5 rounded-xl px-3 py-2 text-sm text-escom-700 ring-1 ring-escom-100 hover:bg-escom-50">
                <Phone className="size-4" /> {s.telefono}
              </a>
            )}
          </div>
        </Tarjeta>

        <Tarjeta className="p-5">
          <h2 className="font-semibold text-escom-700">Datos de la solicitud</h2>
          <dl className="mt-3 space-y-3 text-sm">
            <Dato nombre="Registro" valor={fechaHora(ticket.creado_en)} />
            {datos.map((d) => <Dato key={d.etiqueta} nombre={d.etiqueta} valor={d.valor} />)}
          </dl>
          <Documentos evidencias={ticket.evidencias} onError={setErrorAccion} />
        </Tarjeta>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <HistorialActividad historial={ticket.historial} />
        <Comentarios folio={folio} comentarios={ticket.comentarios} alEnviar={cargar}
          vacio="Sin comentarios. Lo que escribas aquí lo ve el solicitante." />
      </div>
    </div>
  )
}
