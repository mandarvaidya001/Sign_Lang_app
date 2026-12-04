import os
import cv2
import numpy as np
import sys
import queue
import threading

try:
    import speech_recognition as sr
except ImportError:
    sr = None


# ============================================================
# TEXT / VOICE → WORD & LETTER AVATAR
# ============================================================
#
# Existing landmark format:
#
#   Sequence shape : (30, 225)
#
#   0   - 98   : Pose       33 × 3
#   99  - 161  : Left hand  21 × 3
#   162 - 224  : Right hand 21 × 3
#
# ============================================================


# ============================================================
# PROJECT PATH
# ============================================================

PROJECT_ROOT = os.path.abspath(
    os.path.join(
        os.path.dirname(__file__),
        "../../.."
    )
)

LANDMARK_ROOT = os.path.join(
    PROJECT_ROOT,
    "Dataset",
    "Words_Landmarks"
)

# Alphabet animations must be saved as landmark sequences in this folder.
# Expected structure: Dataset/Alphabet_Landmarks/A/*.npy, B/*.npy, etc.
ALPHABET_LANDMARK_ROOT = os.path.join(
    PROJECT_ROOT,
    "Dataset",
    "Alphabet_Landmarks"
)

LANDMARK_ROOTS = [LANDMARK_ROOT, ALPHABET_LANDMARK_ROOT]


# ============================================================
# SETTINGS
# ============================================================

SEQUENCE_LENGTH = 30
FEATURES_PER_FRAME = 225

FPS = 20

WINDOW_NAME = "ISL Animated Avatar"


# Internal canvas.
# OpenCV will scale this to the screen.
CANVAS_WIDTH = 1280
CANVAS_HEIGHT = 720
EXIT_BUTTON = (CANVAS_WIDTH - 190, CANVAS_HEIGHT - 78, 150, 48)
window_exit_requested = False
last_avatar_frame = None


# ============================================================
# SIGN DICTIONARY
# ============================================================

SIGN_DICTIONARY = {

    # -------------------------
    # Greetings
    # -------------------------

    "hello": "Hello",

    "thank you": "Thank you",

    "good morning": "Good Morning",

    "good afternoon": "Good afternoon",

    "good evening": "Good evening",

    "good night": "Good night",

    "how are you": "How are you",

    "pleased": "Pleased",

    "alright": "Alright",


    # -------------------------
    # Animals
    # -------------------------

    "animal": "Animal",

    "bird": "Bird",

    "cat": "Cat",

    "cow": "Cow",

    "dog": "Dog",

    "fish": "Fish",

    "horse": "Horse",

    "mouse": "Mouse",
}


# ============================================================
# NORMALIZE DATASET NAMES
# ============================================================

def normalize_name(text):

    if text is None:
        return ""

    text = str(text).lower().strip()

    text = text.replace(" ", "")
    text = text.replace("_", "")
    text = text.replace("-", "")

    return text


# ============================================================
# NORMALIZE USER INPUT
# ============================================================

def normalize_input(text):

    if text is None:
        return ""

    text = text.lower().strip()

    punctuation = [
        ",",
        ".",
        "!",
        "?",
        ";",
        ":"
    ]

    for char in punctuation:
        text = text.replace(char, " ")

    text = text.replace("_", " ")
    text = text.replace("-", " ")

    while "  " in text:
        text = text.replace("  ", " ")

    return text.strip()


# ============================================================
# FIND SIGN FOLDER
# ============================================================

def find_sign_folder(sign_name):
    """Find a word or alphabet-letter folder in either landmark dataset."""
    target = normalize_name(sign_name)

    # A single character must resolve to the alphabet dataset first, so a
    # letter such as "A" never accidentally loads a similarly named word folder.
    roots_to_check = (
        [ALPHABET_LANDMARK_ROOT, LANDMARK_ROOT]
        if len(target) == 1 and target.isalpha()
        else [LANDMARK_ROOT, ALPHABET_LANDMARK_ROOT]
    )

    for landmark_root in roots_to_check:
        if not os.path.exists(landmark_root):
            continue

        # Check the root's immediate child folders first, then nested folders.
        for root, dirs, files in os.walk(landmark_root):
            for directory in dirs:
                if normalize_name(directory) == target:
                    return os.path.join(root, directory)

    return None


# ============================================================
# FIND LANDMARK FILE
# ============================================================

def find_npy_for_sign(sign_name):
    folder = find_sign_folder(sign_name)
    if folder is None:
        return None

    npy_files = [
        os.path.join(folder, filename)
        for filename in os.listdir(folder)
        if filename.lower().endswith(".npy")
    ]

    if not npy_files:
        return None

    npy_files.sort(key=lambda path: path.lower())
    return npy_files[0]


def find_letter_npy(letter):
    """Find a letter animation specifically inside Alphabet_Landmarks."""
    letter = str(letter).strip().upper()
    if len(letter) != 1 or not letter.isalpha():
        return None

    if not os.path.isdir(ALPHABET_LANDMARK_ROOT):
        return None

    target = normalize_name(letter)
    for root, dirs, files in os.walk(ALPHABET_LANDMARK_ROOT):
        for directory in dirs:
            if normalize_name(directory) != target:
                continue

            folder = os.path.join(root, directory)
            npy_files = [
                os.path.join(folder, name)
                for name in os.listdir(folder)
                if name.lower().endswith(".npy")
            ]
            if npy_files:
                npy_files.sort(key=lambda path: path.lower())
                return npy_files[0]

    return None


# ============================================================
# LOAD SEQUENCE
# ============================================================

def load_sequence(npy_path):

    try:

        sequence = np.load(
            npy_path
        )

    except Exception as e:

        print()
        print("ERROR loading landmark file:")
        print(npy_path)
        print(e)

        return None


    sequence = np.asarray(
        sequence,
        dtype=np.float32
    )


    # --------------------------------------------------------
    # Validate dimensions
    # --------------------------------------------------------

    if sequence.ndim != 2:

        print()
        print(
            "ERROR: Invalid landmark sequence."
        )

        print(
            "Shape:",
            sequence.shape
        )

        return None


    # --------------------------------------------------------
    # Validate feature count
    # --------------------------------------------------------

    if sequence.shape[1] != FEATURES_PER_FRAME:
        print(
            "ERROR: Unexpected landmark feature count."
        )

        print(
            "Expected:",
            FEATURES_PER_FRAME
        )

        print(
            "Found:",
            sequence.shape[1]
        )

        return None


    # --------------------------------------------------------
    # Resize frame count if necessary
    # --------------------------------------------------------

    if sequence.shape[0] != SEQUENCE_LENGTH:

        print(
            f"WARNING: Sequence contains "
            f"{sequence.shape[0]} frames."
        )

        print(
            f"Resizing to {SEQUENCE_LENGTH} frames."
        )

        sequence = resize_sequence(
            sequence,
            SEQUENCE_LENGTH
        )


    return sequence


# ============================================================
# RESIZE SEQUENCE
# ============================================================

def resize_sequence(
    sequence,
    target_length
):

    old_length = sequence.shape[0]


    if old_length == target_length:

        return sequence


    if old_length <= 1:

        return np.repeat(
            sequence,
            target_length,
            axis=0
        )


    old_positions = np.linspace(
        0,
        1,
        old_length
    )

    new_positions = np.linspace(
        0,
        1,
        target_length
    )


    resized = np.zeros(
        (
            target_length,
            sequence.shape[1]
        ),
        dtype=np.float32
    )


    for feature in range(
        sequence.shape[1]
    ):

        resized[:, feature] = np.interp(
            new_positions,
            old_positions,
            sequence[:, feature]
        )


    return resized


# ============================================================
# SPLIT LANDMARKS
# ============================================================

def split_landmarks(frame):

    # Pose
    pose = frame[
        0:99
    ].reshape(
        33,
        3
    )


    # Left hand
    left_hand = frame[
        99:162
    ].reshape(
        21,
        3
    )


    # Right hand
    right_hand = frame[
        162:225
    ].reshape(
        21,
        3
    )


    return (
        pose,
        left_hand,
        right_hand
    )


# ============================================================
# LANDMARK → SCREEN
# ============================================================

def landmark_to_screen(
    point,
    center_x,
    center_y,
    scale
):

    x = float(point[0])
    y = float(point[1])


    screen_x = int(
        center_x + x * scale
    )

    screen_y = int(
        center_y + y * scale
    )


    return (
        screen_x,
        screen_y
    )


# ============================================================
# POSE CONNECTIONS
# ============================================================

POSE_CONNECTIONS = [

    # Face
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 7),

    (0, 4),
    (4, 5),
    (5, 6),
    (6, 8),

    (9, 10),

    # Shoulders
    (11, 12),

    # Left arm
    (11, 13),
    (13, 15),

    (15, 17),
    (15, 19),
    (15, 21),

    # Right arm
    (12, 14),
    (14, 16),

    (16, 18),
    (16, 20),
    (16, 22),

    # Torso
    (11, 23),
    (12, 24),
    (23, 24),

    # Left leg
    (23, 25),
    (25, 27),
    (27, 29),
    (29, 31),

    # Right leg
    (24, 26),
    (26, 28),
    (28, 30),
    (30, 32),
]


# ============================================================
# HAND CONNECTIONS
# ============================================================

HAND_CONNECTIONS = [

    # Thumb
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),

    # Index
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),

    # Middle
    (0, 9),
    (9, 10),
    (10, 11),
    (11, 12),

    # Ring
    (0, 13),
    (13, 14),
    (14, 15),
    (15, 16),

    # Pinky
    (0, 17),
    (17, 18),
    (18, 19),
    (19, 20),

    # Palm
    (5, 9),
    (9, 13),
    (13, 17),
]


# ============================================================
# DRAW CONNECTIONS
# ============================================================

def draw_connections(
    image,
    landmarks,
    connections,
    center_x,
    center_y,
    scale,
    thickness=3
):

    for start, end in connections:

        if start >= len(landmarks):
            continue

        if end >= len(landmarks):
            continue


        p1 = landmark_to_screen(
            landmarks[start],
            center_x,
            center_y,
            scale
        )


        p2 = landmark_to_screen(
            landmarks[end],
            center_x,
            center_y,
            scale
        )


        cv2.line(
            image,
            p1,
            p2,
            (110, 145, 185),
            thickness,
            cv2.LINE_AA
        )


# ============================================================
# DRAW LANDMARK POINTS
# ============================================================

def draw_points(
    image,
    landmarks,
    center_x,
    center_y,
    scale,
    radius=4
):

    for point in landmarks:

        x, y = landmark_to_screen(
            point,
            center_x,
            center_y,
            scale
        )


        cv2.circle(
            image,
            (x, y),
            radius,
            (235, 245, 255),
            -1,
            cv2.LINE_AA
        )


# ============================================================
# DRAW BODY
# ============================================================

def draw_body(
    image,
    pose,
    center_x,
    center_y,
    scale
):
    shell = (226, 231, 232)
    shell_shadow = (157, 169, 174)
    shell_highlight = (250, 252, 250)
    visor = (31, 39, 45)
    cyan = (202, 239, 238)
    cyan_glow = (224, 255, 255)
    dark = (22, 29, 34)
    outline = (38, 48, 53)

    def point(index):
        return landmark_to_screen(pose[index], center_x, center_y, scale)

    left_shoulder = point(11)
    right_shoulder = point(12)
    left_elbow = point(13)
    right_elbow = point(14)
    left_wrist = point(15)
    right_wrist = point(16)
    left_hip = point(23)
    right_hip = point(24)

    shoulder_width = max(40, abs(right_shoulder[0] - left_shoulder[0]))
    head_center = (
        (left_shoulder[0] + right_shoulder[0]) // 2,
        min(left_shoulder[1], right_shoulder[1]) - int(shoulder_width * 0.52)
    )
    head_radius = max(28, int(shoulder_width * 0.34))
    def rounded_box(x, y, width, height, radius, fill, border=outline, thickness=3):
        cv2.rectangle(image, (x + radius, y), (x + width - radius, y + height), fill, -1)
        cv2.rectangle(image, (x, y + radius), (x + width, y + height - radius), fill, -1)
        for cx, cy in ((x + radius, y + radius), (x + width - radius, y + radius), (x + radius, y + height - radius), (x + width - radius, y + height - radius)):
            cv2.circle(image, (cx, cy), radius, fill, -1, cv2.LINE_AA)
        cv2.rectangle(image, (x + radius, y), (x + width - radius, y + height), border, thickness, cv2.LINE_AA)
        cv2.rectangle(image, (x, y + radius), (x + width, y + height - radius), border, thickness, cv2.LINE_AA)

    head_width = int(head_radius * 2.35)
    head_height = int(head_radius * 1.9)
    head_left = head_center[0] - head_width // 2
    head_top = head_center[1] - head_height // 2
    rounded_box(head_left + 3, head_top + 5, head_width, head_height, max(12, head_radius // 3), shell_shadow, dark, 3)
    rounded_box(head_left, head_top, head_width, head_height, max(12, head_radius // 3), shell, outline, 3)
    visor_left = head_left + int(head_width * 0.13)
    visor_top = head_top + int(head_height * 0.26)
    visor_width = int(head_width * 0.74)
    visor_height = int(head_height * 0.46)
    rounded_box(visor_left, visor_top, visor_width, visor_height, max(10, head_radius // 4), visor, dark, 2)
    eye_y = visor_top + visor_height // 2
    eye_offset = max(12, int(visor_width * 0.23))
    for eye_x in (head_center[0] - eye_offset, head_center[0] + eye_offset):
        cv2.circle(image, (eye_x, eye_y), max(12, head_radius // 3), (41, 141, 145), -1, cv2.LINE_AA)
        cv2.circle(image, (eye_x, eye_y), max(8, head_radius // 4), cyan, -1, cv2.LINE_AA)
        cv2.circle(image, (eye_x - 4, eye_y - 5), max(3, head_radius // 10), cyan_glow, -1, cv2.LINE_AA)
    cv2.line(image, (head_center[0] - 10, head_top + head_height - 17), (head_center[0] + 10, head_top + head_height - 17), dark, 3, cv2.LINE_AA)

    neck_width = max(14, int(shoulder_width * 0.22))
    neck_top = (head_center[0], head_center[1] + head_radius)
    cv2.line(image, neck_top, ((left_shoulder[0] + right_shoulder[0]) // 2, left_shoulder[1]), dark, neck_width + 5, cv2.LINE_AA)
    cv2.line(image, neck_top, ((left_shoulder[0] + right_shoulder[0]) // 2, left_shoulder[1]), shell_shadow, neck_width, cv2.LINE_AA)

    torso = np.array([
        (left_shoulder[0], left_shoulder[1]),
        (right_shoulder[0], right_shoulder[1]),
        (right_hip[0], right_hip[1]),
        (left_hip[0], left_hip[1]),
    ], dtype=np.int32)
    cv2.fillConvexPoly(image, torso, shell_shadow)
    torso_highlight = np.array([
        (left_shoulder[0] + shoulder_width // 5, left_shoulder[1] + 8),
        ((left_shoulder[0] + right_shoulder[0]) // 2, left_shoulder[1] + 10),
        ((left_shoulder[0] + right_shoulder[0]) // 2, (left_hip[1] + right_hip[1]) // 2),
        (left_hip[0] + shoulder_width // 5, left_hip[1] - 4),
    ], dtype=np.int32)
    cv2.fillConvexPoly(image, torso_highlight, shell)
    cv2.line(image, (left_shoulder[0] + shoulder_width // 5, left_shoulder[1] + 15), (left_hip[0] + shoulder_width // 5, left_hip[1] - 12), shell_highlight, 5, cv2.LINE_AA)
    collar_y = min(left_shoulder[1], right_shoulder[1]) + max(8, int(shoulder_width * 0.13))
    chest_width = max(24, int(shoulder_width * 0.48))
    chest_height = max(20, int(shoulder_width * 0.25))
    rounded_box((left_shoulder[0] + right_shoulder[0] - chest_width) // 2, collar_y + 42, chest_width, chest_height, 8, (45, 137, 145), dark, 2)
    cv2.rectangle(image, ((left_shoulder[0] + right_shoulder[0]) // 2 - 3, collar_y + 48), ((left_shoulder[0] + right_shoulder[0]) // 2 + 3, collar_y + 42 + chest_height - 6), cyan, -1)
    cv2.polylines(image, [torso], True, outline, 4, cv2.LINE_AA)
    cv2.line(image, (left_shoulder[0] + shoulder_width // 4, collar_y), ((left_shoulder[0] + right_shoulder[0]) // 2, collar_y + 18), outline, 3, cv2.LINE_AA)
    cv2.line(image, (right_shoulder[0] - shoulder_width // 4, collar_y), ((left_shoulder[0] + right_shoulder[0]) // 2, collar_y + 18), outline, 3, cv2.LINE_AA)
    for button_y in range(collar_y + 42, (left_hip[1] + right_hip[1]) // 2, 42):
        cv2.circle(image, ((left_shoulder[0] + right_shoulder[0]) // 2, button_y), 4, (220, 190, 92), -1, cv2.LINE_AA)

    for hip, knee, ankle in ((23, 25, 27), (24, 26, 28)):
        hip_point = point(hip)
        knee_point = point(knee)
        ankle_point = point(ankle)
        cv2.line(image, hip_point, knee_point, dark, max(19, int(shoulder_width * 0.2)), cv2.LINE_AA)
        cv2.line(image, hip_point, knee_point, shell, max(13, int(shoulder_width * 0.14)), cv2.LINE_AA)
        cv2.line(image, knee_point, ankle_point, dark, max(16, int(shoulder_width * 0.16)), cv2.LINE_AA)
        cv2.line(image, knee_point, ankle_point, shell, max(11, int(shoulder_width * 0.1)), cv2.LINE_AA)
        cv2.circle(image, hip_point, max(11, int(shoulder_width * 0.12)), shell_shadow, -1, cv2.LINE_AA)
        cv2.circle(image, knee_point, max(8, int(shoulder_width * 0.1)), (68, 155, 160), -1, cv2.LINE_AA)
        cv2.circle(image, ankle_point, max(7, int(shoulder_width * 0.08)), shell_shadow, -1, cv2.LINE_AA)

    joint_radius = max(9, int(shoulder_width * 0.105))
    for joint in (left_shoulder, right_shoulder):
        cv2.circle(image, joint, joint_radius + 4, outline, -1, cv2.LINE_AA)
        cv2.circle(image, joint, joint_radius, shell_shadow, -1, cv2.LINE_AA)

    for start, end in (
        (left_shoulder, left_elbow),
        (left_elbow, left_wrist),
        (right_shoulder, right_elbow),
        (right_elbow, right_wrist),
    ):
        arm_width = max(12, int(shoulder_width * 0.16))
        cv2.line(image, start, end, outline, arm_width + 7, cv2.LINE_AA)
        cv2.line(image, start, end, dark, arm_width + 7, cv2.LINE_AA)
        cv2.line(image, start, end, shell, arm_width, cv2.LINE_AA)
        cv2.line(image, (start[0] - 2, start[1] - 2), (end[0] - 2, end[1] - 2), shell_highlight, max(5, arm_width - 5), cv2.LINE_AA)
        cv2.circle(image, start, joint_radius, shell_shadow, -1, cv2.LINE_AA)
        cv2.circle(image, end, joint_radius, shell_shadow, -1, cv2.LINE_AA)

    cv2.circle(image, left_wrist, max(10, int(shoulder_width * 0.11)), shell_shadow, -1, cv2.LINE_AA)
    cv2.circle(image, right_wrist, max(10, int(shoulder_width * 0.11)), shell_shadow, -1, cv2.LINE_AA)
    for ankle in (point(27), point(28)):
        shoe = (ankle[0], ankle[1] + 16)
        cv2.ellipse(image, shoe, (max(14, int(shoulder_width * 0.18)), max(7, int(shoulder_width * 0.1))), 0, 0, 360, dark, -1, cv2.LINE_AA)
        cv2.ellipse(image, (shoe[0], shoe[1] - 2), (max(12, int(shoulder_width * 0.15)), max(5, int(shoulder_width * 0.07))), 0, 0, 360, shell, -1, cv2.LINE_AA)

    cv2.circle(image, head_center, max(3, head_radius // 12), (55, 48, 45), -1, cv2.LINE_AA)


# ============================================================
# DRAW HAND
# ============================================================

def draw_hand(
    image,
    hand,
    center_x,
    center_y,
    scale
):
    palm = landmark_to_screen(hand[0], center_x, center_y, scale)
    palm_radius = max(12, min(24, int(scale * 0.15)))
    robot_dark = (24, 34, 39)
    robot_shell = (215, 225, 226)
    robot_cyan = (214, 244, 244)
    robot_glow = (255, 255, 235)

    cv2.ellipse(image, palm, (palm_radius + 8, int(palm_radius * 1.25) + 8), 0, 0, 360, robot_dark, -1, cv2.LINE_AA)
    cv2.ellipse(image, palm, (palm_radius + 3, int(palm_radius * 1.25) + 3), 0, 0, 360, robot_shell, -1, cv2.LINE_AA)
    cv2.ellipse(image, palm, (palm_radius - 2, max(5, int(palm_radius * 0.8))), 0, 0, 360, (57, 151, 157), 2, cv2.LINE_AA)

    for start, end in HAND_CONNECTIONS:
        p1 = landmark_to_screen(hand[start], center_x, center_y, scale)
        p2 = landmark_to_screen(hand[end], center_x, center_y, scale)
        cv2.line(image, p1, p2, robot_dark, 10, cv2.LINE_AA)
        cv2.line(image, p1, p2, robot_shell, 6, cv2.LINE_AA)
        cv2.line(image, p1, p2, robot_cyan, 3, cv2.LINE_AA)

    for index, point in enumerate(hand):
        x, y = landmark_to_screen(point, center_x, center_y, scale)
        radius = 9 if index == 0 else 6
        cv2.circle(image, (x, y), radius + 3, robot_dark, -1, cv2.LINE_AA)
        cv2.circle(image, (x, y), radius, robot_glow if index in (4, 8, 12, 16, 20) else robot_cyan, -1, cv2.LINE_AA)
        cv2.circle(image, (x - 2, y - 2), max(2, radius // 3), (255, 255, 255), -1, cv2.LINE_AA)


# ============================================================
# DRAW AVATAR
# ============================================================

def draw_avatar(
    frame,
    sign_name,
    frame_number,
    total_frames,
    browser_rendering=False
):

    canvas = np.zeros(
        (
            CANVAS_HEIGHT,
            CANVAS_WIDTH,
            3
        ),
        dtype=np.uint8
    )
    canvas[:] = (22, 27, 36)


    # --------------------------------------------------------
    # Split landmarks
    # --------------------------------------------------------

    pose, left_hand, right_hand = (
        split_landmarks(frame)
    )


    # --------------------------------------------------------
    # Avatar center
    # --------------------------------------------------------

    shoulder_center = (pose[11] + pose[12]) / 2.0
    center_x = CANVAS_WIDTH // 2
    center_y = 385
    visual_pose = pose.copy()
    visual_pose[:, 0] -= shoulder_center[0]
    visual_pose[:, 1] -= shoulder_center[1]
    visual_pose[:, 0] *= 1.55


    # --------------------------------------------------------
    # Avatar scale
    # --------------------------------------------------------

    shoulder_width = abs(float(pose[11][0] - pose[12][0]))
    body_indices = [11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]
    body_y = visual_pose[body_indices, 1]
    pose_y_min = float(np.min(body_y))
    pose_y_max = float(np.max(body_y))
    pose_height = max(pose_y_max - pose_y_min, 0.01)
    scale = min(260.0 / max(shoulder_width, 0.01), 520.0 / pose_height)
    scale = max(45.0, min(95.0, scale))
    center_y = 360

    def draw_attached_hand(hand, wrist_index):
        attached_hand = hand.copy()
        wrist = visual_pose[wrist_index]
        attached_hand[:, 0] = (attached_hand[:, 0] - hand[0, 0]) * 1.55 + wrist[0]
        attached_hand[:, 1] += wrist[1] - hand[0, 1]
        attached_hand[:, 0] = (attached_hand[:, 0] - wrist[0]) * 1.18 + wrist[0]
        attached_hand[:, 1] = (attached_hand[:, 1] - wrist[1]) * 1.18 + wrist[1]
        draw_hand(canvas, attached_hand, center_x, center_y, scale)


    # --------------------------------------------------------
    # Draw body
    # --------------------------------------------------------

    draw_body(
        canvas,
        visual_pose,
        center_x,
        center_y,
        scale
    )


    draw_attached_hand(left_hand, 15)
    draw_attached_hand(right_hand, 16)


    # ========================================================
    # TEXT
    # ========================================================

    cv2.putText(
        canvas,
        "TEXT -> INDIAN SIGN LANGUAGE",
        (35, 50),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.0,
        (255, 255, 255),
        2,
        cv2.LINE_AA
    )


    cv2.putText(
        canvas,
        f"Sign: {sign_name}",
        (35, 95),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.95,
        (255, 255, 255),
        2,
        cv2.LINE_AA
    )


    cv2.putText(
        canvas,
        f"Frame: {frame_number + 1}/{total_frames}",
        (35, 135),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (200, 200, 200),
        2,
        cv2.LINE_AA
    )


    if not browser_rendering:
        cv2.putText(
            canvas,
            "SPACE = Pause / Play",
            (35, CANVAS_HEIGHT - 55),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (200, 200, 200),
            2,
            cv2.LINE_AA
        )


        cv2.putText(
            canvas,
            "Q / ESC = Quit",
            (35, CANVAS_HEIGHT - 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (200, 200, 200),
            2,
            cv2.LINE_AA
        )

        exit_x, exit_y, exit_width, exit_height = EXIT_BUTTON
        cv2.rectangle(
            canvas,
            (exit_x, exit_y),
            (exit_x + exit_width, exit_y + exit_height),
            (52, 74, 82),
            -1,
            cv2.LINE_AA
        )
        cv2.rectangle(
            canvas,
            (exit_x, exit_y),
            (exit_x + exit_width, exit_y + exit_height),
            (220, 245, 245),
            2,
            cv2.LINE_AA
        )
        cv2.putText(
            canvas,
            "EXIT",
            (exit_x + 47, exit_y + 32),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (235, 255, 255),
            2,
            cv2.LINE_AA
        )


    return canvas


# ============================================================
# CREATE FULLSCREEN WINDOW
# ============================================================

def create_window():

    global window_exit_requested
    window_exit_requested = False

    cv2.namedWindow(
        WINDOW_NAME,
        cv2.WINDOW_NORMAL
    )
    cv2.setMouseCallback(WINDOW_NAME, handle_window_mouse)


    # --------------------------------------------------------
    # Try fullscreen
    # --------------------------------------------------------

    try:

        cv2.setWindowProperty(
            WINDOW_NAME,
            cv2.WND_PROP_FULLSCREEN,
            cv2.WINDOW_FULLSCREEN
        )

    except cv2.error:

        pass


def handle_window_mouse(event, x, y, flags, param):
    global window_exit_requested
    if event != cv2.EVENT_LBUTTONDOWN:
        return

    exit_x, exit_y, exit_width, exit_height = EXIT_BUTTON
    if exit_x <= x <= exit_x + exit_width and exit_y <= y <= exit_y + exit_height:
        window_exit_requested = True


# ============================================================
# PLAY ONE SIGN
# ============================================================

def play_sign(sign_name, close_when_finished=False):

    global last_avatar_frame

    npy_path = find_npy_for_sign(
        sign_name
    )


    if npy_path is None:

        print()
        print(
            f"ERROR: No landmark file found for: "
            f"{sign_name}"
        )

        return True


    print()
    print(
        "Playing:"
    )

    print(
        f"  Sign: {sign_name}"
    )

    print(
        f"  NPY: {npy_path}"
    )


    sequence = load_sequence(
        npy_path
    )


    if sequence is None:

        return True


    total_frames = len(
        sequence
    )


    if total_frames == 0:

        print(
            "ERROR: Empty landmark sequence."
        )

        return True


    # --------------------------------------------------------
    # Create window
    # --------------------------------------------------------

    create_window()


    frame_number = 0

    paused = False


    delay = max(
        1,
        int(1000 / FPS)
    )


    while True:

        if window_exit_requested:
            cv2.destroyWindow(WINDOW_NAME)
            return False

        # ----------------------------------------------------
        # Check if window still exists
        # ----------------------------------------------------

        try:

            visible = cv2.getWindowProperty(
                WINDOW_NAME,
                cv2.WND_PROP_VISIBLE
            )

            if visible < 1:

                cv2.destroyWindow(
                    WINDOW_NAME
                )

                return True

        except cv2.error:

            return True


        # ----------------------------------------------------
        # Current frame
        # ----------------------------------------------------

        frame = sequence[
            frame_number
        ]


        avatar = draw_avatar(
            frame,
            sign_name,
            frame_number,
            total_frames
        )
        last_avatar_frame = avatar


        cv2.imshow(
            WINDOW_NAME,
            avatar
        )


        # ----------------------------------------------------
        # Keyboard
        # ----------------------------------------------------

        if paused:

            key = cv2.waitKey(
                100
            ) & 0xFF

        else:

            key = cv2.waitKey(
                delay
            ) & 0xFF

        if window_exit_requested:
            cv2.destroyWindow(WINDOW_NAME)
            return False


        # ----------------------------------------------------
        # QUIT
        # ----------------------------------------------------

        if key in (
            ord("q"),
            ord("Q"),
            27
        ):

            cv2.destroyWindow(
                WINDOW_NAME
            )

            return False


        # ----------------------------------------------------
        # SPACE
        # ----------------------------------------------------

        if key == 32:

            paused = not paused

            continue


        # ----------------------------------------------------
        # PAUSED FRAME CONTROL
        # ----------------------------------------------------

        if paused:

            if key in (
                ord("d"),
                ord("D")
            ):

                frame_number += 1

                if frame_number >= total_frames:

                    frame_number = 0


            elif key in (
                ord("a"),
                ord("A")
            ):

                frame_number -= 1

                if frame_number < 0:

                    frame_number = (
                        total_frames - 1
                    )


            continue


        # ----------------------------------------------------
        # NEXT FRAME
        # ----------------------------------------------------

        frame_number += 1


        # ----------------------------------------------------
        # SIGN COMPLETE
        # ----------------------------------------------------

        if frame_number >= total_frames:

            frame_number = (
                total_frames - 1
            )


            final_avatar = draw_avatar(
                sequence[frame_number],
                sign_name,
                frame_number,
                total_frames
            )
            last_avatar_frame = final_avatar


            cv2.imshow(
                WINDOW_NAME,
                final_avatar
            )


            # Keep final frame visible briefly
            key = cv2.waitKey(
                300
            ) & 0xFF


            if key in (
                ord("q"),
                ord("Q"),
                27
            ):

                cv2.destroyWindow(
                    WINDOW_NAME
                )

                return False


            # ------------------------------------------------
            # Normal completion
            # ------------------------------------------------

            if close_when_finished:
                cv2.destroyWindow(WINDOW_NAME)

            return True


# ============================================================
# FIND LONGEST PHRASE
# ============================================================

def find_longest_phrase(
    words,
    start
):

    phrases = sorted(
        SIGN_DICTIONARY.keys(),
        key=lambda x: len(
            x.split()
        ),
        reverse=True
    )


    for phrase in phrases:

        phrase_words = phrase.split()

        phrase_length = len(
            phrase_words
        )


        if (
            start + phrase_length
            >
            len(words)
        ):

            continue


        candidate = words[
            start:
            start + phrase_length
        ]


        if candidate == phrase_words:

            return (
                phrase,
                phrase_length
            )


    return None


# ============================================================
# TEXT → SIGN SEQUENCE
# ============================================================

def convert_text_to_signs(text):
    """Convert text into word signs, spelling unsupported words when possible."""
    text = normalize_input(text)
    if not text:
        return []

    words = text.split()
    signs = []
    index = 0

    while index < len(words):
        match = find_longest_phrase(words, index)

        if match:
            phrase, length = match
            signs.append(SIGN_DICTIONARY[phrase])
            index += length
            continue

        # If the word has no word-level sign, try spelling it with letter
        # animations. Only use this fallback when every letter has a sequence.
        word = ''.join(ch for ch in words[index] if ch.isalpha())
        if word and all(find_npy_for_sign(letter) is not None for letter in word):
            signs.extend(list(word.upper()))
        else:
            print(
                f"WARNING: No word sign for '{words[index]}', "
                "and one or more letter animations are missing."
            )

        index += 1

    return signs


# ============================================================
# SHOW AVAILABLE SIGNS
# ============================================================

def show_available_signs():
    print("\n" + "=" * 60)
    print("AVAILABLE WORD AND LETTER SIGNS")
    print("=" * 60)

    found = []
    for landmark_root in LANDMARK_ROOTS:
        if not os.path.exists(landmark_root):
            continue

        for root, dirs, files in os.walk(landmark_root):
            for directory in dirs:
                folder = os.path.join(root, directory)
                try:
                    files_inside = os.listdir(folder)
                except OSError:
                    continue

                if any(name.lower().endswith(".npy") for name in files_inside):
                    kind = "LETTER" if landmark_root == ALPHABET_LANDMARK_ROOT else "WORD"
                    found.append((kind, directory))

    if not found:
        print("No .npy landmark sequences were found.")
        print("Word landmark folder:", LANDMARK_ROOT)
        print("Letter landmark folder:", ALPHABET_LANDMARK_ROOT)
        return

    for kind, name in sorted(set(found), key=lambda item: (item[0], item[1].lower())):
        print(f"[{kind}] {name}")

    print("=" * 60)


def read_next_text(prompt="Enter word/sentence: "):
    """Read terminal input without freezing the persistent OpenCV window."""
    if last_avatar_frame is None:
        return input(prompt)

    result = queue.Queue(maxsize=1)

    def read_from_terminal():
        try:
            result.put(input(prompt))
        except (EOFError, KeyboardInterrupt):
            result.put("exit")

    threading.Thread(target=read_from_terminal, daemon=True).start()

    while result.empty():
        if window_exit_requested:
            return "exit"

        if last_avatar_frame is not None:
            cv2.imshow(WINDOW_NAME, last_avatar_frame)

        key = cv2.waitKey(50) & 0xFF
        if key in (ord("q"), ord("Q"), 27):
            return "exit"

    return result.get()




# ============================================================
def normalize_recognized_speech(text):
    """Normalize common speech-recognition shortcuts before sign matching."""
    import re

    if not text:
        return ""

    normalized = text.lower().strip()
    normalized = re.sub(r"[,.!?;:]", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()

    # Common ASR shortcuts for phrases that exist in SIGN_DICTIONARY.
    phrase_corrections = [
        (r"\bhow\s+r\s+u\b", "how are you"),
        (r"\bhow\s+are\s+u\b", "how are you"),
        (r"\bhow\s+r\s+you\b", "how are you"),
        (r"\bhow\s+ya\b", "how are you"),
        (r"\bthank\s+u\b", "thank you"),
        (r"\bthanks\s+u\b", "thanks you"),
    ]

    for pattern, replacement in phrase_corrections:
        normalized = re.sub(pattern, replacement, normalized)

    return normalized


# VOICE INPUT → TEXT
# ============================================================

def listen_for_voice():
    """Capture one spoken sentence and return the recognized text."""
    if sr is None:
        print("\nVoice input is not installed.")
        print("Install it with: python -m pip install SpeechRecognition PyAudio")
        return None

    recognizer = sr.Recognizer()

    try:
        with sr.Microphone() as source:
            print("\nAdjusting microphone for background noise...")
            recognizer.adjust_for_ambient_noise(source, duration=0.6)
            print("Listening now. Speak your sentence...")
            audio = recognizer.listen(source, timeout=8, phrase_time_limit=12)

        print("Recognizing speech...")
        spoken_text = recognizer.recognize_google(audio, language="en-IN").strip()

        if spoken_text:
            print(f"\nRecognized voice: {spoken_text}")
            normalized_text = normalize_recognized_speech(spoken_text)
            if normalized_text != spoken_text.lower().strip():
                print(f"Normalized for sign mapping: {normalized_text}")
            return normalized_text

        print("No speech was recognized.")
        return None

    except sr.WaitTimeoutError:
        print("No speech detected before timeout. Try the voice command again.")
    except sr.UnknownValueError:
        print("Sorry, I couldn't understand that. Please try speaking clearly.")
    except sr.RequestError as error:
        print(f"Speech recognition service error: {error}")
        print("Check your internet connection and try again.")
    except OSError as error:
        print(f"Microphone error: {error}")
        print("Check that a microphone is connected and enabled.")
    except Exception as error:
        print(f"Voice input failed: {error}")

    return None


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print(
        "=" * 60
    )

    print(
        "       TEXT → ANIMATED ISL AVATAR"
    )

    print(
        "=" * 60
    )

    print()

    print("Word landmark directory:")
    print(LANDMARK_ROOT)
    print("Alphabet landmark directory:")
    print(ALPHABET_LANDMARK_ROOT)

    if not any(os.path.exists(path) for path in LANDMARK_ROOTS):
        print("\nERROR: Neither landmark directory exists.")
        return


    show_available_signs()


    print()
    print(
        "Choose a mode for each input:"
    )

    print(
        "  1 → letter-by-letter visualization"
    )

    print(
        "  2 → existing word-sign visualization"
    )

    print(
        "You can type voice at the text prompt to speak instead."
    )

    print(
        "Type signs at the mode prompt to list available animations."
    )

    print(
        "  exit  → close program"
    )

    print()
    print(
        "Avatar controls:"
    )

    print(
        "  SPACE → pause/play"
    )

    print(
        "  A     → previous frame"
    )

    print(
        "  D     → next frame"
    )

    print(
        "  Q/ESC → stop animation"
    )

    if len(sys.argv) > 1:
        requested_text = " ".join(sys.argv[1:])
        signs = convert_text_to_signs(requested_text)
        if not signs:
            print("No known signs found.")
            return
        for sign in signs:
            if not play_sign(sign):
                return
        cv2.destroyAllWindows()
        return


    while True:

        print()


        # Ask which visualization mode to use for this input.
        print("\nChoose visualization mode:")
        print("  1. Letter by letter (A → B → C)")
        print("  2. Word signs (existing word animations)")
        print("  Type exit to close the program.")

        try:
            mode_choice = read_next_text("Choose 1 or 2: ").strip().lower()

            if mode_choice == "exit":
                break
            if mode_choice == "signs":
                show_available_signs()
                continue
            if mode_choice not in ("1", "2"):
                print("Please choose 1 for letter-by-letter or 2 for word signs.")
                continue

            text = read_next_text("Enter text (or type voice to speak): ")

        except KeyboardInterrupt:
            print("\nProgram stopped.")
            break
        except EOFError:
            print()
            break

        # ----------------------------------------------------
        # VOICE INPUT (available in either mode)
        # ----------------------------------------------------

        if text.strip().lower() in ("voice", "v"):
            recognized_text = listen_for_voice()
            if not recognized_text:
                continue
            text = recognized_text

        # ----------------------------------------------------
        # EXIT
        # ----------------------------------------------------

        if text.strip().lower() == "exit":

            break


        # ----------------------------------------------------
        # SHOW SIGNS
        # ----------------------------------------------------

        if text.strip().lower() == "signs":

            show_available_signs()

            continue


        if not text.strip():

            continue


        # ----------------------------------------------------
        # MODE SELECTION
        # 1 = spell every alphabetic character using alphabet animations
        # 2 = use the existing word/phrase sign dictionary
        # ----------------------------------------------------

        stripped_text = text.strip()
        if mode_choice == "1":
            spelling = ''.join(character for character in stripped_text if character.isalpha()).upper()
            if not spelling:
                print("Please enter letters or a word to spell.")
                continue

            missing = [letter for letter in spelling if find_letter_npy(letter) is None]
            if missing:
                print("Missing alphabet animation(s):", ", ".join(sorted(set(missing))))
                print("Add a .npy sequence for each letter under:")
                print(f"  {ALPHABET_LANDMARK_ROOT}/<LETTER>/")
                continue
            signs = list(spelling)
        else:
            # Preserve existing word and phrase visualization.
            signs = convert_text_to_signs(stripped_text)

        if not signs:

            print()
            print(
                "No known signs found."
            )

            continue


        # ----------------------------------------------------
        # Display sequence
        # ----------------------------------------------------

        print()
        print(
            "=" * 60
        )

        print(
            "SIGN SEQUENCE"
        )

        print(
            "=" * 60
        )


        for number, sign in enumerate(
            signs,
            1
        ):

            print(
                f"{number}. {sign}"
            )


        print(
            "=" * 60
        )


        # ----------------------------------------------------
        # Play signs
        # ----------------------------------------------------

        should_continue = True


        for sign in signs:

            should_continue = play_sign(
                sign
            )


            if not should_continue:

                print()
                print(
                    "Avatar stopped by user."
                )

                break


    cv2.destroyAllWindows()


# ============================================================
# START
# ============================================================

if __name__ == "__main__":

    main()
    