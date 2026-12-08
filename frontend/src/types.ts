export type Status = "ok" | "grab" | "short";
export interface Where { place: string; qty: number }
export interface Part { name: string; carried: number; chests: number; where: Where[] }
export interface Row {
  label: string; group: string; min: number; carry: number;
  carried: number; chests: number; total: number; need: number; grab: number;
  status: Status; items: Part[];
}
export interface InvRow { id: string; name: string; carried: number; chests: number; category: string; max_stack: number; material: boolean; gathered: boolean; farm: boolean; where: Where[] }
export interface WatchDef { label: string; group: string; items: string[]; match: string[]; exclude: string[]; min: number; carry: number }
export interface CatalogItem { name: string; category: string }
export interface Snapshot {
  version: number; error: string | null; character: string | null; save_dir: string;
  files: { character: { file: string; saved_at: number } | null; world: { file: string; saved_at: number } | null };
  chests: number; summary: Record<Status, number>; watch: Row[]; inventory: InvRow[];
  parse_ms: number; built_at: number;
  blockers: Blockers; farming: Crop[]; gathered_out: { name: string; category: string }[];
  share_mode: "solo" | "host" | "client";
  remote?: { ok: boolean; error: string | null; host: string };
}
export interface Blockers {
  recipes: number; known_only: boolean;
  blocked: { name: string; station: string; short: Record<string, number> }[];
  raw: { name: string; have: number; need: number; blocks: string[]; farm: boolean }[];
}
export interface Crop {
  name: string; have: number; animal: boolean; source: string; need: number; blocks: string[]; had: boolean;
  seedling?: string; seedlings?: number; yields?: number; seedbed?: { name: string; qty: number; have: number }[];
}
