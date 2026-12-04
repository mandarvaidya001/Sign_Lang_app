import os
import cv2
import threading
import numpy as np
from collections import deque
import mediapipe as mp
import tensorflow as tf

# ============================================================
# PATHS AND CONFIGURATION
# ============================================================

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(PROJECT_ROOT, "modules", "words", "models")
WORD_MODEL_FILE = os.path.join(MODEL_PATH, "word_model_normalized_attention.keras")
WORD_LABEL_FILE = os.path.join(MODEL_PATH, "word_labels.npy")

SEQUENCE_LENGTH = 30
FEATURES_PER_FRAME = 225
BUFFER_MAX_LEN = 60

# ============================================================
# LAZY-LOADED SINGLETON STATE
# ============================================================

_word_model = None
_word_labels = None
_holistic = None
_model_lock = threading.Lock()

_frame_buffer = deque(maxlen=BUFFER_MAX_LEN)
_buffer_lock = threading.Lock()


def get_word_model():
    """
    Lazy-loads the word recognition model and labels once.
    Reuses the loaded model across all subsequent requests.
    """
    global _word_model, _word_labels

    if _word_model is not None and _word_labels is not None:
        return _word_model, _word_labels

    with _model_lock:
        if _word_model is None:
            if not os.path.exists(WORD_MODEL_FILE):
                raise FileNotFoundError(f"Word model file not found: {WORD_MODEL_FILE}")
            if not os.path.exists(WORD_LABEL_FILE):
                raise FileNotFoundError(f"Word label file not found: {WORD_LABEL_FILE}")

            print("[Word Recognition] Loading BiLSTM + Attention model...")
            _word_model = tf.keras.models.load_model(WORD_MODEL_FILE)
            raw_labels = np.load(WORD_LABEL_FILE, allow_pickle=True)
            _word_labels = np.array([str(x) for x in raw_labels])
            print(f"[Word Recognition] Model loaded successfully. Classes ({len(_word_labels)}): {_word_labels}")

    return _word_model, _word_labels


def get_holistic():
    """
    Lazy-loads the MediaPipe Holistic instance once.
    """
    global _holistic

    if _holistic is not None:
        return _holistic

    with _model_lock:
        if _holistic is None:
            mp_holistic = mp.solutions.holistic
            _holistic = mp_holistic.Holistic(
                static_image_mode=False,
                model_complexity=1,
                smooth_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
            print("[Word Recognition] MediaPipe Holistic initialized.")

    return _holistic


# ============================================================
# LANDMARK NORMALIZATION (Matches mediapipe_utils.py exactly)
# ============================================================

def normalize_landmarks(landmarks):
    """
    Normalizes 225 landmark features:
        Pose       : 99 values (33 x 3)
        Left hand  : 63 values (21 x 3)
        Right hand : 63 values (21 x 3)
    Total: 225 values

    1. Centers around shoulder midpoint.
    2. Scales using shoulder distance.
    """
    pts = landmarks.reshape(75, 3)
    pose = pts[:33]

    left_shoulder = pose[11]
    right_shoulder = pose[12]

    shoulder_distance = np.linalg.norm(left_shoulder - right_shoulder)

    if shoulder_distance < 1e-6:
        return pts.flatten().astype(np.float32)

    center = (left_shoulder + right_shoulder) / 2.0
    normalized = (pts - center) / shoulder_distance
    return normalized.flatten().astype(np.float32)


# ============================================================
# FEATURE EXTRACTION (Matches mediapipe_utils.py exactly)
# ============================================================

def extract_holistic_landmarks(frame):
    """
    Extracts 225 normalized landmarks from a single BGR frame.
    Returns: (features_array_225, has_hands)
    """
    holistic = get_holistic()
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = holistic.process(rgb)

    landmarks = []

    # Pose: 33 x 3 = 99
    if results.pose_landmarks:
        for lm in results.pose_landmarks.landmark:
            landmarks.extend([lm.x, lm.y, lm.z])
    else:
        landmarks.extend([0.0] * 99)

    # Left Hand: 21 x 3 = 63
    has_left = results.left_hand_landmarks is not None
    if has_left:
        for lm in results.left_hand_landmarks.landmark:
            landmarks.extend([lm.x, lm.y, lm.z])
    else:
        landmarks.extend([0.0] * 63)

    # Right Hand: 21 x 3 = 63
    has_right = results.right_hand_landmarks is not None
    if has_right:
        for lm in results.right_hand_landmarks.landmark:
            landmarks.extend([lm.x, lm.y, lm.z])
    else:
        landmarks.extend([0.0] * 63)

    raw_array = np.array(landmarks, dtype=np.float32)
    normalized = normalize_landmarks(raw_array)

    has_hands = has_left or has_right
    return normalized, has_hands


# ============================================================
# BUFFER MANAGEMENT & SEQUENCE PREDICTION
# ============================================================

def process_word_frame(frame):
    """
    Extracts features from frame and appends to sequence buffer.
    Returns: (features, has_hands, current_buffer_length)
    """
    features, has_hands = extract_holistic_landmarks(frame)

    with _buffer_lock:
        _frame_buffer.append(features)
        count = len(_frame_buffer)

    return features, has_hands, count


def sample_sequence(buffer_data):
    """
    Uniformly selects exactly 30 frames from a buffer of >= 30 frames.
    """
    data = np.asarray(buffer_data, dtype=np.float32)
    if len(data) < SEQUENCE_LENGTH:
        return None

    indices = np.linspace(0, len(data) - 1, SEQUENCE_LENGTH).astype(int)
    sampled = data[indices]

    if sampled.shape != (SEQUENCE_LENGTH, FEATURES_PER_FRAME):
        return None

    return sampled


def predict_current_word():
    """
    Attempts to predict a word from the active sequence buffer.
    Returns: (word or None, confidence or 0.0, buffer_length, message)
    """
    with _buffer_lock:
        buffer_copy = list(_frame_buffer)
        count = len(buffer_copy)

    if count < SEQUENCE_LENGTH:
        return None, 0.0, count, f"Collecting frames ({count}/{SEQUENCE_LENGTH})..."

    sampled = sample_sequence(buffer_copy)
    if sampled is None or not np.isfinite(sampled).all():
        return None, 0.0, count, "Invalid sequence data"

    # Shape: (1, 30, 225)
    batch = np.expand_dims(sampled, axis=0)

    model, labels = get_word_model()

    probs = model.predict(batch, verbose=0)[0]
    top_index = int(np.argmax(probs))
    confidence = float(probs[top_index] * 100.0)
    word = str(labels[top_index])

    return word, confidence, count, "Success"


def reset_word_buffer():
    """
    Clears the active frame buffer.
    """
    with _buffer_lock:
        _frame_buffer.clear()

