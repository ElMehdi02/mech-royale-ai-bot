# Oval Survivor — Mech Royale

Survival-first autonomous mech bot built for Builders Mech Royale using Python 3's standard library.

## Files
- `example_bot.py`: strategy and decision logic
- `mechfight.py`: official protocol wrapper
- `Dockerfile`: competition packaging

## Test
With the official kit extracted alongside this repository, from the kit folder:

```powershell
python check/check.py -- python -u ../mech_royale_submission/example_bot.py
```

Test the **real competition container** from the kit folder (PowerShell):

```powershell
docker build -t oval-survivor ../mech_royale_submission
$arena = (Resolve-Path .\arena).Path
docker run --rm -i --network none --cpus 1 --memory 512m --read-only --tmpfs /tmp:rw,size=64m --user 65534:65534 -v "${arena}:/arena:ro" oval-survivor
```

The last command starts an interactive container; press Ctrl+C to exit. To run the automated container compliance check, use:

```powershell
python check/check.py --map-dir /arena -- docker run --rm -i --network none --cpus 1 --memory 512m --read-only --tmpfs /tmp:rw,size=64m --user 65534:65534 -v "${arena}:/arena:ro" oval-survivor
```

## Submit
1. Create a public GitHub repository.
2. Upload `Dockerfile`, `example_bot.py`, `mechfight.py`, `README.md`, and `LICENSE` into its **root**.
3. Paste the repository URL in the Mech Royale track submission box.
4. Review the official practice-match score; passing `check.py` is not proof of high placement.

## Strategy
Prioritize zone safety, enemy avoidance, opportunistic loot, combat target leading, and upgrades. This initial strategy has only been protocol-tested, not battle-tested. Improve it based on practice-match results.
