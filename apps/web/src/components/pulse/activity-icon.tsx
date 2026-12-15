import {
  Apple,
  Bed,
  Bike,
  BookOpen,
  Brain,
  Code,
  Coffee,
  Droplet,
  Dumbbell,
  Footprints,
  Heart,
  Languages,
  Leaf,
  type LucideIcon,
  Music,
  NotebookPen,
  Pill,
  Repeat,
  Wallet,
  Waves,
} from "lucide-react";

/**
 * Icons an activity can use. The key is stored in `routine_activities.icon`. These are
 * Lucide equivalents of the Material Symbols in the Stitch mockups.
 */
export const ACTIVITY_ICONS = {
  "book-open": BookOpen,
  dumbbell: Dumbbell,
  "notebook-pen": NotebookPen,
  brain: Brain,
  wallet: Wallet,
  droplet: Droplet,
  footprints: Footprints,
  waves: Waves,
  bike: Bike,
  apple: Apple,
  bed: Bed,
  coffee: Coffee,
  heart: Heart,
  pill: Pill,
  leaf: Leaf,
  music: Music,
  code: Code,
  languages: Languages,
} satisfies Record<string, LucideIcon>;

export type ActivityIconName = keyof typeof ACTIVITY_ICONS;

export function ActivityIcon({ name, className }: { name?: string | null; className?: string }) {
  const Icon = (name && ACTIVITY_ICONS[name as ActivityIconName]) || Repeat;
  return <Icon className={className} aria-hidden />;
}
