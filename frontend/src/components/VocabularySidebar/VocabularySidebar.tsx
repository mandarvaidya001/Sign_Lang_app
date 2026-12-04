import { useState, useMemo } from "react";
import {
  Search,
  X,
  BookOpen,
  ChevronRight,
} from "lucide-react";
import {
  SUPPORTED_WORDS,
  getAlphabeticalWords,
  type SupportedWord,
} from "@/data/supportedWords";
import { ReferenceVideoModal } from "./ReferenceVideoModal";
import { cn } from "@/utils/cn";

interface VocabularySidebarProps {
  className?: string;
  isOpen: boolean;
}

export function VocabularySidebar({ className, isOpen }: VocabularySidebarProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedWord, setSelectedWord] = useState<SupportedWord | null>(() => {
    // Default to first word alphabetically
    const alpha = getAlphabeticalWords();
    return alpha[0] ?? null;
  });
  const [isVideoOpen, setIsVideoOpen] = useState(false);

  // Alphabetically sorted list
  const alphabeticalWords = useMemo(() => getAlphabeticalWords(), []);

  // Filtered by search query
  const filteredWords = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return alphabeticalWords;
    return alphabeticalWords.filter((w) =>
      w.name.toLowerCase().includes(query)
    );
  }, [searchQuery, alphabeticalWords]);

  return (
    <>
      {/* Main Sidebar Container */}
      <aside
        id="supported-words-sidebar"
        inert={!isOpen}
        aria-hidden={!isOpen}
        className={cn(
          "z-20 flex min-h-0 flex-col overflow-hidden transition-[width,transform,opacity] duration-200 ease-out motion-reduce:transition-none",
          // Desktop positioning: strictly constrained to parent container height
          "lg:relative lg:inset-y-auto lg:left-auto lg:flex lg:shrink-0",
          // Mobile / Small screen: slide-over drawer
          "absolute inset-y-4 left-4 w-[calc(100vw-32px)] sm:w-80",
          isOpen ? "translate-x-0 opacity-100 lg:w-72 xl:w-80" : "pointer-events-none -translate-x-[120%] opacity-0 lg:w-0 lg:translate-x-0",
          className
        )}
        aria-label="Supported Words Sidebar"
      >
        <div className="flex min-h-0 flex-1 w-full lg:w-72 xl:w-80 flex-col overflow-hidden rounded-2xl sm:rounded-3xl border border-white/10 bg-black/40 shadow-[0_20px_50px_rgba(0,0,0,0.6)] backdrop-blur-xl">
          {/* Header */}
          <div className="flex shrink-0 items-center justify-between border-b border-white/10 px-4 py-2.5 sm:px-5 sm:py-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl border border-white/10 bg-white/[0.06] text-emerald-400">
                <BookOpen className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-sm font-semibold tracking-tight text-white">
                  Supported Words
                </h2>
                <p className="text-[11px] text-white/50">
                  Model vocabulary
                </p>
              </div>
            </div>
            <span className="flex items-center justify-center rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2.5 py-0.5 text-xs font-semibold text-emerald-300">
              {SUPPORTED_WORDS.length}
            </span>
          </div>

          {/* Search Box */}
          <div className="shrink-0 border-b border-white/10 px-4 py-2">
            <div className="relative flex items-center">
              <Search className="pointer-events-none absolute left-3 h-3.5 w-3.5 text-white/40" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search vocabulary..."
                className="w-full rounded-xl border border-white/10 bg-white/[0.04] py-1.5 pl-9 pr-8 text-xs text-white placeholder-white/40 transition focus:border-emerald-500/50 focus:bg-white/[0.06] focus:outline-none focus:ring-1 focus:ring-emerald-500/30"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => setSearchQuery("")}
                  className="absolute right-2.5 flex h-4 w-4 items-center justify-center rounded-full text-white/40 hover:text-white"
                  title="Clear search"
                >
                  <X className="h-3 w-3" />
                </button>
              )}
            </div>
          </div>

          {/* Word List (Scrollable, constrained with min-h-0) */}
          <div className="flex-1 min-h-0 overflow-y-auto px-3 py-1.5 scrollbar-thin scrollbar-track-transparent scrollbar-thumb-white/10">
            {filteredWords.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-8 text-center">
                <p className="text-xs text-white/40">No words match "{searchQuery}"</p>
                <button
                  type="button"
                  onClick={() => setSearchQuery("")}
                  className="mt-2 text-xs text-emerald-400 hover:underline"
                >
                  Clear search
                </button>
              </div>
            ) : (
              <div className="flex flex-col gap-1">
                {filteredWords.map((word) => {
                  const isSelected = selectedWord?.id === word.id;
                  return (
                    <button
                      key={word.id}
                      type="button"
                      onClick={() => { setSelectedWord(word); setIsVideoOpen(true); }}
                      className={cn(
                        "group flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs transition-all duration-150",
                        isSelected
                          ? "border border-emerald-500/30 bg-emerald-500/15 font-medium text-emerald-200 shadow-[0_2px_12px_rgba(16,185,129,0.15)]"
                          : "border border-transparent text-white/70 hover:border-white/5 hover:bg-white/[0.04] hover:text-white"
                      )}
                    >
                      <div className="flex items-center gap-2 truncate">
                        <span
                          className={cn(
                            "flex h-5 w-5 shrink-0 items-center justify-center rounded-md text-[10px] font-semibold transition",
                            isSelected
                              ? "bg-emerald-400/25 text-emerald-200"
                              : "bg-white/[0.05] text-white/40 group-hover:text-white/70"
                          )}
                        >
                          {word.name.charAt(0).toUpperCase()}
                        </span>
                        <span className="truncate">{word.name}</span>
                      </div>

                      <div className="flex items-center gap-1.5 shrink-0">
                        <ChevronRight
                          className={cn(
                            "h-3.5 w-3.5 transition",
                            isSelected
                              ? "text-emerald-300 translate-x-0.5"
                              : "text-white/20 group-hover:text-white/40"
                          )}
                        />
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>


        </div>
      </aside>
      {isVideoOpen && selectedWord && (
        <ReferenceVideoModal key={selectedWord.id} word={selectedWord} onClose={() => setIsVideoOpen(false)} />
      )}
    </>
  );
}
