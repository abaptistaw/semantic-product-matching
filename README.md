# Semantic Product Matching

Laboratorio reproducible de recuperación de productos mediante algoritmos textuales, embeddings locales y reglas deterministas. Demuestra una arquitectura de IA híbrida sin APIs de inferencia de pago.

[English](README.en.md) · [Resultados completos](benchmarks/RESULTS.md) · [Metodología](docs/REALISTIC.md)

![Comparación de recuperación de candidatos con el benchmark real local](docs/assets/retrieval-benchmark.png)

## Resultados reales de la versión 0.3.0

Qwen3 Embedding 0.6B ejecutado mediante Ollama en Windows 10, con GTX 1080 de 8 GB, Intel i7-4790 y 32 GB de RAM. Catálogo de 5.000 referencias y 100 consultas sintéticas redactadas manualmente y etiquetadas antes de la evaluación.

| Recuperación | Top 1 | Top 5 | Top 10 |
|---|---:|---:|---:|
| Palabras | 50,00 % | 66,25 % | 71,25 % |
| Trigramas | 73,75 % | 87,50 % | 95,00 % |
| Fusión textual | 71,25 % | 87,50 % | 93,75 % |
| Semántica (Qwen) | 72,50 % | 93,75 % | 96,25 % |
| **Fusión textual + IA** | **82,50 %** | **97,50 %** | **98,75 %** |

El motor híbrido recuperó al menos un candidato relevante en 79 de las 80 consultas con productos disponibles, frente a 76 de 80 usando trigramas. Las 60 solicitudes con una referencia única fueron recuperadas dentro de las diez primeras. No significa que haya identificado automáticamente las 60: el motor de decisión mantuvo las reglas anteriores, con solo 6 propuestas únicas correctas y 42 decisiones correctas de las 100, sin propuestas incorrectas en este conjunto. Los 20 casos sin referencia no se incluyen en métricas de recuperación.

Las marcas y especificaciones son ficticias. No se han utilizado datos reales de clientes. No se afirma que este rendimiento se generalice a catálogos reales.

[Informe real JSON](benchmarks/v03-real-realistic.json) · [Detalle CSV](benchmarks/v03-real-realistic.csv)

## Funcionalidades

- Búsqueda por SKU, palabras, trigramas y similitud semántica.
- Fusión de rankings mediante Reciprocal Rank Fusion (RRF).
- Extracción de características y validación independiente de compatibilidad.
- Caché de embeddings con identidad del modelo y catálogo.
- Interfaz local bilingüe Streamlit y análisis de resultados históricos.
- Exportación JSON/CSV y pruebas automatizadas.

## Iniciar en Windows

Desde la carpeta del proyecto, disponer de Python 3.13, revisar los scripts y ejecutar:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\INSTALL.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\RUN.ps1
```

La instalación crea o reutiliza un entorno virtual local. No modifica Python global, controladores ni instala modelos. El servidor Streamlit se limita a loopback. La pestaña **Desafío realista** permite consultar los resultados reales incluidos sin Ollama. Para detener Streamlit, Ctrl+C.

## Repetir la evaluación

Iniciar Ollama y confirmar que existe el modelo:

```powershell
ollama list
# Solo si falta:
ollama pull qwen3-embedding:0.6b
```

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\BENCHMARK.ps1 -Semantic -Split realistic
```

El resultado se guarda en `benchmarks/local-v03-realistic.json` y `.csv`. Esos archivos locales no se suben a Git por defecto. Se conservan los informes históricos incluidos. Omitir `-Semantic` para ejecutar el benchmark sin IA. Si Ollama no responde, el modo semántico se detiene con error; no simula resultados.

El primer uso del modelo puede demorar por la indexación del catálogo. El índice puede reutilizarse en las siguientes ejecuciones. Para ejecutar desde Python en otras plataformas, consultar [README en inglés](README.en.md#quick-start).

## Estructura de datos y límites

Se incluyen 5.000 productos ficticios, 1.000 solicitudes generadas (200 de calibración y 800 de prueba), 45 casos anteriores y un conjunto adicional congelado de 100 consultas realistas sintéticas. Hit@K mide la presencia de al menos un candidato relevante, no certeza de identificación ni compatibilidad.

Este proyecto es una demostración educativa, sin conexión a ERP ni a clientes. No debe usarse para cotizar o seleccionar componentes técnicos sin verificar sus características. Las pruebas de código se ejecutaron en Linux con Python 3.12 y 3.13; la inferencia de IA se ejecutó en el equipo del propietario. La versión de portafolio incorpora evidencia real sin modificar los algoritmos de la versión 0.3.0. La interfaz empaquetada aún requiere comprobación visual de ejecución; el flujo inicial de CI de GitHub se ejecutó correctamente en Windows y Linux.

Licencia MIT para el proyecto y los datos sintéticos. Véase [licencia](LICENSE) y [dependencias externas](docs/THIRD_PARTY.md).
