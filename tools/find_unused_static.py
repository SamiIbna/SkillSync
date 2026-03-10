import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC_IMG = ROOT / "app" / "static" / "img"
TEMPLATES = ROOT / "app" / "templates"
STATIC = ROOT / "app" / "static"


def read_all_text(paths):
    content = []
    for path in paths:
        try:
            content.append(path.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            pass
    return "\n".join(content)


template_text = read_all_text(TEMPLATES.rglob("*.html"))
css_text = read_all_text((STATIC / "css").rglob("*.css")) if (STATIC / "css").exists() else ""
js_text = read_all_text((STATIC / "js").rglob("*.js")) if (STATIC / "js").exists() else ""

haystack = template_text + "\n" + css_text + "\n" + js_text
referenced = set(re.findall(r"img/([A-Za-z0-9_\-\.]+\.(?:png|jpg|jpeg|webp|svg|gif))", haystack))
actual = set(path.name for path in STATIC_IMG.glob("*.*")) if STATIC_IMG.exists() else set()
unused = sorted(actual - referenced)

print("Referenced images:", len(referenced))
print("Actual images:", len(actual))
print("\nUNUSED candidates (review before delete):")
for filename in unused:
    print("  -", filename)
