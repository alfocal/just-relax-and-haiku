# Just Relax and Haiku

Un lugar público y sin prisas donde un grupo de amigos deja sus haikus, ordenados por año y estación.

**Para leerlos**: [alfocal.github.io/just-relax-and-haiku](https://alfocal.github.io/just-relax-and-haiku/)

**Para dejar uno**: pulsa «Dejar un haiku» en la web, escribe los tres versos y confirma en GitHub. Un bot lo coloca en su estación y te responde con el enlace. Si no colaboras en el repositorio, tu haiku espera a que lo lea quien lo cuida, que lo aprueba con la etiqueta `aceptado`.

La portada es siempre la estación en curso, y al final de cada una hay un enlace a la anterior. No hay retos, sílabas contadas ni recordatorios.

## Dónde vive cada haiku

Cada haiku es un archivo de texto UTF-8 con tres líneas, una por verso:

```text
haikus/<año>/<estación>/<autor>/<nombre>.txt
```

- La **estación** es `primavera`, `verano`, `otono` o `invierno`, y es la del momento en que se escribió.
- El **año** va de primavera a invierno: un haiku de enero de 2027 va a `haikus/2026/invierno/`, que en la web se lee «Invierno 2026–27».
- El **autor** es su usuario de GitHub.

Al llegar a `main`, el haiku aparece solo en la web.

## Verla en tu ordenador

Con Python 3.11 o posterior, sin instalar nada más:

```bash
python3 scripts/preview.py
```

Abre la web en el navegador y la regenera cada vez que recargas.

## Los otros just-relax

- [Just Relax and Write](https://alfocal.github.io/just-relax-and-write/): un microrrelato a la semana.
- [Just Relax and Have Fun](https://alfocal.github.io/just-relax-and-have-fun/): un reto de pixel art a la semana.

## Licencia

El código tiene licencia [MIT](LICENSE). Los derechos de cada haiku son de su autor.
