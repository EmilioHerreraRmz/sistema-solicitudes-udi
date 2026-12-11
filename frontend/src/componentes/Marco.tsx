import { LogOut, type LucideIcon } from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'

import { useSesion } from '../auth/Sesion'
import { iniciales } from '../utilidades'
import { Logo } from './ui'

export interface Enlace {
  a: string
  texto: string
  icono: LucideIcon
  exacto?: boolean
}

/** Estructura común: barra superior con navegación y, en celular, navegación inferior (RNF-03). */
export function Marco({ enlaces, subtitulo }: { enlaces: Enlace[]; subtitulo?: string }) {
  const { usuario, salir } = useSesion()

  return (
    <div className="flex h-full flex-col">
      <header className="bg-escom-700 text-white">
        <div className="mx-auto flex max-w-7xl items-center gap-3 px-4 py-2.5">
          <Logo claro />
          <nav className="ml-2 hidden gap-1 sm:flex">
            {enlaces.map(({ a, texto, icono: Icono, exacto }) => (
              <NavLink key={a} to={a} end={exacto}
                className={({ isActive }) =>
                  `flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                    isActive ? 'bg-white/15 text-white' : 'text-escom-100 hover:bg-white/10'
                  }`
                }>
                <Icono className="size-4" /> {texto}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-3">
            {/* Desde lg: en tabletas, con los cuatro enlaces del administrador, el nombre desbordaba la barra */}
            <div className="hidden text-right text-xs leading-tight lg:block">
              <div className="font-semibold">{usuario?.nombre}</div>
              <div className="text-escom-100">{subtitulo ?? usuario?.correo}</div>
            </div>
            <div className="grid size-8 place-items-center rounded-full bg-turquesa-500 text-xs font-bold">
              {iniciales(usuario?.nombre ?? '')}
            </div>
            <button onClick={salir} className="rounded-lg p-2 text-escom-100 hover:bg-white/10" aria-label="Cerrar sesión" title="Cerrar sesión">
              <LogOut className="size-4" />
            </button>
          </div>
        </div>
      </header>

      <main className="min-h-0 flex-1 overflow-y-auto">
        <Outlet />
      </main>

      {enlaces.length > 1 && (
        <nav className="grid border-t border-escom-100 bg-white sm:hidden" style={{ gridTemplateColumns: `repeat(${enlaces.length}, 1fr)` }}>
          {enlaces.map(({ a, texto, icono: Icono, exacto }) => (
            <NavLink key={a} to={a} end={exacto}
              className={({ isActive }) =>
                `flex flex-col items-center gap-0.5 py-2 text-xs font-medium ${isActive ? 'text-turquesa-600' : 'text-slate-500'}`
              }>
              <Icono className="size-5" /> {texto}
            </NavLink>
          ))}
        </nav>
      )}
    </div>
  )
}
