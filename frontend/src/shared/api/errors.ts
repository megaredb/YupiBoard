import axios from "axios";
import { z } from "zod";

const validationDetailSchema = z.array(
  z.object({
    loc: z.array(z.union([z.string(), z.number()])),
    msg: z.string(),
  }),
);

const errorBodySchema = z.object({
  detail: z.unknown().optional(),
  code: z.string().optional(),
  extra: z.unknown().optional(),
});

/** The backend nests extra context under `extra`, e.g. `{ extra: { banned_until } }`. */
const banExtraSchema = z.object({ banned_until: z.string() });

/**
 * The only error shape the UI sees. `status` is `null` when no response arrived (offline,
 * timeout). `message` is kept for logging and must never be shown to users (ERR-2).
 */
export class ApiError extends Error {
  readonly status: number | null;
  readonly code: string | null;
  readonly bannedUntil: string | null;
  readonly fieldErrors?: Record<string, string>;

  constructor(options: {
    status: number | null;
    code: string | null;
    message: string;
    bannedUntil?: string | null;
    fieldErrors?: Record<string, string>;
  }) {
    super(options.message);
    this.name = "ApiError";
    this.status = options.status;
    this.code = options.code;
    this.bannedUntil = options.bannedUntil ?? null;
    this.fieldErrors = options.fieldErrors;
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

const ACCOUNT_BANNED_CODE = "account_banned";

/** The backend rejected the request because the account is banned (403 `account_banned`). */
export function isAccountBannedError(error: unknown): boolean {
  return toApiError(error).code === ACCOUNT_BANNED_CODE;
}

/** ISO timestamp until which the account is banned, when provided by the backend. */
export function getAccountBannedUntil(error: unknown): string | null {
  return toApiError(error).bannedUntil;
}

/** The server rejected specific fields; forms show these next to the fields, not as a banner. */
export function hasFieldErrors(error: unknown): boolean {
  return isApiError(error) && Boolean(error.fieldErrors);
}

function parseFieldErrors(detail: unknown): Record<string, string> | undefined {
  const parsed = validationDetailSchema.safeParse(detail);
  if (!parsed.success || parsed.data.length === 0) return undefined;
  return Object.fromEntries(parsed.data.map((item) => [String(item.loc.at(-1)), item.msg]));
}

function parseErrorBody(data: unknown): {
  detail: unknown;
  code: string | null;
  bannedUntil: string | null;
} {
  const body = errorBodySchema.safeParse(data);
  if (!body.success) return { detail: undefined, code: null, bannedUntil: null };
  return {
    detail: body.data.detail,
    code: body.data.code ?? null,
    bannedUntil: banExtraSchema.safeParse(body.data.extra).data?.banned_until ?? null,
  };
}

export function toApiError(error: unknown): ApiError {
  if (isApiError(error)) return error;
  if (!axios.isAxiosError(error)) {
    return new ApiError({ status: null, code: null, message: String(error) });
  }
  const response = error.response;
  if (!response) {
    return new ApiError({ status: null, code: error.code ?? null, message: error.message });
  }
  const { detail, code, bannedUntil } = parseErrorBody(response.data);
  return new ApiError({
    status: response.status,
    code,
    bannedUntil,
    message: typeof detail === "string" ? detail : error.message,
    fieldErrors: parseFieldErrors(detail),
  });
}
