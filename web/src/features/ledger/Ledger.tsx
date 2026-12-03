import { motion, useReducedMotion } from "framer-motion";
import type { Release } from "../../shared/data/report";
import { rowDelay, standard } from "../../shared/theme/motion";
import styles from "./ledger.module.css";
import { STAGES, stages, statusText } from "./stages";

interface Props {
  release: Release;
  selected: string | null;
  onSelect: (id: string) => void;
}

export function Ledger({ release, selected, onSelect }: Props) {
  const reduce = useReducedMotion();
  const rows = release.items;
  return (
    <table className={styles.ledger} aria-label={`Change items in ${release.name}`}>
      <thead>
        <tr>
          <th scope="col" className={styles.itemCol}>
            Change item
          </th>
          {STAGES.map((s) => (
            <th key={s} scope="col" className={styles.stageCol}>
              {s}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((item, i) => {
          const marks = stages(item, release);
          const active = item.id === selected;
          return (
            <tr key={item.id} className={active ? styles.active : undefined}>
              <th scope="row" className={styles.itemCol}>
                <button type="button" className={styles.pick} aria-pressed={active} onClick={() => onSelect(item.id)}>
                  <span className={styles.key}>{item.key}</span>
                  <span className={styles.title}>{item.title.replace(/^CR-[A-Z]+-\d+: /, "")}</span>
                </button>
              </th>
              {marks.map((m, j) => (
                <td key={j} className={styles.cell}>
                  <motion.span
                    className={`${styles.mark} ${styles[m]}`}
                    initial={reduce ? false : { scaleX: 0 }}
                    animate={{ scaleX: 1 }}
                    transition={{ ...standard, delay: reduce ? 0 : rowDelay(i, rows.length) + j * 0.03 }}
                  />
                  <span className={styles.sr}>{statusText[m]}</span>
                </td>
              ))}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
