import { api } from "./api";
import type { AvatarAnimation, Conversion, SupportedSign } from "@/types/textToSign";

export const textToSign = {
  supported: async (signal: AbortSignal) => {
    const result = await api.get<{ success: boolean; dictionary: SupportedSign[] }>("/supported_signs", signal);
    if (!result?.success || !Array.isArray(result.dictionary)) throw new Error("Unable to load supported signs.");
    return result.dictionary.filter((item) => item.has_avatar_animation)
      .sort((a, b) => a.sign.localeCompare(b.sign));
  },
  convert: async (text: string, signal: AbortSignal) => {
    const result = await api.post<Conversion>("/text_to_sign", { text }, signal);
    if (!result?.success || !Array.isArray(result.token_details)) throw new Error(result?.error ?? "Unable to convert this text.");
    return result;
  },
};

/** Encoded JPEGs only: at most eight signs / 16 MiB of characters. */
export class AnimationCache {
  private entries = new Map<string, AvatarAnimation>();
  private pending = new Map<string, { signal: AbortSignal; promise: Promise<AvatarAnimation> }>();
  private bytes = 0;

  async get(sign: string, signal: AbortSignal): Promise<AvatarAnimation> {
    if (signal.aborted) throw new Error("Cancelled");
    const cached = this.entries.get(sign);
    if (cached) {
      this.entries.delete(sign);
      this.entries.set(sign, cached);
      return cached;
    }
    const pending = this.pending.get(sign);
    if (pending && !pending.signal.aborted) return pending.promise;
    const promise = this.fetch(sign, signal);
    this.pending.set(sign, { signal, promise });
    try { return await promise; }
    finally { if (this.pending.get(sign)?.promise === promise) this.pending.delete(sign); }
  }

  private async fetch(sign: string, signal: AbortSignal) {
    const data = await api.get<AvatarAnimation>(`/avatar_sign?sign=${encodeURIComponent(sign)}&animation=true`, signal);
    if (signal.aborted) throw new Error("Cancelled");
    if (!data?.success || !Array.isArray(data.animation_frames) || data.frames !== data.animation_frames.length
      || data.frames < 1 || data.frames > 300 || !Number.isFinite(data.fps) || data.fps <= 0
      || !Number.isFinite(data.final_frame_hold_ms) || data.final_frame_hold_ms < 0
      || data.canvas_size?.[0] !== 1280 || data.canvas_size?.[1] !== 720
      || !data.animation_frames.every((frame) => frame.startsWith("data:image/jpeg;base64,"))) {
      throw new Error(`Invalid animation response for ${sign}.`);
    }
    const size = this.size(data);
    if (size > 16 * 1024 * 1024) throw new Error("Animation is too large to load safely.");
    while (this.entries.size && (this.entries.size >= 8 || this.bytes + size > 16 * 1024 * 1024)) {
      const oldest = this.entries.keys().next().value!;
      this.bytes -= this.size(this.entries.get(oldest)!);
      this.entries.delete(oldest);
    }
    this.entries.set(sign, data);
    this.bytes += size;
    return data;
  }

  private size(data: AvatarAnimation) { return data.animation_frames.reduce((sum, frame) => sum + frame.length, 0); }
  clear() { this.entries.clear(); this.pending.clear(); this.bytes = 0; }
}
