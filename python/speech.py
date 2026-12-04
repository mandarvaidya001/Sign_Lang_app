import sys
import threading

def speak_text(text: str) -> bool:
    """
    Speaks the given text out loud using the system TTS engine.
    Thread-safe and offline-first. Uses Windows SAPI5 via pywin32
    with a pyttsx3 fallback.
    """
    if not text or not str(text).strip():
        return False

    clean_text = str(text).strip()

    # Approach 1: Native Windows SAPI.SpVoice via win32com (Direct, fast, thread-safe)
    try:
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        try:
            speaker = win32com.client.Dispatch("SAPI.SpVoice")
            speaker.Speak(clean_text)
            return True
        finally:
            pythoncom.CoUninitialize()
    except Exception as sapi_err:
        print(f"[TTS Warning] SAPI direct call failed: {sapi_err}, trying pyttsx3 fallback...")

    # Approach 2: pyttsx3 fallback
    try:
        import pyttsx3
        engine = pyttsx3.init()
        engine.say(clean_text)
        engine.runAndWait()
        return True
    except Exception as pyttsx3_err:
        print(f"[TTS Error] All TTS engines failed for '{clean_text}': {pyttsx3_err}")
        return False


def get_speech_engine_info():
    """
    Returns diagnostic information about available TTS voices.
    """
    info = {"engine": "none", "voices": []}
    try:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        try:
            speaker = win32com.client.Dispatch("SAPI.SpVoice")
            voices = speaker.GetVoices()
            info["engine"] = "SAPI5 (win32com)"
            for i in range(voices.Count):
                info["voices"].append(voices.Item(i).GetDescription())
        finally:
            pythoncom.CoUninitialize()
    except Exception:
        try:
            import pyttsx3
            engine = pyttsx3.init()
            info["engine"] = "pyttsx3"
            for v in engine.getProperty("voices"):
                info["voices"].append(v.name)
        except Exception as e:
            info["error"] = str(e)

    return info


if __name__ == "__main__":
    print("Testing speech.py directly...")
    print("Engine info:", get_speech_engine_info())
    test_phrase = sys.argv[1] if len(sys.argv) > 1 else "Text to speech is working correctly."
    print(f"Speaking: '{test_phrase}'")
    success = speak_text(test_phrase)
    print("Speech success:", success)

