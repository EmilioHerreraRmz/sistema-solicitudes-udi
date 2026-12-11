import { Bot, Table2 } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'

import { api } from '../../api/cliente'
import type { Metricas as DatosMetricas } from '../../api/tipos'
import { useSesion } from '../../auth/Sesion'
import { BarrasHorizontales, ColumnasAgrupadas, Leyenda, Linea, SERIE_1, SERIE_2 } from '../../componentes/graficas'
import { Aviso, Cargando, Tarjeta } from '../../componentes/ui'

const PERIODOS = [7, 30, 90] as const
const SERIES_VOLUMEN = [
  { nombre: 'Recibidos', color: SERIE_1 },
  { nombre: 'Concluidos', color: SERIE_2 },
]

const diaCorto = new Intl.DateTimeFormat('es-MX', { day: 'numeric', month: 'short', timeZone: 'UTC' })
const etiquetaDia = (iso: string) => diaCorto.format(new Date(iso))
const isoLocal = (d: Date) => new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 10)

export default function Metricas() {
  const { usuario } = useSesion()
  const [dias, setDias] = useState<(typeof PERIODOS)[number]>(30)
  const [datos, setDatos] = useState<DatosMetricas | null>(null)
  // Periodo de la última respuesta recibida: mientras no coincida con el elegido, se está cargando
  const [diasCargados, setDiasCargados] = useState<number | null>(null)
  const cargando = diasCargados !== dias
  const [error, setError] = useState('')
  const [verTabla, setVerTabla] = useState(false)

  useEffect(() => {
    const hasta = new Date()
    const desde = new Date(hasta.getTime() - (dias - 1) * 86_400_000)
    let vigente = true
    api.get<DatosMetricas>(`/metricas?desde=${isoLocal(desde)}&hasta=${isoLocal(hasta)}`)
      .then((m) => { if (vigente) { setDatos(m); setError('') } })
      .catch((e) => vigente && setError(e.message))
      .finally(() => vigente && setDiasCargados(dias))
    return () => { vigente = false }
  }, [dias])

  const alcance = usuario?.rol === 'administrador' ? 'Todas las áreas' : `Área: ${usuario?.areas.map((a) => a.nombre).join(', ')}`

  return (
    <div className="mx-auto max-w-7xl space-y-4 p-4">
      <div>
        <h1 className="text-xl font-bold text-escom-700">Métricas</h1>
        <p className="text-sm text-slate-500">{alcance}</p>
      </div>

      {/* Filtro de periodo: una fila, arriba de todo lo que afecta */}
      <div className="flex flex-wrap gap-2">
        {PERIODOS.map((d) => (
          <button key={d} onClick={() => setDias(d)}
            className={`rounded-full px-3 py-1.5 text-xs font-medium ring-1 ${
              dias === d ? 'bg-escom-700 text-white ring-escom-700' : 'bg-white text-escom-700 ring-escom-100 hover:ring-turquesa-500'
            }`}>
            Últimos {d} días
          </button>
        ))}
      </div>

      {error && <Aviso>{error}</Aviso>}
      {!datos && !error && <Cargando />}

      {datos && (
        // Al recargar se conserva lo anterior, atenuado, sin saltos
        <div className={`space-y-4 transition-opacity ${cargando ? 'opacity-50' : ''}`}>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Cifra titulo="Tickets en el periodo" valor={datos.total} />
            <Cifra titulo="Abiertos" valor={datos.abiertos} pie={`${datos.por_estado.recibida} sin revisar`} />
            <Cifra titulo="Concluidos hoy" valor={datos.concluidos_hoy} />
            <Cifra titulo="Tiempo de resolución"
              valor={datos.horas_resolucion.mediana !== null ? `${datos.horas_resolucion.mediana} h` : '—'}
              pie={datos.horas_resolucion.promedio !== null ? `mediana · promedio ${datos.horas_resolucion.promedio} h` : 'aún sin tickets concluidos'} />
          </div>

          <Tarjeta className="p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="font-semibold text-escom-700">Volumen de solicitudes</h2>
                <p className="text-xs text-slate-500">Tickets recibidos y concluidos por día</p>
              </div>
              <div className="flex items-center gap-4">
                <Leyenda series={SERIES_VOLUMEN} />
                <button onClick={() => setVerTabla((v) => !v)} className="flex items-center gap-1 text-xs text-turquesa-600 hover:underline">
                  <Table2 className="size-3.5" /> {verTabla ? 'Ver gráfica' : 'Ver tabla'}
                </button>
              </div>
            </div>
            <div className="mt-4">
              {verTabla ? (
                <div className="max-h-64 overflow-y-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="sticky top-0 bg-white text-xs text-slate-500">
                      <tr><th className="py-2">Día</th><th className="py-2 text-right">Recibidos</th><th className="py-2 text-right">Concluidos</th></tr>
                    </thead>
                    <tbody className="divide-y divide-escom-50 tabular-nums">
                      {datos.serie_diaria.map((d) => (
                        <tr key={d.fecha}><td className="py-1.5">{etiquetaDia(d.fecha)}</td><td className="text-right">{d.recibidos}</td><td className="text-right">{d.concluidos}</td></tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <ColumnasAgrupadas series={SERIES_VOLUMEN} etiqueta={etiquetaDia}
                  datos={datos.serie_diaria.map((d) => ({ clave: d.fecha, valores: [d.recibidos, d.concluidos] }))} />
              )}
            </div>
          </Tarjeta>

          <div className="grid gap-4 lg:grid-cols-2">
            <Tarjeta className="p-5">
              <h2 className="font-semibold text-escom-700">Tiempo promedio de resolución</h2>
              <p className="text-xs text-slate-500">Horas desde el registro hasta la conclusión, por semana</p>
              <div className="mt-4">
                {datos.horas_por_semana.length === 0 ? (
                  <p className="py-10 text-center text-sm text-slate-400">Aún no hay tickets concluidos en el periodo</p>
                ) : (
                  <Linea unidad="h" etiqueta={(s) => `Sem. ${etiquetaDia(s)}`}
                    datos={datos.horas_por_semana.map((s) => ({ clave: s.semana, valor: s.promedio, extra: String(s.tickets) }))}
                    detalle={(d) => `${d.extra} tickets concluidos`} />
                )}
              </div>
            </Tarjeta>

            <Tarjeta className="space-y-6 p-5">
              <div>
                <h2 className="mb-3 font-semibold text-escom-700">Por servicio</h2>
                <BarrasHorizontales datos={datos.por_servicio.map((d) => ({ nombre: d.nombre, valor: d.tickets, detalle: `${d.porcentaje}%` }))} />
              </div>
              {usuario?.rol === 'administrador' && (
                <div>
                  <h2 className="mb-3 font-semibold text-escom-700">Por área</h2>
                  <BarrasHorizontales datos={datos.por_area.map((d) => ({ nombre: d.nombre, valor: d.tickets, detalle: `${d.porcentaje}%` }))} />
                </div>
              )}
            </Tarjeta>
          </div>

          {datos.asistente && (
            <Tarjeta className="p-5">
              <h2 className="flex items-center gap-2 font-semibold text-escom-700"><Bot className="size-4" /> Asistente</h2>
              <p className="text-xs text-slate-500">Conversaciones iniciadas en el periodo</p>
              <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
                <Cifra titulo="Conversaciones" valor={datos.asistente.conversaciones} plano />
                <Cifra titulo="Terminaron en ticket" valor={`${datos.asistente.tasa_conversion}%`}
                  pie={`${datos.asistente.con_ticket} de ${datos.asistente.conversaciones}`} plano />
                <Cifra titulo="Mensajes fuera de alcance" valor={datos.asistente.mensajes_fuera_alcance}
                  pie={`de ${datos.asistente.mensajes_usuario} mensajes`} plano />
                <Cifra titulo="Confianza del clasificador"
                  valor={datos.asistente.confianza_promedio !== null ? `${Math.round(datos.asistente.confianza_promedio * 100)}%` : '—'}
                  pie="promedio" plano />
              </div>
            </Tarjeta>
          )}
        </div>
      )}
    </div>
  )
}

function Cifra({ titulo, valor, pie, plano = false }: { titulo: string; valor: ReactNode; pie?: string; plano?: boolean }) {
  const contenido = (
    <>
      <div className="text-xs text-slate-500">{titulo}</div>
      <div className="mt-1 text-2xl font-semibold text-escom-700 tabular-nums">{valor}</div>
      {pie && <div className="mt-0.5 text-xs text-slate-400">{pie}</div>}
    </>
  )
  return plano ? <div className="rounded-xl bg-escom-50 p-3.5">{contenido}</div> : <Tarjeta className="p-4">{contenido}</Tarjeta>
}
