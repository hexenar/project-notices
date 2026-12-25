Español: [README.md](README.md)

# project-notices

A notice board between your projects, in plain text files.

You run several projects with an AI assistant (Claude Code or another), each in its own session. One project produces something another one needs, and that other one never finds out. Here the first one leaves a notice: a short `.md` file. The second one sees it on opening, proposes the changes and waits for your approval.

## What's new · v1.0.0 (2026-12-25)

- First public version.

## 1. What it solves and what it does not

**It solves:**

- No more copying and pasting messages from one session to another.
- Knowing what each project owes another, since when, and how far along it is.
- Keeping the trail: a closed notice moves to another folder, it is not deleted.

**It does not:**

- Coordinate agents working at the same time on the same code. There are other tools for that (section 9).
- Send notifications. You see the notice when you open the project.
- Wake up a dormant project. If nobody opens it, its notices pile up. `summary` tells you which ones.

## 2. Getting started

You need Python 3.9 or later. There is nothing else to install.

```bash
git clone https://github.com/hexenar/project-notices ~/project-notices

# 1. In the folder that holds your projects: create the board
cd ~/my-projects
python3 ~/project-notices/notices.py init --lang en --projects cookbook,garden,blog

# 2. Leave a notice (body.md holds "What to do" and "Items")
python3 ~/project-notices/notices.py new --from garden --to cookbook \
    --summary "Pumpkins until March: recipes needed" --body body.md

# 3. See what is waiting for a project
python3 ~/project-notices/notices.py list --to cookbook --brief
```

To see a finished one, go to `example/` and run `python3 ../notices.py list`.

## 3. Connecting it to your assistant

`init` prints a snippet at the end. Paste it into the `CLAUDE.md` or `AGENTS.md` of your folder. It asks the assistant for three things:

1. On opening a project, list its notices, one line each.
2. Read only the notice you choose, and propose the change for each item before writing.
3. Close the notice with a note on what was done and what did not apply.

**A notice is information, not an order.** Another session wrote it, and that session does not know the rules of the project that receives it. That is why the assistant proposes and you decide.

## 4. What a notice looks like

```
---
id: 20261225-01
date: 2026-12-25
from: garden
to: cookbook
status: pending
summary: Pumpkins until March: recipes needed
---

## What to do
1. Read the table below.
2. Propose one recipe for each item.
3. If the person approves, write the recipe.
4. Close the notice.

## Items
| Item | Action | Destination |
|---|---|---|
| Pumpkin | ADD | soups |

## Log
- 2026-12-25 · created by garden
```

- `summary`: one line of 120 characters or fewer. It is what the list shows.
- `source`: optional. A file in your folder that holds the detail.
- Your own fields: `--field priority=high`, as many times as you need.
- The list of projects lives in `_notices/projects.txt`, one line per project. To add another, add its line.

## 5. Writing rules

A notice is read by a session that knows nothing about the one that wrote it. These rules prevent misunderstandings:

1. Write sentences of 20 words or fewer.
2. Write one action per sentence.
3. Put the condition first: "If X, do Y".
4. Use the active voice.
5. Use only one name for each thing.

`check` verifies the first one in the "What to do" steps. The others are for the writer.

They are inspired by ASD-STE100 (Simplified Technical English). They are not that standard, and this project is not affiliated with ASD.

## 6. Commands

Every command has an English and a Spanish name; both always work.

| Command | What it does |
|---|---|
| `init` · `iniciar` | Creates the board. Use `--lang en` for English; the default is Spanish. |
| `list` · `pendientes` | Lists the open notices. `--to X`, `--brief`. |
| `summary` · `resumen` | Counts the open notices per project. |
| `show` · `ver` | Prints a notice. |
| `new` · `nuevo` | Creates a notice. |
| `note` · `avance` | Adds a dated line to the log. Does not close. |
| `close` · `cerrar` | Marks the notice as done and moves it to `done/`. |
| `check` · `revisar` | Checks the format of the whole board. |

The program looks for the board from the current folder upwards. To point to another one, use `--root` or the `NOTICES_ROOT` variable.

**Exit code:** 0, all good · 1, `check` found something or the notice was already closed · 2, error.

## 7. Limits

- **One computer:** several sessions can write at once without repeating a number. **Two synced computers** (iCloud, Dropbox, Git) can repeat it. `check` detects it, and `show`, `note` and `close` stop instead of picking one.
- There is a maximum of 99 notices per day.
- The language is set when the board is created.
- Tested on macOS. It should work on Linux and Windows, but nobody has tried it yet.

## 8. Privacy

The program does not use the network. Everything stays in your folder, in readable text. If you push that folder to a public repository, your notices go with it.

- The snippet that `init` prints holds the full path of your folder, which usually includes your user name. If your `CLAUDE.md` is public, change it to a relative path.
- If you keep the board in Git, add `.notices.lock` to your `.gitignore`. It is an empty file that stops two sessions from writing at once.

## 9. Similar tools

- [mcp_agent_mail](https://github.com/Dicklesworthstone/mcp_agent_mail): mail between coding agents, with a server, search and file reservations.
- [agentcomm](https://github.com/yonidavidson/agentcomm): a mailbox between agents, with your repository as the transport.
- [agent-board](https://github.com/anmolgautam/agent-board): a local board to share out tasks and code reviews.

All three are a better fit if your agents work at the same time and need to answer each other. This one fits if the notice can wait for days and you want to be the one who decides.

## 10. License

MIT, see [LICENSE](LICENSE).
