import { ChevronDown, FileText, ListPlus, Pencil, Plus, Trash2 } from 'lucide-react'
import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from 'react'

import { api, ErrorApi } from '../../api/cliente'
import type { Area, Articulo, Autollenado, CampoAdmin, Opcion, Requisito, ServicioAdmin, TipoCampo } from '../../api/tipos'
import { Aviso, Boton, Campo, Cargando, claseEntrada, Tarjeta } from '../../componentes/ui'
import { fecha } from '../../utilidades'

const TIPOS: { valor: TipoCampo; nombre: string }[] = [
  { valor: 'texto', nombre: 'Texto' },
  { valor: 'numero', nombre: 'Número' },
  { valor: 'fecha', nombre: 'Fecha' },
  { valor: 'hora', nombre: 'Hora' },
  { valor: 'opcion', nombre: 'Opción' },
]
const FORMATOS = ['pdf', 'jpg', 'png']
const AUTOLLENADO: { valor: Autollenado; nombre: string }[] = [
  { valor: 'correo_contacto', nombre: 'Se llena con el correo personal de acceso' },
  { valor: 'correo_institucional', nombre: 'Se llena con el correo institucional' },
]

/** Ejecuta una llamada a la API mostrando su error; devuelve true si salió bien. */
function useAccion() {
  const [error, setError] = useState('')
  const [enCurso, setEnCurso] = useState(false)
  const ejecutar = useCallback(async (accion: () => Promise<unknown>) => {
    setEnCurso(true)
    setError('')
    try {
      await accion()
      return true
    } catch (e) {
      setError(e instanceof ErrorApi ? e.message : 'No se pudo guardar')
      return false
    } finally {
      setEnCurso(false)
    }
  }, [])
  return { error, enCurso, ejecutar, setError }
}

export default function Conocimiento() {
  const [pestana, setPestana] = useState<'servicios' | 'articulos'>('servicios')
  return (
    <div className="mx-auto max-w-5xl space-y-4 p-4">
      <div>
        <h1 className="text-xl font-bold text-escom-700">Base de conocimiento</h1>
        <p className="text-sm text-slate-500">Lo que el asistente sabe y pregunta. Los cambios aplican de inmediato, sin tocar código.</p>
      </div>
      <div className="flex gap-2">
        {(['servicios', 'articulos'] as const).map((p) => (
          <button key={p} onClick={() => setPestana(p)}
            className={`rounded-full px-4 py-1.5 text-sm font-medium ring-1 ${
              pestana === p ? 'bg-escom-700 text-white ring-escom-700' : 'bg-white text-escom-700 ring-escom-100'
            }`}>
            {p === 'servicios' ? 'Servicios' : 'Artículos'}
          </button>
        ))}
      </div>
      {pestana === 'servicios' ? <Servicios /> : <Articulos />}
    </div>
  )
}

// ---------------------------------------------------------------------
// Servicios
// ---------------------------------------------------------------------

function Servicios() {
  const [servicios, setServicios] = useState<ServicioAdmin[] | null>(null)
  const [areas, setAreas] = useState<Area[]>([])
  const [creando, setCreando] = useState(false)

  const recargar = useCallback(() => {
    api.get<ServicioAdmin[]>('/admin/servicios').then(setServicios).catch(() => {})
  }, [])
  useEffect(() => {
    recargar()
    api.get<Area[]>('/areas').then(setAreas).catch(() => {})
  }, [recargar])

  if (!servicios) return <Cargando />
  return (
    <div className="space-y-3">
      {servicios.map((s) => <TarjetaServicio key={s.id} servicio={s} areas={areas} recargar={recargar} />)}
      {creando ? (
        <FormServicio areas={areas} onListo={() => { setCreando(false); recargar() }} onCancelar={() => setCreando(false)} />
      ) : (
        <Boton variante="secundario" onClick={() => setCreando(true)}><Plus className="size-4" /> Nuevo servicio</Boton>
      )}
    </div>
  )
}

function FormServicio({ servicio, areas, onListo, onCancelar }: {
  servicio?: ServicioAdmin; areas: Area[]; onListo: () => void; onCancelar: () => void
}) {
  const [clave, setClave] = useState('')
  const [nombre, setNombre] = useState(servicio?.nombre ?? '')
  const [descripcion, setDescripcion] = useState(servicio?.descripcion ?? '')
  const [area, setArea] = useState(servicio?.area?.clave ?? '')
  const [permitePersonal, setPermitePersonal] = useState(servicio?.permite_cuenta_personal ?? false)
  const { error, enCurso, ejecutar } = useAccion()

  async function guardar(e: FormEvent) {
    e.preventDefault()
    const datos = { nombre, descripcion, area: area || null, permite_cuenta_personal: permitePersonal }
    const ok = await ejecutar(() => servicio
      ? api.patch(`/admin/servicios/${servicio.clave}`, datos)
      : api.post('/admin/servicios', { ...datos, clave }))
    if (ok) onListo()
  }

  return (
    <Tarjeta className="p-5">
      <form onSubmit={guardar} className="space-y-3">
        <h3 className="font-semibold text-escom-700">{servicio ? 'Editar servicio' : 'Nuevo servicio'}</h3>
        <div className="grid gap-3 sm:grid-cols-2">
          {!servicio && (
            <Campo etiqueta="Clave" ayuda="Minúsculas y guion bajo; no se puede cambiar después.">
              <input value={clave} onChange={(e) => setClave(e.target.value.toLowerCase())} required pattern="[a-z][a-z0-9_]{1,29}" className={claseEntrada} placeholder="impresion" />
            </Campo>
          )}
          <Campo etiqueta="Nombre">
            <input value={nombre} onChange={(e) => setNombre(e.target.value)} required minLength={3} className={claseEntrada} />
          </Campo>
          <Campo etiqueta="Área responsable" ayuda="Vacío si la decide un campo de opción (como en soporte).">
            <select value={area} onChange={(e) => setArea(e.target.value)} className={claseEntrada}>
              <option value="">Definida por un campo de opción</option>
              {areas.map((a) => <option key={a.clave} value={a.clave}>{a.nombre}</option>)}
            </select>
          </Campo>
        </div>
        <Campo etiqueta="Descripción" ayuda="El asistente la usa para reconocer el servicio; describe qué cubre con palabras de los usuarios.">
          <textarea value={descripcion} onChange={(e) => setDescripcion(e.target.value)} required minLength={10} rows={2} className={`${claseEntrada} resize-y`} />
        </Campo>
        <label className="flex items-start gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={permitePersonal} onChange={(e) => setPermitePersonal(e.target.checked)} className="mt-0.5 accent-turquesa-500" />
          <span>Permitir a cuentas personales de Google <span className="block text-xs text-slate-500">Para quien no puede entrar a su correo del IPN. El personal verá «verificar identidad».</span></span>
        </label>
        {error && <Aviso>{error}</Aviso>}
        <div className="flex gap-2">
          <Boton type="submit" cargando={enCurso}>Guardar</Boton>
          <Boton type="button" variante="fantasma" onClick={onCancelar}>Cancelar</Boton>
        </div>
      </form>
    </Tarjeta>
  )
}

function TarjetaServicio({ servicio, areas, recargar }: { servicio: ServicioAdmin; areas: Area[]; recargar: () => void }) {
  const [abierto, setAbierto] = useState(false)
  const [editando, setEditando] = useState(false)
  const [nuevoCampo, setNuevoCampo] = useState(false)
  const [nuevoRequisito, setNuevoRequisito] = useState(false)
  const { error, ejecutar } = useAccion()

  if (editando) return <FormServicio servicio={servicio} areas={areas} onListo={() => { setEditando(false); recargar() }} onCancelar={() => setEditando(false)} />

  const alternarActivo = async () => {
    if (await ejecutar(() => api.patch(`/admin/servicios/${servicio.clave}`, { activo: !servicio.activo }))) recargar()
  }

  return (
    <Tarjeta className={servicio.activo ? '' : 'opacity-75'}>
      <div className="flex flex-wrap items-center gap-3 p-4">
        <button onClick={() => setAbierto((a) => !a)} className="flex min-w-0 flex-1 items-center gap-3 text-left">
          <ChevronDown className={`size-4 shrink-0 text-slate-400 transition ${abierto ? '' : '-rotate-90'}`} />
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-escom-700">{servicio.nombre}</span>
              <span className="font-mono text-[11px] text-slate-400">{servicio.clave}</span>
              <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${servicio.activo ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-500'}`}>
                {servicio.activo ? 'Activo' : 'Inactivo'}
              </span>
              {servicio.permite_cuenta_personal && (
                <span className="rounded-full bg-turquesa-50 px-2 py-0.5 text-[11px] font-semibold text-turquesa-600">Acepta cuenta personal</span>
              )}
            </div>
            <div className="truncate text-xs text-slate-500">
              {servicio.area ? `Área: ${servicio.area.nombre}` : 'Área según campo de opción'} · {servicio.campos.length} campos · {servicio.requisitos.length} documentos
            </div>
          </div>
        </button>
        <Boton variante="fantasma" onClick={() => setEditando(true)}><Pencil className="size-4" /> Editar</Boton>
        <Boton variante={servicio.activo ? 'peligro' : 'acento'} onClick={alternarActivo}>{servicio.activo ? 'Desactivar' : 'Activar'}</Boton>
      </div>
      {error && <div className="px-4 pb-3"><Aviso>{error}</Aviso></div>}

      {abierto && (
        <div className="space-y-5 border-t border-escom-100 p-4">
          <p className="text-sm text-slate-600">{servicio.descripcion}</p>

          <Seccion titulo="Datos que pide el asistente" ayuda="En este orden. Nombre, boleta, correo y teléfono vienen del perfil.">
            {servicio.campos.map((c) => <FilaCampo key={c.id} campo={c} servicio={servicio} areas={areas} recargar={recargar} />)}
            {nuevoCampo
              ? <FormCampo servicio={servicio} areas={areas} onListo={() => { setNuevoCampo(false); recargar() }} onCancelar={() => setNuevoCampo(false)} />
              : <Boton variante="fantasma" onClick={() => setNuevoCampo(true)}><ListPlus className="size-4" /> Agregar dato</Boton>}
          </Seccion>

          <Seccion titulo="Documentos requeridos">
            {servicio.requisitos.map((r) => <FilaRequisito key={r.id} requisito={r} recargar={recargar} />)}
            {nuevoRequisito
              ? <FormRequisito servicio={servicio} onListo={() => { setNuevoRequisito(false); recargar() }} onCancelar={() => setNuevoRequisito(false)} />
              : <Boton variante="fantasma" onClick={() => setNuevoRequisito(true)}><FileText className="size-4" /> Agregar documento</Boton>}
          </Seccion>
        </div>
      )}
    </Tarjeta>
  )
}

function Seccion({ titulo, ayuda, children }: { titulo: string; ayuda?: string; children: ReactNode }) {
  return (
    <div>
      <h4 className="text-xs font-semibold tracking-wide text-slate-500 uppercase">{titulo}</h4>
      {ayuda && <p className="text-xs text-slate-400">{ayuda}</p>}
      <div className="mt-2 space-y-2">{children}</div>
    </div>
  )
}

function FilaCampo({ campo, servicio, areas, recargar }: { campo: CampoAdmin; servicio: ServicioAdmin; areas: Area[]; recargar: () => void }) {
  const [editando, setEditando] = useState(false)
  const { error, ejecutar } = useAccion()
  if (editando) return <FormCampo campo={campo} servicio={servicio} areas={areas} onListo={() => { setEditando(false); recargar() }} onCancelar={() => setEditando(false)} />

  const eliminar = async () => {
    if (!confirm(`¿Eliminar el dato «${campo.etiqueta}»? Los tickets anteriores lo conservan.`)) return
    if (await ejecutar(() => api.delete(`/admin/campos/${campo.id}`))) recargar()
  }

  return (
    <div className="rounded-xl p-3 ring-1 ring-escom-100">
      <div className="flex flex-wrap items-start gap-2">
        <span className="grid size-6 shrink-0 place-items-center rounded-full bg-escom-50 text-[11px] font-bold text-escom-700">{campo.orden}</span>
        <div className="min-w-0 flex-1">
          <div className="text-sm font-medium text-slate-800">
            {campo.etiqueta}
            <span className="ml-2 font-mono text-[11px] text-slate-400">{campo.clave}</span>
            <span className="ml-2 text-[11px] text-slate-500">{TIPOS.find((t) => t.valor === campo.tipo)?.nombre}{campo.obligatorio ? '' : ' · opcional'}</span>
            {campo.autollenado && <span className="ml-2 text-[11px] text-turquesa-600">· {AUTOLLENADO.find((a) => a.valor === campo.autollenado)?.nombre}</span>}
          </div>
          <div className="text-xs text-slate-500">“{campo.pregunta}”</div>
          {campo.opciones && (
            <div className="mt-1 flex flex-wrap gap-1">
              {campo.opciones.map((o) => (
                <span key={o.valor} className="rounded-full bg-turquesa-50 px-2 py-0.5 text-[11px] text-turquesa-600">
                  {o.etiqueta}{o.area ? ` → ${areas.find((a) => a.clave === o.area)?.nombre ?? o.area}` : ''}
                </span>
              ))}
            </div>
          )}
        </div>
        <button onClick={() => setEditando(true)} className="rounded-lg p-1.5 text-slate-500 hover:bg-escom-50" aria-label="Editar dato"><Pencil className="size-4" /></button>
        <button onClick={eliminar} className="rounded-lg p-1.5 text-red-500 hover:bg-red-50" aria-label="Eliminar dato"><Trash2 className="size-4" /></button>
      </div>
      {error && <div className="mt-2"><Aviso>{error}</Aviso></div>}
    </div>
  )
}

function FormCampo({ campo, servicio, areas, onListo, onCancelar }: {
  campo?: CampoAdmin; servicio: ServicioAdmin; areas: Area[]; onListo: () => void; onCancelar: () => void
}) {
  const [clave, setClave] = useState(campo?.clave ?? '')
  const [etiqueta, setEtiqueta] = useState(campo?.etiqueta ?? '')
  const [tipo, setTipo] = useState<TipoCampo>(campo?.tipo ?? 'texto')
  const [obligatorio, setObligatorio] = useState(campo?.obligatorio ?? true)
  const [pregunta, setPregunta] = useState(campo?.pregunta ?? '')
  const [orden, setOrden] = useState(campo?.orden ?? servicio.campos.length + 1)
  const [opciones, setOpciones] = useState<Opcion[]>(campo?.opciones ?? [{ valor: '', etiqueta: '' }])
  const [autollenado, setAutollenado] = useState<Autollenado | ''>(campo?.autollenado ?? '')
  const { error, enCurso, ejecutar } = useAccion()

  const cambiarOpcion = (i: number, cambio: Partial<Opcion>) => setOpciones((ops) => ops.map((o, j) => (j === i ? { ...o, ...cambio } : o)))

  async function guardar(e: FormEvent) {
    e.preventDefault()
    const ops = tipo === 'opcion' ? opciones.map((o) => ({ ...o, area: o.area || null })) : undefined
    const datos = { etiqueta, obligatorio, pregunta, orden, autollenado: autollenado || null, ...(ops ? { opciones: ops } : {}) }
    const ok = await ejecutar(() => campo
      ? api.patch(`/admin/campos/${campo.id}`, datos)
      : api.post(`/admin/servicios/${servicio.clave}/campos`, { ...datos, clave, tipo }))
    if (ok) onListo()
  }

  return (
    <form onSubmit={guardar} className="space-y-3 rounded-xl bg-escom-50 p-4 ring-1 ring-escom-100">
      <div className="grid gap-3 sm:grid-cols-3">
        {!campo && (
          <Campo etiqueta="Clave">
            <input value={clave} onChange={(e) => setClave(e.target.value.toLowerCase())} required pattern="[a-z][a-z0-9_]{1,29}" className={claseEntrada} placeholder="salon" />
          </Campo>
        )}
        <Campo etiqueta="Etiqueta">
          <input value={etiqueta} onChange={(e) => setEtiqueta(e.target.value)} required minLength={2} className={claseEntrada} placeholder="Salón" />
        </Campo>
        {!campo && (
          <Campo etiqueta="Tipo">
            <select value={tipo} onChange={(e) => setTipo(e.target.value as TipoCampo)} className={claseEntrada}>
              {TIPOS.map((t) => <option key={t.valor} value={t.valor}>{t.nombre}</option>)}
            </select>
          </Campo>
        )}
        <Campo etiqueta="Orden">
          <input type="number" min={1} value={orden} onChange={(e) => setOrden(Number(e.target.value))} className={claseEntrada} />
        </Campo>
      </div>
      <Campo etiqueta="Pregunta del asistente">
        <input value={pregunta} onChange={(e) => setPregunta(e.target.value)} required minLength={5} className={claseEntrada} placeholder="¿En qué salón ocurre?" />
      </Campo>
      <div className="flex flex-wrap items-end gap-4">
        <label className="flex items-center gap-2 pb-2.5 text-sm text-slate-700">
          <input type="checkbox" checked={obligatorio} onChange={(e) => setObligatorio(e.target.checked)} className="accent-turquesa-500" /> Obligatorio
        </label>
        {tipo === 'texto' && (
          <Campo etiqueta="Llenado automático" ayuda="Si el dato ya se conoce por el perfil, el asistente no lo pregunta.">
            <select value={autollenado} onChange={(e) => setAutollenado(e.target.value as Autollenado | '')} className={claseEntrada}>
              <option value="">Siempre preguntar</option>
              {AUTOLLENADO.map((a) => <option key={a.valor} value={a.valor}>{a.nombre}</option>)}
            </select>
          </Campo>
        )}
      </div>

      {tipo === 'opcion' && (
        <div className="space-y-2">
          <div className="text-xs font-semibold tracking-wide text-slate-600 uppercase">Opciones</div>
          {opciones.map((o, i) => (
            <div key={i} className="grid gap-2 sm:grid-cols-[1fr_1.5fr_1.5fr_auto]">
              <input value={o.valor} onChange={(e) => cambiarOpcion(i, { valor: e.target.value })} required placeholder="valor" className={claseEntrada} aria-label="Valor" />
              <input value={o.etiqueta} onChange={(e) => cambiarOpcion(i, { etiqueta: e.target.value })} required placeholder="Etiqueta visible" className={claseEntrada} aria-label="Etiqueta" />
              <select value={o.area ?? ''} onChange={(e) => cambiarOpcion(i, { area: e.target.value })} className={claseEntrada} aria-label="Área">
                <option value="">Sin área (no enruta)</option>
                {areas.map((a) => <option key={a.clave} value={a.clave}>Enviar a {a.nombre}</option>)}
              </select>
              <button type="button" onClick={() => setOpciones((ops) => ops.filter((_, j) => j !== i))} disabled={opciones.length === 1}
                className="rounded-lg p-2 text-red-500 hover:bg-red-50 disabled:opacity-30" aria-label="Quitar opción"><Trash2 className="size-4" /></button>
            </div>
          ))}
          <Boton type="button" variante="fantasma" onClick={() => setOpciones((ops) => [...ops, { valor: '', etiqueta: '' }])}><Plus className="size-4" /> Opción</Boton>
        </div>
      )}

      {error && <Aviso>{error}</Aviso>}
      <div className="flex gap-2">
        <Boton type="submit" cargando={enCurso}>Guardar</Boton>
        <Boton type="button" variante="fantasma" onClick={onCancelar}>Cancelar</Boton>
      </div>
    </form>
  )
}

function FilaRequisito({ requisito, recargar }: { requisito: Requisito; recargar: () => void }) {
  const [editando, setEditando] = useState(false)
  const { error, ejecutar } = useAccion()
  if (editando) return <FormRequisito requisito={requisito} onListo={() => { setEditando(false); recargar() }} onCancelar={() => setEditando(false)} />

  const eliminar = async () => {
    if (!confirm(`¿Eliminar el documento «${requisito.nombre}»?`)) return
    if (await ejecutar(() => api.delete(`/admin/requisitos/${requisito.id}`))) recargar()
  }

  return (
    <div className="rounded-xl p-3 ring-1 ring-escom-100">
      <div className="flex items-center gap-2">
        <FileText className="size-4 shrink-0 text-turquesa-600" />
        <div className="min-w-0 flex-1 text-sm">
          <span className="font-medium text-slate-800">{requisito.nombre}</span>
          <span className="ml-2 text-xs text-slate-500">
            {requisito.formatos.map((f) => f.toUpperCase()).join(', ')} · máx. {requisito.tamano_max_mb} MB{requisito.obligatorio ? '' : ' · opcional'}
          </span>
        </div>
        <button onClick={() => setEditando(true)} className="rounded-lg p-1.5 text-slate-500 hover:bg-escom-50" aria-label="Editar documento"><Pencil className="size-4" /></button>
        <button onClick={eliminar} className="rounded-lg p-1.5 text-red-500 hover:bg-red-50" aria-label="Eliminar documento"><Trash2 className="size-4" /></button>
      </div>
      {error && <div className="mt-2"><Aviso>{error}</Aviso></div>}
    </div>
  )
}

function FormRequisito({ requisito, servicio, onListo, onCancelar }: {
  requisito?: Requisito; servicio?: ServicioAdmin; onListo: () => void; onCancelar: () => void
}) {
  const [nombre, setNombre] = useState(requisito?.nombre ?? '')
  const [formatos, setFormatos] = useState<string[]>(requisito?.formatos ?? ['pdf', 'jpg'])
  const [tamano, setTamano] = useState(requisito?.tamano_max_mb ?? 5)
  const [obligatorio, setObligatorio] = useState(requisito?.obligatorio ?? true)
  const { error, enCurso, ejecutar } = useAccion()

  async function guardar(e: FormEvent) {
    e.preventDefault()
    const datos = { nombre, formatos, tamano_max_mb: tamano, obligatorio }
    const ok = await ejecutar(() => requisito
      ? api.patch(`/admin/requisitos/${requisito.id}`, datos)
      : api.post(`/admin/servicios/${servicio!.clave}/requisitos`, datos))
    if (ok) onListo()
  }

  return (
    <form onSubmit={guardar} className="space-y-3 rounded-xl bg-escom-50 p-4 ring-1 ring-escom-100">
      <div className="grid gap-3 sm:grid-cols-[2fr_1fr]">
        <Campo etiqueta="Documento">
          <input value={nombre} onChange={(e) => setNombre(e.target.value)} required minLength={3} className={claseEntrada} placeholder="Credencial IPN vigente" />
        </Campo>
        <Campo etiqueta="Tamaño máximo (MB)">
          <input type="number" min={1} max={10} value={tamano} onChange={(e) => setTamano(Number(e.target.value))} className={claseEntrada} />
        </Campo>
      </div>
      <div className="flex flex-wrap gap-4 text-sm text-slate-700">
        {FORMATOS.map((f) => (
          <label key={f} className="flex items-center gap-1.5">
            <input type="checkbox" checked={formatos.includes(f)} className="accent-turquesa-500"
              onChange={(e) => setFormatos((fs) => (e.target.checked ? [...fs, f] : fs.filter((x) => x !== f)))} /> {f.toUpperCase()}
          </label>
        ))}
        <label className="flex items-center gap-1.5">
          <input type="checkbox" checked={obligatorio} onChange={(e) => setObligatorio(e.target.checked)} className="accent-turquesa-500" /> Obligatorio
        </label>
      </div>
      {error && <Aviso>{error}</Aviso>}
      <div className="flex gap-2">
        <Boton type="submit" cargando={enCurso} disabled={formatos.length === 0}>Guardar</Boton>
        <Boton type="button" variante="fantasma" onClick={onCancelar}>Cancelar</Boton>
      </div>
    </form>
  )
}

// ---------------------------------------------------------------------
// Artículos
// ---------------------------------------------------------------------

function Articulos() {
  const [articulos, setArticulos] = useState<Articulo[] | null>(null)
  const [servicios, setServicios] = useState<ServicioAdmin[]>([])
  const [editando, setEditando] = useState<Articulo | 'nuevo' | null>(null)

  const recargar = useCallback(() => {
    api.get<Articulo[]>('/admin/articulos').then(setArticulos).catch(() => {})
  }, [])
  useEffect(() => {
    recargar()
    api.get<ServicioAdmin[]>('/admin/servicios').then(setServicios).catch(() => {})
  }, [recargar])

  if (!articulos) return <Cargando />
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-500">El asistente responde las dudas de los usuarios usando solo los artículos activos.</p>
      {editando === 'nuevo' && <FormArticulo servicios={servicios} onListo={() => { setEditando(null); recargar() }} onCancelar={() => setEditando(null)} />}
      {editando !== 'nuevo' && <Boton variante="secundario" onClick={() => setEditando('nuevo')}><Plus className="size-4" /> Nuevo artículo</Boton>}
      {articulos.map((a) => editando !== 'nuevo' && editando?.id === a.id
        ? <FormArticulo key={a.id} articulo={a} servicios={servicios} onListo={() => { setEditando(null); recargar() }} onCancelar={() => setEditando(null)} />
        : <TarjetaArticulo key={a.id} articulo={a} onEditar={() => setEditando(a)} recargar={recargar} />)}
    </div>
  )
}

function TarjetaArticulo({ articulo, onEditar, recargar }: { articulo: Articulo; onEditar: () => void; recargar: () => void }) {
  const { error, ejecutar } = useAccion()
  const alternar = async () => {
    if (await ejecutar(() => api.patch(`/admin/articulos/${articulo.id}`, { activo: !articulo.activo }))) recargar()
  }
  const eliminar = async () => {
    if (!confirm(`¿Eliminar el artículo «${articulo.titulo}»?`)) return
    if (await ejecutar(() => api.delete(`/admin/articulos/${articulo.id}`))) recargar()
  }
  return (
    <Tarjeta className={`p-4 ${articulo.activo ? '' : 'opacity-70'}`}>
      <div className="flex flex-wrap items-start gap-2">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-escom-700">{articulo.titulo}</span>
            <span className="rounded-full bg-escom-50 px-2 py-0.5 text-[11px] text-slate-600">{articulo.servicio?.nombre ?? 'General'}</span>
            {!articulo.activo && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] text-slate-500">Inactivo</span>}
          </div>
          <p className="mt-1 line-clamp-3 text-sm text-slate-600">{articulo.contenido}</p>
          <div className="mt-1 text-[11px] text-slate-400">Actualizado: {fecha(articulo.actualizado_en)}</div>
        </div>
        <div className="flex gap-1">
          <button onClick={onEditar} className="rounded-lg p-1.5 text-slate-500 hover:bg-escom-50" aria-label="Editar artículo"><Pencil className="size-4" /></button>
          <button onClick={eliminar} className="rounded-lg p-1.5 text-red-500 hover:bg-red-50" aria-label="Eliminar artículo"><Trash2 className="size-4" /></button>
        </div>
      </div>
      <button onClick={alternar} className="mt-2 text-xs font-medium text-turquesa-600 hover:underline">{articulo.activo ? 'Desactivar' : 'Activar'}</button>
      {error && <div className="mt-2"><Aviso>{error}</Aviso></div>}
    </Tarjeta>
  )
}

function FormArticulo({ articulo, servicios, onListo, onCancelar }: {
  articulo?: Articulo; servicios: ServicioAdmin[]; onListo: () => void; onCancelar: () => void
}) {
  const [titulo, setTitulo] = useState(articulo?.titulo ?? '')
  const [contenido, setContenido] = useState(articulo?.contenido ?? '')
  const [servicio, setServicio] = useState(articulo?.servicio?.clave ?? '')
  const { error, enCurso, ejecutar } = useAccion()

  async function guardar(e: FormEvent) {
    e.preventDefault()
    const datos = { titulo, contenido, servicio: servicio || null }
    const ok = await ejecutar(() => articulo ? api.patch(`/admin/articulos/${articulo.id}`, datos) : api.post('/admin/articulos', datos))
    if (ok) onListo()
  }

  return (
    <Tarjeta className="p-5">
      <form onSubmit={guardar} className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-[2fr_1fr]">
          <Campo etiqueta="Título">
            <input value={titulo} onChange={(e) => setTitulo(e.target.value)} required minLength={3} className={claseEntrada} />
          </Campo>
          <Campo etiqueta="Servicio">
            <select value={servicio} onChange={(e) => setServicio(e.target.value)} className={claseEntrada}>
              <option value="">General</option>
              {servicios.map((s) => <option key={s.clave} value={s.clave}>{s.nombre}</option>)}
            </select>
          </Campo>
        </div>
        <Campo etiqueta="Contenido" ayuda="Escribe solo información confirmada: el asistente no inventa lo que no esté aquí.">
          <textarea value={contenido} onChange={(e) => setContenido(e.target.value)} required minLength={20} rows={6} className={`${claseEntrada} resize-y`} />
        </Campo>
        {error && <Aviso>{error}</Aviso>}
        <div className="flex gap-2">
          <Boton type="submit" cargando={enCurso}>Guardar</Boton>
          <Boton type="button" variante="fantasma" onClick={onCancelar}>Cancelar</Boton>
        </div>
      </form>
    </Tarjeta>
  )
}
