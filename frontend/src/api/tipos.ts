// Tipos de la API. Reflejan los esquemas de backend/app/schemas.py.

export type Rol = 'solicitante' | 'personal' | 'administrador'
export type EstadoTicket = 'recibida' | 'en_revision' | 'en_proceso' | 'concluida' | 'cancelada'

export interface Area {
  id: number
  clave: string
  nombre: string
}

export interface Usuario {
  id: number
  correo: string
  nombre: string
  boleta_empleado: string | null
  telefono: string | null
  rol: Rol
  perfil_completo: boolean
  acceso_institucional: boolean // entra con una cuenta de Google del IPN
  cuenta_verificada: boolean // acceso institucional o cuenta institucional vinculada
  correo_institucional: string | null
  sin_correo_institucional: boolean
  aviso_pendiente: boolean // no ha leído la versión vigente del aviso de privacidad
  areas: Area[]
}

export interface UsuarioBreve {
  id: number
  nombre: string
  cuenta_verificada?: boolean
}

export interface TokenRespuesta {
  access_token: string
  usuario: Usuario
  vincular_con: string | null // cuenta personal (enmascarada) que declaró este correo institucional
}

export interface Requisito {
  id: number
  nombre: string
  formatos: string[]
  tamano_max_mb: number
  obligatorio: boolean
}

export interface ServicioBreve {
  clave: string
  nombre: string
}

export interface Evidencia {
  id: number
  nombre_archivo: string
  tipo_mime: string
  tamano_bytes: number
  requisito: Requisito | null
  subido_en: string
}

export interface Historial {
  estado_anterior: EstadoTicket | null
  estado_nuevo: EstadoTicket
  usuario: UsuarioBreve | null
  nota: string | null
  creado_en: string
}

export interface Comentario {
  id: number
  autor: UsuarioBreve
  texto: string
  creado_en: string
}

export interface TicketResumen {
  folio: string
  servicio: ServicioBreve
  area: Area
  estado: EstadoTicket
  descripcion: string
  solicitante: UsuarioBreve
  asignado: UsuarioBreve | null
  creado_en: string
  cerrado_en: string | null
}

export interface SolicitanteContacto {
  id: number
  nombre: string
  correo: string // de acceso: recibe las notificaciones
  correo_ipn: string | null
  cuenta_verificada: boolean
  boleta_empleado: string | null
  telefono: string | null
}

export interface TicketDetalle extends TicketResumen {
  solicitante: SolicitanteContacto
  datos: Record<string, unknown>
  historial: Historial[]
  comentarios: Comentario[]
  evidencias: Evidencia[]
}

export interface Mensaje {
  id: number
  emisor: 'usuario' | 'asistente'
  contenido: string
  creado_en: string
}

export interface Conversacion {
  id: number
  estado: 'activa' | 'ticket_generado' | 'fuera_alcance' | 'abandonada'
  servicio: ServicioBreve | null
  esperando_confirmacion: boolean
  ticket_folio: string | null
  mensajes: Mensaje[]
  evidencias: Evidencia[]
  iniciada_en: string
}

export interface Distribucion {
  nombre: string
  tickets: number
  porcentaje: number
}

export interface Metricas {
  desde: string
  hasta: string
  total: number
  por_estado: Record<EstadoTicket, number>
  abiertos: number
  concluidos_hoy: number
  por_servicio: Distribucion[]
  por_area: Distribucion[]
  horas_resolucion: { promedio: number | null; mediana: number | null }
  serie_diaria: { fecha: string; recibidos: number; concluidos: number }[]
  horas_por_semana: { semana: string; promedio: number; tickets: number }[]
  asistente: {
    conversaciones: number
    con_ticket: number
    abandonadas: number
    en_curso: number
    tasa_conversion: number
    mensajes_usuario: number
    mensajes_fuera_alcance: number
    confianza_promedio: number | null
  } | null
}

// ---------------------------------------------------------------------
// Administración (RF-02, RF-12)
// ---------------------------------------------------------------------

export type TipoCampo = 'texto' | 'numero' | 'fecha' | 'hora' | 'opcion'

export interface Opcion {
  valor: string
  etiqueta: string
  area?: string | null
}

export interface CampoAdmin {
  id: number
  clave: string
  etiqueta: string
  tipo: TipoCampo
  obligatorio: boolean
  opciones: Opcion[] | null
  pregunta: string
  orden: number
  autollenado: Autollenado | null
}

export type Autollenado = 'correo_contacto' | 'correo_institucional'

export interface ServicioAdmin {
  id: number
  clave: string
  nombre: string
  descripcion: string
  activo: boolean
  permite_cuenta_personal: boolean
  area: Area | null
  campos: CampoAdmin[]
  requisitos: Requisito[]
}

export interface Articulo {
  id: number
  servicio: ServicioBreve | null
  titulo: string
  contenido: string
  activo: boolean
  actualizado_en: string
}

export interface UsuarioAdmin {
  id: number
  correo: string
  nombre: string
  rol: Rol
  activo: boolean
  areas: Area[]
  cuenta_verificada: boolean
  correo_institucional: string | null
  registrado: boolean
  perfil_completo: boolean
  creado_en: string
}
