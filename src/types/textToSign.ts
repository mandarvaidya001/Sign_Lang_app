export interface SupportedSign {
  phrase: string;
  sign: string;
  has_avatar_animation: boolean;
}

export interface SignToken {
  input: string;
  sign: string | null;
  status: "playable" | "unavailable" | "unsupported";
}

export interface Conversion {
  success: boolean;
  error?: string;
  matched_signs: string[];
  token_details: SignToken[];
}

export interface AvatarAnimation {
  success: boolean;
  sign: string;
  frames: number;
  fps: number;
  canvas_size: [number, number];
  final_frame_hold_ms: number;
  animation_frames: string[];
}
