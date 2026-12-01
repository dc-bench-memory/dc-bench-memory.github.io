"""Build index.html from src/index.template.html, inlining static/examples.json.

Regenerate the examples first (needs the dc-bench-data folder):
    python3 src/build_examples.py <dc-bench-data dir> static
then:
    python3 src/build.py
"""
import json, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
tpl = (root / "src/index.template.html").read_text()
ex = json.loads((root / "static/examples.json").read_text())
blob = json.dumps(ex, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
(root / "index.html").write_text(tpl.replace("/*EXAMPLES*/", blob))
print("wrote index.html,", len(ex), "examples")
