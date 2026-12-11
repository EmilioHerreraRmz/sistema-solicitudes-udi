import type { EstadoTicket } from './api/tipos'

export const ESTADOS: Record<EstadoTicket, { nombre: string; descripcion: string; clases: string }> = {
  recibida: { nombre: 'Recibida', descripcion: 'Pendiente', clases: 'bg-amber-100 text-amber-800' },
  en_revision: { nombre: 'En revisión', descripcion: 'Diagnóstico', clases: 'bg-turquesa-100 text-turquesa-600' },
  en_proceso: { nombre: 'En proceso', descripcion: 'Atención', clases: 'bg-escom-100 text-escom-700' },
  concluida: { nombre: 'Concluida', descripcion: 'Resuelta', clases: 'bg-emerald-100 text-emerald-800' },
  cancelada: { nombre: 'Cancelada', descripcion: 'Rechazada', clases: 'bg-red-100 text-red-700' },
}

export const ORDEN_ESTADOS: EstadoTicket[] = ['recibida', 'en_revision', 'en_proceso', 'concluida']

export const esAbierto = (estado: EstadoTicket) => estado !== 'concluida' && estado !== 'cancelada'

const formatoFecha = new Intl.DateTimeFormat('es-MX', { day: 'numeric', month: 'short', year: 'numeric' })
const formatoFechaHora = new Intl.DateTimeFormat('es-MX', {
  day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
})
const formatoHora = new Intl.DateTimeFormat('es-MX', { hour: '2-digit', minute: '2-digit' })

export const fecha = (iso: string) => formatoFecha.format(new Date(iso))
export const fechaHora = (iso: string) => formatoFechaHora.format(new Date(iso))
export const hora = (iso: string) => formatoHora.format(new Date(iso))

export const iniciales = (nombre: string) =>
  nombre.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]!.toUpperCase()).join('')

export const tamano = (bytes: number) =>
  bytes < 1024 * 1024 ? `${Math.round(bytes / 1024)} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`
