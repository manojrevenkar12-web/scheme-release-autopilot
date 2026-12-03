import type { Release } from "../../shared/data/report";
import styles from "./readiness.module.css";

export function ReadinessPack({ release }: { release: Release }) {
  const r = release.readiness;
  return (
    <section className={styles.pack} aria-labelledby="pack-title">
      <div className={styles.verdict} data-ready={r.ready}>
        <h2 id="pack-title">{r.ready ? "Ready for the change board" : "On hold"}</h2>
        <p>
          {r.traced_rows} criterion-module links traced to a story, a merged change and a passing test
          {r.reasons.length ? `; held because of ${r.reasons.join(" and ")}` : ""}.
        </p>
      </div>
      {r.gaps.length > 0 && (
        <table className={styles.gaps} aria-label="Trace gaps">
          <thead>
            <tr>
              <th scope="col">Change item</th>
              <th scope="col">Module</th>
              <th scope="col">Missing</th>
            </tr>
          </thead>
          <tbody>
            {r.gaps.map((g) => (
              <tr key={`${g.item}-${g.module}`}>
                <td>{g.item}</td>
                <td>{g.module}</td>
                <td className={styles.missing}>{g.missing}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <div>
        <h3>Release notes, only for complete chains</h3>
        <ul className={styles.notes}>
          {r.notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      </div>
      <p className={styles.aside}>This sample leaves one module unmerged and one quality gate red, so the pack shows a hold.</p>
    </section>
  );
}
