#!/usr/bin/env python3
"""
notices.py — tablero de avisos entre proyectos, en archivos .md.

Un proyecto deja un aviso para otro: un archivo corto con pasos y elementos. La sesión del otro
proyecto lo ve al abrir, propone los cambios y espera el visto bueno de la persona. El aviso
informa; no autoriza a escribir.

Uso (cada comando y cada opción tienen también su nombre en inglés):
  notices.py iniciar [--lang es|en] [--proyectos a,b,c]
  notices.py pendientes [--para X] [--breve]
  notices.py resumen
  notices.py ver <id>
  notices.py nuevo --de X --para Y --resumen "…" --cuerpo ARCHIVO [--fuente RUTA] [--campo clave=valor]…
  notices.py avance <id> --nota "…"
  notices.py cerrar <id> [--nota "…"]
  notices.py revisar

El tablero es la carpeta `_avisos/` (en español) o `_notices/` (en inglés); su nombre fija el
idioma de los archivos, los mensajes y la ayuda. Se busca en --raiz, en la variable NOTICES_ROOT
o, sin ellas, desde el directorio actual hacia arriba.

Código de salida: 0 = bien · 1 = `revisar` encontró algo, o `cerrar` recibió un aviso ya cerrado ·
2 = error.

Solo escribe dentro del tablero. Archivos en UTF-8 con LF; el frontmatter se lee a mano (líneas
«clave: valor»), sin YAML.
"""
import argparse
import contextlib
import datetime
import errno
import os
import re
import sys
import tempfile
import time
import traceback
import unicodedata
from pathlib import Path

try:
    import fcntl
except ImportError:                                # Windows
    fcntl = None
    import msvcrt

VERSION = "1.0.0"
VARIABLE_RAIZ = "NOTICES_ROOT"
OBLIGATORIOS = ("id", "fecha", "de", "para", "estado", "resumen")
TOPE_RESUMEN = 120
TOPE_PALABRAS = 20
CANDADO = ".notices.lock"
ESPERA_CANDADO = 10                                # segundos
RX_ARCHIVO = re.compile(r"^(\d{8}-\d{2})_.*\.md$")
RX_ID = re.compile(r"\d{8}-\d{2}")
RX_FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")
RX_PROYECTO = re.compile(r"[a-z0-9][a-z0-9-]*")
RX_CAMPO = re.compile(r"[^\W_](?:[^\W_]|-)*")      # letras, números y guion

# ---------- textos ----------
# La guía que `iniciar` deja en el tablero cumple sus propias reglas de forma; una prueba lo comprueba.
GUIA_ES = """\
# Tablero de avisos

Un proyecto deja un aviso aquí. El proyecto que lo recibe lo lee al abrir. Nadie copia mensajes a mano.

En esta guía, «la persona» es quien decide sobre los proyectos. `notices.py` es el programa del tablero.

## Reglas de forma

1. Escribe frases de {palabras} palabras o menos.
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

- `resumen`: una línea de {resumen} caracteres o menos. La lista breve solo muestra esa línea.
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
"""

GUIA_EN = """\
# Notice board

A project leaves a notice here. The project that receives it reads it when it opens. Nobody copies messages by hand.

In this guide, "the person" is whoever decides about the projects. `notices.py` is the program of the board.

## Writing rules

1. Write sentences of {palabras} words or fewer.
2. Write one action per sentence.
3. Put the condition first: "If X, do Y".
4. Use the active voice.
5. Use one name for each thing.
6. Do not write private data in a notice.

These rules take inspiration from ASD-STE100 (Simplified Technical English). They are not that standard.

The program only counts the words in each step of "What to do". The writer takes care of the rest.

## Folders

- `pending/`: open notices.
- `done/`: closed notices. The program moves them here.
- `projects.txt`: list of projects.
- Each notice is one file. This way, two sessions do not write the same file.

## Projects

`projects.txt` has one line per project: `name | description`. The description is optional.

- The name has lowercase letters without accents, numbers and hyphens.
- A line that starts with `#` is a comment.
- If a new project needs notices, add its line.

## Actions

Each item in a notice has one action.

| Action | Meaning |
|---|---|
| `ADD` | Something new. Propose where it goes. |
| `REPLACE` | Replaces something that is already there. Say what. |
| `REVIEW` | Compare what is already there with the source. |
| `READ` | For information only. It changes nothing. |

## Format of a notice

The program sets the file name: `YYYYMMDD-NN_from-<from>_to-<to>.md`.

```
---
id: 20260315-01
date: 2026-03-15
from: garden
to: cookbook
status: pending
summary: Too much squash: 2 recipes to add
harvest: squash, basil
source: garden/march-harvest.md
---

## What to do
1. Read the harvest list in `garden/march-harvest.md`.
2. Propose the change for each item to the person.
3. If the person approves, write with the rules of your project.
4. Close the notice with `notices.py close <id>`.

## Items
| Item | Action | Destination | Detail |
|---|---|---|---|
| Squash soup | ADD | soups | Uses 2 medium squashes |
| Pesto | REVIEW | sauces | The recipe needs more basil than there is |

## Log
- 2026-03-15 · created by garden
```

- `summary`: one line of {resumen} characters or fewer. The brief list shows only that line.
- `source`: optional. It is the file the notice comes from. The path starts at the folder that contains `_notices/`.
- Other fields: optional. Add them with `--field key=value`.
- `closed`: it is the closing date. The program sets it.

## What the receiving project does

1. When you open, run `notices.py list --to <project> --brief`.
2. If there are notices, show the list to the person.
3. If the person picks a notice, read only that one with `notices.py show <id>`.
4. Propose the change for each item.
5. Wait for the person's approval.
6. If the work continues in another session, record the progress with `notices.py note <id> --note "…"`.
7. If an item does not apply, say so in the note.
8. If every item is done or discarded, close with `notices.py close <id> --note "…"`.

The notice does not authorize writing. The rules of the receiving project and the person's approval come first.

## What the sending project does

1. Write "What to do" and "Items" in a temporary file.
2. Create the notice with `notices.py new --from <from> --to <to> --summary "…" --body <file>`.
3. If you notify two projects, create two notices.
4. Run `notices.py check`.
5. If `check` reports findings, correct the notice.

## Commands

| Command | What it does |
|---|---|
| `notices.py list [--to X] [--brief]` | Lists the open notices. |
| `notices.py summary` | Counts the pending notices per project. |
| `notices.py show <id>` | Prints a notice. |
| `notices.py new --from X --to Y --summary "…" --body F [--source R] [--field k=v]` | Creates a notice. |
| `notices.py note <id> --note "…"` | Adds a dated line to the log. Does not close. |
| `notices.py close <id> [--note "…"]` | Marks `done` and moves the file to `done/`. |
| `notices.py check` | Checks the format. Exits 0 if all is well and 1 if there are findings. |
"""

FRAGMENTO_ES = """\
## Avisos entre proyectos

En estos pasos, `notices.py` quiere decir `{programa}`.

1. Al abrir un proyecto, corre `notices.py pendientes --para <proyecto> --breve` y muestra la lista a la persona.
2. Lee solo el aviso que la persona elija, con `notices.py ver <id>`.
3. El aviso no autoriza a escribir. Propón cada cambio y espera el visto bueno de la persona.
4. Al terminar, cierra el aviso con `notices.py cerrar <id> --nota "…"`. La nota dice qué se hizo y qué no
   aplicó."""

FRAGMENTO_EN = """\
## Notices between projects

In these steps, `notices.py` means `{programa}`.

1. When you open a project, run `notices.py list --to <project> --brief` and show the list to the person.
2. Read only the notice that the person picks, with `notices.py show <id>`.
3. The notice does not authorize writing. Propose each change and wait for the person's approval.
4. When you finish, close the notice with `notices.py close <id> --note "…"`. The note says what was done and what
   did not apply."""

TEXTOS = {
    "es": {
        # formato en disco
        "carpeta": "_avisos",
        "pendientes": "pendientes",
        "hechos": "hechos",
        "proyectos": "proyectos.txt",
        "guia": "LEEME.md",
        "archivo": "{id}_de-{de}_para-{para}.md",
        "campos": {"id": "id", "fecha": "fecha", "de": "de", "para": "para", "estado": "estado",
                   "resumen": "resumen", "fuente": "fuente", "cerrado": "cerrado"},
        "estados": {"pendiente": "pendiente", "hecho": "hecho"},
        "secciones": {"que_hacer": "Qué hacer", "bitacora": "Bitácora"},
        "niveles": {"ERROR": "ERROR", "AVISO": "AVISO"},
        "meses": ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"),
        # nombres de comandos y opciones: valen los de todos los idiomas, y la ayuda abre con el propio
        "comandos": {"iniciar": "iniciar", "pendientes": "pendientes", "resumen": "resumen", "ver": "ver",
                     "nuevo": "nuevo", "avance": "avance", "cerrar": "cerrar", "revisar": "revisar"},
        "opciones": {"raiz": "--raiz", "lang": "--lang", "proyectos": "--proyectos", "para": "--para",
                     "breve": "--breve", "de": "--de", "resumen": "--resumen", "cuerpo": "--cuerpo",
                     "fuente": "--fuente", "campo": "--campo", "nota": "--nota"},
        # plantillas de `iniciar`
        "t_guia": GUIA_ES,
        "t_proyectos": "# Un renglón por proyecto: nombre | descripción\n"
                       "# El nombre lleva minúsculas sin acento, números y guiones. La descripción es opcional.\n",
        "t_fragmento": FRAGMENTO_ES,
        # errores (código 2)
        "error": "error: {texto}",
        "sin_tablero": "no hay un tablero (`_avisos/` o `_notices/`) en {ruta}; créalo con «notices.py iniciar»",
        "sin_tablero_arriba": "no hay un tablero (`_avisos/` o `_notices/`) en {ruta} ni en las carpetas de arriba; "
                              "créalo con «notices.py iniciar» o di dónde está con --raiz",
        "sin_carpeta": "no existe la carpeta {ruta}",
        "ya_hay_tablero": "ya hay un tablero en {ruta}; no cambié nada",
        "sin_lista": "falta {ruta}, la lista de proyectos: un renglón por proyecto, «nombre | descripción»",
        "lista_vacia": "{opcion} {nombre!r} no es un nombre válido: la lista de proyectos está vacía; "
                       "agrega el proyecto en {ruta}",
        "renglon": "{ruta}, renglón {n}",
        "proyecto_mal_escrito": "{donde}: «{nombre}» no es un nombre de proyecto; usa minúsculas sin acento, "
                                "números y guiones",
        "proyecto_repetido": "{donde}: el proyecto «{nombre}» está repetido",
        "nombre_invalido": "{opcion} {nombre!r} no es un nombre válido; usa uno de: {lista}",
        "id_invalido": "id inválido {id!r}: se espera AAAAMMDD-NN",
        "id_repetido": "el id {id} está repetido; cambia el número de uno, en el nombre y en el campo «id»:\n{lista}",
        "no_existe": "no existe el aviso {id}",
        "no_pendiente": "no hay aviso pendiente con id {id}",
        "sin_cabecera": "{ruta} no tiene frontmatter; corre «notices.py revisar»",
        "no_utf8": "{ruta} no está en UTF-8",
        "vacio": "{opcion} está vacío",
        "con_saltos": "{opcion} no puede llevar saltos de línea",
        "resumen_largo": "{opcion} tiene {n} caracteres; el máximo es {tope}",
        "sin_fuente": "{opcion} no existe en la raíz del tablero: {ruta}",
        "sin_cuerpo": "{opcion} no existe: {ruta}",
        "campo_invalido": "{opcion} {valor!r} no es válido; se espera clave=valor, y la clave solo lleva letras, "
                          "números y guion",
        "campo_reservado": "{opcion}: «{campo}» es un campo del programa",
        "campo_repetido": "{opcion}: el campo «{campo}» está repetido",
        "sin_numero": "ya no hay número libre para el {fecha}",
        "ocupado": "otra sesión está escribiendo en el tablero; esperé {n} s. Vuelve a intentarlo",
        # salida de los comandos
        "p_iniciado": "tablero creado en {ruta}",
        "p_proyectos": "proyectos: {lista}",
        "p_sin_proyectos": "agrega tus proyectos en {ruta}, un renglón por proyecto",
        "p_pegar": "\nPega esto en el CLAUDE.md o AGENTS.md que lee tu asistente:\n",
        "p_cero": "0 avisos pendientes",
        "p_cero_para": "0 avisos pendientes para {para}",
        "p_bitacora": "    bitácora: {texto}",
        "p_bitacora_vacia": "(vacía)",
        "p_hace": "hace {n} días",
        "p_hace_uno": "hace {n} día",
        "p_fecha_invalida": "fecha inválida",
        "p_por_proyecto": "{para}: {n}{viejo}",
        "p_viejo": " (el más viejo del {dia:02d}-{mes})",
        "p_total": "total: {n}",
        "p_avance": "avance anotado en {ruta}",
        "p_cerrado": "cerrado {id} → {ruta}",
        "p_ya_cerrado": "aviso: {id} ya está cerrado ({ruta})",
        "b_creado": "creado por {de}",
        "b_cerrado": "cerrado: {nota}",
        "b_sin_nota": "sin nota",
        # hallazgos de `revisar`
        "r_sin_cabecera": "sin frontmatter entre «---»",
        "r_falta": "falta el campo «{campo}»",
        "r_id": "el id {id} no coincide con el del nombre del archivo ({numero})",
        "r_fecha": "fecha inválida {fecha!r}: se espera AAAA-MM-DD",
        "r_nombre": "«{campo}: {nombre}» no es un nombre válido (lista en proyectos.txt)",
        "r_estado": "estado «{estado}» en {carpeta}/; debe ser «{debido}»",
        "r_fuente": "la fuente no existe: {ruta}",
        "r_resumen": "resumen de {n} caracteres; el máximo es {tope}",
        "r_frase": "Qué hacer, paso {paso}: frase de {n} palabras; el máximo es {tope}",
        "r_repetido": "id repetido {id}: {rutas}",
        "r_total": "{n} avisos revisados · {errores} ERROR · {avisos} AVISO",
        # ayuda
        "h_descripcion": "Tablero de avisos entre proyectos, en archivos .md.",
        "h_entorno": "Sin --raiz se usa la variable NOTICES_ROOT; sin ella, la primera carpeta desde el directorio\n"
                     "actual hacia arriba que tenga `_avisos/` o `_notices/`.",
        "h_comando": "comando",
        "h_id": "número del aviso, AAAAMMDD-NN",
        "h_raiz": "carpeta que contiene el tablero",
        "h_lang": "idioma del tablero que se crea, o cuál usar si están los dos (es, en)",
        "h_proyectos": "nombres separados por coma para la lista de proyectos",
        "h_para": "proyecto que recibe",
        "h_breve": "una línea por aviso",
        "h_de": "proyecto que avisa",
        "h_resumen": "una línea de 120 caracteres o menos",
        "h_cuerpo": "archivo con «Qué hacer» y «Elementos»",
        "h_fuente": "archivo del que sale el aviso (ruta desde la raíz del tablero)",
        "h_campo": "campo adicional, clave=valor; se puede repetir",
        "h_nota": "texto para la bitácora, en una línea",
        "c_iniciar": "crea un tablero en la raíz dada o en el directorio actual",
        "c_pendientes": "lista los avisos sin cerrar",
        "c_resumen": "cuenta los pendientes por proyecto",
        "c_ver": "imprime un aviso",
        "c_nuevo": "crea un aviso",
        "c_avance": "agrega una línea fechada a la bitácora; no cierra",
        "c_cerrar": "marca «hecho» y mueve el aviso a hechos/",
        "c_revisar": "comprueba el formato; sale 1 si hay hallazgos",
    },
    "en": {
        "carpeta": "_notices",
        "pendientes": "pending",
        "hechos": "done",
        "proyectos": "projects.txt",
        "guia": "README.md",
        "archivo": "{id}_from-{de}_to-{para}.md",
        "campos": {"id": "id", "fecha": "date", "de": "from", "para": "to", "estado": "status",
                   "resumen": "summary", "fuente": "source", "cerrado": "closed"},
        "estados": {"pendiente": "pending", "hecho": "done"},
        "secciones": {"que_hacer": "What to do", "bitacora": "Log"},
        "niveles": {"ERROR": "ERROR", "AVISO": "WARNING"},
        "meses": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
        "comandos": {"iniciar": "init", "pendientes": "list", "resumen": "summary", "ver": "show",
                     "nuevo": "new", "avance": "note", "cerrar": "close", "revisar": "check"},
        "opciones": {"raiz": "--root", "lang": "--lang", "proyectos": "--projects", "para": "--to",
                     "breve": "--brief", "de": "--from", "resumen": "--summary", "cuerpo": "--body",
                     "fuente": "--source", "campo": "--field", "nota": "--note"},
        "t_guia": GUIA_EN,
        "t_proyectos": "# One line per project: name | description\n"
                       "# The name has lowercase letters without accents, numbers and hyphens. "
                       "The description is optional.\n",
        "t_fragmento": FRAGMENTO_EN,
        "error": "error: {texto}",
        "sin_tablero": "there is no board (`_avisos/` or `_notices/`) in {ruta}; create one with "
                       "\"notices.py init --lang en\"",
        "sin_tablero_arriba": "there is no board (`_avisos/` or `_notices/`) in {ruta} or in the folders above it; "
                              "create one with \"notices.py init --lang en\" or say where it is with --root",
        "sin_carpeta": "the folder {ruta} does not exist",
        "ya_hay_tablero": "there is already a board in {ruta}; nothing was changed",
        "sin_lista": "{ruta}, the list of projects, is missing: one line per project, \"name | description\"",
        "lista_vacia": "{opcion} {nombre!r} is not a valid name: the list of projects is empty; "
                       "add the project to {ruta}",
        "renglon": "{ruta}, line {n}",
        "proyecto_mal_escrito": "{donde}: \"{nombre}\" is not a project name; use lowercase letters without "
                                "accents, numbers and hyphens",
        "proyecto_repetido": "{donde}: the project \"{nombre}\" is repeated",
        "nombre_invalido": "{opcion} {nombre!r} is not a valid name; use one of: {lista}",
        "id_invalido": "invalid id {id!r}: expected YYYYMMDD-NN",
        "id_repetido": "the id {id} is repeated; change the number of one, in the name and the \"id\" field:\n{lista}",
        "no_existe": "there is no notice {id}",
        "no_pendiente": "there is no pending notice with id {id}",
        "sin_cabecera": "{ruta} has no frontmatter; run \"notices.py check\"",
        "no_utf8": "{ruta} is not in UTF-8",
        "vacio": "{opcion} is empty",
        "con_saltos": "{opcion} cannot contain line breaks",
        "resumen_largo": "{opcion} has {n} characters; the maximum is {tope}",
        "sin_fuente": "{opcion} does not exist in the root of the board: {ruta}",
        "sin_cuerpo": "{opcion} does not exist: {ruta}",
        "campo_invalido": "{opcion} {valor!r} is not valid; expected key=value, and the key can only have letters, "
                          "numbers and hyphens",
        "campo_reservado": "{opcion}: \"{campo}\" is a field of the program",
        "campo_repetido": "{opcion}: the field \"{campo}\" is repeated",
        "sin_numero": "there are no numbers left for {fecha}",
        "ocupado": "another session is writing to the board; waited {n} s. Try again",
        "p_iniciado": "board created in {ruta}",
        "p_proyectos": "projects: {lista}",
        "p_sin_proyectos": "add your projects to {ruta}, one line per project",
        "p_pegar": "\nPaste this into the CLAUDE.md or AGENTS.md that your assistant reads:\n",
        "p_cero": "0 pending notices",
        "p_cero_para": "0 pending notices for {para}",
        "p_bitacora": "    log: {texto}",
        "p_bitacora_vacia": "(empty)",
        "p_hace": "{n} days ago",
        "p_hace_uno": "{n} day ago",
        "p_fecha_invalida": "invalid date",
        "p_por_proyecto": "{para}: {n}{viejo}",
        "p_viejo": " (oldest from {dia:02d}-{mes})",
        "p_total": "total: {n}",
        "p_avance": "progress recorded in {ruta}",
        "p_cerrado": "closed {id} → {ruta}",
        "p_ya_cerrado": "notice: {id} is already closed ({ruta})",
        "b_creado": "created by {de}",
        "b_cerrado": "closed: {nota}",
        "b_sin_nota": "no note",
        "r_sin_cabecera": "no frontmatter between \"---\"",
        "r_falta": "the field \"{campo}\" is missing",
        "r_id": "the id {id} does not match the one in the file name ({numero})",
        "r_fecha": "invalid date {fecha!r}: expected YYYY-MM-DD",
        "r_nombre": "\"{campo}: {nombre}\" is not a valid name (list in projects.txt)",
        "r_estado": "status \"{estado}\" in {carpeta}/; it must be \"{debido}\"",
        "r_fuente": "the source does not exist: {ruta}",
        "r_resumen": "summary of {n} characters; the maximum is {tope}",
        "r_frase": "What to do, step {paso}: sentence of {n} words; the maximum is {tope}",
        "r_repetido": "repeated id {id}: {rutas}",
        "r_total": "{n} notices checked · {errores} ERROR · {avisos} WARNING",
        "h_descripcion": "Notice board between projects, in .md files.",
        "h_entorno": "Without --root, the variable NOTICES_ROOT is used; without it, the first folder from the\n"
                     "current directory upwards that has `_avisos/` or `_notices/`.",
        "h_comando": "command",
        "h_id": "number of the notice, YYYYMMDD-NN",
        "h_raiz": "folder that contains the board",
        "h_lang": "language of the board to create, or which one to use if both exist (es, en)",
        "h_proyectos": "comma-separated names for the list of projects",
        "h_para": "project that receives",
        "h_breve": "one line per notice",
        "h_de": "project that sends",
        "h_resumen": "one line of 120 characters or fewer",
        "h_cuerpo": "file with \"What to do\" and \"Items\"",
        "h_fuente": "file the notice comes from (path from the root of the board)",
        "h_campo": "additional field, key=value; can be repeated",
        "h_nota": "text for the log, on one line",
        "c_iniciar": "create a board in the given root or in the current directory",
        "c_pendientes": "list the open notices",
        "c_resumen": "count the pending notices per project",
        "c_ver": "print a notice",
        "c_nuevo": "create a notice",
        "c_avance": "add a dated line to the log; does not close",
        "c_cerrar": "mark as \"done\" and move the notice to done/",
        "c_revisar": "check the format; exits 1 if there are findings",
    },
}
IDIOMA = "es"                                      # lo fija `main` con el tablero encontrado


def tr(clave, **datos):
    return TEXTOS[IDIOMA][clave].format(**datos)


def nombre_de(grupo, clave):
    """Nombre en el idioma del tablero de un campo, un estado, una sección, un comando…"""
    return TEXTOS[IDIOMA][grupo][clave]


def nombres_de(grupo, clave):
    """El nombre propio y sus sinónimos en los demás idiomas, sin repetir."""
    return list(dict.fromkeys([nombre_de(grupo, clave)] + [t[grupo][clave] for t in TEXTOS.values()]))


class ErrorAviso(Exception):
    pass


def hoy():
    # Función aparte para que las pruebas fijen la fecha.
    return datetime.date.today()


# ---------- el tablero ----------

def raiz_dada(opcion):
    dada = opcion or os.environ.get(VARIABLE_RAIZ)
    return Path(dada).expanduser().resolve() if dada else None


def idioma_en(carpeta, lang):
    """Idioma del tablero que hay en la carpeta, o None. Si están los dos, manda `lang`; sin él, el español."""
    for idioma in sorted(TEXTOS, key=lambda i: i != (lang or "es")):
        if os.path.isdir(str(carpeta / TEXTOS[idioma]["carpeta"])):
            return idioma
    return None


def buscar_tablero(opcion, lang):
    """(raíz, idioma), o None si no hay tablero. Solo sube de carpeta cuando nadie dijo dónde está."""
    dada = raiz_dada(opcion)
    for carpeta in [dada] if dada else [Path.cwd()] + list(Path.cwd().parents):
        idioma = idioma_en(carpeta, lang)
        if idioma:
            return carpeta, idioma
    return None


def base_de(raiz):
    return raiz / TEXTOS[IDIOMA]["carpeta"]


def carpetas(raiz):
    return base_de(raiz) / TEXTOS[IDIOMA]["pendientes"], base_de(raiz) / TEXTOS[IDIOMA]["hechos"]


def comprobar_proyectos(pares):
    """Nombres de [(dónde está escrito, nombre)], en su orden; el primero mal escrito o repetido es un error."""
    nombres = []
    for donde, nombre in pares:
        if not RX_PROYECTO.fullmatch(nombre):
            raise ErrorAviso(tr("proyecto_mal_escrito", donde=donde, nombre=nombre))
        if nombre in nombres:
            raise ErrorAviso(tr("proyecto_repetido", donde=donde, nombre=nombre))
        nombres.append(nombre)
    return nombres


def leer_proyectos(raiz):
    p = base_de(raiz) / TEXTOS[IDIOMA]["proyectos"]
    if not p.is_file():
        raise ErrorAviso(tr("sin_lista", ruta=rel(raiz, p)))
    return comprobar_proyectos((tr("renglon", ruta=rel(raiz, p), n=n), ln.split("|", 1)[0].strip())
                               for n, ln in enumerate(leer_texto(p).split("\n"), 1)
                               if ln.strip() and not ln.lstrip().startswith("#"))


def validar_nombre(raiz, nombre, opcion):
    opcion, nombres = nombre_de("opciones", opcion), leer_proyectos(raiz)
    if not nombres:
        ruta = rel(raiz, base_de(raiz) / TEXTOS[IDIOMA]["proyectos"])
        raise ErrorAviso(tr("lista_vacia", opcion=opcion, nombre=nombre, ruta=ruta))
    if nombre not in nombres:
        raise ErrorAviso(tr("nombre_invalido", opcion=opcion, nombre=nombre, lista=", ".join(nombres)))


# ---------- candado ----------

def tomar(fd):
    """True si el candado quedó en este proceso; False si lo tiene otro."""
    try:
        if fcntl:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    except OSError as ex:
        if ex.errno in (errno.EAGAIN, errno.EWOULDBLOCK, errno.EACCES, errno.EDEADLK):
            return False
        raise
    return True


@contextlib.contextmanager
def candado(raiz):
    """Un solo escritor a la vez en el tablero. El candado es del sistema, no la existencia del archivo: si el
    proceso muere, se suelta solo. Por eso el archivo nunca se borra."""
    fd = os.open(str(base_de(raiz) / CANDADO), os.O_RDWR | os.O_CREAT, 0o666)
    try:
        limite = time.monotonic() + ESPERA_CANDADO
        while not tomar(fd):
            if time.monotonic() >= limite:
                raise ErrorAviso(tr("ocupado", n=ESPERA_CANDADO))
            time.sleep(0.02)
        try:
            yield
        finally:
            if not fcntl:                          # Windows no promete soltarlo enseguida al cerrar
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    finally:
        os.close(fd)


# ---------- archivos ----------

def archivos(carpeta):
    """Avisos de la carpeta: `AAAAMMDD-NN_….md`. Quedan fuera las copias de respaldo (`.bak`, `.md~`)."""
    if not carpeta.is_dir():
        return []
    return sorted(p for p in carpeta.iterdir()
                  if p.is_file() and RX_ARCHIVO.match(p.name) and ".bak" not in p.name)


def numero(p):
    return RX_ARCHIVO.match(p.name).group(1)


def ubicar(raiz, ident):
    """(ruta, si está cerrado) del aviso; (None, False) si no existe. Con el número repetido no elige: se detiene."""
    if not RX_ID.fullmatch(ident):
        raise ErrorAviso(tr("id_invalido", id=ident))
    pend, hechos = carpetas(raiz)
    rutas = [p for c in (pend, hechos) for p in archivos(c) if numero(p) == ident]
    # otra sesión pudo cerrarlo entre la lectura de una carpeta y la de la otra
    rutas = [p for p in rutas if p.exists()] if len(rutas) > 1 else rutas
    if len(rutas) > 1:
        raise ErrorAviso(tr("id_repetido", id=ident, lista="\n".join("  " + rel(raiz, p) for p in rutas)))
    return (rutas[0], rutas[0].parent == hechos) if rutas else (None, False)


def rel(raiz, p):
    try:
        return p.relative_to(raiz).as_posix()
    except ValueError:
        return str(p)


def leer_texto(p):
    """Texto con LF. `utf-8-sig`: algunos editores de Windows ponen una marca al inicio que escondería el primer
    renglón."""
    try:
        with open(p, encoding="utf-8-sig") as f:
            return f.read()
    except UnicodeDecodeError:
        raise ErrorAviso(tr("no_utf8", ruta=p))


def partir(texto):
    """(campos o None, renglones del frontmatter, cuerpo): líneas «clave: valor» entre los dos primeros `---`."""
    lineas = texto.split("\n")
    if lineas[0].strip() == "---":
        for i in range(1, len(lineas)):
            if lineas[i].strip() == "---":
                cabecera = lineas[1:i]
                fm = {k.strip(): v.strip() for k, v in (ln.split(":", 1) for ln in cabecera if ":" in ln)}
                return fm, cabecera, "\n".join(lineas[i + 1:])
    return None, [], texto


def poner_campo(cabecera, clave, valor):
    """Cambia o agrega un campo en los renglones del frontmatter y deja los demás como están."""
    linea = "%s: %s" % (clave, valor)
    for i, ln in enumerate(cabecera):
        if ":" in ln and ln.split(":", 1)[0].strip() == clave:
            cabecera[i] = linea
            return
    cabecera.append(linea)


def componer(cabecera, cuerpo):
    return "---\n%s\n---\n%s" % ("\n".join(cabecera), cuerpo)


def escribir_atomico(p, texto):
    """Reescribe un aviso con un temporal en la misma carpeta y rename: nadie lo lee a medio escribir."""
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=".notices.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(texto.encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, p.stat().st_mode & 0o777)    # mkstemp crea con 0600
        os.replace(tmp, str(p))
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


# ---------- cuerpo ----------

def seccion(lineas, clave):
    """(inicio, fin) de la sección: de su encabezado al siguiente «## » o al final. (None, None) si no está."""
    titulo = "## " + nombre_de("secciones", clave)
    # NFC: un «á» escrito descompuesto no debe esconder la sección.
    ini = next((i for i, ln in enumerate(lineas) if unicodedata.normalize("NFC", ln).strip() == titulo), None)
    if ini is None:
        return None, None
    return ini, next((j for j in range(ini + 1, len(lineas)) if lineas[j].startswith("## ")), len(lineas))


def agregar_bitacora(cuerpo, texto):
    """Pone una línea fechada al final de la bitácora; si la sección no existe, la crea al final del cuerpo."""
    linea = "- %s · %s" % (hoy().isoformat(), texto)
    lineas = cuerpo.rstrip("\n").split("\n")
    ini, fin = seccion(lineas, "bitacora")
    if ini is None:
        lineas += ["", "## " + nombre_de("secciones", "bitacora"), linea]
    else:
        while fin > ini + 1 and not lineas[fin - 1].strip():
            fin -= 1
        lineas.insert(fin, linea)
    return "\n".join(lineas) + "\n"


def ultima_bitacora(cuerpo):
    lineas = cuerpo.split("\n")
    ini, fin = seccion(lineas, "bitacora")
    llenas = [ln.strip() for ln in lineas[ini + 1:fin] if ln.strip()] if ini is not None else []
    if not llenas:
        return None
    return llenas[-1][2:] if llenas[-1].startswith("- ") else llenas[-1]


# ---------- fechas y valores ----------

def fecha_iso(texto):
    """date o None. Con el patrón: desde Python 3.11 `fromisoformat` acepta también otros formatos."""
    try:
        return datetime.date.fromisoformat(texto) if RX_FECHA.fullmatch(texto) else None
    except ValueError:
        return None


def fecha_de(fm, p):
    """La fecha del frontmatter; si falta o no es válida, la del número en el nombre del archivo."""
    fecha = fecha_iso(fm.get(nombre_de("campos", "fecha"), ""))
    return fecha or fecha_iso("%s-%s-%s" % (p.name[:4], p.name[4:6], p.name[6:8]))


def hace(d):
    if d is None:
        return tr("p_fecha_invalida")
    n = (hoy() - d).days
    return tr("p_hace_uno" if n == 1 else "p_hace", n=n)


def una_linea(valor, opcion):
    """Un valor de frontmatter o de bitácora: sin saltos de línea (romperían el archivo) y no vacío."""
    valor = valor.strip()
    if not valor:
        raise ErrorAviso(tr("vacio", opcion=opcion))
    if "\n" in valor or "\r" in valor:
        raise ErrorAviso(tr("con_saltos", opcion=opcion))
    return valor


def campos_extra(pares):
    """{clave: valor} de cada --campo, en su orden."""
    opcion, campos = nombre_de("opciones", "campo"), {}
    reservados = set(TEXTOS[IDIOMA]["campos"].values())
    for par in pares:
        clave, igual, valor = par.partition("=")
        clave = unicodedata.normalize("NFC", clave.strip())
        if not igual or not RX_CAMPO.fullmatch(clave):
            raise ErrorAviso(tr("campo_invalido", opcion=opcion, valor=par))
        if clave.casefold() in reservados:
            raise ErrorAviso(tr("campo_reservado", opcion=opcion, campo=clave))
        if clave in campos:
            raise ErrorAviso(tr("campo_repetido", opcion=opcion, campo=clave))
        campos[clave] = una_linea(valor, "%s %s" % (opcion, clave))
    return campos


def cargar(carpeta):
    """[(fecha, ruta, campos, cuerpo)] del más viejo al más nuevo."""
    out = []
    for p in archivos(carpeta):
        try:
            fm, _, cuerpo = partir(leer_texto(p))
        except FileNotFoundError:                  # otra sesión lo cerró en este momento
            continue
        out.append((fecha_de(fm or {}, p), p, fm or {}, cuerpo))
    out.sort(key=lambda x: (x[0] or datetime.date.max, x[1].name))
    return out


# ---------- comandos ----------

def cmd_iniciar(a):
    global IDIOMA
    raiz = raiz_dada(a.raiz) or Path.cwd()
    # Sin --lang manda el tablero que ya esté: si no, `iniciar` crearía otro al lado, en el idioma por defecto.
    IDIOMA = a.lang or idioma_en(raiz, None) or "es"
    if not raiz.is_dir():
        raise ErrorAviso(tr("sin_carpeta", ruta=raiz))
    base = base_de(raiz)
    if base.exists():
        raise ErrorAviso(tr("ya_hay_tablero", ruta=base))
    nombres = comprobar_proyectos((nombre_de("opciones", "proyectos"), x.strip())
                                  for x in a.proyectos.split(",") if x.strip())
    base.mkdir()
    for carpeta in carpetas(raiz):
        carpeta.mkdir()
    lista = base / TEXTOS[IDIOMA]["proyectos"]
    for p, texto in ((lista, tr("t_proyectos") + "".join(n + "\n" for n in nombres)),
                     (base / TEXTOS[IDIOMA]["guia"], tr("t_guia", palabras=TOPE_PALABRAS, resumen=TOPE_RESUMEN))):
        p.write_bytes(texto.encode("utf-8"))
    print(tr("p_iniciado", ruta=base))
    print(tr("p_proyectos", lista=", ".join(nombres)) if nombres else tr("p_sin_proyectos", ruta=rel(raiz, lista)))
    print(tr("p_pegar"))
    programa = '%s "%s" %s "%s"' % ("python" if os.name == "nt" else "python3", Path(__file__).resolve(),
                                    nombre_de("opciones", "raiz"), raiz)
    print(tr("t_fragmento", programa=programa))
    return 0


def cmd_pendientes(raiz, a):
    if a.para:
        validar_nombre(raiz, a.para, "para")
    c = TEXTOS[IDIOMA]["campos"]
    avisos = [x for x in cargar(carpetas(raiz)[0]) if not a.para or x[2].get(c["para"]) == a.para]
    if not avisos:
        print(tr("p_cero_para", para=a.para) if a.para else tr("p_cero"))
        return 0
    conocidos = {c[k] for k in OBLIGATORIOS + ("cerrado",)}
    for fecha, p, fm, cuerpo in avisos:
        de, para, resumen = (fm.get(c[k], "?") for k in ("de", "para", "resumen"))
        print("%s · %s → %s · %s · %s" % (fm.get(c["id"]) or numero(p), de, para, resumen, hace(fecha)))
        if not a.breve:
            for k, v in fm.items():
                if v and k not in conocidos:
                    print("    %s: %s" % (k, v))
            print(tr("p_bitacora", texto=ultima_bitacora(cuerpo) or tr("p_bitacora_vacia")))
    return 0


def cmd_resumen(raiz, a):
    nombres, por = leer_proyectos(raiz), {}
    for fecha, _, fm, _ in cargar(carpetas(raiz)[0]):
        por.setdefault(fm.get(nombre_de("campos", "para"), "?"), []).append(fecha)
    for para in sorted(por, key=lambda x: (nombres.index(x) if x in nombres else len(nombres), x)):
        fechas = [f for f in por[para] if f]
        viejo = ""
        if fechas:
            viejo = tr("p_viejo", dia=min(fechas).day, mes=TEXTOS[IDIOMA]["meses"][min(fechas).month - 1])
        print(tr("p_por_proyecto", para=para, n=len(por[para]), viejo=viejo))
    print(tr("p_total", n=sum(len(v) for v in por.values())))
    return 0


def cmd_ver(raiz, a):
    p, _ = ubicar(raiz, a.id)
    if p is None:
        raise ErrorAviso(tr("no_existe", id=a.id))
    texto = leer_texto(p)
    sys.stdout.write(texto if texto.endswith("\n") else texto + "\n")
    return 0


def cmd_nuevo(raiz, a):
    def opcion(clave):
        return nombre_de("opciones", clave)
    validar_nombre(raiz, a.de, "de")
    validar_nombre(raiz, a.para, "para")
    resumen = una_linea(a.resumen, opcion("resumen"))
    if len(resumen) > TOPE_RESUMEN:
        raise ErrorAviso(tr("resumen_largo", opcion=opcion("resumen"), n=len(resumen), tope=TOPE_RESUMEN))
    extra = campos_extra(a.campo)
    if a.fuente is not None:
        # as_posix: una ruta de Windows con «\» no serviría en otra computadora
        fuente = Path(una_linea(a.fuente, opcion("fuente"))).as_posix()
        if not (raiz / fuente).exists():
            raise ErrorAviso(tr("sin_fuente", opcion=opcion("fuente"), ruta=fuente))
        extra[nombre_de("campos", "fuente")] = fuente
    if not Path(a.cuerpo).is_file():
        raise ErrorAviso(tr("sin_cuerpo", opcion=opcion("cuerpo"), ruta=a.cuerpo))
    cuerpo = leer_texto(a.cuerpo)
    if seccion(cuerpo.split("\n"), "bitacora")[0] is None:
        cuerpo = agregar_bitacora(cuerpo, tr("b_creado", de=a.de))
    elif not cuerpo.endswith("\n"):
        cuerpo += "\n"
    d = hoy()
    pend, hechos = carpetas(raiz)
    with candado(raiz):
        pend.mkdir(exist_ok=True)
        usados = {numero(p) for c in (pend, hechos) for p in archivos(c)}
        for nn in range(1, 100):
            ident = "%s-%02d" % (d.strftime("%Y%m%d"), nn)
            if ident in usados:
                continue
            valores = {"id": ident, "fecha": d.isoformat(), "de": a.de, "para": a.para,
                       "estado": nombre_de("estados", "pendiente"), "resumen": resumen}
            campos = [(nombre_de("campos", k), valores[k]) for k in OBLIGATORIOS] + list(extra.items())
            datos = componer(["%s: %s" % kv for kv in campos], "\n" + cuerpo).encode("utf-8")
            ruta = pend / tr("archivo", id=ident, de=a.de, para=a.para)
            try:
                # «x»: aunque el candado fallara (hay discos de red que lo ignoran), nunca pisa un archivo.
                with open(ruta, "xb") as f:
                    f.write(datos)
            except FileExistsError:
                continue
            print(ident)
            print(rel(raiz, ruta))
            return 0
    raise ErrorAviso(tr("sin_numero", fecha=d.isoformat()))


def abrir_pendiente(raiz, p, ident):
    """(renglones del frontmatter, cuerpo) de un aviso que se va a modificar."""
    if p is None:
        raise ErrorAviso(tr("no_pendiente", id=ident))
    fm, cabecera, cuerpo = partir(leer_texto(p))
    if fm is None:
        raise ErrorAviso(tr("sin_cabecera", ruta=rel(raiz, p)))
    return cabecera, cuerpo


def cmd_avance(raiz, a):
    nota = una_linea(a.nota, nombre_de("opciones", "nota"))
    with candado(raiz):
        p, cerrado = ubicar(raiz, a.id)
        cabecera, cuerpo = abrir_pendiente(raiz, None if cerrado else p, a.id)
        escribir_atomico(p, componer(cabecera, agregar_bitacora(cuerpo, nota)))
    print(tr("p_avance", ruta=rel(raiz, p)))
    return 0


def cmd_cerrar(raiz, a):
    nota = una_linea(a.nota, nombre_de("opciones", "nota")) if a.nota is not None else tr("b_sin_nota")
    with candado(raiz):
        p, cerrado = ubicar(raiz, a.id)
        if cerrado:
            print(tr("p_ya_cerrado", id=a.id, ruta=rel(raiz, p)), file=sys.stderr)
            return 1
        cabecera, cuerpo = abrir_pendiente(raiz, p, a.id)
        poner_campo(cabecera, nombre_de("campos", "estado"), nombre_de("estados", "hecho"))
        poner_campo(cabecera, nombre_de("campos", "cerrado"), hoy().isoformat())
        hechos = carpetas(raiz)[1]
        hechos.mkdir(exist_ok=True)
        # Primero se marca y luego se mueve: si se corta a la mitad, nunca quedan dos copias con el mismo número.
        escribir_atomico(p, componer(cabecera, agregar_bitacora(cuerpo, tr("b_cerrado", nota=nota))))
        os.replace(str(p), str(hechos / p.name))
    print(tr("p_cerrado", id=a.id, ruta=rel(raiz, hechos / p.name)))
    return 0


def pasos(lineas):
    """[(número, texto)] de una lista numerada; un paso puede seguir en renglones con sangría."""
    out, abierto = [], False
    for ln in lineas:
        m = re.match(r"^\s*(\d+)\.\s+(.*)$", ln)
        if m:
            out.append(list(m.groups()))
        elif abierto and re.match(r"^\s+(?![-*+]\s|[|>#]|```)\S", ln):
            out[-1][1] += " " + ln.strip()
            continue
        abierto = bool(m)
    return out


def frases_largas(paso):
    """Largo (en palabras) de cada frase del paso que pasa del tope; lo que va entre `…` cuenta como una."""
    texto = re.sub(r"`[^`]*`", " CODIGO ", paso)
    largos = [sum(1 for t in frase.split() if re.search(r"\w", t)) for frase in re.split(r"[.?!](?=\s|$)", texto)]
    return [n for n in largos if n > TOPE_PALABRAS]


def revisar_aviso(raiz, p, estado, nombres):
    """[(nivel, hallazgo)] de un aviso que, por su carpeta, debe tener ese estado."""
    fm, _, cuerpo = partir(leer_texto(p))
    if fm is None:
        return [("ERROR", tr("r_sin_cabecera"))]
    c, debido = TEXTOS[IDIOMA]["campos"], nombre_de("estados", estado)
    v = {k: fm.get(c[k], "") for k in c}
    out = [("ERROR", tr("r_falta", campo=c[k])) for k in OBLIGATORIOS if not v[k]]
    if v["id"] and v["id"] != numero(p):
        out.append(("ERROR", tr("r_id", id=v["id"], numero=numero(p))))
    if v["fecha"] and not fecha_iso(v["fecha"]):
        out.append(("ERROR", tr("r_fecha", fecha=v["fecha"])))
    for k in ("de", "para"):
        if v[k] and v[k] not in nombres:
            out.append(("ERROR", tr("r_nombre", campo=c[k], nombre=v[k])))
    if v["estado"] and v["estado"] != debido:
        out.append(("ERROR", tr("r_estado", estado=v["estado"], carpeta=p.parent.name, debido=debido)))
    if v["fuente"] and not (raiz / v["fuente"]).exists():
        out.append(("ERROR", tr("r_fuente", ruta=v["fuente"])))
    if len(v["resumen"]) > TOPE_RESUMEN:
        out.append(("ERROR", tr("r_resumen", n=len(v["resumen"]), tope=TOPE_RESUMEN)))
    if estado == "pendiente":
        lineas = cuerpo.split("\n")
        ini, fin = seccion(lineas, "que_hacer")
        for paso, texto in pasos(lineas[ini + 1:fin]) if ini is not None else []:
            out += [("AVISO", tr("r_frase", paso=paso, n=n, tope=TOPE_PALABRAS)) for n in frases_largas(texto)]
    return out


def cmd_revisar(raiz, a):
    nombres, cuenta, vistos = leer_proyectos(raiz), {"ERROR": 0, "AVISO": 0}, {}
    for carpeta, estado in zip(carpetas(raiz), ("pendiente", "hecho")):
        for p in archivos(carpeta):
            try:
                hallazgos = revisar_aviso(raiz, p, estado, nombres)
            except FileNotFoundError:              # otra sesión lo cerró en este momento
                continue
            vistos.setdefault(numero(p), []).append(p)
            for nivel, texto in hallazgos:
                cuenta[nivel] += 1
                print("%s %s: %s" % (nombre_de("niveles", nivel), rel(raiz, p), texto))
    total = sum(len(rutas) for rutas in vistos.values())
    for ident, rutas in sorted(vistos.items()):
        rutas = [rel(raiz, p) for p in rutas if len(rutas) > 1 and p.exists()]
        if len(rutas) > 1:
            cuenta["ERROR"] += 1
            print("%s %s" % (nombre_de("niveles", "ERROR"), tr("r_repetido", id=ident, rutas=" · ".join(rutas))))
    print(tr("r_total", n=total, errores=cuenta["ERROR"], avisos=cuenta["AVISO"]))
    return 1 if any(cuenta.values()) else 0


# ---------- línea de comandos ----------

def agregar_opcion(p, clave, **ajustes):
    nombres = nombres_de("opciones", clave)
    if "action" not in ajustes or ajustes["action"] == "append":
        ajustes.setdefault("metavar", nombres[0].lstrip("-").upper())
    p.add_argument(*nombres, dest=clave, help=tr("h_" + clave), **ajustes)


def crear_parser():
    ap = argparse.ArgumentParser(prog="notices.py", description=tr("h_descripcion"), epilog=tr("h_entorno"),
                                 formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    ap.add_argument("--version", action="version", version="notices.py " + VERSION)
    agregar_opcion(ap, "raiz")
    agregar_opcion(ap, "lang", choices=sorted(TEXTOS), metavar="{en,es}")
    sub = ap.add_subparsers(dest="comando", required=True, metavar=tr("h_comando"))

    def comando(clave, funcion):
        nombre, *otros = nombres_de("comandos", clave)
        p = sub.add_parser(nombre, aliases=otros, help=tr("c_" + clave), description=tr("c_" + clave),
                           allow_abbrev=False)
        p.set_defaults(funcion=funcion)
        # SUPPRESS: sin él, el valor por defecto del subcomando pisaría una opción puesta antes
        agregar_opcion(p, "raiz", default=argparse.SUPPRESS)
        agregar_opcion(p, "lang", default=argparse.SUPPRESS, choices=sorted(TEXTOS), metavar="{en,es}")
        return p

    p = comando("iniciar", cmd_iniciar)
    agregar_opcion(p, "proyectos", default="")
    p = comando("pendientes", cmd_pendientes)
    agregar_opcion(p, "para")
    agregar_opcion(p, "breve", action="store_true")
    comando("resumen", cmd_resumen)
    comando("ver", cmd_ver).add_argument("id", help=tr("h_id"))
    p = comando("nuevo", cmd_nuevo)
    for clave in ("de", "para", "resumen", "cuerpo"):
        agregar_opcion(p, clave, required=True)
    agregar_opcion(p, "fuente")
    agregar_opcion(p, "campo", action="append", default=[])
    for clave, funcion in (("avance", cmd_avance), ("cerrar", cmd_cerrar)):
        p = comando(clave, funcion)
        p.add_argument("id", help=tr("h_id"))
        agregar_opcion(p, "nota", required=clave == "avance")
    comando("revisar", cmd_revisar)
    return ap


def main(argv=None):
    global IDIOMA
    for salida in (sys.stdout, sys.stderr):
        if hasattr(salida, "reconfigure"):
            salida.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else [str(x) for x in argv]
    # El tablero se busca antes de leer lo demás: su idioma es el de la ayuda y el de los errores.
    previo = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    for clave in ("raiz", "lang"):
        previo.add_argument(*nombres_de("opciones", clave), dest=clave, nargs="?")
    antes = previo.parse_known_args(argv)[0]
    lang = antes.lang if antes.lang in TEXTOS else None
    IDIOMA = lang or "es"
    try:
        tablero = buscar_tablero(antes.raiz, lang)
        if tablero:
            IDIOMA = tablero[1]
        a = crear_parser().parse_args(argv)
        if a.funcion is cmd_iniciar:
            return cmd_iniciar(a)
        if not tablero:
            dada = raiz_dada(a.raiz)
            raise ErrorAviso(tr("sin_tablero" if dada else "sin_tablero_arriba", ruta=dada or Path.cwd()))
        return a.funcion(tablero[0], a)
    except (ErrorAviso, OSError, UnicodeError) as ex:
        print(tr("error", texto=ex), file=sys.stderr)
    except Exception:
        # sin esto, Python saldría con 1, que aquí significa «hay hallazgos»
        traceback.print_exc()
    return 2


if __name__ == "__main__":
    sys.exit(main())
