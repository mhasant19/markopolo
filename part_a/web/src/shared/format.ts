/** `pending_approval` becomes `pending approval`. */
export function toWords(code: string): string {
  return code.replaceAll("_", " ");
}

export function formatTime(time: string): string {
  return new Date(time).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });
}

export function formatBdt(amount: number): string {
  return `BDT ${amount.toLocaleString("en-US")}`;
}
