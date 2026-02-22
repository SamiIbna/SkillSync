import os

import requests


def chat(prompt: str) -> str:
    base = os.environ.get("LMSTUDIO_BASE_URL", "http://127.0.0.1:1234")
    url = f"{base}/v1/chat/completions"
    payload = {
        "model": "local-model",
        "messages": [
            {
                "role": "system",
                "content": "Extract skills from the given text. Return a bullet list only.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 250,
    }
    r = requests.post(url, json=payload, timeout=15)
    r.raise_for_status()
    data = r.json()
    return data["choices"][0]["message"]["content"]
