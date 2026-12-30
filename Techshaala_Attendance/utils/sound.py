import threading
import winsound


def play_success_sound() -> None:
    def _beep():
        try:
            winsound.Beep(1000, 180)
            winsound.Beep(1400, 220)
        except Exception:
            pass
    threading.Thread(target=_beep, daemon=True).start()


def speak_offline(text: str) -> None:
    def _speak():
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.setProperty("rate", 165)
            engine.say(text)
            engine.runAndWait()
        except Exception:
            pass
    threading.Thread(target=_speak, daemon=True).start()
