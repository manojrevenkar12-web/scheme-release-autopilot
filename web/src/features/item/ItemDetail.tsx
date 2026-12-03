import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import type { Item } from "../../shared/data/report";
import { messageOf, num, ruleLabel, tagOf } from "../../shared/format";
import { quick } from "../../shared/theme/motion";
import { Empty } from "../../shared/ui/states";
import styles from "./item.module.css";

function Quoted({ text, quotes }: { text: string; quotes: string[] }) {
  const q = quotes.find((x) => text.includes(x));
  if (!q) return <p className={styles.clause}>{text}</p>;
  const [before, after] = [text.slice(0, text.indexOf(q)), text.slice(text.indexOf(q) + q.length)];
  return (
    <p className={styles.clause}>
      {before}
      <mark>{q}</mark>
      {after}
    </p>
  );
}

export function ItemDetail({ item }: { item: Item | null }) {
  const reduce = useReducedMotion();
  if (!item) return <Empty title="Choose a change item">Pick a row in the ledger to see its sentence, criteria, impact and tests.</Empty>;
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.article
        key={item.id}
        className={styles.detail}
        aria-labelledby="item-title"
        initial={reduce ? false : { opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        exit={reduce ? undefined : { opacity: 0, y: -4 }}
        transition={quick}
      >
        <header className={styles.head}>
          <p className={styles.key}>{item.key}</p>
          <h2 id="item-title">{item.title}</h2>
        </header>

        <section>
          <h3>The rulebook sentence ({item.clause.id})</h3>
          <Quoted text={item.clause.text} quotes={item.criteria.map((c) => c.quote)} />
        </section>

        <section>
          <h3>Acceptance criteria</h3>
          {item.criteria.length ? (
            <ul className={styles.criteria}>
              {item.criteria.map((c, i) => (
                <li key={i}>
                  <span className={styles.rule}>
                    {tagOf(c.element)} {ruleLabel[c.rule] ?? c.rule}
                    {c.value ? ` ${c.value}` : ""}
                    {c.conditional ? " when the postal address is present" : ""}
                  </span>
                  <code className={styles.path}>{c.element}</code>
                </li>
              ))}
            </ul>
          ) : (
            <p className={styles.muted}>None could be proven from the rulebook.</p>
          )}
          {item.needs_person.length > 0 && (
            <div className={styles.person} role="note">
              <p>A person writes the rest, because:</p>
              <ul>
                {item.needs_person.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </div>
          )}
        </section>

        <section>
          <h3>Impacted modules, read from the code</h3>
          {item.modules.length + item.possible_modules.length ? (
            <ul className={styles.modules}>
              {item.modules.map((m) => (
                <li key={m}>{m}</li>
              ))}
              {item.possible_modules.map((m) => (
                <li key={m} className={styles.possible} title="builds the path at runtime: confirm by reading the file">
                  {m} (to confirm)
                </li>
              ))}
            </ul>
          ) : (
            <p className={styles.muted}>Waiting for criteria.</p>
          )}
        </section>

        {item.gherkin.length > 0 && (
          <section>
            <h3>Story acceptance criteria</h3>
            <pre className={styles.gherkin}>{item.gherkin.join("\n").trim()}</pre>
          </section>
        )}

        {item.scenarios.length > 0 && (
          <section>
            <h3>Generated scenarios</h3>
            <table className={styles.scenarios}>
              <tbody>
                {item.scenarios.map((s, i) => (
                  <tr key={i}>
                    <td className={styles.kind}>{s.kind}</td>
                    <td>{s.title}</td>
                    <td className={s.expect === "accept" ? styles.accept : styles.reject}>{s.expect === "accept" ? "accepted" : "rejected"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        {item.test_message && item.criteria[0] && (
          <section>
            <h3>
              Test message, {messageOf(item.criteria[0].element)}, expected {item.test_message_expect === "accept" ? "accepted" : "rejected"}
            </h3>
            <pre className={styles.xml}>{item.test_message.replace(/></g, ">\n<")}</pre>
          </section>
        )}

        <footer className={styles.foot}>
          <p>
            Person hours on this item: <strong>{num(item.hours.autopilot)}</strong> with the autopilot, {num(item.hours.manual)} by hand.
          </p>
          <p>
            Ready for development on day {item.ready_day.autopilot}, against day {item.ready_day.manual} by hand.
          </p>
        </footer>
      </motion.article>
    </AnimatePresence>
  );
}
