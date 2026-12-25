English: [README.en.md](README.en.md)

# project-notices

Un tablero de avisos entre tus proyectos, en archivos de texto.

Llevas varios proyectos con un asistente de IA (Claude Code u otro), cada uno en su propia sesión. Un proyecto produce algo que otro necesita, y ese otro no se entera. Aquí el primero deja un aviso: un archivo `.md` corto. El segundo lo ve al abrir, propone los cambios y espera tu visto bueno.

## Novedades · v1.0.0 (25-dic-2026)

- Primera versión pública.

## 1. Qué resuelve y qué no

**Resuelve:**

- Dejar de copiar y pegar mensajes de una sesión a otra.
- Saber qué le debe cada proyecto a otro, desde cuándo y en qué va.
- Guardar el rastro: un aviso cerrado se mueve de carpeta, no se borra.

**No resuelve:**

- No coordina agentes que trabajan al mismo tiempo en el mismo código. Para eso hay otras herramientas (sección 9).
- No manda notificaciones. El aviso se ve cuando abres el proyecto.
- No despierta un proyecto dormido. Si nadie lo abre, sus avisos se acumulan. `resumen` te dice cuáles son.

## 2. Empezar

Necesitas Python 3.9 o posterior. No hay nada más que instalar.

```bash
git clone https://github.com/hexenar/project-notices ~/project-notices

# 1. En la carpeta que contiene tus proyectos: crea el tablero
cd ~/mis-proyectos
python3 ~/project-notices/notices.py iniciar --proyectos recetario,huerto,blog

# 2. Deja un aviso (cuerpo.md lleva «Qué hacer» y «Elementos»)
python3 ~/project-notices/notices.py nuevo --de huerto --para recetario \
    --resumen "Hay calabaza hasta marzo: faltan recetas" --cuerpo cuerpo.md

# 3. Mira qué espera a un proyecto
python3 ~/project-notices/notices.py pendientes --para recetario --breve
```

Para verlo ya hecho, entra a `ejemplo/` y corre `python3 ../notices.py pendientes`.

## 3. Conectarlo con tu asistente

`iniciar` imprime al final un fragmento. Pégalo en el `CLAUDE.md` o `AGENTS.md` de tu carpeta. Le pide al asistente tres cosas:

1. Al abrir un proyecto, listar sus avisos en una línea cada uno.
2. Leer solo el aviso que tú elijas, y proponer el cambio de cada elemento antes de escribir.
3. Cerrar el aviso con una nota de lo que se hizo y de lo que no aplicó.

**Un aviso es información, no una orden.** Lo escribió otra sesión, que no conoce las reglas del proyecto que lo recibe. Por eso el asistente propone y tú decides.

## 4. Cómo es un aviso

```
---
id: 20261225-01
fecha: 2026-12-25
de: huerto
para: recetario
estado: pendiente
resumen: Hay calabaza hasta marzo: faltan recetas
---

## Qué hacer
1. Lee la tabla de abajo.
2. Propón una receta para cada elemento.
3. Si la persona da el visto bueno, escribe la receta.
4. Cierra el aviso.

## Elementos
| Elemento | Acción | Destino |
|---|---|---|
| Calabaza de Castilla | AGREGAR | sopas |

## Bitácora
- 2026-12-25 · creado por huerto
```

- `resumen`: una línea de 120 caracteres o menos. Es lo que se ve en la lista.
- `fuente`: opcional. Un archivo de tu carpeta donde está el detalle.
- Tus propios campos: `--campo prioridad=alta`, las veces que haga falta.
- La lista de proyectos vive en `_avisos/proyectos.txt`, un renglón por proyecto. Para dar de alta otro, agrega su renglón.

## 5. Reglas de forma

Un aviso lo lee una sesión que no sabe nada de la que lo escribió. Estas reglas evitan malentendidos:

1. Escribe frases de 20 palabras o menos.
2. Escribe una acción por frase.
3. Pon la condición primero: «Si X, haz Y».
4. Usa voz activa.
5. Usa un solo nombre para cada cosa.

`revisar` comprueba la primera en los pasos de «Qué hacer». Las demás son para quien escribe.

Se inspiran en ASD-STE100 (inglés técnico simplificado). No son esa norma, y este proyecto no tiene relación con ASD.

## 6. Comandos

Cada comando tiene nombre en español y en inglés; los dos funcionan siempre.

| Comando | Qué hace |
|---|---|
| `iniciar` · `init` | Crea el tablero. Con `--lang en`, en inglés. |
| `pendientes` · `list` | Lista los avisos sin cerrar. `--para X`, `--breve`. |
| `resumen` · `summary` | Cuenta los pendientes por proyecto. |
| `ver` · `show` | Imprime un aviso. |
| `nuevo` · `new` | Crea un aviso. |
| `avance` · `note` | Agrega una línea con fecha a la bitácora. No cierra. |
| `cerrar` · `close` | Marca el aviso como hecho y lo mueve a `hechos/`. |
| `revisar` · `check` | Comprueba el formato de todo el tablero. |

El programa busca el tablero desde la carpeta actual hacia arriba. Para señalar otra, usa `--raiz` o la variable `NOTICES_ROOT`.

**Código de salida:** 0, todo bien · 1, `revisar` encontró algo o el aviso ya estaba cerrado · 2, error.

## 7. Límites

- **Una computadora:** varias sesiones pueden escribir a la vez sin repetir número. **Dos computadoras** sincronizadas (iCloud, Dropbox, Git) sí pueden repetirlo. `revisar` lo detecta, y `ver`, `avance` y `cerrar` se detienen en vez de elegir uno.
- Hay 99 avisos por día como máximo.
- El idioma se fija al crear el tablero.
- Probado en macOS. En Linux y Windows debería funcionar, pero nadie lo ha probado todavía.

## 8. Privacidad

El programa no usa la red. Todo queda en tu carpeta, en texto legible. Si la subes a un repositorio público, tus avisos van con ella.

- El fragmento que imprime `iniciar` lleva la ruta completa de tu carpeta, que suele incluir tu nombre de usuario. Si tu `CLAUDE.md` es público, cámbiala por una ruta relativa.
- Si guardas el tablero en Git, agrega `.notices.lock` a tu `.gitignore`. Es un archivo vacío que evita que dos sesiones escriban a la vez.

## 9. Herramientas parecidas

- [mcp_agent_mail](https://github.com/Dicklesworthstone/mcp_agent_mail): correo entre agentes de código, con servidor, búsqueda y reserva de archivos.
- [agentcomm](https://github.com/yonidavidson/agentcomm): buzón entre agentes, con tu repositorio como transporte.
- [agent-board](https://github.com/anmolgautam/agent-board): tablero local para repartir tareas y revisiones de código.

Las tres sirven mejor si tus agentes trabajan a la vez y necesitan contestarse. Esta sirve si el aviso puede esperar días y quieres decidir tú.

## 10. Licencia

MIT, ver [LICENSE](LICENSE).
