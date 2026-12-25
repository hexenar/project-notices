# Notice board

A project leaves a notice here. The project that receives it reads it when it opens. Nobody copies messages by hand.

In this guide, "the person" is whoever decides about the projects. `notices.py` is the program of the board.

## Writing rules

1. Write sentences of 20 words or fewer.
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

- `summary`: one line of 120 characters or fewer. The brief list shows only that line.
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
