import { z } from "zod";
import { pageNumberSchema } from "@/features/events/schemas/catalog-search.schema";

export const EVENT_BOOKINGS_PAGE_SIZE = 10;

const PROMOTION_RETURNS = ["success", "cancelled"] as const;

/** `promotion` and `transaction_id` are set by the payment provider's redirect back to the event. */
export const eventDetailsSearchSchema = z.object({
  bookingsPage: pageNumberSchema,
  promotion: z.enum(PROMOTION_RETURNS).optional().catch(undefined),
  transaction_id: z.string().optional().catch(undefined),
});

export const EVENT_DETAILS_SEARCH_DEFAULTS = { bookingsPage: 1 } as const;
