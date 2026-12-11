import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'

import { api, cuandoExpire, sesion } from '../api/cliente'
import type { TokenRespuesta, Usuario } from '../api/tipos'

interface ValorSesion {
  usuario: Usuario | null
  cargando: boolean
  vincularCon: string | null // cuenta personal que declaró este correo institucional
  resolverVinculacion: (unir: boolean) => Promise<void>
  entrar: (respuesta: TokenRespuesta) => void
  salir: () => void
  actualizar: (usuario: Usuario) => void
}

const Contexto = createContext<ValorSesion | null>(null)

export function ProveedorSesion({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null)
  const [vincularCon, setVincularCon] = useState<string | null>(null)
  const [cargando, setCargando] = useState(() => sesion.token() !== null)

  const salir = useCallback(() => {
    sesion.cerrar()
    localStorage.removeItem('udi.conversacion')
    setUsuario(null)
  }, [])

  // Recupera la sesión guardada al abrir la aplicación
  useEffect(() => {
    cuandoExpire(salir)
    if (!sesion.token()) return
    api
      .get<Usuario>('/auth/me')
      .then(setUsuario)
      .catch(salir)
      .finally(() => setCargando(false))
  }, [salir])

  const entrar = useCallback((respuesta: TokenRespuesta) => {
    sesion.guardar(respuesta.access_token)
    setUsuario(respuesta.usuario)
    setVincularCon(respuesta.vincular_con)
  }, [])

  const resolverVinculacion = useCallback(async (unir: boolean) => {
    entrar(await api.post<TokenRespuesta>('/auth/vincular', { unir }))
  }, [entrar])

  return (
    <Contexto.Provider value={{ usuario, cargando, vincularCon, resolverVinculacion, entrar, salir, actualizar: setUsuario }}>
      {children}
    </Contexto.Provider>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export function useSesion() {
  const valor = useContext(Contexto)
  if (!valor) throw new Error('useSesion debe usarse dentro de ProveedorSesion')
  return valor
}
