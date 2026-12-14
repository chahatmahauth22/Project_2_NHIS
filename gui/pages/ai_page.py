"""
gui/pages/ai_page.py - AI assistant: a real chatbot with voice, photos and web search.

* Ask anything by typing, speaking (Voice) or sending a photo of a question (Photo).
* Calculations are computed by NEXUS's own engine (exact); explanations come from the AI model.
* Questions that need fresh facts (news, prices, "current ...") are answered with live web search.
* The conversation is saved between sessions.  Works offline in a basic, rule-based mode.
"""
from __future__ import annotations

import os
from tkinter import filedialog, simpledialog

import customtkinter as ctk

from gui.async_helper import run_async
from gui.buttons import Button3D
from gui.pages.tools_pages import BasePage, title_block
from gui.widgets import Entry, Frame, Label, Segmented, Switch, TextBox, toast
from services import chat_store, voice
from services.ai_assistant import AIAssistant, resolve_key

EXAMPLES = ["Explain recursion with an example", "What is 18% GST on 5000?",
            "Tips to score well in NIMCET maths", "Latest news about NIT MCA admissions"]
WELCOME = ("Hi! I'm NEXUS AI. Ask me anything: maths, coding, exam tips, general questions. Type, press Voice to speak, "
           "or press Photo to send a picture of a question.")


class AIPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        t = self.theme
        d = app.settings.data
        self.ai = AIAssistant(app.engine, resolve_key(d["groq_key"]), d["ai_model"])
        self._busy = False
        self._listening = False
        self._lines = []

        title_block(self, t, "AI Assistant", "A real chatbot: ask anything, speak, send a photo of a question, or ask "
                                             "for live news. Numbers are always computed exactly by NEXUS.")
        card = Frame(self, t, "panel", 16, border=True)
        card.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        self.rowconfigure(1, weight=1)
        card.columnconfigure(0, weight=1)
        card.rowconfigure(1, weight=1)

        self.status = Label(card, t, "", 12, "normal", "text_muted")
        self.status.grid(row=0, column=0, sticky="w", padx=18, pady=(12, 0))

        self.chat = TextBox(card, t, height=260, mono=False, size=14)
        self.chat.grid(row=1, column=0, sticky="nsew", padx=14, pady=8)
        tb = self.chat._textbox
        tb.tag_config("you", foreground=t.palette["accent"], spacing1=10)
        tb.tag_config("bot", foreground=t.palette["text"], lmargin1=10, lmargin2=10)
        tb.tag_config("res", foreground=t.palette["success"], lmargin1=10, lmargin2=10)
        tb.tag_config("err", foreground=t.palette["error"], lmargin1=10, lmargin2=10)
        tb.tag_config("note", foreground=t.palette["text_muted"], lmargin1=10, lmargin2=10)

        lines, hist = chat_store.load()
        if lines:
            for ln in lines:
                self._say(ln["tag"], ln["text"])
            self.ai.history = hist
        else:
            self._say("note", WELCOME)

        chips = ctk.CTkFrame(card, fg_color="transparent")
        chips.grid(row=2, column=0, sticky="ew", padx=14)
        for i, ex in enumerate(EXAMPLES):
            chips.columnconfigure(i, weight=1, uniform="ex")
            Button3D(chips, t, ex if len(ex) < 30 else ex[:28] + "...", lambda e=ex: self.send(e),
                     category="function", font_size=10, height=36, radius=9
                     ).grid(row=0, column=i, sticky="ew", padx=2)

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.grid(row=3, column=0, sticky="ew", padx=14, pady=(8, 4))
        row.columnconfigure(0, weight=1)
        self.entry = Entry(row, t, placeholder="Ask anything and press Enter...")
        self.entry.configure(height=42)
        self.entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.entry.bind("<Return>", lambda e: self.send())
        self.photo_btn = Button3D(row, t, "Photo", self.send_photo, category="function", font_size=13,
                                  font_weight="bold", width=80, height=46, radius=12)
        self.photo_btn.grid(row=0, column=1, padx=(0, 8))
        self.voice_btn = Button3D(row, t, "Voice", self.voice_input, category="function", font_size=13,
                                  font_weight="bold", width=90, height=46, radius=12)
        self.voice_btn.grid(row=0, column=2, padx=(0, 8))
        Button3D(row, t, "Send", self.send, category="equals", font_size=14, font_weight="bold",
                 width=100, height=46, radius=12).grid(row=0, column=3)

        opts = ctk.CTkFrame(card, fg_color="transparent")
        opts.grid(row=4, column=0, sticky="ew", padx=14, pady=(2, 12))
        self.speak_sw = Switch(opts, t, "Speak answers", self._speak_changed)
        if d["speak_answers"]:
            self.speak_sw.select()
        self.speak_sw.grid(row=0, column=0, padx=(4, 14))
        Label(opts, t, "Web search", 12, "normal", "text_muted").grid(row=0, column=1, padx=(0, 6))
        self.web_seg = Segmented(opts, t, ["Auto", "Always", "Never"], command=self._web_changed)
        self.web_seg.set(d["web_search"])
        self.web_seg.grid(row=0, column=2, padx=(0, 14))
        for col, (txt, cmd, w) in enumerate((("API key", self.set_key, 84), ("Mic", self.next_mic, 60),
                                             ("New chat", self.new_chat, 90)), start=3):
            Button3D(opts, t, txt, cmd, category="utility", font_size=11, font_weight="bold",
                     width=w, height=36, radius=9).grid(row=0, column=col, padx=3)
        self._refresh_status()

    # ------------------------------------------------------------------ helpers
    def on_show(self) -> None:
        self._refresh_status()
        self.entry.focus_set()

    def _say(self, tag: str, text: str, record: bool = True) -> None:
        if record:
            self._lines.append({"tag": tag, "text": text})
        self.chat.configure(state="normal")
        self.chat.insert("end", text + "\n", tag)
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _type(self, tag: str, text: str, done, i: int = 0) -> None:
        """Show an answer a few characters at a time, like a chatbot typing."""
        if len(text) > 1800:
            self.chat.configure(state="normal")
            self.chat.insert("end", text + "\n", tag)
            self.chat.configure(state="disabled")
            self.chat.see("end")
            return done()
        step = max(4, len(text) // 90)
        self.chat.configure(state="normal")
        self.chat.insert("end", text[i:i + step], tag)
        self.chat.see("end")
        if i + step < len(text):
            self.chat.configure(state="disabled")
            self.after(14, lambda: self._type(tag, text, done, i + step))
        else:
            self.chat.insert("end", "\n", tag)
            self.chat.configure(state="disabled")
            done()

    def _save_chat(self) -> None:
        chat_store.save(self._lines, self.ai.history)

    def _refresh_status(self) -> None:
        p = self.theme.palette
        if self.ai.online_ready:
            self.status.configure(text=f"AI online  -  model: {self.ai.model}", text_color=p["success"])
        else:
            self.status.configure(text="Offline mode (basic maths phrases only). Click 'API key' to unlock the full AI.",
                                  text_color=p["text_muted"])

    def _speak_changed(self) -> None:
        self.app.settings.data["speak_answers"] = bool(self.speak_sw.get())
        self.app.settings.save()

    def _web_changed(self, v: str) -> None:
        self.app.settings.data["web_search"] = v
        self.app.settings.save()

    def set_key(self) -> None:
        key = simpledialog.askstring(
            "Groq API key", "Paste your free Groq API key (from console.groq.com).\n"
                            "Leave empty to remove it.", parent=self.winfo_toplevel(), show="*")
        if key is None:
            return
        key = key.strip()
        self.app.settings.data["groq_key"] = key
        self.app.settings.save()
        self.ai.key = resolve_key(key)
        self._refresh_status()
        toast(self, self.theme, "API key saved" if key else "API key removed")

    def next_mic(self) -> None:
        """Cycle through the available microphones (default -> mic 1 -> mic 2 ... -> default)."""
        devices = voice.input_devices()
        if not devices:
            self._say("err", "No microphone list available. Install sounddevice and plug in a microphone.")
            return
        ids = [-1] + [i for i, _ in devices]
        cur = self.app.settings.data["mic_device"]
        nxt = ids[(ids.index(cur) + 1) % len(ids)] if cur in ids else -1
        self.app.settings.data["mic_device"] = nxt
        self.app.settings.save()
        self._say("note", "Microphone: " + ("system default (" + voice.device_name(-1) + ")" if nxt == -1
                                            else voice.device_name(nxt)) + "  - press Voice and speak to test it.")

    def new_chat(self) -> None:
        self.ai.clear()
        self._lines = []
        chat_store.clear()
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")
        self._say("note", "New chat started. " + WELCOME)

    # ------------------------------------------------------------------ asking
    def _use_web(self):
        return {"Auto": None, "Always": True, "Never": False}[self.app.settings.data["web_search"]]

    def send(self, text: str = None, spoken: bool = False) -> None:
        text = (text if text is not None else self.entry.get()).strip()
        if not text or self._busy:
            return
        self.entry.delete(0, "end")
        self._say("you", "You: " + text)
        self._busy = True
        use_web = self._use_web()
        self.status.configure(text="Thinking...", text_color=self.theme.palette["accent"])
        run_async(self, lambda: self.ai.ask(text, use_web), lambda r, e: self._answered(text, r, e))

    def send_photo(self) -> None:
        if self._busy:
            return
        if not self.ai.online_ready:
            self._say("err", "Photo questions need the online AI. Click 'API key' first.")
            return
        path = filedialog.askopenfilename(
            parent=self.winfo_toplevel(), title="Choose a photo of the question",
            filetypes=[("Pictures", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All files", "*.*")])
        if not path:
            return
        note = self.entry.get().strip()
        self.entry.delete(0, "end")
        self._say("you", f"You: [photo: {os.path.basename(path)}] {note}".rstrip())
        self._busy = True
        self.status.configure(text="Reading the picture...", text_color=self.theme.palette["accent"])
        run_async(self, lambda: self.ai.ask_image(path, note), lambda r, e: self._answered(note or "photo", r, e))

    def _answered(self, question, reply, err) -> None:
        self._refresh_status()
        if err is not None or reply is None:
            self._busy = False
            self._say("err", "Something went wrong: %s" % (err,))
            return
        if self.ai.model != self.app.settings.data["ai_model"] and reply.ok and reply.source == "ai":
            self.app.settings.data["ai_model"] = self.ai.model          # remember the model that worked
            self.app.settings.save()
        tag = "bot" if reply.ok else "err"
        text = "NEXUS: " + reply.text
        self._lines.append({"tag": tag, "text": text})
        if self.app.settings.data["speak_answers"]:
            self._speak(reply.spoken())

        def finish():
            if reply.result:
                shown = (reply.expression + " = " if reply.expression else "") + reply.result
                self._say("res", "      " + shown)
                self.app.history.add(reply.expression or question, reply.result, "AI assistant")
            if reply.sources:
                self._say("note", "Sources: " + "  |  ".join(reply.sources))
            self._busy = False
            self._save_chat()
        self._type(tag, text, finish)

    # ------------------------------------------------------------------ voice
    def _speak(self, text: str) -> None:
        ok, why = voice.output_available()
        if not ok:
            if not getattr(self, "_warned_tts", False):
                self._warned_tts = True
                self._say("note", why)
            return
        run_async(self, lambda: voice.speak(text), lambda r, e: self._say("err", str(e)) if e else None)

    def voice_input(self) -> None:
        if self._listening or self._busy:
            return
        d = self.app.settings.data
        ok, why = voice.input_available()
        if not ok and not (d["offline_voice"] and voice.offline_status()[0] and "sounddevice" not in why):
            self._say("err", why)
            return
        self._listening = True
        self.voice_btn.set_text("Listening...")
        self.voice_btn.set_category("danger")
        self.status.configure(text="Listening - speak now...", text_color=self.theme.palette["accent"])
        lang, mic, off = d["voice_lang"], d["mic_device"], d["offline_voice"]
        run_async(self, lambda: voice.listen(lang, device=mic, offline=off), self._heard)

    def _heard(self, text, err) -> None:
        self._listening = False
        self.voice_btn.set_text("Voice")
        self.voice_btn.set_category("function")
        self._refresh_status()
        if err is not None:
            self._say("err", str(err))
            return
        self.send(text, spoken=True)
