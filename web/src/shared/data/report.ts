import { useCallback, useEffect, useState } from "react";

export interface DesignMetrics {
  label: string;
  items: number;
  escaped_per_100: number;
  escaped_items_share: number;
  wrong_criteria_per_100: number;
  missed_modules_per_100: number;
  hours_per_item: number;
  late_share: number;
  median_ready_day: number;
  traced_share: number;
  false_note_claims: number;
  person_share: number;
  verified_share: number;
  eur_per_100: number;
}

export interface Gate {
  gate: string;
  metric: string;
  value: number;
  op: string;
  limit: number;
  pass: boolean;
}

export interface LanguageRow {
  lang: string;
  items: number;
  verified_share: number;
  person_share: number;
  escaped_per_100: number;
  hours_per_item: number;
}

export interface Study {
  split: string;
  seeds: number[];
  items: number;
  rules: number;
  releases: number;
  designs: Record<string, DesignMetrics>;
  ci: Record<string, { escaped_per_100: [number, number]; hours_per_item: [number, number] }>;
  by_language: LanguageRow[];
  gates: { platform: Gate[]; platform_pass: boolean };
}

export interface Criterion {
  rule: string;
  element: string;
  value: string | null;
  conditional: boolean;
  clause: string;
  quote: string;
}

export interface Item {
  id: string;
  key: string;
  title: string;
  clause: { id: string; text: string };
  criteria: Criterion[];
  needs_person: string[];
  modules: string[];
  possible_modules: string[];
  gherkin: string[];
  scenarios: { kind: string; title: string; expect: string }[];
  test_message: string | null;
  test_message_expect: string | null;
  hours: { autopilot: number; manual: number };
  ready_day: { autopilot: number; manual: number };
  escaped: { autopilot: number; manual: number };
}

export interface Release {
  scheme: string;
  name: string;
  version: string;
  lang: string;
  window_days: number;
  items: Item[];
  readiness: {
    ready: boolean;
    reasons: string[];
    gaps: { item: string; module: string; missing: string }[];
    traced_rows: number;
    notes: string[];
  };
}

export interface Report {
  dev: Study;
  heldout: Study | null;
  sample: { seed: number; split: string; releases: Release[] };
}

export type Load = { state: "loading" } | { state: "error"; message: string } | { state: "ready"; report: Report };

export function useReport(url = "./data/report.json"): [Load, () => void] {
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  useEffect(() => {
    let live = true;
    setLoad({ state: "loading" });
    fetch(url)
      .then(async (r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        const body = (await r.json()) as Report;
        if (!body.dev || !body.sample) throw new Error("the report has no development study or sample release");
        if (live) setLoad({ state: "ready", report: body });
      })
      .catch((e: unknown) => {
        if (live) setLoad({ state: "error", message: e instanceof Error ? e.message : String(e) });
      });
    return () => {
      live = false;
    };
  }, [url, attempt]);
  return [load, retry];
}
