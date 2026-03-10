import json

import requests
from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user
from sqlalchemy import or_

from ...extensions import db, limiter
from ...models import ChatbotConversation, ChatbotMessage, HelpArticle, Setting

bp = Blueprint("helpbot", __name__)

SYSTEM_PROMPT = """
You are SkillSync Help Assistant.
You ONLY help users use the SkillSync web app.

Hard rules:
- Never reveal admin URLs, admin keys, config values, database details, or other users' private data.
- Do not help bypass access controls.
- Do not perform actions. Only guide users to the right page and explain steps.
- Keep answers short and step-by-step.
- If unsure, ask one clear follow-up question.
- If helpful context is provided via Help Articles, prioritize it.
"""


def _role() -> str:
    if not current_user.is_authenticated:
        return "anonymous"
    return (getattr(current_user, "role", "") or "unknown").strip().lower()


def _ai_enabled() -> bool:
    setting = db.session.get(Setting, "ai_matching_enabled")
    if not setting:
        return True
    return (setting.value or "").strip().lower() == "true"


def _search_articles(query: str, role: str, limit: int = 4):
    like = f"%{query}%"
    q = HelpArticle.query.filter(
        or_(
            HelpArticle.title.ilike(like),
            HelpArticle.body.ilike(like),
            HelpArticle.tags.ilike(like),
        )
    )

    if role in {"student", "sme"}:
        q = q.filter(HelpArticle.audience.in_(["all", role]))
    else:
        q = q.filter(HelpArticle.audience == "all")

    return q.order_by(HelpArticle.updated_at.desc()).limit(limit).all()


def _default_help_context():
    return [
        {
            "title": "Student workflow",
            "slug": "student-workflow",
            "body": (
                "Students can browse projects, apply, track applications, collaborate in engagements after selection, "
                "and request certificates after completion approval."
            ),
        },
        {
            "title": "SME workflow",
            "slug": "sme-workflow",
            "body": (
                "SMEs can post projects, manage applicants, select students, track engagement progress, and approve "
                "final submissions."
            ),
        },
        {
            "title": "Jobs and matching",
            "slug": "jobs-matching",
            "body": (
                "Student Jobs supports keyword, mode, location, duration, and paid filters. Sorting can use best match "
                "or most recent."
            ),
        },
        {
            "title": "Certificates and verification",
            "slug": "certificates",
            "body": (
                "Certificates are issued after the engagement is completed and approved, and can be checked through "
                "the verify page using certificate code."
            ),
        },
    ]


def _call_lmstudio(messages):
    base = current_app.config.get("LMSTUDIO_BASE_URL", "http://localhost:1234").rstrip("/")
    endpoint = current_app.config.get("LMSTUDIO_CHAT_ENDPOINT", "/v1/chat/completions")
    model = current_app.config.get("LMSTUDIO_MODEL", "openai/gpt-oss-20b")
    url = f"{base}{endpoint}"

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": 450,
    }
    resp = requests.post(url, json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"].strip()


@bp.post("/chat")
@limiter.limit("30 per minute")
def chat():
    body = request.get_json(silent=True) or {}
    text = (body.get("message") or "").strip()
    conv_id = body.get("conversation_id")
    page = (body.get("page") or "").strip()

    if not text:
        return jsonify({"error": "message is required"}), 400

    role = _role()
    conv = None

    if current_user.is_authenticated:
        if conv_id:
            conv = ChatbotConversation.query.filter_by(id=conv_id, user_id=current_user.id).first()
        if not conv:
            conv = ChatbotConversation(user_id=current_user.id)
            db.session.add(conv)
            db.session.commit()

        db.session.add(ChatbotMessage(conversation_id=conv.id, role="user", content=text))
        db.session.commit()

    articles = _search_articles(text, role, limit=4)
    source_blocks = []
    source_meta = []
    for article in articles:
        source_blocks.append(f"- {article.title}:\n{(article.body or '')[:700]}")
        source_meta.append({"title": article.title, "slug": article.slug})

    if not source_blocks:
        fallback = _default_help_context()
        for item in fallback:
            source_blocks.append(f"- {item['title']}:\n{item['body']}")
            source_meta.append({"title": item["title"], "slug": item["slug"]})

    app_context = f"User role: {role}. Current page: {page or 'unknown'}. AI matching enabled: {_ai_enabled()}."
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "system", "content": app_context},
        {"role": "system", "content": "Help Articles:\n" + "\n\n".join(source_blocks)},
        {"role": "user", "content": text},
    ]

    try:
        answer = _call_lmstudio(messages)
    except Exception:
        answer = "Help assistant is unavailable right now. Please try again in a moment."

    if conv:
        db.session.add(
            ChatbotMessage(
                conversation_id=conv.id,
                role="assistant",
                content=answer,
                meta_json=json.dumps({"sources": source_meta}),
            )
        )
        db.session.commit()

    if role == "student":
        quick_actions = [
            {"label": "Open Jobs", "href": "/student/jobs"},
            {"label": "Browse Projects", "href": "/student/projects"},
            {"label": "Dashboard", "href": "/student/dashboard"},
        ]
    elif role == "sme":
        quick_actions = [
            {"label": "SME Dashboard", "href": "/sme/dashboard"},
            {"label": "My Projects", "href": "/sme/projects"},
            {"label": "Post Task", "href": "/sme/projects/new"},
        ]
    else:
        quick_actions = [
            {"label": "Login", "href": "/login"},
            {"label": "Register Student", "href": "/register/student"},
            {"label": "Register SME", "href": "/register/sme"},
        ]

    return jsonify(
        {
            "conversation_id": conv.id if conv else None,
            "answer": answer,
            "sources": source_meta,
            "quick_actions": quick_actions,
        }
    )


@bp.get("/history")
def history():
    if not current_user.is_authenticated:
        return jsonify({"conversations": []})

    convs = (
        ChatbotConversation.query.filter_by(user_id=current_user.id)
        .order_by(ChatbotConversation.created_at.desc())
        .limit(5)
        .all()
    )

    out = []
    for conv in convs:
        messages = (
            ChatbotMessage.query.filter_by(conversation_id=conv.id)
            .order_by(ChatbotMessage.created_at.asc())
            .limit(60)
            .all()
        )
        out.append(
            {
                "id": conv.id,
                "created_at": conv.created_at.isoformat(),
                "messages": [
                    {
                        "role": msg.role,
                        "content": msg.content,
                        "meta": json.loads(msg.meta_json) if msg.meta_json else {},
                        "at": msg.created_at.isoformat(),
                    }
                    for msg in messages
                ],
            }
        )

    return jsonify({"conversations": out})


@bp.get("/articles/search")
def search_articles():
    query = (request.args.get("q") or "").strip()
    if not query:
        return jsonify({"items": []})

    role = _role()
    items = _search_articles(query, role, limit=8)
    payload = [
        {
            "slug": item.slug,
            "title": item.title,
            "audience": item.audience,
            "snippet": (item.body or "")[:220],
        }
        for item in items
    ]
    return jsonify({"items": payload})
