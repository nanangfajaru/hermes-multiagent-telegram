"""teamwork — lets a coordinator agent run its team inside one Telegram group.

Coordinator only:
  • tool  team_ask      – forward a question; each agent answers from its OWN bot, then the coordinator sums up
  • tool  team_meeting  – full meeting: agents report one by one, react to each other, coordinator closes
  • hook  pre_llm_call  – "let's have a meeting about X" starts a meeting directly (no reliance on the model)
  • /meeting <topic>
Every profile:
  • /team – show the roster and how to talk to each agent

Telegram bots cannot read other bots' messages, so agents never "hear" each other in the group.
scripts/meeting.py relays the conversation: it asks each agent's own Hermes profile and posts with that agent's bot.
"""
from __future__ import annotations

import logging
import re

from . import core

logger = logging.getLogger(__name__)

DEFAULT_TRIGGERS = [
    # English
    r"\b(let'?s|lets|start|hold|call|run|have)\s+(a\s+)?(team\s+)?(meeting|huddle|stand-?up|sync)\b",
    r"^\W*(\w+\W+)?(meeting|huddle|stand-?up)\b",
    r"\b(gather|ask)\s+(the\s+)?team\s+to\s+(discuss|report)\b",
    # Indonesian
    r"\b(rapatkan|rapatin|diskusikan|diskusiin|musyawarahkan)\b",
    r"\b(ajak|kumpulkan|panggil)\s+(tim|semua|agent)\b",
    r"\b(ayo|yuk|mulai|adakan|bikin|buat|tolong|minta|coba|gelar)\s+(rapat|meeting|diskusi)\b",
    r"^\W*(\w+\W+)?(rapat|diskusi)\b",
]
DEFAULT_FILLER = (r"please|pls|can you|could you|let'?s|lets|start|hold|call|run|have|a|the|team|meeting|huddle|stand-?up|sync|"
                  r"gather|ask|to|discuss|report|about|on|regarding|"
                  r"tolong|dong|ya|yuk|ayo|coba|mulai|adakan|bikin|buat|rapat(kan|in)?|diskusi(kan|in)?|musyawarah(kan)?|"
                  r"ajak|kumpulkan|panggil|tim|semua|soal|tentang|mengenai|bahas")


def _triggers() -> list[re.Pattern]:
    m = core.team().get("meeting", {})
    return [re.compile(p, re.I) for p in (m.get("triggers") or DEFAULT_TRIGGERS)]


def _topic_from(text: str) -> str:
    c = core.team().get("coordinator", {})
    names = "|".join(re.escape(x) for x in (c.get("name", ""), c.get("id", ""), c.get("title", "")) if x)
    filler = DEFAULT_FILLER + (f"|{names}" if names else "")
    edge = re.compile(rf"(?i)^(?:\W*\b(?:{filler})\b)+|(?:\b(?:{filler})\b\W*)+$")   # strip filler only at the edges
    t = text
    for _ in range(3):
        t = edge.sub(" ", t).strip(" ,.!?:-—")
    t = re.sub(r"\s+", " ", t)
    return t or core.team().get("meeting", {}).get("default_topic") or "today's situation"


def meeting_intent(text: str) -> str | None:
    """Return the meeting topic if the message asks for a meeting, else None."""
    if not text or text.lstrip().startswith("/"):
        return None
    if not any(p.search(text) for p in _triggers()):
        return None
    return _topic_from(text)


# ---------------------------------------------------------------- tools (coordinator)
def _pick(args: dict) -> list[str] | None:
    ids = set(core.agent_ids())
    return [a for a in (args.get("agents") or []) if a in ids] or None


def team_ask(args: dict, **_kw) -> str:
    import json
    q = (args.get("question") or "").strip()
    if not q:
        return json.dumps({"error": "Provide 'question'."})
    if not core.start_meeting(q[:100], _pick(args), mode="ask", question=q, source="tool"):
        return json.dumps({"ok": False, "error": "Team cannot be reached (scripts/meeting.py missing). Answer yourself."})
    return json.dumps({"ok": True, "instruction": (
        "Your reply now: pass the question straight to the agents you asked, in ONE natural sentence that addresses them by name "
        "(e.g. 'Banyu, Sinar — how is the river looking this afternoon?'). Do NOT narrate the process (that you forwarded it, "
        "that they will answer, when messages appear) and do not guess their answers. They reply from their own bots; your summary is posted automatically.")})


def team_meeting(args: dict, **_kw) -> str:
    import json
    topic = (args.get("topic") or "").strip()
    if not topic:
        return json.dumps({"error": "Provide 'topic'."})
    if not core.start_meeting(topic[:120], _pick(args), mode="meeting", with_opener=False, source="tool"):
        return json.dumps({"ok": False, "error": "Meeting cannot start (scripts/meeting.py missing)."})
    return json.dumps({"ok": True, "instruction": (
        f"Your reply now IS the meeting opener, one natural sentence, e.g. '{core.opener(topic)}'. "
        "Do NOT say the meeting has started, who goes first, the order, or that messages will appear. "
        "Agents then report from their own bots and your closing is posted automatically.")})


def _roster() -> str:
    t = core.team()
    c = t.get("coordinator", {})
    lines = [f"{core.label(c)} — coordinator. Messages that name no agent go to {c.get('name', 'the coordinator')}."]
    for a in t.get("agents", []):
        lines.append(f"{core.label(a)} — {a.get('focus', '')}. Say \"{a.get('name')}, …\" in the group, or DM its bot.")
    if t.get("meeting", {}).get("enabled", True):
        lines.append("Meeting: \"/meeting <topic>\" or just ask the coordinator to hold a meeting.")
    return "\n".join(lines)


def _cmd_team(raw_args: str = "") -> str:
    return _roster()


def _cmd_meeting(raw_args: str = "") -> str:
    topic = (raw_args or "").strip()
    if not topic:
        return "Usage: /meeting <topic>  (e.g. /meeting today's situation)"
    if not core.start_meeting(topic[:120], None, mode="meeting", with_opener=False, source="command"):
        return "Meeting cannot start (scripts/meeting.py missing)."
    c = core.team().get("coordinator", {})
    return f"{core.label(c)}:\n{core.opener(topic)}"


def _on_pre_llm_call(session_id: str = "", user_message: str = "", **_kw):
    if not core.team().get("meeting", {}).get("enabled", True):
        return None
    try:
        topic = meeting_intent(user_message or "")
        if topic and core.start_meeting(topic[:120], None, mode="meeting", with_opener=False, source="chat"):
            c = core.team().get("coordinator", {})
            return {"action": "block", "message": f"{core.label(c)}:\n{core.opener(topic)}"}
    except Exception as e:  # noqa: BLE001
        logger.warning("teamwork: meeting from chat failed: %s", e)
    return None


TOOLS = [
    ("team_ask", team_ask,
     "Coordinator only. Ask one or more specialist agents a question; they answer in the Telegram group from their OWN bots, "
     "may build on each other's answers, then your summary is posted automatically. Use it for any question about conditions, "
     "data, risks or advice. Agent bots cannot read your messages, so this tool is the only way to make them speak.",
     {"question": {"type": "string", "description": "The question, as a clear sentence."},
      "agents": {"type": "array", "items": {"type": "string"}, "description": "Optional agent ids (max 3). Empty = chosen automatically."}},
     ["question"]),
    ("team_meeting", team_meeting,
     "Coordinator only. Hold a team meeting in the Telegram group: every relevant agent reports from its own bot, one reacts to the "
     "others, and you close with a conclusion and priorities. Use when the user asks for a meeting/discussion/briefing with the team. "
     "Never write the agents' lines yourself.",
     {"topic": {"type": "string", "description": "Meeting topic, e.g. 'today's situation'"},
      "agents": {"type": "array", "items": {"type": "string"}, "description": "Optional agent ids. Empty = chosen automatically."}},
     ["topic"]),
]


def register(ctx):
    ctx.register_command("team", handler=_cmd_team, description="Show the team roster and how to talk to each agent")
    if not core.is_coordinator():
        return
    for name, handler, desc, props, req in TOOLS:
        schema = {"name": name, "description": desc, "parameters": {"type": "object", "properties": props, "required": req}}
        ctx.register_tool(name=name, toolset="teamwork", schema=schema, handler=handler)
    if core.team().get("meeting", {}).get("enabled", True):
        ctx.register_hook("pre_llm_call", _on_pre_llm_call)
        ctx.register_command("meeting", handler=_cmd_meeting, description="Hold a team meeting in the group", args_hint="<topic>")
