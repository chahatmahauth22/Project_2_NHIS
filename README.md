# NEXUS - Advanced Smart Calculator

Python + CustomTkinter only. Built for Windows 11 (also runs on Linux/macOS).

## Run
    pip install -r requirements.txt
    python main.py

## Test
    python -m unittest discover -s tests -t .

## Modes (Ctrl+1 ... Ctrl+0)
Calc, Prog, Finance, Units, Currency, Graph, Solve, Vars, AI, Settings

## Shortcuts
Ctrl+D theme · Ctrl+P side panel (preview / tape / history) · Ctrl+Shift+S scientific keys · F11 full screen

## Where data is kept
Windows: %APPDATA%\NEXUS  (settings.json, history database, rates_cache.json)

## Voice and AI (added)
    pip install -r requirements.txt
* Calc > **Voice**: say e.g. "twelve plus five times three" (needs microphone + internet).
* **AI** tab: chat by typing or speaking. Free key from console.groq.com -> click "API key",
  or put `GROQ_API_KEY=...` in a `.env` file next to main.py. Works offline in basic mode without a key.

## Version 4 - what's new
* New tabs: **Matrix, Stats, Digital, Dates, Health, Timer, Formulas** (17 tabs; they wrap into two rows).
* **AI**: open chatbot, Photo (send a picture of a question), live web search (Auto/Always/Never), saved chats, typing effect.
* **Timer**: Pomodoro, quick countdown, alarms (popup + beep + optional voice). They run while you use other tabs.
* **Export**: History and every table/result exports to PDF (with chart) and Excel (with chart).
* **Settings**: 8 colour themes, Compact (phone-style) layout, PIN lock (Ctrl+L), offline voice (optional `pip install vosk`).
* EMI schedule and SIP are in the **Finance** tab (Export gives a chart of the schedule).
