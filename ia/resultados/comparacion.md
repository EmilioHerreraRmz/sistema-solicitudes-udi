# Comparación de clasificadores de intención

Entrenamiento: 959 frases sintéticas. Prueba: 127 frases (sintéticas + 7 reales de la entrevista). Prueba difícil: 38 frases escritas a mano.

| Modelo | Exactitud prueba | F1 macro prueba | Exactitud difícil | F1 macro difícil | Latencia (ms) |
| --- | --- | --- | --- | --- | --- |
| TF-IDF + regresión logística | 99.2% | 0.992 | 81.6% | 0.818 | 2.25 |
| BETO (ONNX, CPU) | 99.2% | 0.992 | 86.8% | 0.873 | 82.21 |
| Gemini (intérprete del asistente) | 100.0% | 1.000 | 94.7% | 0.952 | 747.0 |

## Errores de TF-IDF + regresión logística en la prueba difícil (7)

- «la lap que me prestaron no prende»: real soporte, predijo laptop
- «ocupo maquina pa la practica de las 7»: real laptop, predijo soporte
- «no puedo entrar al saes»: real fuera_alcance, predijo correo
- «no me deja entrar al saes con mi boleta»: real fuera_alcance, predijo correo
- «olvidé la contraseña del wifi de la escuela»: real soporte, predijo correo
- «el proyector del salón no da imagen»: real fuera_alcance, predijo soporte
- «la impresora del laboratorio no imprime»: real fuera_alcance, predijo soporte

## Errores de BETO (ONNX, CPU) en la prueba difícil (5)

- «la lap que me prestaron no prende»: real soporte, predijo laptop
- «ocupo maquina pa la practica de las 7»: real laptop, predijo fuera_alcance
- «no puedo entrar al saes»: real fuera_alcance, predijo soporte
- «el proyector del salón no da imagen»: real fuera_alcance, predijo soporte
- «la impresora del laboratorio no imprime»: real fuera_alcance, predijo soporte

## Errores de Gemini (intérprete del asistente) en la prueba difícil (2)

- «el proyector del salón no da imagen»: real fuera_alcance, predijo soporte
- «la impresora del laboratorio no imprime»: real fuera_alcance, predijo soporte
