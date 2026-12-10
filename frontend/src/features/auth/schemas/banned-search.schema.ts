import { z } from "zod";

export const bannedSearchSchema = z.object({
  source: z.enum(["login", "session"]).optional().catch(undefined),
  until: z.string().optional().catch(undefined),
});
