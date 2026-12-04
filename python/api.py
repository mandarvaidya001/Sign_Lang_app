import cv2
import numpy as np
import threading
from flask import Flask, request, jsonify
from flask_cors import CORS

# Import your existing ML functions
from predict import extract_landmarks, predict
from word_recognition import process_word_frame, predict_current_word, reset_word_buffer
from speech import speak_text
from text_to_sign_service import translate_text_to_signs, get_avatar_animation, list_supported_signs


app = Flask(__name__)
CORS(app)
# =====================================
# Recognition State
# =====================================
generated_text = ""
speech_status = "idle"

# Latest letter predicted by /predict
current_prediction = None

# Cursor position inside generated_text
cursor_pos = 0

state_lock = threading.Lock()


def _async_speak(text):
    global speech_status

    try:
        speech_status = "speaking"
        print(f"[TTS] Speaking aloud: '{text}'")
        speak_text(text)
        print(f"[TTS] Finished speaking: '{text}'")
    except Exception as e:
        print(f"[TTS Error] Speech playback failed for '{text}': {e}")
    finally:
        speech_status = "idle"


@app.route("/health", methods=["GET"])
@app.route("/status", methods=["GET"])
def health():
    return jsonify({
        "status": "ok",
        "message": "HandTalk AI backend is running",
        "online": True,
        "cameraReady": True,
        "modelReady": True,
        "speechStatus": speech_status
    })


@app.route("/predict", methods=["POST"])
def prediction():

    try:
        # Check whether an image was received
        if "image" not in request.files:
            return jsonify({
                "error": "No image received"
            }), 400

        image_file = request.files["image"]

        # Read image bytes
        image_bytes = image_file.read()

        # Convert bytes to NumPy array
        image_array = np.frombuffer(image_bytes, np.uint8)

        # Decode image
        frame = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

        if frame is None:
            return jsonify({
                "error": "Unable to decode image"
            }), 400

        # Extract hand landmarks using your existing function
        features, processed_frame, hand_count = extract_landmarks(frame)

        # No hand detected
        if features is None:
            return jsonify({
                "success": True,
                "letter": None,
                "confidence": 0,
                "hand_count": 0,
                "message": "No hand detected"
            })

        # Use your existing ML prediction function
        letter, confidence = predict(features)

        # Remember the latest predicted letter
        global current_prediction
        current_prediction = str(letter)

        return jsonify({
               "success": True,
               "letter": str(letter),
               "confidence": float(confidence),
               "hand_count": int(hand_count)
            })

    except Exception as e:

        print("Prediction Error:", e)

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500
# =====================================
# Generated Text
# =====================================

# =====================================
# Word Recognition Endpoint (Component 2)
# =====================================

@app.route("/predict_word", methods=["POST"])
def predict_word_endpoint():
    try:
        if "image" not in request.files:
            return jsonify({
                "error": "No image received",
                "success": False
            }), 400

        image_file = request.files["image"]
        image_bytes = image_file.read()
        image_array = np.frombuffer(image_bytes, np.uint8)
        frame = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

        if frame is None:
            return jsonify({
                "error": "Unable to decode image",
                "success": False
            }), 400

        features, has_hands, frame_count = process_word_frame(frame)
        word, confidence, buffer_size, msg = predict_current_word()

        global current_prediction
        if word and confidence >= 40.0:
            current_prediction = str(word)

        return jsonify({
            "success": True,
            "word": word,
            "confidence": round(confidence, 2) if confidence else 0.0,
            "frame_count": buffer_size,
            "target_frames": 30,
            "has_hands": has_hands,
            "message": msg
        })

    except Exception as e:
        print("Word Prediction Error:", e)
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/text", methods=["GET"])
def get_text():
    return jsonify({
        "text": generated_text
    })


# =====================================
# Text-to-Sign & Avatar Endpoints (Component 3)
# =====================================

@app.route("/text_to_sign", methods=["POST"])
def text_to_sign_endpoint():
    try:
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            return jsonify({"success": False, "error": "Expected a JSON object"}), 400
        text = data.get("text", "")
        if not isinstance(text, str) or not text.strip():
            return jsonify({
                "success": False,
                "error": "Missing or empty 'text' field",
                "error_code": "empty_input"
            }), 400
        result = translate_text_to_signs(text)
        return jsonify(result), 200 if result.get("success") else 400
    except Exception as e:
        print("Text to sign error:", e)
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/avatar_sign", methods=["GET", "POST"])
def avatar_sign_endpoint():
    try:
        if request.method == "POST":
            data = request.get_json(silent=True) or {}
            if not isinstance(data, dict):
                return jsonify({"success": False, "error": "Expected a JSON object"}), 400
            sign_name = data.get("sign", "")
            preview = data.get("preview", False)
            animation = data.get("animation", False)
        else:
            sign_name = request.args.get("sign", "")
            preview = request.args.get("preview", "false").lower() in ("true", "1")
            animation = request.args.get("animation", "false")

        if not isinstance(sign_name, str) or not sign_name.strip() or len(sign_name) > 128:
            return jsonify({
                "success": False,
                "error": "Missing 'sign' parameter"
            }), 400

        if isinstance(animation, str):
            animation = animation.lower()
            if animation not in ("true", "false", "1", "0"):
                return jsonify({"success": False, "error": "Invalid 'animation' flag"}), 400
            animation = animation in ("true", "1")
        elif not isinstance(animation, bool):
            return jsonify({"success": False, "error": "Invalid 'animation' flag"}), 400

        result = get_avatar_animation(sign_name, include_preview_frame=preview,
                                      include_animation=animation)
        status_code = 200 if result.get("success") else 404
        return jsonify(result), status_code
    except Exception as e:
        print("Avatar sign error:", e)
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/supported_signs", methods=["GET"])
def supported_signs_endpoint():
    try:
        result = list_supported_signs()
        return jsonify(result)
    except Exception as e:
        print("Supported signs error:", e)
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# =====================================
# Recognition Actions
# =====================================

@app.route("/action", methods=["POST"])
def action():
    global generated_text
    global cursor_pos
    global current_prediction

    data = request.get_json(silent=True) or {}
    action_name = data.get("action")

    if action_name == "letter":
        letter = data.get("letter")

        if letter:
            generated_text = (
                generated_text[:cursor_pos]
                + str(letter)
                + generated_text[cursor_pos:]
            )
            cursor_pos += len(str(letter))

    elif action_name == "space":
        # Accept the currently predicted letter
        if current_prediction:
            generated_text = (
                generated_text[:cursor_pos]
                + current_prediction
                + generated_text[cursor_pos:]
            )
            cursor_pos += len(str(current_prediction))

    elif action_name == "backspace":
        if cursor_pos > 0:
            generated_text = (
            generated_text[:cursor_pos - 1]
            + generated_text[cursor_pos:]
        )
            cursor_pos -= 1

    elif action_name == "left":
        if cursor_pos > 0:
            cursor_pos -= 1

    elif action_name == "right":
       if cursor_pos < len(generated_text):
        cursor_pos += 1      

    elif action_name == "clear":
        generated_text = ""
        cursor_pos = 0
        reset_word_buffer()

    elif action_name == "enter":
        text_to_speak = generated_text.strip()
        if not text_to_speak and current_prediction:
            text_to_speak = str(current_prediction).strip()

        if text_to_speak:
            threading.Thread(
                target=_async_speak,
                args=(text_to_speak,),
                daemon=True
            ).start()

    elif action_name == "quit":
        generated_text = ""
        cursor_pos = 0
        current_prediction = None
        reset_word_buffer()

    else:
        return jsonify({
            "success": False,
            "error": "Invalid action"
        }), 400

    return jsonify({
         "success": True,
         "action": action_name,
         "text": generated_text,
         "cursor_pos": cursor_pos
    })
if __name__ == "__main__":
    import sys
    import os
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT", 5001))

    print("\n================================")
    print("       HandTalk AI Backend")
    print("================================")
    print("Backend starting...")
    print(f"URL: http://127.0.0.1:{port}")
    print("================================\n")

    app.run(
        host="127.0.0.1",
        port=port,
        debug=False
    )
