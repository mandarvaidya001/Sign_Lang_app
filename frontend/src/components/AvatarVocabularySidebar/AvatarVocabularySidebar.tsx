import { useMemo, useState } from "react";
import { BookOpen, Search, X } from "lucide-react";
import type { SupportedSign } from "@/types/textToSign";

interface Props {
  open: boolean;
  signs: SupportedSign[];
  loading: boolean;
  error: string;
  onSelect: (sign: string) => void;
  onRetry: () => void;
}

export function AvatarVocabularySidebar({ open, signs, loading, error, onSelect, onRetry }: Props) {
  const [query, setQuery] = useState("");
  const filtered = useMemo(() => signs.filter((item) => item.sign.toLowerCase().includes(query.trim().toLowerCase())), [signs, query]);
  return (
    <aside id="avatar-vocabulary" aria-label="Supported avatar signs" aria-hidden={!open} inert={!open}
      className={`absolute inset-y-4 left-4 z-20 flex min-h-0 w-[calc(100%-32px)] flex-col overflow-hidden transition-[width,transform,opacity] duration-200 motion-reduce:transition-none sm:w-80 lg:relative lg:inset-y-auto lg:left-auto lg:shrink-0 ${open ? "translate-x-0 opacity-100 lg:w-72 xl:w-80" : "pointer-events-none -translate-x-[120%] opacity-0 lg:w-0 lg:translate-x-0"}`}>
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-3xl border border-white/10 bg-zinc-950/95 shadow-2xl backdrop-blur-xl lg:w-72 lg:bg-black/40 xl:w-80">
        <div className="flex shrink-0 items-center justify-between gap-3 border-b border-white/10 px-4 py-3">
          <div className="flex items-center gap-2.5">
            <BookOpen className="h-5 w-5 text-emerald-400" />
            <div><h2 className="text-sm font-semibold text-white">Supported Signs</h2><p className="text-[11px] text-white/50">Avatar vocabulary</p></div>
          </div>
          <span className="rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2.5 py-0.5 text-xs text-emerald-300">{signs.length}</span>
        </div>
        <div className="relative m-3 shrink-0">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-white/40" />
          <input aria-label="Search supported signs" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search vocabulary…"
            className="w-full rounded-xl border border-white/10 bg-white/[0.04] py-2 pl-9 pr-8 text-xs text-white placeholder:text-white/40 focus:border-emerald-500/50 focus:outline-none" />
          {query && <button type="button" onClick={() => setQuery("")} aria-label="Clear search" className="absolute right-2 top-2 p-0.5 text-white/60"><X className="h-4 w-4" /></button>}
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto px-3 pb-3">
          {loading ? <p className="p-3 text-xs text-white/60" role="status">Loading supported signs…</p>
            : error ? <div className="p-3 text-sm text-white/70"><p role="alert">{error}</p><button type="button" onClick={onRetry} className="mt-3 text-emerald-400 underline">Retry</button></div>
            : filtered.length ? filtered.map((item) => <button key={item.sign} type="button" onClick={() => onSelect(item.sign)}
              className="mb-1 flex w-full items-center gap-2 rounded-xl border border-transparent px-3 py-2 text-left text-xs text-white/70 transition hover:border-white/10 hover:bg-white/[0.04] hover:text-emerald-200">
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-md bg-white/5 text-[10px]">{item.sign[0]}</span>{item.sign}
            </button>) : <p className="p-3 text-xs text-white/50">{signs.length ? "No signs match your search." : "No playable signs are currently available."}</p>}
        </div>
        <p className="shrink-0 border-t border-white/10 px-4 py-3 text-[11px] text-white/40">Select a sign to fill the text input.</p>
      </div>
    </aside>
  );
}
