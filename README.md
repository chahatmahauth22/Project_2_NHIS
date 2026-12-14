# NEXUS - Advanced Smart Calculator

A desktop calculator built with **Python + CustomTkinter** (Windows 11 first; also runs on Linux/macOS).
Light and dark themes, a calculator-style PIN lock screen, 17 tools in one window, and an optional AI assistant.

| Dark | Light |
|------|-------|
| ![Lock screen, dark](docs/lock_dark.png) | ![Lock screen, light](docs/lock_light.png) |

## Features
- **Calculator:** safe built-in expression parser (no `eval()`), history tape, live preview, scientific keys.
- **Tools:** Programmer, Finance (EMI / SIP), Units, Currency, Graphing, Equation Solver, Variables, Matrix, Stats, Digital, Dates, Health, Timer (Pomodoro, alarms), Formulas.
- **Export:** history and results to PDF (with chart) and Excel (with chart).
- **Themes:** light/dark, 8 colour presets, compact phone-style layout.
- **PIN lock** (Ctrl+L): salted PBKDF2 hash, keypad or keyboard input. It is a privacy screen, not strong security.
- **AI assistant (optional):** chat, photo questions and web search via Groq. Needs a free API key.
- **Voice (optional):** speak calculations, hear answers.

## Run
```
pip install -r requirements.txt
python main.py
```
Python 3.10+ recommended. On Linux you may also need `sudo apt install python3-tk`.

### Optional extras
```
pip install -r requirements-voice.txt     # voice input / spoken answers
```
For the AI tab, get a free key at console.groq.com and either click **API key** inside the app,
or copy `.env.example` to `.env` and paste the key there.

## Test
```
python -m unittest discover -s tests -t .
```
GUI tests are skipped automatically when no display is available.

## Shortcuts
Ctrl+1...0 switch mode · Ctrl+D theme · Ctrl+P side panel · Ctrl+Shift+S scientific keys · Ctrl+L lock · F11 full screen

## Where data is stored
Windows: `%APPDATA%\NEXUS` (settings.json, history database, rates_cache.json). Other systems: `~/.nexus`.
Nothing is stored inside the project folder.

## Privacy
The AI chat, photo questions, web search, currency rates and voice recognition send your input to outside
services (Groq, DuckDuckGo/Wikipedia, a currency API, Google speech). Everything else works offline.
Your Groq key is saved in plain text in `settings.json` on your own PC.

## License
MIT - see `LICENSE`.
