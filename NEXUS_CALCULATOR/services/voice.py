"""
services/voice.py - voice input (speech to text) and voice output (text to speech)

Speech to text : records from the default microphone with `sounddevice`, then sends the
                 clip to Google's free web recogniser through the `SpeechRecognition`
                 package.  This needs an internet connection and NO PyAudio.
Text to speech : `pyttsx3` (uses the Windows built-in voices, works offline).

Nothing here touches the GUI.  Every function either returns a result or raises
VoiceError with a message that is safe to show to the user.

    pip install SpeechRecognition sounddevice pyttsx3
"""
from __future__ import annotations

import logging
import re
import threading
from typing import Iterable, Iterator, List, Optional, Tuple

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000
CHUNK = 1600                    # 0.1 s per chunk


class VoiceError(Exception):
    """A problem with the microphone, the speech service or the speaker."""


# --------------------------------------------------------------------------- availability
def input_available() -> Tuple[bool, str]:
    try:
        import sounddevice  # noqa: F401
        import speech_recognition  # noqa: F401
    except (ImportError, OSError):          # OSError: the audio library (PortAudio) is missing
        return False, ("Voice input needs two packages. In the terminal run:\n"
                       "pip install SpeechRecognition sounddevice")
    return True, ""


def output_available() -> Tuple[bool, str]:
    try:
        import pyttsx3  # noqa: F401
    except (ImportError, OSError):
        return False, "Spoken answers need:  pip install pyttsx3"
    return True, ""


# --------------------------------------------------------------------------- recording
def collect_until_silence(chunks: Iterable, rate: int = SAMPLE_RATE, chunk: int = CHUNK,
                          max_seconds: float = 12.0, wait_seconds: float = 7.0,
                          silence_seconds: float = 1.4) -> Optional[bytes]:
    """Consume int16 mono chunks (numpy arrays) and return the raw audio of ONE spoken phrase.

    * the first 0.3 s is thrown away (it contains the mouse-click sound of the Voice button),
    * the next 0.3 s measures the background noise,
    * speech starts only after 2 loud chunks in a row, so a single click or cough is ignored,
    * it ends after `silence_seconds` of quiet (or `max_seconds` in total),
    * returns None when nobody spoke within `wait_seconds`.
    """
    import numpy as np

    per = chunk / rate
    noise: List[float] = []
    pending: List = []              # loud chunks seen before speech is confirmed
    voiced: List = []
    history: List = []              # a little audio from just before the speech, so the first word is kept
    started = False
    quiet = 0.0
    elapsed = 0.0
    threshold = 300.0
    n = 0
    for data in chunks:
        arr = np.asarray(data, dtype=np.int16).reshape(-1)
        level = float(np.sqrt(np.mean(arr.astype(np.float64) ** 2))) if arr.size else 0.0
        elapsed += per
        n += 1
        if n <= 3:                                          # click sound of the button: ignore
            continue
        if len(noise) < 3:                                  # measure background noise
            noise.append(level)
            if len(noise) == 3:
                threshold = max(300.0, 2.6 * (sum(noise) / 3))
            continue
        if not started:
            history.append(arr)
            history = history[-4:]
            if level > threshold:
                pending.append(arr)
                if len(pending) >= 2:
                    started = True
                    voiced = list(history)
                    quiet = 0.0
            else:
                pending.clear()
                if elapsed > wait_seconds:
                    return None
            continue
        voiced.append(arr)
        quiet = 0.0 if level > threshold * 0.7 else quiet + per
        if quiet >= silence_seconds or elapsed >= max_seconds:
            break
    if not started or not voiced:
        return None
    return np.concatenate(voiced).astype(np.int16).tobytes()


def _boost(audio: bytes) -> bytes:
    """Raise a quiet recording to a healthy volume (laptop microphones are often very quiet)."""
    import numpy as np

    a = np.frombuffer(audio, dtype=np.int16).astype(np.float64)
    peak = float(np.max(np.abs(a))) if a.size else 0.0
    if peak < 1:
        return audio
    gain = min(20000.0 / peak, 12.0)
    return np.clip(a * gain, -32768, 32767).astype(np.int16).tobytes()


def _save_debug_wav(audio: bytes) -> None:
    """Keep the last recording at ~/.nexus/last_voice.wav so you can play it and hear what was captured."""
    import wave
    from pathlib import Path

    try:
        folder = Path.home() / ".nexus"
        folder.mkdir(exist_ok=True)
        with wave.open(str(folder / "last_voice.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SAMPLE_RATE)
            w.writeframes(audio)
    except Exception:
        pass


def input_devices() -> List[Tuple[int, str]]:
    """[(index, name)] of microphones, one per name (Windows lists each device several times)."""
    try:
        import sounddevice as sd
        seen, out = set(), []
        for i, d in enumerate(sd.query_devices()):
            name = str(d.get("name", "")).strip()
            if d.get("max_input_channels", 0) > 0 and name not in seen:
                seen.add(name)
                out.append((i, name))
        return out
    except Exception:
        return []


def device_name(device: Optional[int]) -> str:
    try:
        import sounddevice as sd
        return str(sd.query_devices(device if device is not None and device >= 0 else None, "input")["name"])
    except Exception:
        return "default microphone"


def _mic_chunks(stop: threading.Event, device: Optional[int] = None) -> Iterator:
    import sounddevice as sd

    try:
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16", blocksize=CHUNK,
                            device=(device if device is not None and device >= 0 else None)) as stream:
            while not stop.is_set():
                data, _overflow = stream.read(CHUNK)
                yield data[:, 0]
    except Exception as exc:                                # no microphone, permission denied ...
        raise VoiceError("I could not open the microphone. Check that one is connected and that "
                         "Windows > Settings > Privacy > Microphone allows desktop apps.\n"
                         f"({exc})") from exc


VOSK_NAME = "vosk-model-small-en-us-0.15"
VOSK_URL = f"https://alphacephei.com/vosk/models/{VOSK_NAME}.zip"
_vosk_model = None


def _vosk_dir():
    from pathlib import Path
    return Path.home() / ".nexus" / VOSK_NAME


def offline_status() -> Tuple[bool, str]:
    """(ready, message) for offline speech recognition."""
    try:
        import vosk  # noqa: F401
    except (ImportError, OSError):
        return False, "Offline voice needs:  pip install vosk"
    if not _vosk_dir().exists():
        return False, "The offline voice model (about 40 MB) is not downloaded yet."
    return True, ""


def download_offline_model() -> str:
    """Download and unpack the small English model into ~/.nexus (needs internet once)."""
    import io
    import urllib.request
    import zipfile

    try:
        with urllib.request.urlopen(VOSK_URL, timeout=60) as r:
            data = r.read()
        _vosk_dir().parent.mkdir(exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            z.extractall(_vosk_dir().parent)
    except Exception as exc:
        raise VoiceError(f"Could not download the offline voice model ({exc}).")
    return "Offline voice model installed."


def _recognize_offline(audio: bytes) -> str:
    global _vosk_model
    import json as _json

    ok, why = offline_status()
    if not ok:
        raise VoiceError(why)
    import vosk
    vosk.SetLogLevel(-1)
    if _vosk_model is None:
        _vosk_model = vosk.Model(str(_vosk_dir()))
    rec = vosk.KaldiRecognizer(_vosk_model, SAMPLE_RATE)
    rec.AcceptWaveform(audio)
    return _json.loads(rec.FinalResult()).get("text", "").strip()


def listen(language: str = "en-IN", stop: Optional[threading.Event] = None, device: Optional[int] = None,
           offline: bool = False) -> str:
    """Block until the person has said something, and return the recognised text."""
    ok, why = input_available()
    if not ok:
        raise VoiceError(why)
    import numpy as np
    import speech_recognition as sr

    stop = stop or threading.Event()
    audio = collect_until_silence(_mic_chunks(stop, device))
    mic = device_name(device)
    if audio is None:
        raise VoiceError(f"I didn't hear anything from '{mic}'. Speak after the button says Listening, "
                         "or press the Mic button to choose a different microphone.")
    arr = np.frombuffer(audio, dtype=np.int16).astype(np.float64)
    info = f"mic: {mic}, {len(arr) / SAMPLE_RATE:.1f}s, loudness {int(np.sqrt(np.mean(arr ** 2)))}"
    audio = _boost(audio)
    _save_debug_wav(audio)
    if offline:                                              # the person chose offline recognition
        text = _recognize_offline(audio)
        if text:
            return text
        raise VoiceError(f"I heard sound but no clear words (offline). [{info}]")
    rec = sr.Recognizer()
    data = sr.AudioData(audio, SAMPLE_RATE, 2)
    langs = [language] + [l for l in ("en-US",) if l != language]
    for lang in langs:
        try:
            return rec.recognize_google(data, language=lang).strip()
        except sr.UnknownValueError:
            continue
        except sr.RequestError as exc:
            if offline_status()[0]:                          # no internet: use the offline model instead
                text = _recognize_offline(audio)
                if text:
                    return text
            raise VoiceError("The speech service could not be reached. Turn on 'Offline voice' in Settings "
                             f"to talk without internet. ({exc})")
        except Exception as exc:
            raise VoiceError(f"Speech recognition failed ({exc}).") from exc
    raise VoiceError("I heard sound but no clear words. Try the Mic button to pick another microphone, "
                     f"and speak close to it.  [{info}]")


# --------------------------------------------------------------------------- speaking
_speak_lock = threading.Lock()


def speak(text: str) -> None:
    """Say `text` aloud (blocking).  Run it in a thread from the GUI."""
    ok, why = output_available()
    if not ok:
        raise VoiceError(why)
    import pyttsx3

    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return
    with _speak_lock:                                       # one voice at a time
        try:
            engine = pyttsx3.init()                         # new engine per call: reliable in threads
            engine.setProperty("rate", 175)
            engine.say(text[:600])
            engine.runAndWait()
            engine.stop()
        except Exception as exc:
            raise VoiceError(f"I could not speak the answer ({exc}).") from exc


def spoken_form(text: str) -> str:
    """Make a result easier to read aloud ('1,234.5' -> '1234.5', '−' -> 'minus', '^' -> 'to the power')."""
    t = text.replace("\u2212", " minus ").replace("×", " times ").replace("÷", " divided by ")
    t = t.replace("^", " to the power of ").replace("√", " square root of ").replace("π", " pi ")
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    t = re.sub(r"\bE\+?(-?\d+)", r" times ten to the power \1", t)
    return re.sub(r"\s+", " ", t).strip()


# --------------------------------------------------------------------------- spoken maths -> text
_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * (i + 2) for i, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split())}
_SCALES = {"hundred": 100, "thousand": 1000, "lakh": 100000, "lakhs": 100000,
           "million": 1000000, "crore": 10000000, "crores": 10000000, "billion": 1000000000}
_NUMWORD = set(_UNITS) | set(_TENS) | set(_SCALES) | {"and"}


def _words_to_int(words: List[str]) -> Optional[int]:
    total, current, seen = 0, 0, False
    for w in words:
        if w == "and":
            continue
        seen = True
        if w in _UNITS:
            current += _UNITS[w]
        elif w in _TENS:
            current += _TENS[w]
        elif w == "hundred":
            current = max(current, 1) * 100
        elif w in _SCALES:
            total += max(current, 1) * _SCALES[w]
            current = 0
        else:
            return None
    return total + current if seen else None


def numbers_from_words(text: str) -> str:
    """'twelve plus twenty five point five' -> '12 plus 25.5'  (digits are left alone)."""
    tokens = re.findall(r"[A-Za-z]+|\d+(?:\.\d+)?|[^\sA-Za-z\d]", text)
    out: List[str] = []
    i = 0
    while i < len(tokens):
        if tokens[i].lower() in _NUMWORD and tokens[i].lower() != "and":
            j = i
            while j < len(tokens) and tokens[j].lower() in _NUMWORD:
                j += 1
            while j > i and tokens[j - 1].lower() == "and":   # a trailing "and" is not part of the number
                j -= 1
            value = _words_to_int([t.lower() for t in tokens[i:j]])
            if value is None:
                out.append(tokens[i])
                i += 1
                continue
            text_val = str(value)
            if j < len(tokens) and tokens[j].lower() == "point":     # decimals: "five point two five"
                k, digits = j + 1, ""
                while k < len(tokens) and tokens[k].lower() in _UNITS and _UNITS[tokens[k].lower()] < 10:
                    digits += str(_UNITS[tokens[k].lower()])
                    k += 1
                if digits:
                    text_val += "." + digits
                    j = k
            out.append(text_val)
            i = j
        else:
            out.append(tokens[i])
            i += 1
    return " ".join(out)


def normalize_spoken(text: str) -> str:
    """Turn what the recogniser heard into something the calculator's interpreter understands."""
    t = text.lower().strip()
    t = numbers_from_words(t)
    t = re.sub(r"(\d)\s+into\s+(\d)", r"\1 * \2", t)               # Indian English: "5 into 3"
    t = re.sub(r"\b(?:equals?|is equal to)\b\s*\??$", "", t)
    t = t.replace("multiply by", "multiplied by")
    t = re.sub(r"(\d)\s*(?:x|X)\s*(\d)", r"\1 * \2", t)
    t = re.sub(r"\bsquare root of\s+(\d+(?:\.\d+)?)", r"sqrt(\1)", t)
    t = re.sub(r"\bpercent of\b", "% of", t)
    return re.sub(r"\s+", " ", t).strip()
