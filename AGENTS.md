# just-relax-and-haiku

Lugar público donde un grupo de amigos deja sus **Haikus**, ordenados por **Año** y **Estación**, con una web estática en GitHub Pages. Es hermano de `just-relax-and-write` y `just-relax-and-have-fun`, pero sin Retos, sorteos, recordatorios ni automatización semanal.

Todavía no hay código. Antes de diseñar o escribir algo, lee `GLOSSARY.md` y los ADR de `docs/adr/`.

Todo el contenido visible (README, guías, textos de la web y mensajes de validación) está en **español**. Los **Haikus** pueden estar en cualquier idioma.

## Límites del proyecto

- **Que siga siendo tranquilo**: sin contador de sílabas, rankings, votaciones, rachas ni avisos. Lo único que se comprueba de un **Haiku** es que tenga tres **Versos** con texto.
- **Enlaces a otros proyectos**: solo en el pie de la web y en el README, nunca entre los **Haikus**. Kire no se nombra como disponible hasta que esté a la venta.
- **Sin dependencias**: Python con la librería estándar, y HTML, CSS y JS sin bundler, como en `just-relax-and-write`.

## Prototipo del diseño

La web sigue la variante **A · Hoja** del prototipo desechable `prototypes/estaciones.html`, que vive solo en la rama `prototype/estaciones`. Sirve de referencia visual (tonos de cada **Estación**, tipografía y espacios); su código no se lleva a `main`.

## Commits y Pull Requests

- **Sin atribución a agentes**: no añadas `Co-Authored-By:` de un agente, `Claude-Session:`, "Generated with Claude Code" ni nada parecido en commits, descripciones de PR o comentarios.
- **Ningún agente es autor**: antes de commitear, comprueba `git config user.name` y `git config user.email`; si es un agente o no está configurado, pregunta a nombre de quién deben ir.

## Agent skills

### Gestor de issues

Las issues y specs viven en GitHub Issues (`alfocal/just-relax-and-haiku`), con la CLI `gh`. Ver `.agents/issue-tracker.md`.

### Etiquetas de triage

Las cinco etiquetas canónicas por defecto (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). Ver `.agents/triage-labels.md`.

### Documentación de dominio

Un solo contexto: `GLOSSARY.md` y `docs/adr/` en la raíz. Ver `.agents/domain.md`.
