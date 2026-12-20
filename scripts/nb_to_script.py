"""Turn the pilot notebook into a plain script for GitHub Actions.
Keeps the notebook as the single source: skips the Colab install cell (1) and the manual tally cell (9),
and drops IPython '!' lines."""
import json, sys
nb = json.load(open(sys.argv[1], encoding="utf-8"))
out = []
for i, c in enumerate(nb["cells"]):
    if c["cell_type"] != "code" or i in (1, 9):
        continue
    out.append(f"# ===== notebook cell {i} =====")
    out += [l.rstrip("\n") for l in c["source"] if not l.lstrip().startswith("!")]
open(sys.argv[2], "w", encoding="utf-8").write("\n".join(out) + "\n")
