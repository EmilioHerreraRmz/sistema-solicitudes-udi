"""Figura 7.2: confianza de BETO en cada frase de prueba, aciertos frente a errores.

Eje en escala logarítmica de 1 − confianza (a la derecha, más confianza), porque
casi todas las confianzas están entre 0.99 y 0.999. Requiere calibracion.py.

Uso:  .\\.venv\\Scripts\\python.exe figura_calibracion.py
Salida: ../documento/figuras/fig_7_02_calibracion.svg
"""

import json
import math

from comun import RAIZ, RESULTADOS

SALIDA = RAIZ.parent / "documento" / "figuras" / "fig_7_02_calibracion.svg"
ACIERTO, ERROR = "#2a78d6", "#eb6834"
TINTA, SECUNDARIA, REJILLA = "#1a1a1a", "#3a4a5c", "#c5cfdb"
ANCHO, IZQ, DER = 860, 150, 830
PASO = 7
C_MIN, C_MAX = 0.75, 0.9992
TICKS = [0.80, 0.90, 0.95, 0.99, 0.995, 0.999]
ETIQUETAS_ERROR = {
    "la lap que me prestaron no prende": "«la lap que me prestaron…»",
    "ocupo maquina pa la practica de las 7": "«ocupo maquina pa la practica…»",
    "no puedo entrar al saes": "«no puedo entrar al saes»",
    "el proyector del salón no da imagen": "«el proyector…»",
    "la impresora del laboratorio no imprime": "«la impresora…»",
    "Oigan, una consulta, ¿me podrían apoyar a checar la terminal 22? No detecta el cable de red y me urge terminar mi laboratorio de BD.": "«…checar la terminal 22?…»",
}


def x(c: float) -> float:
    v, a, b = math.log10(1 - c), math.log10(1 - C_MIN), math.log10(1 - C_MAX)
    return IZQ + (a - v) / (a - b) * (DER - IZQ)


def fila(partes: list[str], titulo: str, sub: str, detalle: list[dict], y0: float) -> float:
    """Dibuja una fila de puntos apilados; devuelve la altura usada."""
    paso, r = PASO, 3.0
    columnas: dict[int, int] = {}
    puntos = []
    for d in sorted(detalle, key=lambda d: (d["beto"] != d["real"], d["confianza"])):
        px = x(d["confianza"])
        col = round(px / paso)
        n = columnas.get(col, 0)
        columnas[col] = n + 1
        puntos.append((col * paso, n, d))
    alto = max(columnas.values()) * paso + 12
    base = y0 + alto
    partes.append(f'<text x="16" y="{base - alto / 2 - 2:.1f}" font-size="15" font-weight="bold">{titulo}</text>')
    partes.append(f'<text x="16" y="{base - alto / 2 + 13:.1f}" font-size="13" fill="{SECUNDARIA}">{sub}</text>')
    partes.append(f'<line x1="{IZQ}" x2="{DER}" y1="{base + 6}" y2="{base + 6}" stroke="{REJILLA}"/>')
    for px, n, d in puntos:
        py = base - n * paso
        if d["beto"] == d["real"]:
            partes.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r}" fill="{ACIERTO}"/>')
        else:
            s = 4.8
            partes.append(f'<path d="M{px:.1f} {py - s:.1f}L{px + s:.1f} {py:.1f}L{px:.1f} {py + s:.1f}L{px - s:.1f} {py:.1f}Z" '
                          f'fill="{ERROR}" stroke="#ffffff" stroke-width="1.5"/>')
    return alto + 24, base, puntos


def main() -> None:
    r = json.loads((RESULTADOS / "calibracion.json").read_text(encoding="utf-8"))
    p = []
    y = 70
    alto1, base1, puntos1 = fila(p, "Prueba sintética", f"127 frases · ECE {r['prueba']['ece']:.3f}", r["prueba"]["frases_detalle"], y)
    y += alto1 + 70
    alto2, base2, puntos2 = fila(p, "Prueba difícil", f"38 frases · ECE {r['dificil']['ece']:.3f}", r["dificil"]["frases_detalle"], y)
    fondo = base2 + 30

    # Etiquetas directas de los errores, en escalones para que ninguna guía cruce un texto:
    # a la izquierda el texto se extiende hacia la izquierda y sube con x; a la derecha, al revés
    def etiquetar(puntos, base, ancla_derecha_desde):
        errores = sorted([t for t in puntos if t[2]["beto"] != t[2]["real"]], key=lambda t: t[0])
        izq = [t for t in errores if t[0] < ancla_derecha_desde]
        der = [t for t in errores if t[0] >= ancla_derecha_desde][::-1]
        tope = base - max(n for _, n, _ in puntos) * PASO
        for grupo, ancla in ((izq, "end"), (der, "start")):
            for nivel, (px, n, d) in enumerate(grupo):
                ty = min(tope, base - 40) - 16 - nivel * 18
                py = base - n * PASO
                p.append(f'<line x1="{px:.1f}" x2="{px:.1f}" y1="{ty + 3:.1f}" y2="{py - 7:.1f}" stroke="{SECUNDARIA}" stroke-width="0.8"/>')
                texto = f'{ETIQUETAS_ERROR.get(d["texto"], d["texto"])} {d["confianza"]:.3f}'
                if ancla == "end" and px - 7.2 * len(texto) < 16:
                    ancla = "start"  # no cabe a la izquierda del margen
                dx = -4 if ancla == "end" else 4
                p.append(f'<text x="{px + dx:.1f}" y="{ty:.1f}" text-anchor="{ancla}" font-size="13" fill="{SECUNDARIA}">'
                         f'{ETIQUETAS_ERROR.get(d["texto"], d["texto"])} {d["confianza"]:.3f}</text>')

    etiquetar(puntos1, base1, x(0.99))
    etiquetar(puntos2, base2, x(0.99))

    # Eje compartido y umbrales
    eje = fondo
    for t in TICKS:
        p.append(f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="60" y2="{eje}" stroke="{REJILLA}" stroke-width="0.6"/>')
        p.append(f'<text x="{x(t):.1f}" y="{eje + 16}" text-anchor="middle" font-size="13" fill="{SECUNDARIA}">{t:g}</text>')
    p.append(f'<text x="{(IZQ + DER) / 2:.0f}" y="{eje + 34}" text-anchor="middle" font-size="14" fill="{SECUNDARIA}">'
             f'Confianza de BETO (escala logarítmica de 1 − confianza)</text>')
    for u, texto, peso in [(0.80, "umbral actual 0.80", "bold"), (0.99, "0.99", "normal")]:
        p.append(f'<line x1="{x(u):.1f}" x2="{x(u):.1f}" y1="50" y2="{eje}" stroke="{TINTA}" stroke-width="1.2" stroke-dasharray="4 3"/>')
        p.append(f'<text x="{x(u) + 5:.1f}" y="58" font-size="13" font-weight="{peso}">{texto}</text>')

    # Título y leyenda
    cab = [
        f'<text x="16" y="22" font-size="16.5" font-weight="bold">Todas las predicciones superan el umbral de 0.80, incluidos los errores</text>',
        f'<circle cx="22" cy="40" r="4" fill="{ACIERTO}"/><text x="31" y="44" font-size="14">Acierto</text>',
        f'<path d="M98 34.8L103.2 40L98 45.2L92.8 40Z" fill="{ERROR}"/><text x="109" y="44" font-size="14">Error</text>',
    ]
    alto_total = eje + 46
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ANCHO} {alto_total:.0f}" '
           f'font-family="Arial, Helvetica, sans-serif" fill="{TINTA}">\n' + "\n".join(cab + p) + "\n</svg>\n")
    SALIDA.write_text(svg, encoding="utf-8")
    print(f"figura: {SALIDA} ({ANCHO}x{alto_total:.0f})")


if __name__ == "__main__":
    main()
