/** Swaps spaces for non-breaking ones so a short value (a date) never wraps in the middle. */
export function keepOnOneLine(text: string): string {
  return text.replaceAll(" ", "\u00A0");
}
