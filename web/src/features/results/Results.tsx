import { useState } from "react";
import type { Study } from "../../shared/data/report";
import { eur, num, pct } from "../../shared/format";
import { Empty } from "../../shared/ui/states";
import styles from "./results.module.css";

const MAIN = ["manual", "copilot", "autopilot"];
const SAFEGUARDS = ["autopilot", "no_quote_check", "model_impact", "model_tests", "no_trace_gate"];
const LANG: Record<string, string> = { en: "English", es: "Spanish", pt: "Portuguese" };

function Bars({ study }: { study: Study }) {
  const max = Math.max(...MAIN.map((k) => study.designs[k]?.escaped_per_100 ?? 0), 1);
  return (
    <figure className={styles.bars} aria-label="Defects reaching production per 100 change items">
      {MAIN.map((k) => {
        const d = study.designs[k];
        if (!d) return null;
        return (
          <div key={k} className={styles.bar} data-us={k === "autopilot"}>
            <span className={styles.barLabel}>{d.label}</span>
            <span className={styles.barTrack}>
              <span className={styles.barFill} style={{ width: `${(100 * d.escaped_per_100) / max}%` }} />
            </span>
            <span className={styles.barValue}>{num(d.escaped_per_100)}</span>
          </div>
        );
      })}
      <figcaption>Defects reaching production per 100 change items (a defect is one module handling one rule wrong)</figcaption>
    </figure>
  );
}

function StudyView({ study }: { study: Study }) {
  return (
    <div className={styles.study}>
      <Bars study={study} />
      <table className={styles.table} aria-label={`Seeds ${study.seeds.join(", ")}: ${study.items} change items`}>
        <thead>
          <tr>
            <th scope="col">Design</th>
            <th scope="col">Defects / 100 items</th>
            <th scope="col">Wrong criteria / 100</th>
            <th scope="col">Person hours per item</th>
            <th scope="col">Late for development</th>
            <th scope="col">Traced end to end</th>
            <th scope="col">Cost / 100 items</th>
          </tr>
        </thead>
        <tbody>
          {MAIN.map((k) => {
            const d = study.designs[k];
            const ci = study.ci[k];
            if (!d || !ci) return null;
            return (
              <tr key={k} data-us={k === "autopilot"}>
                <th scope="row">{d.label}</th>
                <td>
                  {num(d.escaped_per_100)} <small>{`${num(ci.escaped_per_100[0])}–${num(ci.escaped_per_100[1])}`}</small>
                </td>
                <td>{num(d.wrong_criteria_per_100)}</td>
                <td>{num(d.hours_per_item)}</td>
                <td>{pct(d.late_share)}</td>
                <td>{pct(d.traced_share)}</td>
                <td>{eur(d.eur_per_100)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <div className={styles.pair}>
        <div>
          <h3>Gates, fixed on the development seeds</h3>
          <ul className={styles.gates}>
            {study.gates.platform.map((g) => (
              <li key={g.gate} data-pass={g.pass}>
                <span>{g.pass ? "pass" : "fail"}</span> {g.gate}: {g.value} ({g.op} {g.limit})
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3>What each safeguard buys</h3>
          <table className={styles.small}>
            <thead>
              <tr>
                <th scope="col">Design</th>
                <th scope="col">Defects / 100</th>
                <th scope="col">Wrong criteria / 100</th>
              </tr>
            </thead>
            <tbody>
              {SAFEGUARDS.map((k) => {
                const d = study.designs[k];
                return d ? (
                  <tr key={k}>
                    <th scope="row">{d.label}</th>
                    <td>{num(d.escaped_per_100)}</td>
                    <td>{num(d.wrong_criteria_per_100)}</td>
                  </tr>
                ) : null;
              })}
            </tbody>
          </table>
        </div>
      </div>

      <div>
        <h3>By rulebook language</h3>
        <table className={styles.small}>
          <thead>
            <tr>
              <th scope="col">Language</th>
              <th scope="col">Items</th>
              <th scope="col">Proven from the quote</th>
              <th scope="col">Written by a person</th>
              <th scope="col">Defects / 100</th>
            </tr>
          </thead>
          <tbody>
            {study.by_language.map((l) => (
              <tr key={l.lang}>
                <th scope="row">{LANG[l.lang] ?? l.lang}</th>
                <td>{l.items}</td>
                <td>{pct(l.verified_share)}</td>
                <td>{pct(l.person_share)}</td>
                <td>{num(l.escaped_per_100)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function Results({ dev, heldout }: { dev: Study; heldout: Study | null }) {
  const [split, setSplit] = useState<"dev" | "heldout">("dev");
  return (
    <section className={styles.results} aria-labelledby="results-title">
      <div className={styles.head}>
        <h2 id="results-title">Measured against the alternatives, on the same simulated luck</h2>
        <div className={styles.switch} role="group" aria-label="Which seeds">
          <button type="button" aria-pressed={split === "dev"} onClick={() => setSplit("dev")}>
            Development seeds
          </button>
          <button type="button" aria-pressed={split === "heldout"} onClick={() => setSplit("heldout")}>
            Held-out seeds, run once
          </button>
        </div>
      </div>
      {split === "dev" ? (
        <StudyView study={dev} />
      ) : heldout ? (
        <StudyView study={heldout} />
      ) : (
        <Empty title="The held-out seeds have not been run">Run python -m sra.cli run heldout once, then regenerate the report.</Empty>
      )}
    </section>
  );
}
