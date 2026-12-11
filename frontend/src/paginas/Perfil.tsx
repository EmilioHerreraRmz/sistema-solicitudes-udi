import { IdCard } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'

import { api, ErrorApi } from '../api/cliente'
import type { Usuario } from '../api/tipos'
import { useSesion } from '../auth/Sesion'
import { Aviso, Boton, Campo, claseEntrada, Logo } from '../componentes/ui'

/** Captura única de boleta y teléfono (RF-01); el asistente ya no los vuelve a preguntar. */
export default function Perfil() {
  const { usuario, actualizar, salir } = useSesion()
  const navegar = useNavigate()
  const [boleta, setBoleta] = useState(usuario?.boleta_empleado ?? '')
  const [telefono, setTelefono] = useState(usuario?.telefono ?? '')
  const [correoIpn, setCorreoIpn] = useState(usuario?.correo_institucional ?? '')
  const [sinCorreoIpn, setSinCorreoIpn] = useState(usuario?.sin_correo_institucional ?? false)
  const cuentaPersonal = usuario ? !usuario.acceso_institucional : false
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)

  async function guardar(e: FormEvent) {
    e.preventDefault()
    setError('')
    if (!/^\d{10}$/.test(telefono)) return setError('El teléfono debe tener 10 dígitos, sin espacios.')
    if (cuentaPersonal && !sinCorreoIpn && !/@(alumno\.)?ipn\.mx$/i.test(correoIpn.trim())) {
      return setError('Escribe tu correo @alumno.ipn.mx o @ipn.mx, o marca que aún no tienes uno.')
    }
    setEnviando(true)
    try {
      const extra = cuentaPersonal
        ? { correo_institucional: sinCorreoIpn ? null : correoIpn.trim(), sin_correo_institucional: sinCorreoIpn }
        : {}
      actualizar(await api.put<Usuario>('/auth/me/perfil', { boleta_empleado: boleta.trim(), telefono, ...extra }))
      navegar('/asistente', { replace: true })
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : 'No se pudo guardar el perfil')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="flex min-h-full items-center justify-center px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 flex justify-center"><Logo /></div>
        <form onSubmit={guardar} className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-escom-100">
          <div className="flex items-center gap-3">
            <div className="grid size-10 place-items-center rounded-xl bg-turquesa-50 text-turquesa-600">
              <IdCard className="size-5" />
            </div>
            <div>
              <h1 className="font-bold text-escom-700">Completa tu perfil</h1>
              <p className="text-sm text-slate-500">Solo una vez. La UDI usa estos datos para contactarte.</p>
            </div>
          </div>

          <div className="mt-5 rounded-xl bg-escom-50 px-3.5 py-2.5 text-sm ring-1 ring-escom-100">
            <div className="font-semibold text-escom-700">{usuario?.nombre}</div>
            <div className="text-slate-500">{usuario?.correo}</div>
          </div>

          <div className="mt-5 space-y-4">
            <Campo etiqueta="Boleta o número de empleado">
              <input value={boleta} onChange={(e) => setBoleta(e.target.value)} required minLength={4} maxLength={20}
                pattern="[A-Za-z0-9]+" title="Solo letras y números" className={claseEntrada} placeholder="2026630123" />
            </Campo>
            <Campo etiqueta="Teléfono de contacto" ayuda="10 dígitos, sin espacios ni guiones.">
              <input value={telefono} onChange={(e) => setTelefono(e.target.value.replace(/\D/g, '').slice(0, 10))} required
                inputMode="numeric" className={claseEntrada} placeholder="5512345678" />
            </Campo>
            {cuentaPersonal && (
              <div className="space-y-2 rounded-xl bg-turquesa-50 p-3.5 ring-1 ring-turquesa-100">
                <p className="text-xs text-slate-600">
                  Entraste con una cuenta personal. Te avisaremos a <b>{usuario?.correo}</b>. Indica tu correo
                  institucional para que la UDI sepa qué cuenta atender.
                </p>
                <Campo etiqueta="Correo institucional">
                  <input type="email" value={correoIpn} onChange={(e) => setCorreoIpn(e.target.value)} disabled={sinCorreoIpn}
                    className={claseEntrada} placeholder="2026630123@alumno.ipn.mx" />
                </Campo>
                <label className="flex items-center gap-2 text-sm text-slate-700">
                  <input type="checkbox" checked={sinCorreoIpn} onChange={(e) => setSinCorreoIpn(e.target.checked)} className="accent-turquesa-500" />
                  Aún no tengo correo institucional (nuevo ingreso)
                </label>
              </div>
            )}
          </div>

          {error && <div className="mt-4"><Aviso>{error}</Aviso></div>}

          <Boton type="submit" cargando={enviando} className="mt-6 w-full">Guardar y continuar</Boton>
          <button type="button" onClick={salir} className="mt-3 w-full text-center text-xs text-slate-500 hover:underline">
            Usar otra cuenta
          </button>
        </form>
      </div>
    </div>
  )
}
