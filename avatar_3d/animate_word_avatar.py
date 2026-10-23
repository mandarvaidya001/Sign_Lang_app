import os
import re
import math

try:
    import bpy
    import numpy as np
    from mathutils import Vector
except Exception:
    bpy = None
    np = None
    Vector = None


# ============================================================
# PATHS
# ============================================================

DEFAULT_PROJECT_ROOT = r"C:\Users\MGV\OneDrive\Desktop\Sign_Lang_app"


def find_project_root():
    candidates = [DEFAULT_PROJECT_ROOT]

    script_path = globals().get("__file__")
    if script_path:
        candidates.insert(
            0,
            os.path.abspath(os.path.join(os.path.dirname(script_path), ".."))
        )

    for candidate in candidates:
        landmark_root = os.path.join(candidate, "Dataset", "Words_Landmarks")
        if os.path.isdir(landmark_root):
            return candidate

    return DEFAULT_PROJECT_ROOT


PROJECT_ROOT = find_project_root()

LANDMARK_ROOT = os.path.join(
    PROJECT_ROOT,
    "Dataset",
    "Words_Landmarks"
)

AVATAR_BLEND_PATH = os.path.join(
    PROJECT_ROOT,
    "avatar_3d",
    "avatar.blend"
)


# ============================================================
# WORD / DATASET LOOKUP
# ============================================================

def normalize_name(value):
    if value is None:
        return ""

    text = str(value).lower().strip()
    text = text.replace(" ", "")
    text = text.replace("_", "")
    text = text.replace("-", "")
    text = re.sub(r"[^a-z]", "", text)
    return text


def normalize_input(value):
    if value is None:
        return ""

    text = str(value).lower().strip()
    text = text.replace("_", " ")
    text = text.replace("-", " ")
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def find_sign_folder(sign_name):
    target = normalize_name(sign_name)

    if not os.path.exists(LANDMARK_ROOT):
        return None

    for root, dirs, files in os.walk(LANDMARK_ROOT):
        for directory in dirs:
            if normalize_name(directory) == target:
                return os.path.join(root, directory)

    return None


def find_npy_for_sign(sign_name):
    folder = find_sign_folder(sign_name)

    if folder is None:
        return None

    candidates = []
    for filename in os.listdir(folder):
        if filename.lower().endswith(".npy"):
            candidates.append(os.path.join(folder, filename))

    if not candidates:
        return None

    candidates.sort(key=lambda x: x.lower())
    return candidates[0]


def resolve_word_to_npy(input_word=None):
    if input_word is None:
        input_word = input("Enter a word/sign name: ").strip()

    input_word = normalize_input(input_word)

    if not input_word:
        raise ValueError("No sign name entered.")

    npy_path = find_npy_for_sign(input_word)

    if npy_path is None:
        raise FileNotFoundError(
            f"No landmark file found for '{input_word}' in {LANDMARK_ROOT}"
        )

    return npy_path


def animate_sign_video(video_path, max_frames=None):
    """Retarget the landmark sequence belonging to one reference video."""
    if not os.path.isfile(video_path):
        raise FileNotFoundError(f"Reference video not found: {video_path}")

    sign_name = os.path.basename(os.path.dirname(os.path.abspath(video_path)))
    landmark_path = find_npy_for_sign(sign_name)
    if landmark_path is None:
        raise FileNotFoundError(
            f"No landmark sequence found for reference video sign '{sign_name}'"
        )

    if bpy is None:
        raise RuntimeError("This function must be run inside Blender.")

    bpy.context.scene["reference_sign_video"] = os.path.abspath(video_path)
    print(f"Reference video: {os.path.abspath(video_path)}")
    print(f"Reference landmarks: {landmark_path}")
    return animate_sign_word(sign_name, max_frames=max_frames)


# ============================================================
# BLENDER RIG HELPERS
# ============================================================

def find_armature():
    if bpy is None:
        return None

    for obj in bpy.data.objects:
        if obj.type == "ARMATURE":
            return obj

    return None


def bone_lookup(armature_obj):
    if armature_obj is None or not hasattr(armature_obj.data, "bones"):
        return {}

    lookup = {}
    for bone in armature_obj.data.bones:
        name = bone.name.lower()
        lookup[name] = bone
    return lookup


def mapped_bone_names():
    return {
        "left_upperarm": [
            "rp_sophia_animated_003_idling_upperarm_l",
            "upperarm_l",
            "upper_arm_l",
            "upper_arm.left",
            "upper_arm.l"
        ],
        "left_lowerarm": [
            "rp_sophia_animated_003_idling_lowerarm_l",
            "lowerarm_l",
            "lower_arm_l",
            "forearm_l",
            "forearm.left",
            "forearm.l"
        ],
        "left_hand": [
            "rp_sophia_animated_003_idling_hand_l",
            "hand_l",
            "hand_left",
            "left_hand"
        ],
        "right_upperarm": [
            "rp_sophia_animated_003_idling_upperarm_r",
            "upperarm_r",
            "upper_arm_r",
            "upper_arm.right",
            "upper_arm.r"
        ],
        "right_lowerarm": [
            "rp_sophia_animated_003_idling_lowerarm_r",
            "lowerarm_r",
            "lower_arm_r",
            "forearm_r",
            "forearm.right",
            "forearm.r"
        ],
        "right_hand": [
            "rp_sophia_animated_003_idling_hand_r",
            "hand_r",
            "hand_right",
            "right_hand"
        ],
        "spine": [
            "rp_sophia_animated_003_idling_spine_01",
            "rp_sophia_animated_003_idling_spine_02",
            "rp_sophia_animated_003_idling_spine_03",
            "spine_01",
            "spine_02",
            "spine_03",
            "spine"
        ],
        "neck": [
            "rp_sophia_animated_003_idling_neck",
            "neck"
        ],
        "head": [
            "rp_sophia_animated_003_idling_head",
            "head"
        ]
    }


def finger_bone_aliases(side, finger, segment):
    side = side.lower()
    suffix = "_l" if side == "left" else "_r"
    short_side = "left" if side == "left" else "right"
    return [
        f"rp_sophia_animated_003_idling_{finger}_{segment}{suffix}",
        f"{finger}_{segment}{suffix}",
        f"{finger}{segment}{suffix}",
        f"{finger}_{segment}.{short_side}",
        f"{finger}.{segment}.{short_side}",
    ]


def find_bone_by_alias(armature_obj, aliases):
    if armature_obj is None:
        return None

    lookup = bone_lookup(armature_obj)
    for alias in aliases:
        if alias.lower() in lookup:
            return lookup[alias.lower()]

    lowered = {k.lower(): k for k in lookup}
    for alias in aliases:
        key = alias.lower()
        for existing_name in lowered:
            if key in existing_name:
                return lookup[existing_name]
    return None


def set_bone_direction(armature_obj, pose_bone_name, start_point, end_point):
    if armature_obj is None:
        return

    if Vector is None:
        return

    try:
        pose_bone = armature_obj.pose.bones.get(pose_bone_name)
    except Exception:
        return

    if pose_bone is None:
        return

    v1 = Vector(start_point)
    v2 = Vector(end_point)
    direction = v2 - v1
    length = direction.length

    if length < 1e-6:
        return

    # Landmark points are in scene space; pose-bone matrices use armature space.
    direction = armature_obj.matrix_world.to_3x3().inverted() @ direction
    if direction.length < 1e-6:
        return

    # Rotate from the bone's current world direction. This preserves the rig's
    # parent-child hierarchy and avoids replacing Sofia's rest-pose roll.
    armature_matrix = armature_obj.matrix_world
    world_matrix = armature_matrix @ pose_bone.matrix
    current_direction = world_matrix.to_3x3() @ Vector((0.0, pose_bone.bone.length, 0.0))
    if current_direction.length < 1e-6:
        return

    delta = current_direction.normalized().rotation_difference(direction.normalized())
    rotated_world = delta.to_matrix().to_4x4() @ world_matrix
    rotated_world.translation = world_matrix.translation
    pose_bone.matrix = armature_matrix.inverted() @ rotated_world


def map_landmark(point, calibration=None):
    mapped = Vector(convert_point(point))
    if calibration is None:
        return np.array(mapped, dtype=np.float32)

    return np.array(
        calibration["anchor"]
        + (mapped - calibration["source_center"]) * calibration["scale"],
        dtype=np.float32
    )


def calibrate_landmarks(armature_obj, frame):
    pose = frame[0:99].reshape(33, 3)
    source_left = Vector(convert_point(pose[11]))
    source_right = Vector(convert_point(pose[12]))
    source_center = (source_left + source_right) / 2.0
    source_width = (source_right - source_left).length

    left_bone = find_bone_by_alias(
        armature_obj, mapped_bone_names()["left_upperarm"]
    )
    right_bone = find_bone_by_alias(
        armature_obj, mapped_bone_names()["right_upperarm"]
    )
    if left_bone is None or right_bone is None or source_width < 1e-6:
        raise RuntimeError("Could not calibrate Sofia's shoulder and arm bones.")

    left_shoulder = armature_obj.matrix_world @ Vector(left_bone.head_local)
    right_shoulder = armature_obj.matrix_world @ Vector(right_bone.head_local)
    anchor = (left_shoulder + right_shoulder) / 2.0
    rig_width = (right_shoulder - left_shoulder).length

    return {
        "anchor": anchor,
        "source_center": source_center,
        "scale": rig_width / source_width,
    }


def create_ik_target(name, location, size=0.12):
    target = bpy.data.objects.get(name)
    if target is None:
        target = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(target)
    else:
        target.animation_data_clear()
    target.empty_display_type = "SPHERE"
    target.empty_display_size = size
    target.location = location
    target.hide_render = True
    return target


def setup_arm_ik(armature_obj, side, target_location, pole_location):
    names = mapped_bone_names()
    lower = find_bone_by_alias(
        armature_obj, names[f"{side}_lowerarm"]
    )
    if lower is None:
        return None

    target = create_ik_target(f"SignIK_{side}_wrist", target_location)
    pole = create_ik_target(f"SignIK_{side}_elbow", pole_location, 0.08)
    pose_lower = armature_obj.pose.bones.get(lower.name)
    constraint = pose_lower.constraints.get(f"SignIK_{side}")
    if constraint is None:
        constraint = pose_lower.constraints.new(type="IK")
        constraint.name = f"SignIK_{side}"
    constraint.target = target
    constraint.pole_target = pole
    constraint.chain_count = 2
    constraint.influence = 1.0
    return target, pole


def build_ik_retargeter(armature_obj, first_frame):
    calibration = calibrate_landmarks(armature_obj, first_frame)
    pose = first_frame[0:99].reshape(33, 3)
    setups = {}
    for side, shoulder_index, elbow_index, wrist_index in (
        ("left", 11, 13, 15),
        ("right", 12, 14, 16),
    ):
        shoulder = map_landmark(pose[shoulder_index], calibration)
        elbow = map_landmark(pose[elbow_index], calibration)
        wrist = map_landmark(pose[wrist_index], calibration)
        upper = elbow - shoulder
        lower = wrist - elbow
        pole_direction = np.cross(upper, lower)
        pole_vector = Vector(pole_direction)
        if pole_vector.length < 1e-6:
            pole_vector = Vector((0.0, 0.0, 1.0))
        pole_vector.normalize()
        pole = Vector(elbow) + pole_vector * calibration["scale"]
        setups[side] = setup_arm_ik(armature_obj, side, wrist, pole)
    return calibration, setups


def update_ik_retargeter(armature_obj, frame, calibration, setups):
    pose = frame[0:99].reshape(33, 3)
    for side, shoulder_index, elbow_index, wrist_index in (
        ("left", 11, 13, 15),
        ("right", 12, 14, 16),
    ):
        if setups.get(side) is None:
            continue
        _, pole = setups[side]
        shoulder = Vector(map_landmark(pose[shoulder_index], calibration))
        elbow = Vector(map_landmark(pose[elbow_index], calibration))
        wrist = Vector(map_landmark(pose[wrist_index], calibration))
        target, _ = setups[side]
        target.location = wrist
        upper = elbow - shoulder
        lower = wrist - elbow
        pole_direction = upper.cross(lower)
        if pole_direction.length < 1e-6:
            pole_direction = Vector((0.0, 0.0, 1.0))
        pole_direction.normalize()
        pole.location = elbow + pole_direction * calibration["scale"]
        target.keyframe_insert(data_path="location", frame=bpy.context.scene.frame_current)
        pole.keyframe_insert(data_path="location", frame=bpy.context.scene.frame_current)


def pose_rig_from_landmarks(armature_obj, frame, calibration=None, drive_arms=True):
    if armature_obj is None:
        return

    if frame.shape[0] < 225:
        return

    pose = frame[0:99].reshape(33, 3)
    left_hand = frame[99:162].reshape(21, 3)
    right_hand = frame[162:225].reshape(21, 3)

    # Landmark mapping using MediaPipe skeleton indices.
    left_shoulder = map_landmark(pose[11], calibration)
    left_elbow = map_landmark(pose[13], calibration)
    left_wrist = map_landmark(pose[15], calibration)

    right_shoulder = map_landmark(pose[12], calibration)
    right_elbow = map_landmark(pose[14], calibration)
    right_wrist = map_landmark(pose[16], calibration)

    left_upper = find_bone_by_alias(armature_obj, mapped_bone_names()["left_upperarm"])
    left_lower = find_bone_by_alias(armature_obj, mapped_bone_names()["left_lowerarm"])
    left_hand_bone = find_bone_by_alias(armature_obj, mapped_bone_names()["left_hand"])

    right_upper = find_bone_by_alias(armature_obj, mapped_bone_names()["right_upperarm"])
    right_lower = find_bone_by_alias(armature_obj, mapped_bone_names()["right_lowerarm"])
    right_hand_bone = find_bone_by_alias(armature_obj, mapped_bone_names()["right_hand"])

    if drive_arms and left_upper is not None:
        set_bone_direction(armature_obj, left_upper.name, left_shoulder, left_elbow)
    if drive_arms and left_lower is not None:
        set_bone_direction(armature_obj, left_lower.name, left_elbow, left_wrist)
    if left_hand_bone is not None:
        left_palm = map_landmark(left_hand[9], calibration)
        set_bone_direction(armature_obj, left_hand_bone.name, left_wrist, left_palm)

    if drive_arms and right_upper is not None:
        set_bone_direction(armature_obj, right_upper.name, right_shoulder, right_elbow)
    if drive_arms and right_lower is not None:
        set_bone_direction(armature_obj, right_lower.name, right_elbow, right_wrist)
    if right_hand_bone is not None:
        right_palm = map_landmark(right_hand[9], calibration)
        set_bone_direction(armature_obj, right_hand_bone.name, right_wrist, right_palm)

    # Drive the individual finger chains from the hand landmarks.
    fingers = {
        "thumb": (1, 2, 3, 4),
        "index": (5, 6, 7, 8),
        "middle": (9, 10, 11, 12),
        "ring": (13, 14, 15, 16),
        "pinky": (17, 18, 19, 20),
    }
    for side, landmarks in (("left", left_hand), ("right", right_hand)):
        for finger, points in fingers.items():
            for segment, (start_index, end_index) in enumerate(zip(points, points[1:]), 1):
                bone = find_bone_by_alias(
                    armature_obj,
                    finger_bone_aliases(side, finger, segment)
                )
                if bone is not None:
                    start = map_landmark(landmarks[start_index], calibration)
                    end = map_landmark(landmarks[end_index], calibration)
                    set_bone_direction(armature_obj, bone.name, start, end)

    # Simple head/neck neutral pose.
    head_bone = find_bone_by_alias(armature_obj, mapped_bone_names()["head"])
    if head_bone is not None:
        pose_bone = armature_obj.pose.bones.get(head_bone.name)
        if pose_bone is not None:
            pose_bone.rotation_mode = 'XYZ'
            pose_bone.rotation_euler = (0.0, 0.0, 0.0)

    # Keep the rig usable even when only a fallback skeleton is present.
    try:
        bpy.context.view_layer.update()
    except Exception:
        pass


# ============================================================
# FALLBACK 3D SKELETON
# ============================================================

def create_joint(name, location, radius=0.07):
    if bpy is None:
        return None

    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=16,
        ring_count=8,
        radius=radius,
        location=location
    )
    obj = bpy.context.object
    obj.name = name
    return obj


def create_bone(name, start, end, radius=0.035):
    if bpy is None:
        return None

    start = np.array(start, dtype=float)
    end = np.array(end, dtype=float)
    direction = end - start
    length = np.linalg.norm(direction)

    if length < 1e-4:
        return None

    midpoint = (start + end) / 2

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=12,
        radius=radius,
        depth=length,
        location=midpoint
    )
    obj = bpy.context.object
    obj.name = name
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = direction / length
    return obj


def build_fallback_skeleton():
    if bpy is None:
        return

    joint_objects = []
    for i in range(33):
        joint_objects.append(create_joint(f"Pose_{i}", (0, 0, 0), 0.075))

    left_hand_objects = []
    for i in range(21):
        left_hand_objects.append(create_joint(f"LeftHand_{i}", (0, 0, 0), 0.045))

    right_hand_objects = []
    for i in range(21):
        right_hand_objects.append(create_joint(f"RightHand_{i}", (0, 0, 0), 0.045))

    pose_connections = [
        (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
        (11, 23), (12, 24), (23, 24), (23, 25), (25, 27),
        (24, 26), (26, 28), (27, 29), (29, 31), (28, 30), (30, 32)
    ]

    hand_connections = [
        (0, 1), (1, 2), (2, 3), (3, 4),
        (0, 5), (5, 6), (6, 7), (7, 8),
        (0, 9), (9, 10), (10, 11), (11, 12),
        (0, 13), (13, 14), (14, 15), (15, 16),
        (0, 17), (17, 18), (18, 19), (19, 20),
        (5, 9), (9, 13), (13, 17)
    ]

    pose_bones = []
    for index, (a, b) in enumerate(pose_connections):
        pose_bones.append((create_bone(f"PoseBone_{index}", (0, 0, 0), (0, 0, 0)), a, b))

    left_bones = []
    for index, (a, b) in enumerate(hand_connections):
        left_bones.append((create_bone(f"LeftBone_{index}", (0, 0, 0), (0, 0, 0)), a, b))

    right_bones = []
    for index, (a, b) in enumerate(hand_connections):
        right_bones.append((create_bone(f"RightBone_{index}", (0, 0, 0), (0, 0, 0)), a, b))

    return {
        "joint_objects": joint_objects,
        "left_hand_objects": left_hand_objects,
        "right_hand_objects": right_hand_objects,
        "pose_bones": pose_bones,
        "left_bones": left_bones,
        "right_bones": right_bones,
    }


def convert_point(point):
    x = float(point[0])
    y = float(point[1])
    z = float(point[2])
    # Sofia's imported rig uses the opposite vertical/depth orientation from
    # the procedural landmark skeleton.
    return (x * 3.0, z * 3.0, y * 3.0)


def update_fallback_pose(frame_data, skeleton):
    pose = frame_data[0:99].reshape(33, 3)
    left_hand = frame_data[99:162].reshape(21, 3)
    right_hand = frame_data[162:225].reshape(21, 3)

    joint_objects = skeleton["joint_objects"]
    left_hand_objects = skeleton["left_hand_objects"]
    right_hand_objects = skeleton["right_hand_objects"]
    pose_bones = skeleton["pose_bones"]
    left_bones = skeleton["left_bones"]
    right_bones = skeleton["right_bones"]

    pose_points = [convert_point(point) for point in pose]
    left_points = [convert_point(point) for point in left_hand]
    right_points = [convert_point(point) for point in right_hand]

    for idx, point in enumerate(pose_points):
        if joint_objects[idx] is not None:
            joint_objects[idx].location = point

    for idx, point in enumerate(left_points):
        if left_hand_objects[idx] is not None:
            left_hand_objects[idx].location = point

    for idx, point in enumerate(right_points):
        if right_hand_objects[idx] is not None:
            right_hand_objects[idx].location = point

    for obj, a, b in pose_bones:
        if obj is None:
            continue
        start = pose_points[a]
        end = pose_points[b]
        direction = np.array(end) - np.array(start)
        length = np.linalg.norm(direction)
        if length < 1e-4:
            continue
        midpoint = (np.array(start) + np.array(end)) / 2
        obj.location = midpoint
        obj.scale.z = length / 2
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = (direction / length).astype(np.float64).tolist()

    for obj, a, b in left_bones:
        if obj is None:
            continue
        start = left_points[a]
        end = left_points[b]
        direction = np.array(end) - np.array(start)
        length = np.linalg.norm(direction)
        if length < 1e-4:
            continue
        midpoint = (np.array(start) + np.array(end)) / 2
        obj.location = midpoint
        obj.scale.z = length / 2
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = (direction / length).astype(np.float64).tolist()

    for obj, a, b in right_bones:
        if obj is None:
            continue
        start = right_points[a]
        end = right_points[b]
        direction = np.array(end) - np.array(start)
        length = np.linalg.norm(direction)
        if length < 1e-4:
            continue
        midpoint = (np.array(start) + np.array(end)) / 2
        obj.location = midpoint
        obj.scale.z = length / 2
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = (direction / length).astype(np.float64).tolist()


# ============================================================
# MAIN BLENDER SCENE
# ============================================================

def build_scene_from_word(input_word):
    if bpy is None:
        raise RuntimeError("This script must be run inside Blender.")

    armature = find_armature()
    if armature is not None:
        print(f"Found armature in current scene: {armature.name}")
        return armature

    print("No armature found in the current Blender scene; using fallback 3D landmark avatar.")
    skeleton = build_fallback_skeleton()
    return skeleton


def animate_sign_word(input_word="Thank you", max_frames=None):
    if bpy is None:
        raise RuntimeError("This script must be run inside Blender.")

    npy_path = resolve_word_to_npy(input_word)
    sequence = np.load(npy_path)
    sequence = np.asarray(sequence, dtype=np.float32)

    if sequence.ndim != 2:
        raise ValueError(f"Expected 2D landmark sequence, got shape {sequence.shape}")

    if sequence.shape[1] != 225:
        raise ValueError(f"Expected 225 landmark features, got {sequence.shape[1]}")

    if max_frames is not None:
        sequence = sequence[:max_frames]

    print(f"Loaded landmark sequence for '{input_word}' with {len(sequence)} frames.")

    result = build_scene_from_word(input_word)

    if isinstance(result, dict):
        skeleton = result
        for frame_index in range(len(sequence)):
            print(f"Processing fallback frame {frame_index + 1}/{len(sequence)}")
            update_fallback_pose(sequence[frame_index], skeleton)
            for obj in skeleton["joint_objects"]:
                if obj is not None:
                    obj.keyframe_insert(data_path="location", frame=frame_index + 1)
            for obj in skeleton["left_hand_objects"]:
                if obj is not None:
                    obj.keyframe_insert(data_path="location", frame=frame_index + 1)
            for obj in skeleton["right_hand_objects"]:
                if obj is not None:
                    obj.keyframe_insert(data_path="location", frame=frame_index + 1)

        scene = bpy.context.scene
        scene.render.fps = 20
        scene.frame_start = 1
        scene.frame_end = len(sequence)
        print(f"Animation built for {input_word} using fallback avatar.")
        return

    armature = result
    print(f"Using armature-based avatar: {armature.name}")
    armature.animation_data_clear()

    scene = bpy.context.scene
    calibration, ik_setups = build_ik_retargeter(armature, sequence[0])
    ik_bone_names = set()
    for setup in ik_setups.values():
        if setup is None:
            continue
        for target in setup:
            if target is not None:
                target.animation_data_clear()
    for side in ("left", "right"):
        lower = find_bone_by_alias(armature, mapped_bone_names()[f"{side}_lowerarm"])
        upper = find_bone_by_alias(armature, mapped_bone_names()[f"{side}_upperarm"])
        if lower is not None:
            ik_bone_names.add(lower.name)
        if upper is not None:
            ik_bone_names.add(upper.name)

    for frame_index in range(len(sequence)):
        print(f"Processing rig frame {frame_index + 1}/{len(sequence)}")
        scene.frame_set(frame_index + 1)
        pose_rig_from_landmarks(
            armature,
            sequence[frame_index],
            calibration=calibration,
            drive_arms=False
        )
        update_ik_retargeter(
            armature,
            sequence[frame_index],
            calibration,
            ik_setups
        )
        for pose_bone in armature.pose.bones:
            if pose_bone.name in ik_bone_names:
                continue
            pose_bone.keyframe_insert(
                data_path="rotation_quaternion",
                frame=frame_index + 1
            )
        try:
            bpy.context.view_layer.update()
        except Exception:
            pass

    scene.render.fps = 20
    scene.frame_start = 1
    scene.frame_end = len(sequence)
    armature.show_in_front = False
    bpy.ops.object.select_all(action='DESELECT')
    armature.select_set(False)
    bpy.context.view_layer.objects.active = None
    print(f"Animation built for {input_word} using rigged avatar.")


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    try:
        word = None
        if len(os.sys.argv) > 1:
            word = os.sys.argv[1]
        else:
            word = "Thank you"
        animate_sign_word(word)
        print("Animation finished. Press Play in Blender to preview the sign.")
    except Exception as exc:
        print(f"ERROR: {exc}")
