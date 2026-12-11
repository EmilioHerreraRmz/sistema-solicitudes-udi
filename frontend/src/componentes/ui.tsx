import { AlertCircle, Layers, LoaderCircle } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'

import type { EstadoTicket } from '../api/tipos'
import { ESTADOS } from '../utilidades'

type Variante = 'primario' | 'acento' | 'secundario' | 'peligro' | 'fantasma'

const VARIANTES: Record<Variante, string> = {
  primario: 'bg-escom-700 text-white hover:bg-escom-800 disabled:bg-escom-600/50',
  acento: 'bg-turquesa-500 text-white hover:bg-turquesa-600 disabled:bg-turquesa-500/50',
  secundario: 'bg-white text-escom-700 ring-1 ring-escom-100 hover:bg-escom-50 disabled:text-slate-400',
  peligro: 'bg-white text-red-600 ring-1 ring-red-200 hover:bg-red-50',
  fantasma: 'text-escom-700 hover:bg-escom-100',
}

export function Boton({
  variante = 'primario',
  cargando = false,
  className = '',
  children,
  disabled,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Variante; cargando?: boolean }) {
  return (
    <button
      {...props}
      disabled={disabled || cargando}
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition-colors disabled:cursor-not-allowed ${VARIANTES[variante]} ${className}`}
    >
      {cargando && <LoaderCircle className="size-4 animate-spin" />}
      {children}
    </button>
  )
}

export function Logo({ claro = false }: { claro?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="grid size-9 place-items-center rounded-xl bg-turquesa-500 text-white shadow-sm">
        <Layers className="size-5" />
      </div>
      <div className="leading-tight">
        <div className={`font-bold tracking-tight ${claro ? 'text-white' : 'text-escom-700'}`}>ESCOM UDI</div>
        <div className={`text-[11px] ${claro ? 'text-turquesa-100' : 'text-slate-500'}`}>Unidad de Informática</div>
      </div>
    </div>
  )
}

export function InsigniaEstado({ estado }: { estado: EstadoTicket }) {
  const e = ESTADOS[estado]
  return <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${e.clases}`}>{e.nombre}</span>
}

export function Tarjeta({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-2xl bg-white shadow-sm ring-1 ring-escom-100 ${className}`}>{children}</div>
}

export function Cargando({ texto = 'Cargando…' }: { texto?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 p-8 text-sm text-slate-500">
      <LoaderCircle className="size-4 animate-spin" /> {texto}
    </div>
  )
}

export function Aviso({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="flex items-start gap-2 rounded-xl bg-red-50 px-3 py-2.5 text-sm text-red-700 ring-1 ring-red-100">
      <AlertCircle className="mt-0.5 size-4 shrink-0" />
      <span>{children}</span>
    </div>
  )
}

export function Campo({
  etiqueta,
  ayuda,
  children,
}: {
  etiqueta: string
  ayuda?: string
  children: ReactNode
}) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-xs font-semibold tracking-wide text-slate-600 uppercase">{etiqueta}</span>
      {children}
      {ayuda && <span className="mt-1 block text-xs text-slate-500">{ayuda}</span>}
    </label>
  )
}

export const claseEntrada =
  'w-full rounded-xl border-0 bg-escom-50 px-3.5 py-2.5 text-sm ring-1 ring-escom-100 placeholder:text-slate-400 focus:bg-white focus:ring-2 focus:ring-turquesa-500 focus:outline-none'
