# Oval Survivor V5 — Mech Royale AI Bot

![Python tests](https://github.com/ElMehdi02/mech-royale-ai-bot/actions/workflows/python-tests.yml/badge.svg)

An autonomous, lightweight **Python** controller for the Builders **Mech Royale** challenge. It receives `mechfight/1` observations and selects movement, aiming, shooting, and upgrade actions. The project emphasizes **placement and survival**, not just kills.

> **Evaluation limitation:** An official protocol `PASS` verifies action format and response timing on prerecorded observations. It does **not** prove improved placement, a win rate, or first-place performance. No full-match results are claimed here.

## Features

- **Navigation:** bounded A* waypoint planning around obstacles (`navigation.py`).
- **Threat assessment:** scores nearby enemies, aiming, and incoming projectiles (`threat_analysis.py`).
- **Adaptive policy:** switches among zone movement, retreat, evade, recovery, collection, and patrol (`strategy.py`).
- **Combat discipline:** suppresses risky shots and selects upgrades according to current conditions (`combat.py`).
- **Game protocol:** standard-library JSON-lines runner (`mechfight.py`).
- **Version history:** `example_bot_v1.py` through `example_bot_v4.py` are retained as baselines/backups; **`example_bot.py` is the active V5 entrypoint**.

## Architecture

```text
Observation (JSON) → V3 aiming / survival → V4 pathfinding → V5 threat and strategy → Action (JSON)
```

All dependencies are Python standard-library. The game process uses the provided protocol wrapper and runs without network access.

## Project files

| File | Purpose |
| --- | --- |
| `example_bot.py` | Active V5 controller; Docker entrypoint |
| `example_bot_v4.py`, `example_bot_v3.py` | Imported tactical base logic; imports must not start the game |
| `navigation.py` | Bounded A* navigation |
| `threat_analysis.py`, `strategy.py`, `combat.py` | Threat, policy, and combat logic |
| `mechfight.py`, `Dockerfile` | Game protocol and runtime |
| `tests/` | Navigation, policy, and score-evaluation unit tests |
| `evaluation/summarize.py` | Summarizes **real** match placements provided by user |
| `.github/workflows/python-tests.yml` | Runs syntax, import, and unit tests on GitHub |

## Test locally

Requirements: Python 3 and Docker Desktop. The competition starter kit (with `check/check.py` and `arena/`) is downloaded separately.

```bash
python3 -m unittest discover -s tests -v
python3 -c "from example_bot import Bot; print(Bot.name)"
bash check_v5.sh "$HOME/Desktop/mechfight-kit/mechfight-kit"
```

The last command builds an `linux/amd64` Docker image and runs the official checker with the configured runtime limits. If it passes, record the actual observation count and timing from **your own output** rather than copying a previous run.

## Evaluate placement (requires real matches)

The official checker is **not** a full battle simulator. Only enter observed game placements from a real match runner or other verifiable game results.

1. Copy `evaluation/placements_template.csv` to `evaluation/placements.csv`.
2. Add one row per match with `version`, `place` (integer 1–16), and an optional `seed` identifier.
3. Run:

```bash
python3 evaluation/summarize.py evaluation/placements.csv
python3 evaluation/summarize.py evaluation/placements.csv --compare v4 v5
```

Scoring is **points = 16 − placement**. For a fair V4/V5 comparison, collect results under similar opponents and conditions, ideally the same seeds if the match runner makes them available. A seed label alone does not establish comparability. The evaluator does not simulate games or invent results.

## Development and limitations

- Official run constraints include a **50 ms** reply budget, **1 CPU**, **512 MB** memory, and no network access. Heavy ML inference may be unsuitable without measuring latency.
- Bounded pathfinding and heuristic risk estimates are not proofs of optimal navigation or optimal play.
- A strong next milestone is a **genuine, reproducible match runner** and a V4/V5 comparison on independent match seeds. Keep V5 as the baseline until evidence supports changing it.
- The original contest has ended; this repository remains a software-engineering and game-AI project.

## License

MIT — see `LICENSE`.
