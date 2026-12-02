"""Build index.html from src/index.template.html, inlining static/examples.json.

Regenerate the examples first (needs the dc-bench-data folder):
    python3 src/build_examples.py <dc-bench-data dir> static
then:
    python3 src/build.py
"""
import json, pathlib

# Set to the public Hugging Face dataset URL once it exists; None shows "Coming soon".
DATASET_URL = "https://huggingface.co/datasets/dc-bench-memory/dc-bench"

DB_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.66 3.58 3 8 3s8-1.34 8-3V5"/><path d="M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3"/></svg>'

root = pathlib.Path(__file__).resolve().parent.parent
tpl = (root / "src/index.template.html").read_text()
ex = json.loads((root / "static/examples.json").read_text())
blob = json.dumps(ex, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
btn = (f'<a class="btn" href="{DATASET_URL}">{DB_ICON}Dataset</a>' if DATASET_URL
       else f'<span class="btn soon">{DB_ICON}Dataset<span class="tag">Coming soon</span></span>')
(root / "index.html").write_text(tpl.replace("/*EXAMPLES*/", blob).replace("<!--DATASET_BUTTON-->", btn))
print("wrote index.html,", len(ex), "examples")
