// Datos del detalle de un ticket, compartidos por el solicitante y el personal.

import { useCallback, useEffect, useMemo, useState } from 'react'

import { api } from '../api/cliente'
import type { TicketDetalle } from '../api/tipos'

interface CampoServicio {
  clave: string
  etiqueta: string
  opciones: { valor: string; etiqueta: string }[] | null
}
interface ServicioConCampos {
  clave: string
  nombre: string
  campos: CampoServicio[]
}

/** Carga el detalle del ticket y permite recargarlo o reemplazarlo tras una acción. */
export function useTicket(folio: string) {
  const [ticket, setTicket] = useState<TicketDetalle | null>(null)
  const [error, setError] = useState('')
  const cargar = useCallback(() => {
    api.get<TicketDetalle>(`/tickets/${folio}`).then(setTicket).catch((e) => setError(e.message))
  }, [folio])
  useEffect(cargar, [cargar])
  return { ticket, setTicket, error, cargar }
}

let cacheServicios: Promise<ServicioConCampos[]> | null = null

/** Los datos del servicio con sus nombres legibles y en el orden en que el asistente los pide. */
export function useDatosLegibles(ticket: TicketDetalle | null) {
  const [servicios, setServicios] = useState<ServicioConCampos[]>([])
  useEffect(() => {
    cacheServicios ??= api.get<ServicioConCampos[]>('/servicios')
    cacheServicios.then(setServicios).catch(() => { cacheServicios = null })
  }, [])

  return useMemo(() => {
    if (!ticket) return []
    const campos = servicios.find((s) => s.clave === ticket.servicio.clave)?.campos ?? []
    // La base de datos devuelve las claves en orden alfabético
    const posicion = (clave: string) => {
      const i = campos.findIndex((c) => c.clave === clave)
      return i === -1 ? campos.length : i
    }
    return Object.entries(ticket.datos)
      .sort(([a], [b]) => posicion(a) - posicion(b))
      .map(([clave, valor]) => {
        const campo = campos.find((c) => c.clave === clave)
        const visible = campo?.opciones?.find((o) => o.valor === valor)?.etiqueta ?? String(valor)
        return { etiqueta: campo?.etiqueta ?? clave, valor: visible }
      })
  }, [ticket, servicios])
}

