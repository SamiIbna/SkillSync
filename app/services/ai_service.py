import re
import requests
from flask import current_app


def _parse_skill_list(text: str):
    # Accept comma-separated or newline-separated lists.
    raw = text.strip()
    if not raw:
        return []
    # Remove bullets
    raw = re.sub(r"^[\-•\*]\s*", "", raw, flags=re.MULTILINE)
    # Split by commas/newlines
    parts = re.split(r"[,\n]+", raw)
    cleaned = []
    for p in parts:
        s = p.strip()
        if not s:
            continue
        # Keep short reasonable strings
        if len(s) > 60:
            continue
        cleaned.append(s)
    # de-duplicate while keeping order
    seen = set()
    out = []
    for s in cleaned:
        key = s.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


def extract_skills_from_cv(cv_text: str):
    """Calls LM Studio local API and returns a list of skills (strings)."""
    base = current_app.config["LMSTUDIO_BASE_URL"].rstrip("/")
    endpoint = current_app.config["LMSTUDIO_CHAT_ENDPOINT"]
    model = current_app.config["LMSTUDIO_MODEL"]

    url = f"{base}{endpoint}"

    prompt = (
        "Extract a clean list of professional skills from the CV text below. "
        "Return ONLY a comma-separated list of skill tags. No explanations.\n\n"
        f"CV TEXT:\n{cv_text}"
    )

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are an assistant that extracts skills from CVs."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 300,
    }

    resp = requests.post(url, json=payload, timeout=20)
    resp.raise_for_status()
    data = resp.json()

    # Common OpenAI-compatible schema:
    content = ""
    try:
        content = data["choices"][0]["message"]["content"]
    except Exception:
        content = str(data)

    return _parse_skill_list(content)
