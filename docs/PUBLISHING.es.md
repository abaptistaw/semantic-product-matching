# Preparación del repositorio público

Este snapshot contiene código, datos sintéticos y resultados de benchmark.
No incluye modelos, índices vectoriales, entornos virtuales, informes locales
ignorados, credenciales ni la observación informal inicial. Mantén la copia de
desarrollo separada.

## Antes de publicar

1. Extrae el ZIP en una carpeta nueva, por ejemplo una carpeta de portafolio.
2. Revisa README.md, README.es.md, LICENSE y los informes en benchmarks.
3. Verifica el nombre y titular de la licencia MIT (actualmente "Tony —
   semantic-product-matching contributors") y cámbialo si corresponde.
4. Confirma que quieres publicar los datos sintéticos y los resultados del
   hardware de prueba. No subas catálogos reales, conversaciones, secretos
   ni archivos privados.
5. Si vas a mostrar una captura de la interfaz, ejecuta RUN.ps1 y comprueba
   la pestaña Desafío realista. No se adjuntó una imagen simulada de la UI.

## Git

Nombre recomendado: `semantic-product-matching`

Descripción recomendada:

> Hybrid product retrieval with local Ollama embeddings, reciprocal rank fusion, deterministic validation, and reproducible benchmarks.

Temas sugeridos: `python`, `ollama`, `embeddings`, `semantic-search`,
`information-retrieval`, `hybrid-search`, `rrf`, `streamlit`, `local-ai`,
`benchmark`.

Crea en GitHub un repositorio vacío con el nombre indicado, sin README, licencia
o .gitignore automáticos (ya se incluyen). Confirma la cuenta y la visibilidad
pública antes de realizar el push. Desde la carpeta recién extraída:

```powershell
git init -b main
git add .
git status --short
git diff --cached --stat
```

Inspecciona la lista de archivos, especialmente que no aparezcan .venv, .cache
ni informes locales. Si todo está correcto:

```powershell
git commit -m "feat: publish hybrid product matching research lab"
git remote add origin URL_DEL_REPOSITORIO
git push -u origin main
```

Reemplaza URL_DEL_REPOSITORIO por la URL real del repositorio vacío creado.
No ejecutes estos comandos en un repositorio existente o una carpeta de otro
proyecto. La publicación es una decisión explícita del propietario.

Una vez completado el push, revisa el README renderizado y el flujo Actions.
Si los checks pasan, opcionalmente crea etiqueta v0.3.0 y release. La
configuración de CI se incluye, pero no se afirma que haya pasado en GitHub.
