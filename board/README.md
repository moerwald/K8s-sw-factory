# Factory board (read-only viewer)

A live kanban view of the software factory's Markdown cards. It only **reads** the card files and never changes them.
Agents write report files, and the orchestrator updates the cards (see `FACTORY.md` and the `factory-board` skill in your repo).

Needs **Python 3.10 or newer** and nothing else.

## Start it

Point it at the cards folder in your infra repo:

```powershell
py server.py --cards C:\code\my-infra\.factory\cards
```

Open http://localhost:8080. The board updates by itself when a card or report file changes.

## See it with sample cards

```powershell
py demo_cards.py demo-cards
py server.py --cards demo-cards
```

`py demo_cards.py demo-cards --mistake` adds one rule break, so you can see the red marking.

## What it shows

- One column per stage, one card per feature, with impact, packages, agent, try number and gate results.
- Click a card: all fields, the request and log from `card.md`, and every agent report, newest first.
- **Rule breaks** in red at the top, for example two cards in the test clusters at once, too many cards working in a column, a card past Testing with a failed gate, two open cards on the same package, a card file that cannot be read, or a card working for more than 3 hours without an update.
- **PAUSED** when the file `PAUSED` exists in the cards folder.

## Options

| Option | Env variable | Default |
| --- | --- | --- |
| `--cards` | `FACTORY_CARDS` | `.factory/cards` |
| `--port` | `FACTORY_PORT` | 8080 |
| `--host` | `FACTORY_HOST` | 127.0.0.1 (only your machine) |

## Tests

```powershell
py -m unittest -v test_board
```
