import { FlaskConical } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { api, ErrorApi } from '../api/cliente'
import type { TokenRespuesta } from '../api/tipos'
import { useSesion } from '../auth/Sesion'
import { Aviso, Boton, claseEntrada, Logo } from '../componentes/ui'

const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined

// Usuarios de db/03_datos_prueba.sql para el inicio de sesión de desarrollo
const USUARIOS_PRUEBA = [
  { correo: 'prueba.alumno1@alumno.ipn.mx', rol: 'Alumno (perfil completo)' },
  { correo: 'prueba.alumno2@alumno.ipn.mx', rol: 'Alumno (sin perfil)' },
  { correo: 'prueba.externo@example.com', rol: 'Alumno con cuenta personal' },
  { correo: 'prueba.correo@ipn.mx', rol: 'Personal · Correo institucional' },
  { correo: 'prueba.prestamos@ipn.mx', rol: 'Personal · Préstamos' },
  { correo: 'prueba.redes@ipn.mx', rol: 'Personal · Redes' },
  { correo: 'prueba.mantenimiento@ipn.mx', rol: 'Personal · Mantenimiento' },
  { correo: 'prueba.admin@ipn.mx', rol: 'Administrador' },
]

const SERVICIOS = ['Correo IPN', 'Préstamo de laptops', 'Soporte de TI', 'Redes']

export default function Login() {
  const { entrar } = useSesion()
  const [error, setError] = useState('')

  return (
    <div className="flex min-h-full flex-col lg:flex-row">
      {/* Panel de identidad */}
      <section className="relative overflow-hidden bg-escom-700 px-6 py-8 text-white lg:flex lg:w-1/2 lg:items-center lg:justify-center lg:py-0">
        <div className="pointer-events-none absolute -top-24 -right-24 size-72 rounded-full bg-white/5" />
        <div className="pointer-events-none absolute -bottom-20 -left-16 size-56 rounded-full bg-turquesa-500/10" />
        <div className="relative max-w-sm">
          <Logo claro />
          <h1 className="mt-6 text-2xl font-bold tracking-tight lg:text-3xl">Tus trámites de la UDI, en una conversación</h1>
          <p className="mt-3 text-sm text-escom-100">
            Cuéntale al asistente qué necesitas: te dice qué requisitos aplican, arma tu solicitud y te avisa cada vez que avanza.
          </p>
          <div className="mt-5 flex flex-wrap gap-2">
            {SERVICIOS.map((s) => (
              <span key={s} className="rounded-full bg-white/10 px-3 py-1 text-xs text-escom-100 ring-1 ring-white/15">
                {s}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* Acceso */}
      <section className="flex flex-1 items-center justify-center px-4 py-10">
        <div className="w-full max-w-sm">
          <div className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-escom-100">
            <h2 className="text-lg font-bold text-escom-700">Bienvenido</h2>
            <p className="mt-1 text-sm text-slate-500">Accede con tu cuenta institucional del IPN.</p>
            <p className="mt-2 text-xs text-slate-500">
              ¿No puedes entrar a tu correo del IPN o aún no tienes uno? Entra con tu cuenta personal de Google
              para solicitar el trámite de correo institucional.
            </p>

            <div className="mt-5">
              {GOOGLE_CLIENT_ID ? (
                <BotonGoogle onError={setError} onEntrar={entrar} />
              ) : (
                <p className="rounded-xl bg-escom-50 px-3 py-2.5 text-xs text-slate-500 ring-1 ring-escom-100">
                  El inicio de sesión con Google se activa al configurar <code>VITE_GOOGLE_CLIENT_ID</code>.
                </p>
              )}
            </div>

            {error && <div className="mt-4"><Aviso>{error}</Aviso></div>}

            {import.meta.env.DEV && <AccesoDesarrollo onError={setError} />}
          </div>
          <p className="mt-6 text-center text-xs text-slate-400">Instituto Politécnico Nacional · ESCOM · Unidad de Informática</p>
          <p className="mt-1 text-center text-xs">
            <Link to="/aviso-privacidad" className="text-slate-500 hover:underline">Aviso de privacidad</Link>
          </p>
        </div>
      </section>
    </div>
  )
}

function AccesoDesarrollo({ onError }: { onError: (mensaje: string) => void }) {
  const { entrar } = useSesion()
  const [correo, setCorreo] = useState(USUARIOS_PRUEBA[0]!.correo)
  const [enviando, setEnviando] = useState(false)

  async function enviar(e: FormEvent) {
    e.preventDefault()
    onError('')
    setEnviando(true)
    try {
      entrar(await api.post<TokenRespuesta>('/auth/dev-login', { correo }))
    } catch (err) {
      onError(err instanceof ErrorApi ? err.message : 'No se pudo iniciar sesión')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <form onSubmit={enviar} className="mt-6 border-t border-dashed border-escom-100 pt-5">
      <div className="mb-3 flex items-center gap-1.5 text-xs font-semibold text-amber-700">
        <FlaskConical className="size-3.5" /> Modo desarrollo: entrar como usuario de prueba
      </div>
      <select value={correo} onChange={(e) => setCorreo(e.target.value)} className={claseEntrada} aria-label="Usuario de prueba">
        {USUARIOS_PRUEBA.map((u) => (
          <option key={u.correo} value={u.correo}>
            {u.rol} — {u.correo}
          </option>
        ))}
      </select>
      <Boton type="submit" cargando={enviando} className="mt-3 w-full">
        Entrar
      </Boton>
    </form>
  )
}

// Google Identity Services: el botón oficial devuelve un ID token que valida el backend
declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (opciones: { client_id: string; callback: (r: { credential: string }) => void; hd?: string }) => void
          renderButton: (elemento: HTMLElement, opciones: Record<string, unknown>) => void
        }
      }
    }
  }
}

function BotonGoogle({ onEntrar, onError }: { onEntrar: (r: TokenRespuesta) => void; onError: (m: string) => void }) {
  const contenedor = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const dibujar = () => {
      if (!window.google || !contenedor.current) return
      window.google.accounts.id.initialize({
        client_id: GOOGLE_CLIENT_ID!,
        callback: async ({ credential }) => {
          onError('')
          try {
            onEntrar(await api.post<TokenRespuesta>('/auth/google', { credencial: credential }))
          } catch (err) {
            onError(err instanceof ErrorApi ? err.message : 'No se pudo iniciar sesión con Google')
          }
        },
      })
      window.google.accounts.id.renderButton(contenedor.current, {
        theme: 'filled_blue', size: 'large', shape: 'pill', text: 'signin_with', locale: 'es', width: 320,
      })
    }
    if (window.google) return dibujar()
    const script = document.createElement('script')
    script.src = 'https://accounts.google.com/gsi/client'
    script.async = true
    script.onload = dibujar
    document.head.appendChild(script)
  }, [onEntrar, onError])

  return <div ref={contenedor} className="flex justify-center" />
}
