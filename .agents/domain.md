# Documentación de dominio

Cómo deben usar las skills de ingeniería la documentación de dominio de este repo al explorar el código.

## Antes de explorar, lee esto

- **`GLOSSARY.md`** en la raíz del repo (términos canónicos; en especial **Año** y **Estación**, que no siguen el año natural).
- **`docs/adr/`**: lee los ADR que toquen la zona en la que vas a trabajar.

Si alguno de estos archivos no existe, **sigue sin decir nada**. No señales su ausencia ni sugieras crearlos de antemano. La skill `/domain-modeling` (a la que se llega con `/grill-with-docs` y `/improve-codebase-architecture`) los crea cuando de verdad se resuelven términos o decisiones.

## Estructura

Repo de un solo contexto:

```
/
├── GLOSSARY.md
└── docs/adr/
    ├── 0001-...md
    └── 0002-...md
```

## Usa el vocabulario del glosario

Cuando tu salida nombre un concepto del dominio (en el título de una issue, una propuesta de refactor, una hipótesis, el nombre de un test), usa el término tal como lo define `GLOSSARY.md`. No derives hacia sinónimos que el glosario evita expresamente.

Si el concepto que necesitas aún no está en el glosario, es una señal: o estás inventando lenguaje que el proyecto no usa (replantéatelo) o hay un hueco real (anótalo para `/domain-modeling`).

## Señala conflictos con ADR

Si tu salida contradice un ADR existente, dilo explícitamente en lugar de ignorarlo en silencio:

> _Contradice el ADR-0007 (…), pero merece reabrirse porque…_
