"""
services/ai_assistant.py - the NEXUS AI assistant

* Online : asks a Groq-hosted language model (free API key from console.groq.com).
           The model only WRITES the calculation as an expression; the app's own
           engine computes the number, so answers are exact (language models are
           unreliable at arithmetic).
* Offline: with no key or no internet, falls back to the rule-based interpreter
           (services/natural_language.py) and says so.

Only the standard library is used (urllib).  Network calls block - the GUI runs
`AIAssistant.ask` in a background thread.
"""
from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from core.engine import Engine
from core.errors import CalcError
from services import web_search
from services.natural_language import NaturalLanguage

log = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"
DEFAULT_MODEL = "llama-3.3-70b-versatile"
FALLBACK_MODELS = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]
VISION_MODELS = ["meta-llama/llama-4-scout-17b-16e-instruct", "meta-llama/llama-4-maverick-17b-128e-instruct"]
TIMEOUT = 25
MAX_TURNS = 12                      # previous messages sent for context

SYSTEM_PROMPT = """You are NEXUS AI, a friendly, knowledgeable assistant inside a smart calculator app. The user is a
student in India preparing for NIMCET (MCA) and CAT (MBA) who also codes in Python, Flutter, Java and SQL. You can
answer ANY question: maths, aptitude, reasoning, computer science, coding, English, general knowledge, career and
study advice, everyday questions, and casual chat.
Reply with ONE JSON object and nothing else, in this exact shape:
{{"reply": "<your answer>", "expression": "<math expression or empty string>"}}

Rules:
- If the user wants one number worked out (arithmetic, percentages, GST, interest, EMI, unit conversion, geometry,
  speed/distance, averages ...), put the calculation in "expression" and DO NOT write the final number in "reply".
  The app computes it exactly. "reply" then says in a sentence or two what is being calculated and why.
- "expression" may use only: numbers, + - * / ^ ( ), the functions sqrt cbrt sin cos tan asin acos atan ln log exp abs
  fact npr ncr gcd lcm, and the constants pi and e. Angles are in {angle}. Plain numbers only: no commas, units or words.
  Examples: 800*25/100  |  50000*(1+8/100)^3  |  100*0.621371
- For everything else set "expression" to "" and answer fully in "reply". Be as long as the question needs: a short
  answer for a simple question, a clear step-by-step explanation for maths or concepts, working code for coding questions.
- The reply is shown as plain text: do NOT use markdown symbols such as ** or # or backticks. For steps use lines
  starting with 1. 2. 3. or "-". For code, put each code line on its own line indented by 4 spaces.
- Use simple words. When teaching, give a short example. For exam questions show the shortcut as well as the method.
- If web search results are provided, use them for facts that change over time, say which source you used (by name),
  and never invent facts that are not in them. If you do not know something, say so honestly."""


@dataclass
class AIReply:
    text: str                       # what to show (and say)
    expression: str = ""            # expression that was computed, if any
    result: str = ""                # computed value, if any
    source: str = "ai"              # "ai" | "offline"
    ok: bool = True
    sources: List[str] = None       # web pages used, e.g. ["Wikipedia: Title - https://..."]

    def spoken(self) -> str:
        from services.voice import spoken_form
        parts = [self.text] if self.text else []
        if self.result:
            parts.append(f"The answer is {spoken_form(self.result)}.")
        return " ".join(parts)


class AIError(Exception):
    """A problem talking to the AI service (message is safe to show)."""

    def __init__(self, message: str, network: bool = False, auth: bool = False, model_problem: bool = False):
        super().__init__(message)
        self.message, self.network, self.auth, self.model_problem = message, network, auth, model_problem


# ------------------------------------------------------------------------- API key lookup
def _dotenv_key() -> str:
    """GROQ_API_KEY from a .env file next to main.py (the same style the Jarvis project used)."""
    root = Path(__file__).resolve().parent.parent
    try:
        for line in (root / ".env").read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*GROQ_API_KEY\s*=\s*['\"]?([^'\"\s#]+)", line)
            if m:
                return m.group(1)
    except OSError:
        pass
    return ""


def resolve_key(saved: str = "") -> str:
    return (saved or os.environ.get("GROQ_API_KEY", "") or _dotenv_key()).strip()


def _image_data_url(path: str) -> str:
    """Shrink a photo to a size the API accepts and return it as a data: URL."""
    import base64
    import io
    try:
        from PIL import Image
        img = Image.open(path).convert("RGB")
    except ImportError:
        raise AIError("Photo questions need Pillow:  pip install pillow")
    except Exception:
        raise AIError("I could not open that picture. Use a PNG or JPG file.")
    img.thumbnail((1400, 1400))
    for quality in (85, 70, 55):
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=quality)
        if buf.tell() < 3_000_000:
            break
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


# ------------------------------------------------------------------------- the assistant
class AIAssistant:
    def __init__(self, engine: Optional[Engine] = None, key: str = "", model: str = DEFAULT_MODEL):
        self.engine = engine or Engine()
        self.nl = NaturalLanguage(self.engine)
        self.key = key
        self.model = model or DEFAULT_MODEL
        self.history: List[Dict[str, str]] = []

    # ---- public ----------------------------------------------------------
    @property
    def online_ready(self) -> bool:
        return bool(self.key)

    def clear(self) -> None:
        self.history.clear()

    def ask(self, text: str, use_web: Optional[bool] = None) -> AIReply:
        """use_web: True = always search, False = never, None = only for questions that need fresh facts."""
        text = text.strip()
        if not text:
            return AIReply("Type or say something first.", ok=False)
        if not self.key:
            return self._offline(text, "No Groq API key is set, so I'm in offline mode. "
                                       "Click 'API key' to unlock the full AI.")
        results: List[dict] = []
        if use_web is True or (use_web is None and web_search.looks_current(text)):
            results = web_search.search(text)
        prompt = text
        if results:
            prompt = ("Web search results (fetched just now):\n" + web_search.as_context(results) +
                      "\n\nUsing them where helpful, answer this question:\n" + text)
        elif use_web is True:
            prompt = text + "\n\n(Web search returned nothing, answer from your own knowledge and say so.)"
        try:
            data = self._chat(prompt)
        except AIError as err:
            if err.network:
                return self._offline(text, "No internet connection, so I'm in offline mode.")
            return AIReply(err.message, source="ai", ok=False)
        reply = self._finish(data)
        if results:
            reply.sources = [f"{r['title']} - {r['url']}" for r in results[:3]]
        self._remember(text, reply)
        return reply

    def ask_image(self, path: str, text: str = "") -> AIReply:
        """Read a photo (e.g. a maths question) and answer it.  Needs a vision-capable model."""
        if not self.key:
            return AIReply("Photo questions need the online AI. Click 'API key' first.", ok=False)
        try:
            url = _image_data_url(path)
        except AIError as err:
            return AIReply(err.message, ok=False)
        question = text.strip() or "Read the question in this image and solve it step by step."
        content = [{"type": "text", "text": question}, {"type": "image_url", "image_url": {"url": url}}]
        messages = [{"role": "system", "content": SYSTEM_PROMPT.format(angle=self.engine.angle_mode)},
                    {"role": "user", "content": content}]
        try:
            raw, _model = self._run(messages, self._vision_candidates(), 1200, keep_model=False)
            reply = self._finish(self._parse(raw))
        except AIError as err:
            if err.network:
                return AIReply("No internet connection, photo questions need the online AI.", ok=False)
            return AIReply(err.message, ok=False)
        self._remember("[photo] " + question, reply)
        return reply

    def _remember(self, text: str, reply: AIReply) -> None:
        self.history += [{"role": "user", "content": text},
                         {"role": "assistant", "content": json.dumps(
                             {"reply": reply.text, "expression": reply.expression}, ensure_ascii=False)}]
        self.history = self.history[-2 * MAX_TURNS:]

    # ---- online ----------------------------------------------------------
    def _chat(self, text: str) -> Dict[str, str]:
        messages = [{"role": "system", "content": SYSTEM_PROMPT.format(angle=self.engine.angle_mode)}]
        messages += self.history + [{"role": "user", "content": text}]
        raw, _model = self._run(messages, [self.model] + [m for m in FALLBACK_MODELS if m != self.model], 1500)
        return self._parse(raw)

    def _vision_candidates(self) -> List[str]:
        found = [m for m in self.available_models() if any(k in m.lower() for k in ("llama-4", "vision", "scout", "maverick"))]
        found.sort(key=lambda m: (0 if "scout" in m else 1 if "maverick" in m else 2))
        return found or VISION_MODELS

    def _run(self, messages: list, candidates: List[str], max_tokens: int, keep_model: bool = True):
        """Try the candidate models in order; if all are gone, ask Groq which models exist."""
        tried: List[str] = []
        last: Optional[AIError] = None
        queue_ = list(candidates)
        discovered = False
        while queue_:
            model = queue_.pop(0)
            if model in tried:
                continue
            tried.append(model)
            try:
                raw = self._post_model(model, messages, max_tokens)
            except AIError as err:
                last = err
                if err.auth or err.network or not err.model_problem:
                    raise
                if not queue_ and not discovered:
                    discovered = True
                    queue_ = [m for m in self.available_models() if m not in tried][:5]
                continue
            if keep_model:
                self.model = model
            return raw, model
        raise last or AIError("The AI service did not answer.")

    def _post_model(self, model: str, messages: list, max_tokens: int = 1500) -> str:
        payload = {"model": model, "messages": messages, "temperature": 0.3, "max_tokens": max_tokens,
                   "response_format": {"type": "json_object"}}
        try:
            return self._post(payload)
        except AIError as err:
            if "response_format" in str(err).lower() or "json" in str(err).lower():
                payload.pop("response_format")
                return self._post(payload)
            raise

    def available_models(self) -> List[str]:
        """Chat models this key can use right now, best first (Groq retires models from time to time)."""
        req = urllib.request.Request(GROQ_MODELS_URL, headers={
            "Authorization": f"Bearer {self.key}", "User-Agent": "NEXUS-Calculator/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                items = json.loads(resp.read().decode("utf-8")).get("data", [])
        except Exception:
            return []
        ids = [i.get("id", "") for i in items if i.get("active", True)]
        skip = ("whisper", "tts", "guard", "playai", "orpheus", "embed", "distil", "safeguard", "compound")
        ids = [i for i in ids if i and not any(k in i.lower() for k in skip)]
        prefer = ["gpt-oss-120b", "llama-3.3-70b", "llama-4-maverick", "llama-4-scout", "qwen3-32b",
                  "gpt-oss-20b", "llama-3.1-8b"]

        def rank(model_id: str) -> int:
            for n, key in enumerate(prefer):
                if key in model_id.lower():
                    return n
            return len(prefer)
        return sorted(ids, key=rank)

    def _post(self, payload: dict) -> str:
        req = urllib.request.Request(
            GROQ_URL, data=json.dumps(payload).encode("utf-8"), method="POST",
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
                     "User-Agent": "NEXUS-Calculator/1.0"})          # the default urllib agent is blocked
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            return body["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = json.loads(exc.read().decode("utf-8")).get("error", {}).get("message", "")
            except Exception:
                pass
            if exc.code in (401, 403):
                raise AIError("The AI service rejected the API key. Click 'API key' and paste a valid "
                              "Groq key (console.groq.com).", auth=True)
            if exc.code == 429:
                raise AIError("The free AI limit was reached for now. Wait a minute and try again.")
            if exc.code in (400, 404):
                low = (detail or "").lower()
                raise AIError(f"The AI model is not available ({detail or exc.code}).",
                              model_problem=("model" in low and "response_format" not in low and "json" not in low))
            raise AIError(f"The AI service had a problem (error {exc.code}). Try again shortly.")
        except (urllib.error.URLError, TimeoutError, OSError):
            raise AIError("Could not reach the AI service.", network=True)
        except (KeyError, IndexError, ValueError):
            raise AIError("The AI service sent a reply I could not read.")

    @staticmethod
    def _parse(raw: str) -> Dict[str, str]:
        raw = raw.strip()
        raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
        try:
            data = json.loads(raw)
        except ValueError:
            m = re.search(r"\{.*\}", raw, re.S)
            try:
                data = json.loads(m.group(0)) if m else None
            except ValueError:
                data = None
        if not isinstance(data, dict):                 # not JSON at all: treat the text as the reply
            return {"reply": raw[:800], "expression": ""}
        return {"reply": str(data.get("reply", "")).strip(), "expression": str(data.get("expression", "")).strip()}

    def _finish(self, data: Dict[str, str]) -> AIReply:
        reply, expr = data["reply"], data["expression"]
        if not expr:
            return AIReply(reply or "I'm not sure how to answer that.")
        clean = expr.replace(",", "").replace("×", "*").replace("÷", "/")
        try:
            res = self.engine.evaluate(clean, remember=False)
        except CalcError as err:
            return AIReply((reply + "\n" if reply else "") +
                           f"I wrote the calculation '{expr}' but the calculator could not run it: {err.message}",
                           expression=expr, ok=False)
        return AIReply(reply or "Here is the calculation.", expression=expr, result=res.pretty)

    # ---- offline ---------------------------------------------------------
    def _offline(self, text: str, note: str) -> AIReply:
        from services.voice import normalize_spoken
        res = self.nl.interpret(normalize_spoken(text))
        if res.ok:
            return AIReply(f"{res.title}\n" + "\n".join(res.details[:3]), expression=res.expression,
                           result=res.answer, source="offline")
        return AIReply(f"{res.answer}\n\n({note})", source="offline", ok=False)
