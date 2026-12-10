function parseNumericParts(
  value: string,
  separator: string,
  expectedLength: number,
): number[] | null {
  const parts = value.split(separator).map(Number);
  if (parts.length < expectedLength) return null;
  const sliced = parts.slice(0, expectedLength);
  return sliced.every((part) => Number.isInteger(part)) ? sliced : null;
}

/**
 * Returns false for local wall-clock times that do not exist because of a spring
 * daylight-saving transition (e.g. 03:30 in Europe/Kyiv on DST start day; SRS 3.2 / BR-22).
 */
export function isValidLocalDateTime(date: string, time: string): boolean {
  if (!date || !time) return true;
  const dateParts = parseNumericParts(date, "-", 3);
  const timeParts = parseNumericParts(time, ":", 2);
  if (!dateParts || !timeParts) return false;
  const [year = 0, month = 0, day = 0] = dateParts;
  const [hour = 0, minute = 0] = timeParts;
  const constructed = new Date(year, month - 1, day, hour, minute, 0, 0);
  const actual = [
    constructed.getFullYear(),
    constructed.getMonth() + 1,
    constructed.getDate(),
    constructed.getHours(),
    constructed.getMinutes(),
  ];
  const expected = [year, month, day, hour, minute];
  return expected.every((val, index) => actual[index] === val);
}
