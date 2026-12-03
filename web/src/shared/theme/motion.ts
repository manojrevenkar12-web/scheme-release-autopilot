import type { Transition } from "framer-motion";

export const easeOut: [number, number, number, number] = [0.2, 0, 0, 1];
export const standard: Transition = { duration: 0.26, ease: easeOut };
export const quick: Transition = { duration: 0.16, ease: easeOut };
/** The one orchestrated moment: ledger rows fill left to right, the whole sequence under 400 ms. */
export function rowDelay(index: number, rows: number): number {
  return Math.min(index * 0.012, 0.3 * (index / Math.max(1, rows)));
}
