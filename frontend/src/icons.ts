// Category icons for item tiles. The game's own item art can't be shipped in this repo.
const ICON: Record<string, [string, string]> = {
  arrow: ["🏹", "#3b4a2a"], potion: ["🧪", "#3a2a4a"], bandage: ["🩹", "#4a2a2a"], food: ["🍲", "#4a3a22"],
  spell: ["✨", "#2a3550"], seed: ["🌱", "#2a4a2e"], ore: ["🔩", "#3a3f46"], wood: ["🪵", "#4a3524"],
  stone: ["🪨", "#3d3d3d"], cloth: ["🧶", "#4a2e40"], tool: ["⛏️", "#3a3a2a"], ring: ["💍", "#4a4222"],
  rune: ["🔷", "#22364a"], weapon: ["⚔️", "#43282a"], armor: ["🛡️", "#2a3a4a"], block: ["🧱", "#4a2f26"],
  decor: ["🪑", "#3a3226"], animal: ["🐾", "#3a3326"], consumable: ["💣", "#3a2a2a"], material: ["📦", "#353a40"],
};
export function iconFor(cat: string): [string, string] {
  return ICON[cat] ?? ["📦", "#30353c"];
}
