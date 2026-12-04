export interface SupportedWord {
  id: number;
  name: string;
  category: "animal" | "greeting";
  sampleImage: string | null;
  sampleVideo: string | null;
}

/**
 * Authoritative list of all 17 recognizable words from the trained BiLSTM+Attention model
 * (modules/words/models/word_labels.npy).
 * 
 * IDs match the exact model class indices (0 - 16).
 * Spacing, capitalization, and spelling are strictly preserved.
 */
export const SUPPORTED_WORDS: readonly SupportedWord[] = [
  { id: 0, name: "Alright", category: "greeting", sampleImage: null, sampleVideo: "/reference-videos/alright.mp4" },
  { id: 1, name: "Animal", category: "animal", sampleImage: null, sampleVideo: "/reference-videos/animal.mp4" },
  { id: 2, name: "Bird", category: "animal", sampleImage: null, sampleVideo: "/reference-videos/bird.mp4" },
  { id: 3, name: "Cat", category: "animal", sampleImage: null, sampleVideo: "/reference-videos/cat.mp4" },
  { id: 4, name: "Cow", category: "animal", sampleImage: null, sampleVideo: "/reference-videos/cow.mp4" },
  { id: 5, name: "Dog", category: "animal", sampleImage: null, sampleVideo: "/reference-videos/dog.mp4" },
  { id: 6, name: "Fish", category: "animal", sampleImage: null, sampleVideo: "/reference-videos/fish.mp4" },
  { id: 7, name: "Good Morning", category: "greeting", sampleImage: null, sampleVideo: "/reference-videos/good-morning.mp4" },
  { id: 8, name: "Good afternoon", category: "greeting", sampleImage: null, sampleVideo: "/reference-videos/good-afternoon.mp4" },
  { id: 9, name: "Good evening", category: "greeting", sampleImage: null, sampleVideo: "/reference-videos/good-evening.mp4" },
  { id: 10, name: "Good night", category: "greeting", sampleImage: null, sampleVideo: "/reference-videos/good-night.mp4" },
  { id: 11, name: "Hello", category: "greeting", sampleImage: null, sampleVideo: "/reference-videos/hello.mp4" },
  { id: 12, name: "Horse", category: "animal", sampleImage: null, sampleVideo: "/reference-videos/horse.mp4" },
  { id: 13, name: "How are you", category: "greeting", sampleImage: null, sampleVideo: "/reference-videos/how-are-you.mp4" },
  { id: 14, name: "Mouse", category: "animal", sampleImage: null, sampleVideo: "/reference-videos/mouse.mp4" },
  { id: 15, name: "Pleased", category: "greeting", sampleImage: null, sampleVideo: "/reference-videos/pleased.mp4" },
  { id: 16, name: "Thank you", category: "greeting", sampleImage: null, sampleVideo: "/reference-videos/thank-you.mp4" },
] as const;

/**
 * Helper to get words sorted alphabetically without modifying the original array or class IDs.
 */
export function getAlphabeticalWords(): SupportedWord[] {
  return [...SUPPORTED_WORDS].sort((a, b) =>
    a.name.localeCompare(b.name, undefined, { sensitivity: "base" })
  );
}
