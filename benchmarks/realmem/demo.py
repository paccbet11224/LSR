"""Synthetic protocol fixture. Scripted outputs are never model ability evidence."""

import json
import re

from lsr.models import LLMResponse


def fixture():
    rows = [
        [(False, "Trip budget is 1000 CNY.")],
        [(False, "Renovation budget is 7000 CNY.")],
        [
            (True, "What is my Trip budget?"),
            (False, "Trip budget is 1500 CNY."),
            (True, "Before this session, what was my Trip budget?"),
        ],
        [(True, "What is my Renovation budget?")],
        [(True, "What are my Trip and Renovation budgets?")],
    ]
    count = 0
    dialogues = []
    for i, turns in enumerate(rows, 1):
        content = []
        for query, text in turns:
            if query:
                count += 1
            content.append(
                dict(
                    speaker="User",
                    is_query=query,
                    content=text,
                    query_id=f"Q-{count:04d}" if query else None,
                )
            )
        dialogues.append(
            dict(
                session_identifier=f"hidden-project-label-{i}",
                dialogue_turns=content,
                extracted_memory=[{"content": "ANNOTATION_MUST_NOT_REACH_MODEL"}],
            )
        )
    return {"_metadata": {"synthetic": True}, "dialogues": dialogues}


def respond(request):
    payload = json.loads(
        next(m["content"] for m in reversed(request.messages) if m["role"] == "user")
    )
    stage = request.metadata["objective"].removeprefix("RealMem ")
    if stage == "route":
        text = json.dumps(payload["input"])
        titles = [p for p in ("Trip", "Renovation") if p in text]
        catalog = {p["title"]: p["project_id"] for p in payload["catalog"]}
        if payload["phase"] == "observe":
            titles = titles[:1]
        missing = [t for t in titles if t not in catalog]
        value = {
            "project_ids": [catalog[t] for t in titles if t in catalog],
            "new_project_title": missing[0] if missing and payload["phase"] == "observe" else None,
        }
    elif stage == "update":
        project = next(iter(payload["committed_state"]["projects"].values()))
        changes = []
        for turn in payload["new_dialogue"]["turns"]:
            match = re.search(r"budget is (\d+) CNY", turn["content"])
            if match:
                changes = [
                    {
                        "scope": "project",
                        "key": "budget",
                        "operation": "set",
                        "value": match[1] + " CNY",
                        "source_refs": [turn["source_ref"]],
                    }
                ]
        value = {"summary": project["title"] + " project", "changes": changes}
    else:
        facts = [
            (p["title"], p["facts"].get("budget")) for p in payload["memory"]["projects"].values()
        ]
        value = {
            "answer": "; ".join(f"{title}: {fact['value']}" for title, fact in facts if fact)
            or "Unknown",
            "source_refs": list(
                dict.fromkeys(ref for _, fact in facts if fact for ref in fact["source_refs"])
            ),
        }
    return LLMResponse(content=json.dumps(value))
