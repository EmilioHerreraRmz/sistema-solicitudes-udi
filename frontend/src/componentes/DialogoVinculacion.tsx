import { Link2 } from 'lucide-react'
import { useState } from 'react'

import { ErrorApi } from '../api/cliente'
import { useSesion } from '../auth/Sesion'
import { Aviso, Boton } from './ui'

/**
 * Aparece al entrar con una cuenta institucional que otra cuenta (personal) declaró como suya.
 * La unión solo ocurre si la persona lo confirma: así nadie se apropia de la cuenta de otro.
 */
export function DialogoVinculacion() {
  const { usuario, vincularCon, resolverVinculacion } = useSesion()
  const [enCurso, setEnCurso] = useState<boolean | null>(null)
  const [error, setError] = useState('')

  if (!vincularCon) return null

  async function responder(unir: boolean) {
    setEnCurso(unir)
    setError('')
    try {
      await resolverVinculacion(unir)
    } catch (e) {
      setError(e instanceof ErrorApi ? e.message : 'No se pudo completar')
    } finally {
      setEnCurso(null)
    }
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-escom-900/50 p-4" role="dialog" aria-modal="true" aria-labelledby="titulo-vincular">
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
        <div className="grid size-10 place-items-center rounded-xl bg-turquesa-50 text-turquesa-600"><Link2 className="size-5" /></div>
        <h2 id="titulo-vincular" className="mt-3 text-lg font-bold text-escom-700">¿Esta cuenta también es tuya?</h2>
        <p className="mt-2 text-sm text-slate-600">
          La cuenta personal <b>{vincularCon}</b> registró <b>{usuario?.correo}</b> como su correo institucional.
        </p>
        <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-600">
          <li><b>Si es tuya</b>, las unimos: conservas tus solicitudes y podrás entrar con cualquiera de las dos.</li>
          <li><b>Si no la reconoces</b>, le quitamos tu correo para que nadie más lo use.</li>
        </ul>
        {error && <div className="mt-3"><Aviso>{error}</Aviso></div>}
        <div className="mt-5 flex flex-wrap gap-2">
          <Boton cargando={enCurso === true} disabled={enCurso !== null} onClick={() => responder(true)}>Sí, es mía: unirlas</Boton>
          <Boton variante="secundario" cargando={enCurso === false} disabled={enCurso !== null} onClick={() => responder(false)}>No la reconozco</Boton>
        </div>
      </div>
    </div>
  )
}
