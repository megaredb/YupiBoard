import { toIsoDate } from "@/shared/lib/date/iso-date";

const DAY_MS = 86_400_000;
const MINUTE_STEP = 5;

interface PromotionEndInput {
  date: string;
  time: string;
}

export function toPromotedUntil({ date, time }: PromotionEndInput): Date {
  return new Date(`${date}T${time}`);
}

function toInput(moment: Date): PromotionEndInput {
  const hours = String(moment.getHours()).padStart(2, "0");
  const minutes = String(moment.getMinutes() - (moment.getMinutes() % MINUTE_STEP)).padStart(
    2,
    "0",
  );
  return { date: toIsoDate(moment), time: `${hours}:${minutes}` };
}

/** One day from now, but never past the start of the event. */
export function getDefaultPromotionEnd(
  eventStart: string,
  now: number = Date.now(),
): PromotionEndInput {
  return toInput(new Date(Math.min(now + DAY_MS, Date.parse(eventStart))));
}

export function getEventStartDate(eventStart: string): string {
  return toIsoDate(new Date(eventStart));
}
