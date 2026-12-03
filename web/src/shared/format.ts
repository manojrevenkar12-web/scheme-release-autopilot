export const pct = (x: number, digits = 0) => `${(100 * x).toFixed(digits)}%`;
export const num = (x: number, digits = 1) => x.toLocaleString("en-GB", { minimumFractionDigits: digits, maximumFractionDigits: digits });
export const eur = (x: number) => `€${Math.round(x).toLocaleString("en-GB")}`;
export const ruleLabel: Record<string, string> = {
  mandatory: "becomes mandatory",
  max_length: "maximum length",
  max_amount: "maximum amount",
  code_add: "code added",
  code_remove: "code removed",
  not_allowed: "no longer accepted",
};
export const tagOf = (element: string) => element.split("/").pop() ?? element;
export const messageOf = (element: string) => element.split(":")[0] ?? "";
