# Gestor de issues: GitHub

Las issues y specs de este repo viven como issues de GitHub en `alfocal/just-relax-and-haiku`. Usa la CLI `gh` para todas las operaciones.

## Convenciones

- **Crear una issue**: `gh issue create --title "..." --body "..."`. Usa un heredoc para cuerpos de varias líneas.
- **Leer una issue**: `gh issue view <número> --json number,title,body,labels,comments`.
- **Listar issues**: `gh issue list --state open --json number,title,body,labels,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body]}]'` con los filtros `--label` y `--state` que correspondan.
- **Hacer una issue sub-issue de otra**: `gh issue create --parent <padre> ...`, o `gh issue edit <padre> --add-sub-issue <hija>` después (`gh` 2.94+). Con `gh` antiguo: `gh api --method POST repos/<owner>/<repo>/issues/<padre>/sub_issues -F sub_issue_id=<id-bd-hija>` (id de base de datos, como en **Bloqueos** abajo). Sin sub-issues, pon `Part of #<padre>` al principio del cuerpo de la hija.
- **Comentar una issue**: `gh issue comment <número> --body "..."`
- **Poner / quitar etiquetas**: `gh issue edit <número> --add-label "..."` / `--remove-label "..."`
- **Cerrar**: `gh issue close <número> --comment "..."`

El repo se infiere de `git remote -v`; `gh` lo hace solo cuando se ejecuta dentro del clon.

## Pull requests como superficie de triage

**PRs as a request surface: no.** _(Cámbialo a `yes` si este repo trata las PRs externas como peticiones de funcionalidad; `/triage` lee este indicador.)_

Con `yes`, las PRs pasan por las mismas etiquetas y estados que las issues, con los equivalentes de `gh pr`:

- **Leer una PR**: `gh pr view <número> --comments` y `gh pr diff <número>` para el diff.
- **Listar PRs externas para triage**: `gh api --paginate 'repos/{owner}/{repo}/pulls?state=open' --jq '.[] | select(.author_association | IN("OWNER","MEMBER","COLLABORATOR") | not) | {number, title, author: .user.login, author_association, labels: [.labels[].name]}'`.
- **Comentar / etiquetar / cerrar**: `gh pr comment`, `gh pr edit --add-label`/`--remove-label`, `gh pr close`.

GitHub comparte la numeración entre issues y PRs, así que un `#42` suelto puede ser cualquiera de las dos: resuélvelo con `gh pr view 42` y, si falla, `gh issue view 42`.

> Nota: las PRs con los **Haikus** de los amigos son envíos, no peticiones de funcionalidad; por eso el indicador está en `no`.

## Cuando una skill diga "publica en el gestor de issues"

Crea una issue de GitHub.

## Cuando una skill diga "obtén el ticket correspondiente"

Léelo como en **Leer una issue**.

## Operaciones de wayfinding

Las usa `/wayfinder`. El **mapa** es una única issue con issues **hijas** como tickets.

- **Mapa**: una issue con la etiqueta `wayfinder:map`, con el cuerpo Notes / Decisions-so-far / Fog. `gh issue create --label wayfinder:map`.
- **Ticket hijo**: una issue enlazada al mapa como sub-issue de GitHub (ver **Hacer una issue sub-issue de otra**). Si no hay sub-issues, añade la hija a una lista de tareas en el cuerpo del mapa y pon `Part of #<mapa>` al principio del cuerpo de la hija. Etiquetas: `wayfinder:<tipo>` (`research`/`prototype`/`grilling`/`task`). Al reclamarlo, se asigna a quien lo lleva.
- **Bloqueos**: las **dependencias nativas de issues** de GitHub, la representación canónica y visible en la UI. Añade una arista con `gh api --method POST repos/<owner>/<repo>/issues/<hija>/dependencies/blocked_by -F issue_id=<id-bd-bloqueante>`, donde `<id-bd-bloqueante>` es el **id de base de datos** numérico (`gh api repos/<owner>/<repo>/issues/<n> --jq .id`, _no_ el `#número` ni el `node_id`). GitHub informa `issue_dependencies_summary.blocked_by` (solo bloqueantes abiertos, la puerta real). Si no hay dependencias, usa una línea `Blocked by: #<n>, #<n>` al principio del cuerpo de la hija. Un ticket está desbloqueado cuando todos sus bloqueantes están cerrados.
- **Consulta de frontera**: lista las hijas abiertas del mapa (`gh issue list --state open`, limitado a las sub-issues / lista de tareas del mapa), descarta las que tengan un bloqueante abierto (`issue_dependencies_summary.blocked_by > 0`, o una issue abierta en la línea `Blocked by`) o una persona asignada; gana la primera en el orden del mapa.
- **Reclamar**: `gh issue edit <n> --add-assignee @me`, la primera escritura de la sesión.
- **Resolver**: `gh issue comment <n> --body "<respuesta>"`, luego `gh issue close <n>`, y añade un puntero de contexto (resumen + enlace) a Decisions-so-far del mapa.
