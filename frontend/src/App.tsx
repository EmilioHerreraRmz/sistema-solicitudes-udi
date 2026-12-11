import { BarChart3, BookOpen, ClipboardList, LayoutDashboard, MessageSquareText, Users } from 'lucide-react'
import type { ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import type { Rol } from './api/tipos'
import { ProveedorSesion, useSesion } from './auth/Sesion'
import { DialogoVinculacion } from './componentes/DialogoVinculacion'
import { Marco, type Enlace } from './componentes/Marco'
import { Cargando } from './componentes/ui'
import Asistente from './paginas/Asistente'
import AvisoPrivacidad from './paginas/AvisoPrivacidad'
import Login from './paginas/Login'
import MisSolicitudes from './paginas/MisSolicitudes'
import Perfil from './paginas/Perfil'
import Bandeja from './paginas/personal/Bandeja'
import DetalleTicket from './paginas/personal/DetalleTicket'
import Metricas from './paginas/personal/Metricas'
import Conocimiento from './paginas/admin/Conocimiento'
import Usuarios from './paginas/admin/Usuarios'

const ENLACES_SOLICITANTE: Enlace[] = [
  { a: '/asistente', texto: 'Asistente', icono: MessageSquareText },
  { a: '/solicitudes', texto: 'Mis solicitudes', icono: ClipboardList },
]

const ENLACES_PERSONAL: Enlace[] = [
  { a: '/panel', texto: 'Tickets', icono: LayoutDashboard, exacto: true },
  { a: '/panel/metricas', texto: 'Métricas', icono: BarChart3 },
]

const ENLACES_ADMIN: Enlace[] = [
  ...ENLACES_PERSONAL,
  { a: '/panel/conocimiento', texto: 'Conocimiento', icono: BookOpen },
  { a: '/panel/usuarios', texto: 'Usuarios', icono: Users },
]

function MarcoPanel() {
  const { usuario } = useSesion()
  return <Marco enlaces={usuario?.rol === 'administrador' ? ENLACES_ADMIN : ENLACES_PERSONAL} />
}

/** Exige sesión (y rol). Antes de usar el sistema se lee el aviso de privacidad, y el solicitante
 *  sin perfil completo va a /perfil. */
function Protegida({ roles, children }: { roles?: Rol[]; children: ReactNode }) {
  const { usuario, cargando } = useSesion()
  if (cargando) return <Cargando />
  if (!usuario) return <Navigate to="/login" replace />
  if (usuario.aviso_pendiente) return <Navigate to="/aviso-privacidad" replace />
  if (roles && !roles.includes(usuario.rol)) return <Navigate to="/" replace />
  if (usuario.rol === 'solicitante' && !usuario.perfil_completo) return <Navigate to="/perfil" replace />
  return children
}

function Inicio() {
  const { usuario, cargando } = useSesion()
  if (cargando) return <Cargando />
  if (!usuario) return <Navigate to="/login" replace />
  return <Navigate to={usuario.rol === 'solicitante' ? '/asistente' : '/panel'} replace />
}

function Rutas() {
  const { usuario, cargando } = useSesion()
  return (
    <Routes>
      <Route path="/" element={<Inicio />} />
      <Route path="/login" element={!cargando && usuario ? <Navigate to="/" replace /> : <Login />} />
      <Route path="/aviso-privacidad" element={cargando ? <Cargando /> : <AvisoPrivacidad />} />
      <Route path="/perfil" element={usuario ? (usuario.aviso_pendiente ? <Navigate to="/aviso-privacidad" replace /> : <Perfil />)
        : cargando ? <Cargando /> : <Navigate to="/login" replace />} />
      <Route element={<Protegida roles={['solicitante']}><Marco enlaces={ENLACES_SOLICITANTE} /></Protegida>}>
        <Route path="/asistente" element={<Asistente />} />
        <Route path="/solicitudes" element={<MisSolicitudes />} />
        <Route path="/solicitudes/:folio" element={<MisSolicitudes />} />
      </Route>
      <Route element={<Protegida roles={['personal', 'administrador']}><MarcoPanel /></Protegida>}>
        <Route path="/panel" element={<Bandeja />} />
        <Route path="/panel/tickets/:folio" element={<DetalleTicket />} />
        <Route path="/panel/metricas" element={<Metricas />} />
        <Route path="/panel/conocimiento" element={<Protegida roles={['administrador']}><Conocimiento /></Protegida>} />
        <Route path="/panel/usuarios" element={<Protegida roles={['administrador']}><Usuarios /></Protegida>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <ProveedorSesion>
        <Rutas />
        <DialogoVinculacion />
      </ProveedorSesion>
    </BrowserRouter>
  )
}
