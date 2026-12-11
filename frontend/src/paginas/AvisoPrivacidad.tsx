import { ShieldCheck } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { api, ErrorApi } from '../api/cliente'
import type { Usuario } from '../api/tipos'
import { useSesion } from '../auth/Sesion'
import { Aviso, Boton, Logo } from '../componentes/ui'

// Contenido según los artículos 21 y 22 de la LGPDPPSO (DOF 20-03-2025). Si se modifica el texto,
// se actualiza aviso_privacidad_version en backend/app/config.py para volver a mostrarlo (RNF-02).

/** Aviso de privacidad: se muestra en el primer ingreso y queda disponible desde el inicio de sesión. */
export default function AvisoPrivacidad() {
  const { usuario, actualizar } = useSesion()
  const navegar = useNavigate()
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')
  const pendiente = usuario?.aviso_pendiente ?? false

  async function continuar() {
    setError('')
    setEnviando(true)
    try {
      actualizar(await api.post<Usuario>('/auth/me/aviso-privacidad', {}))
      navegar('/', { replace: true })
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : 'No se pudo registrar la lectura del aviso')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="flex min-h-full justify-center px-4 py-10">
      <div className="w-full max-w-2xl">
        <div className="mb-6 flex justify-center"><Logo /></div>
        <article className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-escom-100">
          <div className="flex items-center gap-3">
            <div className="grid size-10 place-items-center rounded-xl bg-turquesa-50 text-turquesa-600">
              <ShieldCheck className="size-5" />
            </div>
            <div>
              <h1 className="font-bold text-escom-700">Aviso de privacidad simplificado</h1>
              <p className="text-sm text-slate-500">Sistema de solicitudes de la Unidad de Informática de ESCOM</p>
            </div>
          </div>

          <p className="mt-4 rounded-xl bg-amber-50 px-3.5 py-2.5 text-xs text-amber-800 ring-1 ring-amber-100">
            Prototipo académico del Trabajo Terminal 27-1-0015. Antes de su uso institucional, este aviso debe ser
            validado por la Unidad de Transparencia del IPN.
          </p>

          <div className="mt-5 space-y-4 text-sm leading-relaxed text-slate-700">
            <Seccion titulo="¿Quién es responsable de tus datos?">
              El Instituto Politécnico Nacional, a través de la Unidad de Informática de la Escuela Superior de Cómputo
              (ESCOM), con domicilio en Av. Juan de Dios Bátiz s/n, esquina Av. Miguel Othón de Mendizábal, colonia
              Lindavista, alcaldía Gustavo A. Madero, C.P. 07738, Ciudad de México.
            </Seccion>
            <Seccion titulo="¿Para qué usamos tus datos?">
              <ul className="list-disc space-y-1 pl-5">
                <li>Identificarte al iniciar sesión.</li>
                <li>Registrar, atender y dar seguimiento a tus solicitudes de servicios de la UDI.</li>
                <li>Verificar tu identidad con las evidencias que adjuntes.</li>
                <li>Contactarte y avisarte por correo electrónico cuando cambie el estado de tu solicitud.</li>
                <li>Elaborar estadísticas de la atención, sin datos que te identifiquen.</li>
              </ul>
              Estas finalidades son necesarias para prestarte el servicio, por lo que no requieren tu consentimiento.
            </Seccion>
            <Seccion titulo="¿Compartimos tus datos?">
              No se transfieren datos personales que requieran tu consentimiento. Para operar, el sistema utiliza
              servicios de Google como proveedor: el inicio de sesión con tu cuenta de Google y el procesamiento del
              texto que escribes en el chat para entender tu solicitud. Tus datos de perfil y tus evidencias no se
              envían a ese servicio. Te pedimos no escribir en el chat datos que el asistente no te solicite.
            </Seccion>
            <Seccion titulo="¿Dónde consultar el aviso integral?">
              Más abajo, en esta misma página.
            </Seccion>
          </div>

          <details className="mt-5 rounded-xl bg-escom-50 px-4 py-3 text-sm text-slate-700 ring-1 ring-escom-100">
            <summary className="cursor-pointer font-semibold text-escom-700">Aviso de privacidad integral</summary>
            <div className="mt-3 space-y-4 leading-relaxed">
              <Seccion titulo="Datos personales que se tratan">
                Nombre, correo electrónico de acceso, correo institucional, número de boleta o de empleado y teléfono
                de contacto; los datos propios de cada solicitud (por ejemplo, la cuenta afectada, el correo alterno,
                la asignatura, el docente, el horario, la ubicación y la descripción del equipo); los mensajes que
                escribes al asistente; y las evidencias que adjuntas (credencial del IPN, INE o capturas de pantalla).
                No se solicitan datos personales sensibles.
              </Seccion>
              <Seccion titulo="Fundamento legal">
                Ley Orgánica del Instituto Politécnico Nacional y Ley General de Protección de Datos Personales en
                Posesión de Sujetos Obligados.
              </Seccion>
              <Seccion titulo="Conservación y seguridad">
                Los datos se conservan durante el tiempo necesario para atender y dar seguimiento a tus solicitudes,
                conforme a las disposiciones aplicables del IPN. Solo pueden consultar tu solicitud el personal de la UDI
                del área que la atiende y la persona que administra el sistema; las evidencias se guardan en un almacenamiento privado y no pueden abrirse
                sin una sesión autorizada.
              </Seccion>
              <Seccion titulo="Derechos ARCO">
                Puedes solicitar el acceso, la rectificación, la cancelación de tus datos o la oposición a su
                tratamiento ante la Unidad de Transparencia del IPN, por escrito o por los medios electrónicos que esta
                habilite. Tu boleta o número de empleado y tu teléfono también puedes corregirlos desde tu perfil.
              </Seccion>
              <Seccion titulo="Cambios al aviso">
                Si este aviso cambia, se te mostrará de nuevo la próxima vez que inicies sesión.
              </Seccion>
            </div>
          </details>

          {error && <div className="mt-4"><Aviso>{error}</Aviso></div>}

          {pendiente ? (
            <Boton onClick={continuar} cargando={enviando} className="mt-6 w-full">He leído el aviso, continuar</Boton>
          ) : (
            <Link to="/" className="mt-6 block text-center text-sm font-semibold text-escom-700 hover:underline">Volver</Link>
          )}
        </article>
      </div>
    </div>
  )
}

function Seccion({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section>
      <h2 className="mb-1 font-semibold text-escom-700">{titulo}</h2>
      <div>{children}</div>
    </section>
  )
}
