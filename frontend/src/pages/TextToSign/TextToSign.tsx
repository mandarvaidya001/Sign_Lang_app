import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, Menu, Play, Pause, RotateCcw, Eraser, Languages, LoaderCircle } from "lucide-react";
import { Navbar } from "@/components/Navbar/Navbar";
import { AnimatedBackground } from "@/components/Background/AnimatedBackground";
import { Button } from "@/components/Button/Button";
import { AvatarVocabularySidebar } from "@/components/AvatarVocabularySidebar/AvatarVocabularySidebar";
import { AnimationCache, textToSign } from "@/services/textToSign";
import { AvatarPlayback, decodeAvatarFrame, idlePlayback } from "@/utils/avatarPlayback";
import type { SignToken, SupportedSign } from "@/types/textToSign";

export function TextToSign() {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [signs, setSigns] = useState<SupportedSign[]>([]);
  const [vocabularyLoading, setVocabularyLoading] = useState(true);
  const [vocabularyError, setVocabularyError] = useState("");
  const [retry, setRetry] = useState(0);
  const [converting, setConverting] = useState(false);
  const [error, setError] = useState("");
  const [skipped, setSkipped] = useState<SignToken[]>([]);
  const [sequence, setSequence] = useState<string[]>([]);
  const [speed, setSpeed] = useState(0.5);
  const [playback, setPlayback] = useState(idlePlayback);
  const player = useRef<AvatarPlayback | null>(null);
  const conversion = useRef<AbortController | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const cache = new AnimationCache();
    const instance = new AvatarPlayback((sign, signal) => cache.get(sign, signal), decodeAvatarFrame, setPlayback);
    player.current = instance;
    return () => { conversion.current?.abort(); instance.dispose(); cache.clear(); player.current = null; };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setVocabularyLoading(true); setVocabularyError("");
    textToSign.supported(controller.signal).then((items) => {
      if (!controller.signal.aborted) setSigns(items);
    }).catch(() => {
      if (!controller.signal.aborted) setVocabularyError("Cannot load supported signs. Check the backend connection.");
    }).finally(() => { if (!controller.signal.aborted) setVocabularyLoading(false); });
    return () => controller.abort();
  }, [retry]);

  const clear = () => {
    conversion.current?.abort(); conversion.current = null;
    player.current?.clear(); setText(""); setError(""); setSkipped([]); setSequence([]); setConverting(false);
    inputRef.current?.focus();
  };
  const convert = async () => {
    conversion.current?.abort(); player.current?.clear();
    const controller = new AbortController(); conversion.current = controller;
    setError(""); setSkipped([]); setSequence([]); setConverting(false);
    if (!text.trim()) { setError("Enter a supported word or phrase to convert."); return; }
    setConverting(true);
    try {
      const result = await textToSign.convert(text.trim(), controller.signal);
      if (controller.signal.aborted) return;
      const playable = result.token_details.filter((token) => token.status === "playable" && token.sign).map((token) => token.sign!);
      setSkipped(result.token_details.filter((token) => token.status !== "playable"));
      setSequence(playable);
      if (!playable.length) setError("No playable signs were found. Choose a sign from Supported Signs.");
      else player.current?.start(playable);
    } catch {
      if (!controller.signal.aborted) setError("Conversion failed. Check that the backend is running, then try again.");
    } finally { if (!controller.signal.aborted) setConverting(false); }
  };

  const busy = converting || playback.status === "loading";
  const canToggle = ["playing", "paused", "loading"].includes(playback.status);
  const status = converting ? "Converting text…" : playback.status === "loading" ? `Loading ${playback.sign}…`
    : playback.status === "playing" ? `Playing ${playback.sign}` : playback.status === "paused" ? `Paused · ${playback.sign}`
      : playback.status === "complete" ? "Playback complete" : playback.status === "error" ? "Playback failed" : "Ready to convert";

  return (
    <div className="relative flex h-svh w-full flex-col overflow-hidden">
      <AnimatedBackground subtle />
      <Navbar className="shrink-0 pl-16 sm:pl-20" right={<div className="flex items-center gap-2">
        <span className="hidden rounded-full border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs text-white/60 sm:block">Mode: Text-to-Sign Conversion</span>
        <button type="button" onClick={() => navigate("/select-mode")} className="flex items-center gap-1.5 rounded-full px-3 py-2 text-sm text-white/70 hover:bg-white/5"><ArrowLeft className="h-4 w-4" />Back</button>
      </div>} />
      <button type="button" onClick={() => setOpen((value) => !value)} aria-label={open ? "Hide supported signs" : "Show supported signs"} aria-controls="avatar-vocabulary" aria-expanded={open}
        className="absolute left-4 top-5 z-30 flex h-10 w-10 items-center justify-center rounded-xl border border-white/15 bg-black/40 text-emerald-400 backdrop-blur-md transition hover:border-emerald-400/40 sm:left-6"><Menu className="h-5 w-5" /></button>
      <div className="relative z-10 flex min-h-0 flex-1 overflow-hidden px-4 pb-4 pt-4 sm:px-6">
        <AvatarVocabularySidebar open={open} signs={signs} loading={vocabularyLoading} error={vocabularyError} onRetry={() => setRetry((value) => value + 1)} onSelect={(sign) => { setText(sign); inputRef.current?.focus(); }} />
        <main className="flex min-h-0 min-w-0 flex-1 flex-col items-center overflow-y-auto px-0 lg:px-4">
          <div className="my-auto w-full max-w-3xl py-2">
            <h1 className="mb-3 text-center text-lg font-medium tracking-tight text-white">Text-to-Sign Conversion</h1>
            <div className="relative mx-auto aspect-video w-full overflow-hidden rounded-2xl border border-white/10 bg-black/50 shadow-2xl">
              {playback.image ? <img src={playback.image} alt={`Avatar performing ${playback.sign}`} className="h-full w-full object-contain" />
                : <div className="flex h-full flex-col items-center justify-center gap-3 px-5 text-center text-white/50"><Languages className="h-10 w-10 text-emerald-400/70" /><p className="text-sm">Your sign animation will appear here.</p><p className="text-xs text-white/35">Enter supported words or phrases below.</p></div>}
              {busy && <div className="absolute inset-0 flex items-center justify-center bg-black/50"><LoaderCircle className="h-8 w-8 animate-spin text-emerald-400" aria-label="Loading animation" /></div>}
            </div>
            <div className="my-3 flex flex-wrap items-center justify-between gap-2 text-xs text-white/60">
              <span role="status" aria-live="polite">{status}</span>
              {sequence.length > 0 && <span>Sign {playback.signIndex + 1} of {sequence.length}</span>}
            </div>
            <form onSubmit={(event) => { event.preventDefault(); void convert(); }}>
              <label htmlFor="sign-text" className="sr-only">Text to convert into signs</label>
              <input id="sign-text" ref={inputRef} value={text} maxLength={2000} onChange={(event) => setText(event.target.value)} placeholder="Try: Hello Good Morning How are you Cat Thank you"
                className="w-full rounded-2xl border border-white/15 bg-white/[0.04] px-4 py-3 text-sm text-white placeholder:text-white/35 focus:border-emerald-400/50 focus:outline-none focus:ring-1 focus:ring-emerald-400/30" />
              <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
                <Button type="submit" variant="control" icon={<Languages className="h-4 w-4" />}>Convert</Button>
                <Button type="button" variant="control" disabled={!canToggle || converting} onClick={() => player.current?.toggle()} icon={playback.status === "paused" ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}>{playback.status === "paused" ? "Play" : "Pause"}</Button>
                <Button type="button" variant="control" disabled={!sequence.length || converting} onClick={() => player.current?.replay()} icon={<RotateCcw className="h-4 w-4" />}>Replay</Button>
                <Button type="button" variant="control" onClick={clear} icon={<Eraser className="h-4 w-4" />}>Clear</Button>
              </div>
              <div className="mt-1 flex justify-center">
                <label className="flex items-center gap-2 rounded-xl px-2 py-2 text-xs text-white/60">Speed
                  <select aria-label="Playback speed" value={speed} onChange={(event) => { const next = Number(event.target.value); setSpeed(next); player.current?.setSpeed(next); }} className="rounded-lg border border-white/15 bg-zinc-900 px-2 py-2 text-white">
                    <option value={0.5}>0.5× · Slow</option><option value={0.75}>0.75× · Moderate</option><option value={1}>1× · Original</option>
                  </select>
                </label>
              </div>
            </form>
            {(error || playback.error) && <p role="alert" className="mt-3 rounded-xl border border-red-400/20 bg-red-400/5 p-3 text-sm text-red-200">{error || playback.error}</p>}
            {skipped.length > 0 && <div className="mt-3 rounded-xl border border-amber-400/20 bg-amber-400/5 p-3 text-sm text-amber-100" role="status">
              <p className="font-medium">Skipped input</p><ul className="mt-1 space-y-1">{skipped.map((token, index) => <li key={index}>“{token.input}” — {token.status === "unavailable" ? "animation unavailable" : "unsupported word or phrase"}</li>)}</ul>
            </div>}
          </div>
        </main>
        <div aria-hidden="true" className={`hidden shrink-0 transition-[width] duration-200 motion-reduce:transition-none 2xl:block ${open ? "w-80" : "w-0"}`} />
      </div>
    </div>
  );
}
