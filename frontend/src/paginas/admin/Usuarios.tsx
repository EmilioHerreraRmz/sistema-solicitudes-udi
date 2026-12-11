import { Search, UserPlus } from 'lucide-react'
import { useCallback, useEffect, useState, type FormEvent } from 'react'

import { api, ErrorApi } from '../../api/cliente'
import type { Area, Rol, UsuarioAdmin } from '../../api/tipos'
import { useSesion } from '../../auth/Sesion'
import { Aviso, Boton, Campo, Cargando, claseEntrada, Tarjeta } from '../../componentes/ui'
import { iniciales } from '../../utilidades'

const ROLES: { valor: Rol; nombre: string }[] = [
  { valor: 'solicitante', nombre: 'Solicitante' },
  { valor: 'personal', nombre: 'Personal UDI' },
  { valor: 'administrador', nombre: 'Administrador' },
]
const nombreRol = (r: Rol) => ROLES.find((x) => x.valor === r)!.nombre

export default function Usuarios() {
  const [usuarios, setUsuarios] = useState<UsuarioAdmin[] | null>(null)
  const [areas, setAreas] = useState<Area[]>([])
  const [texto, setTexto] = useState('')
  const [rol, setRol] = useState('')
  const [area, setArea] = useState('')
  const [registrando, setRegistrando] = useState(false)
  const [editando, setEditando] = useState<number | null>(null)

  const buscar = useCallback(() => {
    const p = new URLSearchParams()
    if (texto.trim()) p.set('q', texto.trim())
    if (rol) p.set('rol', rol)
    if (area) p.set('area', area)
    api.get<UsuarioAdmin[]>(`/admin/usuarios?${p}`).then(setUsuarios).catch(() => {})
  }, [texto, rol, area])

  useEffect(() => {
    const t = setTimeout(buscar, 250) // espera a que termine de escribir
    return () => clearTimeout(t)
  }, [buscar])
  useEffect(() => {
    api.get<Area[]>('/areas').then(setAreas).catch(() => {})
  }, [])

  return (
    <div className="mx-auto max-w-5xl space-y-4 p-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-escom-700">Usuarios</h1>
          <p className="text-sm text-slate-500">Los alumnos y docentes se registran solos. El personal se pre-registra aquí por correo.</p>
        </div>
        {!registrando && <Boton onClick={() => setRegistrando(true)}><UserPlus className="size-4" /> Pre-registrar personal</Boton>}
      </div>

      {registrando && <FormPreregistro areas={areas} onListo={() => { setRegistrando(false); buscar() }} onCancelar={() => setRegistrando(false)} />}

      <div className="flex flex-wrap gap-2">
        <div className="relative min-w-56 flex-1">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
          <input value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Buscar por nombre o correo" className={`${claseEntrada} pl-9`} aria-label="Buscar usuario" />
        </div>
        <select value={rol} onChange={(e) => setRol(e.target.value)} className={`${claseEntrada} w-auto`} aria-label="Filtrar por rol">
          <option value="">Todos los roles</option>
          {ROLES.map((r) => <option key={r.valor} value={r.valor}>{r.nombre}</option>)}
        </select>
        <select value={area} onChange={(e) => setArea(e.target.value)} className={`${claseEntrada} w-auto`} aria-label="Filtrar por área">
          <option value="">Todas las áreas</option>
          {areas.map((a) => <option key={a.clave} value={a.clave}>{a.nombre}</option>)}
        </select>
      </div>

      {!usuarios ? <Cargando /> : (
        <Tarjeta className="divide-y divide-escom-50">
          {usuarios.length === 0 && <p className="p-6 text-center text-sm text-slate-400">Sin resultados</p>}
          {usuarios.map((u) => editando === u.id
            ? <FormEdicion key={u.id} usuario={u} areas={areas} onListo={() => { setEditando(null); buscar() }} onCancelar={() => setEditando(null)} />
            : <FilaUsuario key={u.id} usuario={u} onEditar={() => setEditando(u.id)} />)}
        </Tarjeta>
      )}
      {usuarios?.length === 100 && <p className="text-center text-xs text-slate-400">Se muestran los primeros 100; afina la búsqueda.</p>}
    </div>
  )
}

function FilaUsuario({ usuario: u, onEditar }: { usuario: UsuarioAdmin; onEditar: () => void }) {
  return (
    <div className={`flex flex-wrap items-center gap-3 p-3.5 ${u.activo ? '' : 'opacity-60'}`}>
      <div className="grid size-9 shrink-0 place-items-center rounded-full bg-escom-100 text-xs font-bold text-escom-700">{iniciales(u.nombre)}</div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="font-semibold text-slate-800">{u.nombre}</span>
          {!u.registrado && <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] text-amber-800">Pre-registrado · no ha entrado</span>}
          {u.registrado && !u.cuenta_verificada && <span className="rounded-full bg-turquesa-50 px-2 py-0.5 text-[11px] text-turquesa-600">Cuenta personal</span>}
          {!u.activo && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] text-slate-500">Desactivado</span>}
        </div>
        <div className="truncate text-xs text-slate-500">
          {u.correo}{u.correo_institucional ? ` · declaró ${u.correo_institucional}` : ''}
        </div>
      </div>
      <div className="text-right text-xs">
        <div className="font-medium text-escom-700">{nombreRol(u.rol)}</div>
        {u.areas.length > 0 && <div className="text-slate-500">{u.areas.map((a) => a.nombre).join(', ')}</div>}
      </div>
      <Boton variante="secundario" onClick={onEditar}>Editar</Boton>
    </div>
  )
}

function SelectorAreas({ areas, elegidas, onCambio }: { areas: Area[]; elegidas: string[]; onCambio: (a: string[]) => void }) {
  return (
    <div className="flex flex-wrap gap-2">
      {areas.map((a) => {
        const activa = elegidas.includes(a.clave)
        return (
          <button key={a.clave} type="button" onClick={() => onCambio(activa ? elegidas.filter((x) => x !== a.clave) : [...elegidas, a.clave])}
            className={`rounded-full px-3 py-1.5 text-xs font-medium ring-1 ${activa ? 'bg-turquesa-500 text-white ring-turquesa-500' : 'bg-white text-escom-700 ring-escom-100'}`}
            aria-pressed={activa}>
            {a.nombre}
          </button>
        )
      })}
    </div>
  )
}

function FormPreregistro({ areas, onListo, onCancelar }: { areas: Area[]; onListo: () => void; onCancelar: () => void }) {
  const [correo, setCorreo] = useState('')
  const [nombre, setNombre] = useState('')
  const [rol, setRol] = useState<Rol>('personal')
  const [elegidas, setElegidas] = useState<string[]>([])
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)

  async function guardar(e: FormEvent) {
    e.preventDefault()
    setEnviando(true)
    setError('')
    try {
      await api.post('/admin/usuarios', { correo, nombre, rol, areas: rol === 'personal' ? elegidas : [] })
      onListo()
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : 'No se pudo registrar')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <Tarjeta className="p-5">
      <form onSubmit={guardar} className="space-y-3">
        <h2 className="font-semibold text-escom-700">Pre-registrar personal</h2>
        <p className="text-xs text-slate-500">La persona entrará con su cuenta de Google y ya tendrá su rol y áreas.</p>
        <div className="grid gap-3 sm:grid-cols-2">
          <Campo etiqueta="Correo institucional" ayuda="Auxiliares de servicio social pueden usar @alumno.ipn.mx.">
            <input type="email" value={correo} onChange={(e) => setCorreo(e.target.value)} required className={claseEntrada} placeholder="nombre@ipn.mx" />
          </Campo>
          <Campo etiqueta="Nombre completo">
            <input value={nombre} onChange={(e) => setNombre(e.target.value)} required minLength={3} className={claseEntrada} />
          </Campo>
          <Campo etiqueta="Rol">
            <select value={rol} onChange={(e) => setRol(e.target.value as Rol)} className={claseEntrada}>
              <option value="personal">Personal UDI</option>
              <option value="administrador">Administrador (solo @ipn.mx)</option>
            </select>
          </Campo>
        </div>
        {rol === 'personal' && (
          <Campo etiqueta="Áreas que atiende">
            <SelectorAreas areas={areas} elegidas={elegidas} onCambio={setElegidas} />
          </Campo>
        )}
        {error && <Aviso>{error}</Aviso>}
        <div className="flex gap-2">
          <Boton type="submit" cargando={enviando} disabled={rol === 'personal' && elegidas.length === 0}>Registrar</Boton>
          <Boton type="button" variante="fantasma" onClick={onCancelar}>Cancelar</Boton>
        </div>
      </form>
    </Tarjeta>
  )
}

function FormEdicion({ usuario, areas, onListo, onCancelar }: { usuario: UsuarioAdmin; areas: Area[]; onListo: () => void; onCancelar: () => void }) {
  const { usuario: yo } = useSesion()
  const [rol, setRol] = useState<Rol>(usuario.rol)
  const [elegidas, setElegidas] = useState(usuario.areas.map((a) => a.clave))
  const [activo, setActivo] = useState(usuario.activo)
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)
  const soyYo = yo?.id === usuario.id

  async function guardar(e: FormEvent) {
    e.preventDefault()
    setEnviando(true)
    setError('')
    try {
      await api.patch(`/admin/usuarios/${usuario.id}`, { rol, activo, areas: rol === 'personal' ? elegidas : [] })
      onListo()
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : 'No se pudo guardar')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <form onSubmit={guardar} className="space-y-3 bg-escom-50 p-4">
      <div>
        <div className="font-semibold text-escom-700">{usuario.nombre}</div>
        <div className="text-xs text-slate-500">{usuario.correo}</div>
      </div>
      <div className="flex flex-wrap items-end gap-4">
        <Campo etiqueta="Rol">
          <select value={rol} onChange={(e) => setRol(e.target.value as Rol)} disabled={soyYo} className={`${claseEntrada} w-auto`}>
            {ROLES.map((r) => <option key={r.valor} value={r.valor}>{r.nombre}</option>)}
          </select>
        </Campo>
        <label className="flex items-center gap-2 pb-2.5 text-sm text-slate-700">
          <input type="checkbox" checked={activo} onChange={(e) => setActivo(e.target.checked)} disabled={soyYo} className="accent-turquesa-500" /> Cuenta activa
        </label>
      </div>
      {soyYo && <p className="text-xs text-slate-500">No puedes cambiar tu propio rol ni desactivar tu cuenta.</p>}
      {rol === 'personal' && (
        <Campo etiqueta="Áreas que atiende" ayuda="Si le quitas un área, sus tickets abiertos de esa área regresan a la bandeja.">
          <SelectorAreas areas={areas} elegidas={elegidas} onCambio={setElegidas} />
        </Campo>
      )}
      {error && <Aviso>{error}</Aviso>}
      <div className="flex gap-2">
        <Boton type="submit" cargando={enviando} disabled={rol === 'personal' && elegidas.length === 0}>Guardar</Boton>
        <Boton type="button" variante="fantasma" onClick={onCancelar}>Cancelar</Boton>
      </div>
    </form>
  )
}
