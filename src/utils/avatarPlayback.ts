import type { AvatarAnimation } from "../types/textToSign";

export type PlaybackStatus = "idle" | "loading" | "playing" | "paused" | "complete" | "error";
export interface PlaybackState {
  status: PlaybackStatus;
  image: string;
  sign: string;
  signIndex: number;
  frame: number;
  error: string;
}
export const idlePlayback: PlaybackState = { status: "idle", image: "", sign: "", signIndex: 0, frame: 0, error: "" };
export function frameDelay(animation: AvatarAnimation, speed: number, frame: number) {
  return 1000 / (animation.fps * speed) + (frame === animation.frames - 1 ? animation.final_frame_hold_ms : 0);
}

/** Sequential, load-aware playback: never skip frames to catch up to a clock. */
export class AvatarPlayback {
  private controller = new AbortController();
  private timer: ReturnType<typeof setTimeout> | undefined;
  private sequence: string[] = [];
  private animation: AvatarAnimation | null = null;
  private ready = false;
  private paused = false;
  private speed = 0.5;
  private state: PlaybackState = { ...idlePlayback };
  private load: (sign: string, signal: AbortSignal) => Promise<AvatarAnimation>;
  private decode: (src: string, signal: AbortSignal) => Promise<void>;
  private emit: (state: PlaybackState) => void;

  constructor(load: AvatarPlayback["load"], decode: AvatarPlayback["decode"], emit: AvatarPlayback["emit"]) {
    this.load = load; this.decode = decode; this.emit = emit;
  }
  private publish(update: Partial<PlaybackState>) { this.state = { ...this.state, ...update }; this.emit(this.state); }
  private cancelTimer() { if (this.timer !== undefined) clearTimeout(this.timer); this.timer = undefined; }
  dispose() { this.cancelTimer(); this.controller.abort(); }
  clear() {
    this.dispose(); this.sequence = []; this.animation = null; this.ready = false; this.paused = false;
    this.publish({ ...idlePlayback });
  }
  start(sequence: string[]) {
    this.clear(); this.controller = new AbortController(); this.sequence = [...sequence];
    if (sequence.length) void this.loadSign(0, this.controller.signal);
  }
  replay() { const sequence = [...this.sequence]; this.start(sequence); }
  setSpeed(speed: number) {
    if (![0.5, 0.75, 1].includes(speed)) return;
    this.speed = speed; this.cancelTimer(); this.schedule();
  }
  toggle() {
    if (!["playing", "paused", "loading"].includes(this.state.status)) return;
    this.paused = !this.paused; this.cancelTimer();
    this.publish({ status: this.paused ? "paused" : this.ready ? "playing" : "loading" });
    this.schedule();
  }
  private async loadSign(index: number, signal: AbortSignal) {
    this.ready = false; this.animation = null;
    this.publish({ signIndex: index, frame: 0, sign: this.sequence[index], status: this.paused ? "paused" : "loading" });
    try {
      const animation = await this.load(this.sequence[index], signal);
      if (signal.aborted) return;
      this.animation = animation;
      // Prefetch only the next sign; share any pending request with its playback.
      const next = this.sequence[index + 1];
      if (next) void this.load(next, signal).catch(() => undefined);
      await this.showFrame(0, signal);
    } catch (error) { this.fail(error, signal); }
  }
  private async showFrame(frame: number, signal: AbortSignal) {
    this.ready = false;
    try {
      const image = this.animation!.animation_frames[frame];
      await this.decode(image, signal);
      if (signal.aborted) return;
      this.ready = true;
      this.publish({ image, frame, status: this.paused ? "paused" : "playing" });
      this.schedule();
    } catch (error) { this.fail(error, signal); }
  }
  private schedule() {
    if (!this.ready || this.paused || !this.animation || this.controller.signal.aborted || this.state.status !== "playing") return;
    this.cancelTimer();
    this.timer = setTimeout(() => {
      this.timer = undefined;
      if (this.state.frame + 1 < this.animation!.frames) {
        void this.showFrame(this.state.frame + 1, this.controller.signal);
      } else if (this.state.signIndex + 1 < this.sequence.length) {
        void this.loadSign(this.state.signIndex + 1, this.controller.signal);
      } else {
        this.ready = false; this.publish({ status: "complete" });
      }
    }, frameDelay(this.animation, this.speed, this.state.frame));
  }
  private fail(error: unknown, signal: AbortSignal) {
    if (signal.aborted) return;
    this.dispose(); this.ready = false;
    this.publish({ status: "error", error: error instanceof Error ? error.message : "Unable to play this animation." });
  }
}

export function decodeAvatarFrame(src: string, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    const cleanup = () => { image.onload = null; image.onerror = null; signal.removeEventListener("abort", abort); };
    const abort = () => { cleanup(); image.src = ""; reject(new Error("Cancelled")); };
    image.onload = () => { cleanup(); resolve(); };
    image.onerror = () => { cleanup(); reject(new Error("An avatar frame could not be decoded. Please retry.")); };
    if (signal.aborted) return abort();
    signal.addEventListener("abort", abort, { once: true });
    image.src = src;
  });
}
