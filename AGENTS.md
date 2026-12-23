# just-relax-and-haiku

Lugar público donde un grupo de amigos deja sus **Haikus**, ordenados por **Año** y **Estación**, con una web estática en GitHub Pages. Es hermano de `just-relax-and-write` y `just-relax-and-have-fun`, pero sin Retos, sorteos, recordatorios ni automatización semanal.

Antes de diseñar o escribir algo, lee `GLOSSARY.md` y los ADR de `docs/adr/`.

Todo el contenido visible (README, guías, textos de la web y mensajes de validación) está en **español**. Los **Haikus** pueden estar en cualquier idioma.

## Cómo funciona

```text
web «Dejar un haiku» → formulario de issue (.github/ISSUE_TEMPLATE/dejar-haiku.yml)
        │
        ▼  .github/workflows/leave-haiku.yml (con scripts/leave_haiku.py)
haikus/<año>/<estación>/<autor>/<nombre>.txt   → un Haiku: tres líneas, UTF-8
        │
        ▼  scripts/build_site.py (con scripts/seasons.py)
web/data.json                                  → catálogo generado, fuera de Git
        │
        ▼  web/index.html + style.css + app.js
GitHub Pages                                   → con cada push a main y cada Haiku del bot
```

## Comandos

```bash
python3 scripts/preview.py                 # sirve la web en local y la regenera al recargar
python3 -m unittest discover -s tests      # pruebas
python3 scripts/build_site.py --strict     # validación: falla si algún Haiku no es válido
```

Cada Pull Request pasa las pruebas y la validación estricta.

## Decisiones que no se ven en el código

- **`web/`, no `docs/`**: se publica la carpeta entera, y `docs/` guarda los ADR.
- **La web calcula la Estación en curso** con el reloj y los cortes del catálogo, porque solo se regenera cuando alguien deja algo. Los cortes y los nombres visibles se cambian solo en `scripts/seasons.py`.
- **La llegada** de un **Haiku** es su entrada en `main`: la de una Pull Request es su merge. Por eso el despliegue necesita el historial completo.
- **Un Haiku no válido no frena a los demás**: el despliegue lo deja fuera y publica el resto; quien falla es la validación de la Pull Request.
- **El formulario une tres sitios**: `web/index.html` rellena los campos por su `id` y `leave_haiku.py` los lee por su `label` y en su orden. Si cambias uno, cambia los tres.
- **El bot nunca repite en su respuesta lo que alguien ha escrito**, y el texto de la issue va de archivo a archivo: ni dentro de un comando ni en el registro del workflow.
- **Una issue deja un solo Haiku**: el bot busca en el historial su commit, que termina en `(#<issue>)`. Así, una ejecución que se rompió a medias se puede repetir. No cambies ese asunto sin cambiar la búsqueda.
- **El bot vuelve a empezar sobre el `main` nuevo si no puede subir**, sin rebase: el nombre del archivo puede estar ya ocupado. El despliegue publica siempre el último `main`, no el commit que lo lanzó.
- **Aprobar es poner la etiqueta `aceptado`, no tenerla**: cuentan el permiso de quien la pone y el texto de ese momento, que sale del evento. Si quien la abrió no es colaborador, editarla después no publica nada, y para repetir una aprobación hay que quitar la etiqueta y volver a ponerla.
- **El aviso de «pendiente» se da una sola vez**: lleva una marca invisible que `leave-haiku.yml` busca en los comentarios del bot.
- **Pruebas en dos puntos**, siempre desde fuera: el generador (carpeta y fecha → catálogo y errores) y el bot (issue y contexto → archivo, estado y mensaje). La web se revisa a mano, a 360 px y en escritorio, en claro y oscuro, y con teclado.
- **Los Haikus de ejemplo viven solo en las pruebas**. Para ver la web con contenido, `preview.py --root` acepta otra carpeta con su `haikus/` y una copia de `web/`.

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
