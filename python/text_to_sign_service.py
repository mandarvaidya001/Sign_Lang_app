import os
import sys
import base64
from collections import OrderedDict
import threading
import cv2
import numpy as np

# Ensure text_to_sign python directory is accessible
T2S_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "modules", "text_to_sign", "python"))
if T2S_DIR not in sys.path:
    sys.path.insert(0, T2S_DIR)

import text_to_sign as friend_t2s
import avatar_sign as friend_avatar

# One render at a time; the LRU is bounded by both entries and encoded bytes.
MAX_CACHE_ENTRIES = 8
MAX_CACHE_BYTES = 16 * 1024 * 1024
MAX_LANDMARK_BYTES = 4 * 1024 * 1024
MAX_TEXT_LENGTH = 2000
FINAL_FRAME_HOLD_MS = 300
_animation_cache = OrderedDict()
_cache_bytes = 0
_render_lock = threading.Lock()


def _validated_animation(sign_name):
    """Return immutable JPEG frames, or reject missing/invalid landmarks.

    Re-resolve the source on every request; replacing or adding a landmark
    automatically invalidates availability without a backend restart.
    """
    global _cache_bytes
    if not isinstance(sign_name, str) or not sign_name.strip() or len(sign_name) > 128:
        raise ValueError("Invalid sign name")
    with _render_lock:
        npy_path = friend_avatar.find_npy_for_sign(sign_name)
        if not npy_path or not os.path.isfile(npy_path):
            raise ValueError(f"No landmark animation found for sign: '{sign_name}'")
        stat = os.stat(npy_path)
        if stat.st_size > MAX_LANDMARK_BYTES:
            raise ValueError("Landmark file exceeds the animation size limit")
        label = os.path.basename(os.path.dirname(npy_path))
        key = (os.path.abspath(npy_path), stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size)
        # Drop stale versions of the same file immediately.
        for old_key in list(_animation_cache):
            if old_key[0] == key[0] and old_key != key:
                _cache_bytes -= _animation_cache.pop(old_key)["encoded_bytes"]
        if key in _animation_cache:
            _animation_cache.move_to_end(key)
            return _animation_cache[key]

        # Validate before load_sequence's interpolation or float32 conversion.
        # Memory mapping rejects an oversized/truncated NPY shape without
        # allocating the shape claimed by an untrusted header.
        raw = np.load(npy_path, allow_pickle=False, mmap_mode="r")
        try:
            if (not isinstance(raw, np.ndarray) or raw.ndim != 2 or raw.shape[0] == 0
                    or raw.shape[1] != friend_avatar.FEATURES_PER_FRAME
                    or raw.dtype.kind not in "fiu" or not np.isfinite(raw).all()):
                raise ValueError("Invalid landmark sequence: expected nonempty finite (N, 225) data")
        finally:
            if getattr(raw, "_mmap", None) is not None:
                raw._mmap.close()
            elif hasattr(raw, "close"):
                raw.close()
        seq = friend_avatar.load_sequence(npy_path)
        if (seq is None or seq.shape != (friend_avatar.SEQUENCE_LENGTH, friend_avatar.FEATURES_PER_FRAME)
                or not np.isfinite(seq).all()):
            raise ValueError("Failed to load a valid 30-frame landmark sequence")

        frames = []
        encoded_bytes = 0
        for index, frame in enumerate(seq):
            canvas = friend_avatar.draw_avatar(frame, label, index, len(seq), browser_rendering=True)
            if (not isinstance(canvas, np.ndarray) or canvas.dtype != np.uint8
                    or canvas.shape != (friend_avatar.CANVAS_HEIGHT, friend_avatar.CANVAS_WIDTH, 3)):
                raise ValueError("Unexpected avatar render dimensions")
            ok, buffer = cv2.imencode(".jpg", canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            if not ok:
                raise ValueError("Unable to encode avatar frame")
            image = "data:image/jpeg;base64," + base64.b64encode(buffer).decode("ascii")
            encoded_bytes += len(image)
            if encoded_bytes > MAX_CACHE_BYTES:
                raise ValueError("Rendered animation exceeds the response size limit")
            frames.append(image)
        entry = {"path": npy_path, "animation_frames": tuple(frames), "encoded_bytes": encoded_bytes}
        while _animation_cache and (len(_animation_cache) >= MAX_CACHE_ENTRIES
                                   or _cache_bytes + encoded_bytes > MAX_CACHE_BYTES):
            _, evicted = _animation_cache.popitem(last=False)
            _cache_bytes -= evicted["encoded_bytes"]
        _animation_cache[key] = entry
        _cache_bytes += encoded_bytes
        return entry


def _availability(sign_name):
    try:
        entry = _validated_animation(sign_name)
        return True, entry["path"]
    except (ValueError, OSError, EOFError, TypeError, IndexError, OverflowError, cv2.error):
        return False, None

def translate_text_to_signs(text: str):
    """Preserve phrase matching and order, with explicit browser availability."""
    if not isinstance(text, str) or not friend_t2s.normalize_input(text):
        return {"success": False, "error": "Empty text provided", "error_code": "empty_input",
                "signs": [], "matched_signs": [], "raw_tokens": [], "sign_details": [], "token_details": []}
    if len(text) > MAX_TEXT_LENGTH:
        return {"success": False, "error": "Text exceeds 2000 characters", "error_code": "input_too_long"}

    recognized = friend_t2s.convert_text_to_signs(text)
    matched = [item["sign"] for item in recognized if item.get("sign")]
    availability = {sign: _availability(sign) for sign in dict.fromkeys(matched)}
    sign_details = [
        {"sign": sign, "has_avatar_animation": availability[sign][0],
         "landmark_path": availability[sign][1],
         "status": "playable" if availability[sign][0] else "unavailable"}
        for sign in matched
    ]
    token_details = [
        {**item, "status": ("unsupported" if item["sign"] is None else
                            "playable" if availability[item["sign"]][0] else "unavailable")}
        for item in recognized
    ]
    return {"success": True, "input_text": text, "raw_tokens": recognized,
            "matched_signs": matched, "sign_details": sign_details, "token_details": token_details}


def get_avatar_animation(sign_name: str, include_preview_frame: bool = False,
                         include_animation: bool = False):
    """Preserve metadata/preview, optionally returning the complete browser animation."""
    try:
        entry = _validated_animation(sign_name)
    except (ValueError, OSError, EOFError, TypeError, IndexError, OverflowError, cv2.error) as error:
        return {"success": False, "error": str(error), "sign": sign_name,
                "error_code": "animation_unavailable"}
    result = {
        "success": True,
        "sign": sign_name,
        "frames": len(entry["animation_frames"]),
        "features_per_frame": friend_avatar.FEATURES_PER_FRAME,
        "fps": friend_avatar.FPS,
        "canvas_size": [friend_avatar.CANVAS_WIDTH, friend_avatar.CANVAS_HEIGHT]
    }
    if include_preview_frame:
        result["preview_image"] = entry["animation_frames"][0]
    if include_animation:
        result["animation_frames"] = list(entry["animation_frames"])
        result["final_frame_hold_ms"] = FINAL_FRAME_HOLD_MS
    return result


def list_supported_signs():
    """Keep every dictionary entry; availability requires valid, renderable data."""
    phrases = []
    for key, sign_name in sorted(friend_t2s.SIGN_DICTIONARY.items()):
        available, _ = _availability(sign_name)
        phrases.append({"phrase": key, "sign": sign_name, "has_avatar_animation": available})
    return {"success": True, "count": len(phrases), "dictionary": phrases}
