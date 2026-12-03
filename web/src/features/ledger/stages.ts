import type { Item, Release } from "../../shared/data/report";

export type Status = "proven" | "person" | "gap";
export const STAGES = ["Clause found", "Criteria proven", "Impact read", "Tests generated", "Traced"] as const;

export function stages(item: Item, release: Release): Status[] {
  const person = item.needs_person.length > 0;
  const has = item.criteria.length > 0;
  const gap = release.readiness.gaps.some((g) => g.item === item.id);
  const found = item.criteria.some((c) => c.clause === item.clause.id);
  return [
    found ? "proven" : "person",
    has && !person ? "proven" : "person",
    item.modules.length > 0 ? "proven" : "person",
    item.scenarios.length > 0 ? "proven" : "person",
    gap ? "gap" : has ? "proven" : "person",
  ];
}

export const statusText: Record<Status, string> = { proven: "done by the autopilot", person: "a person decides", gap: "missing link" };
