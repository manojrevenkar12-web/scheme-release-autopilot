import { useMemo, useState } from "react";
import { ItemDetail } from "../features/item/ItemDetail";
import { Ledger } from "../features/ledger/Ledger";
import { ReadinessPack } from "../features/readiness/ReadinessPack";
import { Results } from "../features/results/Results";
import type { Report } from "../shared/data/report";
import { useReport } from "../shared/data/report";
import { ErrorState, Loading } from "../shared/ui/states";
import styles from "./App.module.css";

const LANG: Record<string, string> = { en: "English", es: "Spanish", pt: "Portuguese" };

function Console({ report }: { report: Report }) {
  const releases = report.sample.releases;
  const [scheme, setScheme] = useState(releases[0]?.scheme ?? "");
  const release = releases.find((r) => r.scheme === scheme) ?? releases[0];
  const [picked, setPicked] = useState<Record<string, string>>({});
  const selectedId = release ? (picked[release.scheme] ?? release.items[0]?.id ?? null) : null;
  const item = useMemo(() => release?.items.find((i) => i.id === selectedId) ?? null, [release, selectedId]);
  if (!release) return <ErrorState message="the sample has no releases" onRetry={() => window.location.reload()} />;
  const person = release.items.filter((i) => i.needs_person.length > 0).length;

  return (
    <>

      <section className={styles.release} aria-labelledby="release-title">
        <nav className={styles.tabs} aria-label="Scheme releases">
          {releases.map((r) => (
            <button key={r.scheme} type="button" aria-current={r.scheme === release.scheme ? "page" : undefined} onClick={() => setScheme(r.scheme)}>
              {r.name}
            </button>
          ))}
        </nav>
        <div className={styles.releaseHead}>
          <h2 id="release-title">
            {release.items.length} change items, {release.items.length - person} proven from the rulebook, {person} with a person
          </h2>
          <p className={styles.lede}>
            {release.name}, version {release.version}, written in {LANG[release.lang] ?? release.lang}. Each row follows one change item from its clause to a
            traced, tested change.
          </p>
          <ul className={styles.legend}>
            <li>
              <span className={styles.kProven} /> done by the autopilot
            </li>
            <li>
              <span className={styles.kPerson} /> a person decides
            </li>
            <li>
              <span className={styles.kGap} /> missing link
            </li>
          </ul>
        </div>
        <div className={styles.grid}>
          <div className={styles.ledger}>
            <Ledger release={release} selected={selectedId} onSelect={(id) => setPicked((p) => ({ ...p, [release.scheme]: id }))} />
          </div>
          <div className={styles.detail}>
            <ItemDetail item={item} />
          </div>
        </div>
      </section>

      <ReadinessPack release={release} />
      <Results dev={report.dev} heldout={report.heldout} />
    </>
  );
}

export function App() {
  const [load, retry] = useReport();
  return (
    <div className={styles.page}>
      <header className={styles.top}>
        <h1>Scheme release autopilot</h1>
        <p>
          A payment scheme publishes its yearly changes. Every rule must become a tested change in every module that reads it, before the deadline, with the
          evidence to prove it.
        </p>
      </header>
      <main className={styles.main}>
        {load.state === "loading" && <Loading label="Loading the report" />}
        {load.state === "error" && <ErrorState message={load.message} onRetry={retry} />}
        {load.state === "ready" && <Console report={load.report} />}
      </main>
      <footer className={styles.footer}>
        <p>
          Everything here is simulated: rulebooks, code, the model, the people and their hours. The numbers compare designs under stated assumptions. Source:
          github.com/manojrevenkar12-web/scheme-release-autopilot
        </p>
      </footer>
    </div>
  );
}
