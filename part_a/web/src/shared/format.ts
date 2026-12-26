/** `pending_approval` becomes `pending approval`. */
export function toWords(code: string): string {
  return code.replaceAll("_", " ");
}
