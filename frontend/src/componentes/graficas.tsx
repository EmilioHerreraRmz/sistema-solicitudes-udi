// Gráficas SVG del panel de métricas (sin librerías).
// Paleta validada con el script de la guía de visualización: azul y naranja pasan
// banda de luminosidad, croma, separación para daltonismo y contraste sobre la superficie.

import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'

export const SERIE_1 = '#2a78d6' // azul
export const SERIE_2 = '#eb6834' // naranja
const REJILLA = '#e1e0d9'
const EJE = '#c3c2b7'
const TEXTO_SUAVE = '#898781'
const SUPERFICIE = '#ffffff'

/** Ancho disponible del contenedor, para que las gráficas sean responsivas. */
function useAncho() {
  const ref = useRef<HTMLDivElement>(null)
  const [ancho, setAncho] = useState(600)
  useLayoutEffect(() => {
    if (!ref.current) return
    const obs = new ResizeObserver(([e]) => setAncho(Math.max(240, e!.contentRect.width)))
    obs.observe(ref.current)
    return () => obs.disconnect()
  }, [])
  return { ref, ancho }
}

/** Marcas "limpias" para el eje Y: 0 y múltiplos de 1, 2 o 5. */
function marcasY(maximo: number, cantidad = 4): number[] {
  if (maximo <= 0) return [0, 1]
  const bruto = maximo / cantidad
  const potencia = 10 ** Math.floor(Math.log10(bruto))
  const paso = [1, 2, 5, 10].map((m) => m * potencia).find((p) => p >= bruto) ?? bruto
  const pasoEntero = Math.max(1, paso)
  const marcas = []
  for (let v = 0; v <= maximo + pasoEntero / 2; v += pasoEntero) marcas.push(Math.round(v * 100) / 100)
  if (marcas[marcas.length - 1]! < maximo) marcas.push(marcas[marcas.length - 1]! + pasoEntero)
  return marcas
}

function Tooltip({ x, y, ancho, children }: { x: number; y: number; ancho: number; children: ReactNode }) {
  const izquierda = Math.min(Math.max(x - 70, 0), ancho - 150)
  return (
    <div className="pointer-events-none absolute z-10 w-[150px] rounded-lg bg-white px-3 py-2 text-xs shadow-lg ring-1 ring-escom-100"
      style={{ left: izquierda, top: Math.max(y - 8, 0), transform: 'translateY(-100%)' }}>
      {children}
    </div>
  )
}

function FilaTooltip({ color, nombre, valor }: { color: string; nombre: string; valor: string }) {
  return (
    <div className="flex items-center gap-2">
      <span className="h-0.5 w-3 rounded" style={{ background: color }} />
      <span className="font-semibold text-slate-900">{valor}</span>
      <span className="text-slate-500">{nombre}</span>
    </div>
  )
}

export function Leyenda({ series }: { series: { nombre: string; color: string }[] }) {
  return (
    <div className="flex flex-wrap gap-4 text-xs text-slate-600">
      {series.map((s) => (
        <span key={s.nombre} className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-sm" style={{ background: s.color }} /> {s.nombre}
        </span>
      ))}
    </div>
  )
}

// Columna con extremo de datos redondeado (4px) y base recta
function columna(x: number, y: number, w: number, h: number) {
  const r = Math.min(4, w / 2, h)
  if (h <= 0) return ''
  return `M${x},${y + h} V${y + r} Q${x},${y} ${x + r},${y} H${x + w - r} Q${x + w},${y} ${x + w},${y + r} V${y + h} Z`
}

// ---------------------------------------------------------------------
// Columnas agrupadas: dos series por categoría (p. ej. recibidos y concluidos por día)
// ---------------------------------------------------------------------

export function ColumnasAgrupadas({
  datos, series, etiqueta, alto = 220,
}: {
  datos: { clave: string; valores: number[] }[]
  series: { nombre: string; color: string }[]
  etiqueta: (clave: string) => string
  alto?: number
}) {
  const { ref, ancho } = useAncho()
  const [activo, setActivo] = useState<number | null>(null)
  const m = { arriba: 12, derecha: 8, abajo: 26, izquierda: 32 }
  const anchoUtil = ancho - m.izquierda - m.derecha
  const altoUtil = alto - m.arriba - m.abajo
  const marcas = marcasY(Math.max(1, ...datos.flatMap((d) => d.valores)))
  const tope = marcas[marcas.length - 1]!
  const banda = anchoUtil / Math.max(1, datos.length)
  const anchoBarra = Math.min(12, Math.max(2, (banda - 4) / series.length - 2))
  const grupo = series.length * anchoBarra + (series.length - 1) * 2
  const yDe = (v: number) => m.arriba + altoUtil - (v / tope) * altoUtil
  const cadaCuanto = Math.ceil(datos.length / Math.max(2, Math.floor(anchoUtil / 64)))

  return (
    <div ref={ref} className="relative">
      <svg width={ancho} height={alto} role="img" aria-label="Gráfica de columnas" onPointerLeave={() => setActivo(null)}>
        {marcas.map((v) => (
          <g key={v}>
            <line x1={m.izquierda} x2={ancho - m.derecha} y1={yDe(v)} y2={yDe(v)} stroke={v === 0 ? EJE : REJILLA} strokeWidth={1} />
            <text x={m.izquierda - 6} y={yDe(v) + 3} textAnchor="end" fontSize={10} fill={TEXTO_SUAVE}>{v}</text>
          </g>
        ))}
        {datos.map((d, i) => {
          const x0 = m.izquierda + i * banda + (banda - grupo) / 2
          return (
            <g key={d.clave}>
              {/* Zona de interacción: toda la banda del día, mayor que las barras */}
              <rect x={m.izquierda + i * banda} y={m.arriba} width={banda} height={altoUtil}
                fill={activo === i ? '#f4f7fb' : 'transparent'}
                onPointerEnter={() => setActivo(i)} onFocus={() => setActivo(i)} tabIndex={0} />
              {d.valores.map((v, s) => (
                <path key={s} d={columna(x0 + s * (anchoBarra + 2), yDe(v), anchoBarra, yDe(0) - yDe(v))}
                  fill={series[s]!.color} pointerEvents="none" opacity={activo === null || activo === i ? 1 : 0.55} />
              ))}
              {i % cadaCuanto === 0 && (
                <text x={m.izquierda + i * banda + banda / 2} y={alto - 8} textAnchor="middle" fontSize={10} fill={TEXTO_SUAVE}>
                  {etiqueta(d.clave)}
                </text>
              )}
            </g>
          )
        })}
      </svg>
      {activo !== null && (
        <Tooltip x={m.izquierda + activo * banda + banda / 2} y={yDe(Math.max(...datos[activo]!.valores))} ancho={ancho}>
          <div className="mb-1 text-slate-500">{etiqueta(datos[activo]!.clave)}</div>
          {series.map((s, j) => <FilaTooltip key={s.nombre} color={s.color} nombre={s.nombre} valor={String(datos[activo]!.valores[j])} />)}
        </Tooltip>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------
// Línea con marcadores y cruz de seguimiento (una serie)
// ---------------------------------------------------------------------

export function Linea({
  datos, unidad, etiqueta, detalle, alto = 200,
}: {
  datos: { clave: string; valor: number; extra?: string }[]
  unidad: string
  etiqueta: (clave: string) => string
  detalle?: (d: { clave: string; valor: number; extra?: string }) => string
  alto?: number
}) {
  const { ref, ancho } = useAncho()
  const [activo, setActivo] = useState<number | null>(null)
  const m = { arriba: 16, derecha: 16, abajo: 26, izquierda: 32 }
  const anchoUtil = ancho - m.izquierda - m.derecha
  const altoUtil = alto - m.arriba - m.abajo
  const marcas = marcasY(Math.max(1, ...datos.map((d) => d.valor)))
  const tope = marcas[marcas.length - 1]!
  const xDe = (i: number) => m.izquierda + (datos.length === 1 ? anchoUtil / 2 : (i / (datos.length - 1)) * anchoUtil)
  const yDe = (v: number) => m.arriba + altoUtil - (v / tope) * altoUtil
  const ruta = datos.map((d, i) => `${i ? 'L' : 'M'}${xDe(i)},${yDe(d.valor)}`).join(' ')

  function alMover(e: React.PointerEvent<SVGSVGElement>) {
    const x = e.clientX - e.currentTarget.getBoundingClientRect().left
    let cercano = 0
    datos.forEach((_, i) => { if (Math.abs(xDe(i) - x) < Math.abs(xDe(cercano) - x)) cercano = i })
    setActivo(cercano)
  }

  return (
    <div ref={ref} className="relative">
      <svg width={ancho} height={alto} role="img" aria-label="Gráfica de línea" onPointerMove={alMover} onPointerLeave={() => setActivo(null)}>
        {marcas.map((v) => (
          <g key={v}>
            <line x1={m.izquierda} x2={ancho - m.derecha} y1={yDe(v)} y2={yDe(v)} stroke={v === 0 ? EJE : REJILLA} strokeWidth={1} />
            <text x={m.izquierda - 6} y={yDe(v) + 3} textAnchor="end" fontSize={10} fill={TEXTO_SUAVE}>{v}</text>
          </g>
        ))}
        {activo !== null && <line x1={xDe(activo)} x2={xDe(activo)} y1={m.arriba} y2={yDe(0)} stroke={EJE} strokeWidth={1} />}
        <path d={`${ruta} L${xDe(datos.length - 1)},${yDe(0)} L${xDe(0)},${yDe(0)} Z`} fill={SERIE_1} opacity={0.1} />
        <path d={ruta} fill="none" stroke={SERIE_1} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
        {datos.map((d, i) => (
          <g key={d.clave}>
            <circle cx={xDe(i)} cy={yDe(d.valor)} r={activo === i ? 6 : 4} fill={SERIE_1} stroke={SUPERFICIE} strokeWidth={2} />
            {datos.length <= 8 || i % Math.ceil(datos.length / 6) === 0 ? (
              <text x={xDe(i)} y={alto - 8} textAnchor="middle" fontSize={10} fill={TEXTO_SUAVE}>{etiqueta(d.clave)}</text>
            ) : null}
          </g>
        ))}
        {/* Etiqueta directa solo en el último punto */}
        {datos.length > 0 && (
          <text x={xDe(datos.length - 1)} y={yDe(datos[datos.length - 1]!.valor) - 10} textAnchor="end" fontSize={11} fontWeight={600} fill="#0b0b0b">
            {datos[datos.length - 1]!.valor} {unidad}
          </text>
        )}
      </svg>
      {activo !== null && (
        <Tooltip x={xDe(activo)} y={yDe(datos[activo]!.valor)} ancho={ancho}>
          <div className="mb-1 text-slate-500">{etiqueta(datos[activo]!.clave)}</div>
          <FilaTooltip color={SERIE_1} nombre={unidad} valor={String(datos[activo]!.valor)} />
          {detalle && <div className="mt-1 text-slate-500">{detalle(datos[activo]!)}</div>}
        </Tooltip>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------
// Barras horizontales (una medida entre categorías)
// ---------------------------------------------------------------------

export function BarrasHorizontales({ datos }: { datos: { nombre: string; valor: number; detalle?: string }[] }) {
  const maximo = Math.max(1, ...datos.map((d) => d.valor))
  if (datos.length === 0) return <p className="py-6 text-center text-sm text-slate-400">Sin datos en el periodo</p>
  return (
    <ul className="space-y-3">
      {datos.map((d) => (
        <li key={d.nombre} className="group" title={`${d.nombre}: ${d.valor}${d.detalle ? ` (${d.detalle})` : ''}`}>
          <div className="mb-1 flex justify-between gap-2 text-xs">
            <span className="truncate text-slate-600">{d.nombre}</span>
            <span className="shrink-0 text-slate-500"><b className="text-slate-900">{d.valor}</b>{d.detalle ? ` · ${d.detalle}` : ''}</span>
          </div>
          <div className="h-3 rounded-r bg-escom-50">
            <div className="h-3 rounded-r transition-[width] group-hover:opacity-80"
              style={{ width: `${(d.valor / maximo) * 100}%`, background: SERIE_1, minWidth: d.valor ? 4 : 0 }} />
          </div>
        </li>
      ))}
    </ul>
  )
}
