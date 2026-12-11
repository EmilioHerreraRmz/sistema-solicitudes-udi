# Clasificador de intención

Entrenamiento y evaluación del clasificador propio del asistente. Identifica si
un mensaje es sobre `correo`, `laptop`, `soporte` o `fuera_alcance`.

## Papel en el asistente

Gemini interpreta los mensajes. BETO participa mientras aún no hay servicio
identificado en la conversación:

- **Segunda opinión:** si contradice a Gemini con confianza ≥ 0.80, el asistente
  pregunta al usuario en lugar de adivinar.
- **Respaldo:** si Gemini no responde (cuota, caída, sin internet), BETO
  identifica el servicio y el asistente sigue en modo básico.

Esta decisión se tomó con los resultados de `resultados/comparacion.md`: BETO
supera a la línea base clásica, pero no a Gemini, y se equivoca con confianza
alta en casos ambiguos.

## Proceso (en orden)

| Paso | Script | Entorno | Resultado |
| --- | --- | --- | --- |
| 1 | `generar_dataset.py` | backend | `datos/entrenamiento.csv`, `datos/prueba.csv` |
| 2 | `entrenar_base.py` | ia | `modelos/base.joblib`, `resultados/base.json` |
| 3 | `entrenar_beto.py` | ia (GPU) | `modelos/beto-intencion/`, `resultados/beto.json` |
| 4 | `exportar_onnx.py` | ia | `../backend/modelos/intencion/` |
| 5 | `cuantizar.py` | ia | modelo int8 (~111 MB) si no pierde exactitud |
| 6 | `evaluar_gemini.py` | backend | `resultados/gemini.json` (~10 min por la cuota) |
| 7 | `evaluar.py` | ia | `resultados/comparacion.md` |
| 8 | `cargar_bd.py` | backend | conjuntos en la tabla `ejemplo_entrenamiento` |

Entornos (desde esta carpeta):

```
.\.venv\Scripts\python.exe entrenar_beto.py              # entorno ia
..\backend\.venv\Scripts\python.exe evaluar_gemini.py    # entorno backend
```

## Conjuntos de datos

- `entrenamiento.csv`: 959 frases sintéticas generadas con Gemini en 6 estilos.
- `prueba.csv`: 120 sintéticas (otras instrucciones) + 7 reales de la entrevista con la UDI.
- `prueba_dificil.csv`: 38 frases escritas a mano, cortas, con jerga y ambiguas.

La prueba sintética no distingue entre modelos (todos ~99 %) porque comparte
generador con el entrenamiento. La prueba difícil sí. **Pendiente:** un
conjunto de frases reales (encuesta a alumnos o histórico de correos de la UDI)
para la evaluación final de RNF-06; al tenerlo, se agrega como `origen=encuesta`,
se repiten los pasos 2 a 7 y se comparan los resultados.

## Resultados actuales

| Modelo | Prueba difícil | Latencia CPU |
| --- | --- | --- |
| TF-IDF + regresión logística | 81.6 % | ~2 ms |
| BETO (int8, ONNX) | 86.8 % | ~6 ms |
| Gemini (intérprete) | 94.7 % | ~750 ms |

# Extractor de datos (reconocimiento de entidades)

BETO ajustado para **marcar en el mensaje los datos de la solicitud**: fecha,
hora de inicio y de fin, asignatura, docente, ubicación, equipo, tipo de trámite
de correo y tipo de falla. Cada tipo de entidad se asocia a un campo de la base de
conocimiento (`extractor_comun.ENTIDADES`); las fechas y horas se convierten con
reglas (`backend/app/ia/normalizar.py`).

## Papel en el asistente

En el modo básico (Gemini no disponible), el extractor toma del mensaje todos los
datos que trae: «laptop para Redes con Martínez el martes de 3 a 5» llena cinco
campos de una vez, en lugar de preguntarlos uno por uno. Solo se usan los campos
que tiene el servicio en curso y todo pasa por la misma validación del servidor.

## Proceso (en orden)

| Paso | Script | Entorno | Resultado |
| --- | --- | --- | --- |
| 1 | `generar_dataset_extractor.py` | backend | `datos/extractor_entrenamiento.jsonl`, `datos/extractor_prueba.jsonl` |
| 2 | `prueba_dificil_extractor.py` | cualquiera | `datos/extractor_prueba_dificil.jsonl` (escrita a mano) |
| 3 | `entrenar_extractor.py` | ia (GPU) | `modelos/beto-extractor/`, `resultados/extractor_beto.json` |
| 4 | `exportar_extractor.py` | ia | `../backend/modelos/extractor/` (ONNX, int8 si no pierde F1) |
| 5 | `evaluar_extractor_gemini.py` | backend | `resultados/extractor_gemini.json` (~20 min por la cuota) |
| 6 | `evaluar_extractor.py` | ia | `resultados/extractor_comparacion.md` |

La línea base son reglas escritas a mano (`extractor_reglas.py`). Se evalúa en
dos niveles: F1 de entidades (fragmento y tipo exactos) y F1 de datos (pares
campo-valor ya convertidos), que es lo que recibe el asistente y permite
comparar también con Gemini.
