# Install the polish pack in your existing repo

This is an **overlay**, not a replacement for your working V5 code. It intentionally does not include or change `example_bot.py`, combat code, Dockerfile, or `mechfight.py`.

1. Make sure your working V5 is on `main` (and the working tree is clean):

   ```bash
   cd ~/Desktop/mech-royale-ai-bot
   git switch main
   git pull origin main
   git switch -c feature/final-docs-evaluation
   ```

2. Unzip this pack and drag the contents of `mech_royale_final_polish` **into the root** of your existing repo. Merge the `.github`, `tests`, and `evaluation` folders; replace `README.md`, `.github/workflows/python-tests.yml`, and `evaluation/summarize.py` when prompted. Do not drag in the outer folder itself. (Finder: press Command+Shift+. to reveal `.github`.)

3. Verify:

   ```bash
   python3 -m unittest discover -s tests -v
   python3 evaluation/summarize.py evaluation/placements_template.csv
   bash check_v5.sh "$HOME/Desktop/mechfight-kit/mechfight-kit"
   git status
   ```

4. Commit and push:

   ```bash
   git add README.md .github/workflows/python-tests.yml evaluation/summarize.py evaluation/placements_template.csv tests/test_evaluation.py INSTALL.md
   git commit -m "docs: document V5 and add reproducible placement evaluation"
   git push -u origin feature/final-docs-evaluation
   ```

5. Open a pull request from `feature/final-docs-evaluation` into `main`. Review checks and merge.

**Do not claim a V5 placement improvement until you have actual battle results.**
