import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import type { SupportedWord } from "@/data/supportedWords";

interface ReferenceVideoModalProps {
  word: SupportedWord;
  onClose: () => void;
}

export function ReferenceVideoModal({ word, onClose }: ReferenceVideoModalProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const previousFocus = document.activeElement as HTMLElement | null;
    const video = videoRef.current;
    // Restore the source after React StrictMode's development cleanup cycle.
    if (video && word.sampleVideo) video.src = word.sampleVideo;
    closeRef.current?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      // Recognition shortcuts listen on window in the bubble phase.
      // Keep native video keyboard behavior while isolating this dialog.
      event.stopPropagation();
      if (event.key === "Escape") {
        event.preventDefault();
        onCloseRef.current();
      }
      if (event.key === "Tab") {
        const focusable = Array.from(dialogRef.current?.querySelectorAll<HTMLElement>(
          'button, video[controls]',
        ) ?? []);
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last?.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first?.focus();
        }
      }
    };
    window.addEventListener("keydown", handleKeyDown, true);
    return () => {
      window.removeEventListener("keydown", handleKeyDown, true);
      if (video) {
        video.pause();
        video.removeAttribute("src");
        video.load();
      }
      previousFocus?.focus();
    };
  }, [word.sampleVideo]);

  return createPortal(
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
      onClick={(event) => { if (event.target === event.currentTarget) onClose(); }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="reference-video-title"
        className="flex max-h-[calc(100svh-32px)] w-full max-w-3xl min-h-0 flex-col overflow-hidden rounded-2xl border border-emerald-400/20 bg-zinc-950 shadow-2xl"
      >
        <header className="flex shrink-0 items-center justify-between gap-4 border-b border-white/10 px-5 py-3">
          <div>
            <p className="text-xs text-emerald-400">Reference video</p>
            <h2 id="reference-video-title" className="text-lg font-semibold text-white">{word.name}</h2>
          </div>
          <button ref={closeRef} type="button" onClick={onClose} aria-label="Close reference video"
            className="rounded-full p-2 text-white/70 transition hover:bg-white/10 hover:text-white focus-visible:outline-emerald-400">
            <X className="h-5 w-5" />
          </button>
        </header>
        <div className="min-h-0 overflow-y-auto p-4">
          {word.sampleVideo && !failed ? (
            <video ref={videoRef} src={word.sampleVideo} controls playsInline preload="metadata"
              tabIndex={0} aria-label={`${word.name} sign reference`}
              onError={() => setFailed(true)}
              className="mx-auto block max-h-[calc(100svh-160px)] w-full rounded-lg bg-black object-contain" />
          ) : (
            <p role="alert" className="py-10 text-center text-sm text-white/70">
              {failed ? `Unable to load the reference video for ${word.name}. Please close and try again.`
                : `The reference video for ${word.name} is not available yet.`}
            </p>
          )}
        </div>
      </div>
    </div>,
    document.body,
  );
}
