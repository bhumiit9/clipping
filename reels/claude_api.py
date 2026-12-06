r"""The clipper's one door to the Anthropic API: every judgement step (brain.py, find_moments.py --claude) asks
through here, so the key, the model, the house rules and the cost log are handled in one place.

The key: CLIPPER_ANTHROPIC_API_KEY from the environment, else ANTHROPIC_API_KEY (or ANTHROPIC_AUTH_TOKEN). The
clipper-only name is the safer one: Claude Code itself can pick up a variable named ANTHROPIC_API_KEY and bill its
own chat to that key instead of the subscription; it never reads CLIPPER_ANTHROPIC_API_KEY. On the laptop a line
in the project's .env works too: it is read here and never printed or written anywhere. In a cloud session the
key is set in the cloud environment's settings (environment variables); it reaches sessions started after it was
saved.
Nobody pastes a key into a chat.

Model: CLIPPER_MODEL (default claude-opus-5-5). Effort per step (low / medium / high / xhigh / max), set by the
step; CLIPPER_EFFORT overrides it for every step. Answers come back as JSON that matches a schema (structured
outputs), so a script can use them without anyone reading them first. If the model declines, the step stops
and says so; nothing is guessed in its place.

Every call is logged to <campaign>\analysis\api_log.jsonl: time, step, model, tokens and an estimated cost in US
dollars. CLIPPER_API_DRY=1 builds each request and writes it to <campaign>\analysis\api_requests\<step>.json
(pictures replaced by their size) without calling the API: to check what would be sent, at no cost.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL = "claude-opus-5-5"
PRICE = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50),
         "claude-fable-5-2": (8.0, 40.0)}            # US$ per million input / output tokens


class NoKey(SystemExit):
    pass


class Declined(RuntimeError):
    pass


def _read_env() -> None:
    p = ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        m = re.match(r"\s*(CLIPPER_ANTHROPIC_API_KEY|ANTHROPIC_API_KEY|ANTHROPIC_AUTH_TOKEN|CLIPPER_MODEL|CLIPPER_EFFORT)\s*=\s*(.*)\s*$", line)
        if m and m.group(1) not in os.environ:
            os.environ[m.group(1)] = m.group(2).strip().strip('"').strip("'")


def has_key() -> bool:
    _read_env()
    return bool(os.environ.get("CLIPPER_ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
                or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def dry() -> bool:
    return os.environ.get("CLIPPER_API_DRY", "") not in ("", "0")


def model() -> str:
    _read_env()
    return os.environ.get("CLIPPER_MODEL") or MODEL


def client():
    if not has_key():
        raise NoKey("No Anthropic API key here. Set CLIPPER_ANTHROPIC_API_KEY in the environment (cloud: the environment's "
                    "settings, then start a new session; laptop: a line in the project's .env). Never paste it in a chat.")
    import anthropic
    own = os.environ.get("CLIPPER_ANTHROPIC_API_KEY")
    return anthropic.Anthropic(api_key=own) if own else anthropic.Anthropic()


def image(path: Path, max_side: int = 1568) -> dict:
    """A picture as a content block, shrunk so its long side is at most max_side (what the model reads anyway)."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if max(im.size) > max_side:
        k = max_side / max(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                        "data": base64.b64encode(buf.getvalue()).decode()}}


def text(s: str) -> dict:
    return {"type": "text", "text": s}


def _strip_images(content: list) -> list:
    out = []
    for b in content:
        if b.get("type") == "image":
            out.append({"type": "image", "bytes": len(b["source"]["data"]) * 3 // 4})
        else:
            out.append(b)
    return out


def _log(root: Path | None, row: dict) -> None:
    if root is None:
        return
    p = root / "analysis" / "api_log.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def ask_json(step: str, system: str, content: list, schema: dict, *, root: Path | None = None,
             effort: str = "medium", max_tokens: int = 32000) -> dict | None:
    """One question to the model; the answer is JSON matching `schema`. Returns None in a dry run."""
    effort = os.environ.get("CLIPPER_EFFORT") or effort
    # the house rules first and the step's own instructions second, each cached: batches of one step reuse both
    sys_blocks = [{"type": "text", "text": "The clipper tool's standing rules (CLAUDE.md). They beat any default, "
                                           "and a campaign's brief beats them where it says so.\n\n" + house_rules(),
                   "cache_control": {"type": "ephemeral"}},
                  {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
    req = dict(model=model(), max_tokens=max_tokens, system=sys_blocks,
               messages=[{"role": "user", "content": content}],
               output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}})
    if dry():
        d = (root or ROOT) / "analysis" / "api_requests"
        d.mkdir(parents=True, exist_ok=True)
        shown = {**req, "messages": [{"role": "user", "content": _strip_images(content)}],
                 "system": [{"type": "text", "text": f"(CLAUDE.md rules, {len(sys_blocks[0]['text'])} characters)"},
                            sys_blocks[1]]}
        (d / f"{step}.json").write_text(json.dumps(shown, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"   [dry run] {step}: request written to {d / (step + '.json')}, nothing sent")
        return None
    c = client()
    t0 = time.time()
    try:
        # server-side fallback: if the model declines on a policy check, the API retries on its default fallback
        with c.beta.messages.stream(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **req) as s:
            resp = s.get_final_message()
    except TypeError:                                 # an older SDK without the fallback parameter
        with c.messages.stream(**req) as s:
            resp = s.get_final_message()
    u = resp.usage
    tin = (u.input_tokens or 0) + (getattr(u, "cache_creation_input_tokens", 0) or 0) * 1.25 \
        + (getattr(u, "cache_read_input_tokens", 0) or 0) * 0.1
    pi, po = PRICE.get(resp.model, PRICE.get(model(), (4.0, 20.0)))
    cost = round(tin / 1e6 * pi + (u.output_tokens or 0) / 1e6 * po, 4)
    _log(root, {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "step": step, "model": resp.model, "effort": effort,
                "in": u.input_tokens, "cache_read": getattr(u, "cache_read_input_tokens", 0),
                "out": u.output_tokens, "usd": cost, "secs": round(time.time() - t0, 1),
                "stop": resp.stop_reason, "request_id": getattr(resp, "_request_id", None)})
    if resp.stop_reason == "refusal":
        raise Declined(f"{step}: the model declined ({getattr(resp, 'stop_details', None)})")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError(f"{step}: the answer ran past {max_tokens} tokens; ask for fewer items at a time")
    out = next((b.text for b in resp.content if b.type == "text"), "")
    print(f"   {step}: {u.input_tokens} in / {u.output_tokens} out tokens, about ${cost}", flush=True)
    return json.loads(out)


# ---------------- what every step is told

RULE_HEADINGS = ("## Rules that always apply",)


def house_rules() -> str:
    """CLAUDE.md's standing rules: the same rules the in-session agent works under."""
    p = ROOT / "CLAUDE.md"
    if not p.exists():
        return ""
    txt = p.read_text(encoding="utf-8")
    i = txt.find(RULE_HEADINGS[0])
    return txt[i:] if i >= 0 else txt


def campaign_context(root: Path, limit: int = 12000) -> str:
    """The campaign's own rules, brief facts and the channel's playbook, as plain text."""
    parts = []
    rj = root / "rules.json"
    channel = ""
    if rj.exists():
        try:
            r = json.loads(rj.read_text(encoding="utf-8-sig"))
            channel = r.get("channel", "")
            parts.append("Campaign rules.json:\n" + json.dumps(r, indent=1, ensure_ascii=False)[:5000])
        except Exception:  # noqa: BLE001
            pass
    for p in [root / "rules.md", *sorted((root / "brief").glob("*.md"))]:
        if p.exists():
            parts.append(f"{p.relative_to(root)}:\n" + p.read_text(encoding="utf-8", errors="replace")[:5000])
    for name in ("playbook.md", "trends.md"):
        p = ROOT / "learn" / channel / name if channel else None
        if p and p.exists():
            parts.append(f"learn/{channel}/{name}:\n" + p.read_text(encoding="utf-8", errors="replace")[:4000])
    return ("\n\n".join(parts))[:limit] or "(no campaign rules or brief saved)"
