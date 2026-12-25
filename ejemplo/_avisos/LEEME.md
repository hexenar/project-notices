# Tablero de avisos

Un proyecto deja un aviso aquí. El proyecto que lo recibe lo lee al abrir. Nadie copia mensajes a mano.

En esta guía, «la persona» es quien decide sobre los proyectos. `notices.py` es el programa del tablero.

## Reglas de forma

1. Escribe frases de 20 palabras o menos.
2. Escribe una acción por frase.
3. Pon la condición primero: «Si X, haz Y».
4. Usa voz activa.
5. Usa un solo nombre para cada cosa.
6. No escribas datos privados en un aviso.

Estas reglas se inspiran en ASD-STE100 (Simplified Technical English). No son esa norma.

El programa solo cuenta las palabras de cada paso de «Qué hacer». Lo demás lo cuida quien escribe.

## Carpetas

- `pendientes/`: avisos sin cerrar.
- `hechos/`: avisos cerrados. El programa los mueve aquí.
- `proyectos.txt`: lista de proyectos.
- Cada aviso es un archivo. Así, dos sesiones no escriben el mismo archivo.

## Proyectos

`proyectos.txt` lleva un renglón por proyecto: `nombre | descripción`. La descripción es opcional.

- El nombre lleva minúsculas sin acento, números y guiones.
- Un renglón que empieza con `#` es un comentario.
- Si un proyecto nuevo necesita avisos, agrega su renglón.

## Acciones

Cada elemento de un aviso lleva una acción.

| Acción | Significado |
|---|---|
| `AGREGAR` | Algo nuevo. Propón dónde entra. |
| `REEMPLAZAR` | Sustituye algo que ya está. Di qué. |
| `REVISAR` | Coteja lo que ya está contra la fuente. |
| `LEER` | Solo informa. No cambia nada. |

## Formato de un aviso

El programa pone el nombre del archivo: `AAAAMMDD-NN_de-<de>_para-<para>.md`.

```
---
id: 20260315-01
fecha: 2026-03-15
de: huerto
para: recetario
estado: pendiente
resumen: Sobra calabaza: 2 recetas por agregar
cosecha: calabaza, albahaca
fuente: huerto/cosecha-marzo.md
---

## Qué hacer
1. Lee la lista de la cosecha en `huerto/cosecha-marzo.md`.
2. Propón a la persona el cambio para cada elemento.
3. Si la persona da el visto bueno, escribe con las reglas de tu proyecto.
4. Cierra el aviso con `notices.py cerrar <id>`.

## Elementos
| Elemento | Acción | Destino | Detalle |
|---|---|---|---|
| Crema de calabaza | AGREGAR | sopas | Usa 2 calabazas medianas |
| Pesto | REVISAR | salsas | La receta pide más albahaca de la que hay |

## Bitácora
- 2026-03-15 · creado por huerto
```

- `resumen`: una línea de 120 caracteres o menos. La lista breve solo muestra esa línea.
- `fuente`: opcional. Es el archivo del que sale el aviso. La ruta parte de la carpeta que contiene `_avisos/`.
- Otros campos: opcionales. Agrégalos con `--campo clave=valor`.
- `cerrado`: es la fecha de cierre. La pone el programa.

## Qué hace el proyecto que recibe

1. Al abrir, corre `notices.py pendientes --para <proyecto> --breve`.
2. Si hay avisos, muestra la lista a la persona.
3. Si la persona elige un aviso, lee solo ese con `notices.py ver <id>`.
4. Propón el cambio para cada elemento.
5. Espera el visto bueno de la persona.
6. Si el trabajo sigue en otra sesión, anota el avance con `notices.py avance <id> --nota "…"`.
7. Si un elemento no aplica, dilo en la nota.
8. Si todos los elementos están hechos o descartados, cierra con `notices.py cerrar <id> --nota "…"`.

El aviso no autoriza a escribir. Mandan las reglas del proyecto que recibe y el visto bueno de la persona.

## Qué hace el proyecto que avisa

1. Escribe «Qué hacer» y «Elementos» en un archivo temporal.
2. Crea el aviso con `notices.py nuevo --de <de> --para <para> --resumen "…" --cuerpo <archivo>`.
3. Si avisas a dos proyectos, crea dos avisos.
4. Corre `notices.py revisar`.
5. Si `revisar` da hallazgos, corrige el aviso.

## Comandos

| Comando | Qué hace |
|---|---|
| `notices.py pendientes [--para X] [--breve]` | Lista los avisos sin cerrar. |
| `notices.py resumen` | Cuenta los pendientes por proyecto. |
| `notices.py ver <id>` | Imprime un aviso. |
| `notices.py nuevo --de X --para Y --resumen "…" --cuerpo F [--fuente R] [--campo c=v]` | Crea un aviso. |
| `notices.py avance <id> --nota "…"` | Agrega una línea fechada a la bitácora. No cierra. |
| `notices.py cerrar <id> [--nota "…"]` | Marca `hecho` y mueve el archivo a `hechos/`. |
| `notices.py revisar` | Comprueba el formato. Sale 0 si todo está bien y 1 si hay hallazgos. |
