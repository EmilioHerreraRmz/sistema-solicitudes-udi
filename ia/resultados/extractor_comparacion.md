# Comparación de extractores (fecha de referencia 2026-11-09)

## prueba (180 mensajes, 579 entidades)

| Modelo | F1 entidades | F1 datos | Precisión datos | Exhaustividad datos | Mensajes exactos | Latencia mediana |
|---|---|---|---|---|---|---|
| reglas | 0.609 | 0.845 | 0.991 | 0.737 | 56.7% | 0.106 ms |
| beto | 0.911 | 0.979 | 0.990 | 0.967 | 91.7% | 26.49 ms |
| gemini | — | 0.896 | 0.960 | 0.840 | 73.9% | 888.0 ms |

F1 de datos por campo:

| Campo | Reglas | BETO | Gemini |
|---|---|---|---|
| asignatura | 0.303 | 0.991 | 0.904 |
| docente | 0.276 | 1.000 | 0.936 |
| equipo | 0.892 | 0.971 | 0.941 |
| fecha | 1.000 | 1.000 | 0.807 |
| hora_fin | 0.986 | 0.986 | 0.892 |
| hora_inicio | 0.992 | 0.983 | 0.868 |
| tipo_falla | 0.907 | 0.871 | 0.936 |
| tipo_tramite | 0.899 | 0.990 | 0.874 |
| ubicacion | 0.985 | 1.000 | 0.944 |

## dificil (56 mensajes, 84 entidades)

| Modelo | F1 entidades | F1 datos | Precisión datos | Exhaustividad datos | Mensajes exactos | Latencia mediana |
|---|---|---|---|---|---|---|
| reglas | 0.697 | 0.887 | 1.000 | 0.798 | 76.8% | 0.062 ms |
| beto | 0.754 | 0.911 | 0.906 | 0.917 | 80.4% | 12.59 ms |
| gemini | — | 0.947 | 0.941 | 0.952 | 91.1% | 919.5 ms |

F1 de datos por campo:

| Campo | Reglas | BETO | Gemini |
|---|---|---|---|
| asignatura | 0.000 | 0.923 | 1.000 |
| docente | 0.857 | 1.000 | 1.000 |
| equipo | 0.923 | 0.667 | 0.714 |
| fecha | 0.957 | 0.917 | 0.870 |
| hora_fin | 0.923 | 1.000 | 1.000 |
| hora_inicio | 0.952 | 0.952 | 1.000 |
| tipo_falla | 0.909 | 0.914 | 1.000 |
| tipo_tramite | 1.000 | 0.941 | 1.000 |
| ubicacion | 0.875 | 0.947 | 0.900 |
