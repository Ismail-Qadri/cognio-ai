export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
  }
}

/** Calls the backend and throws an ApiError with a readable message if anything goes wrong. */
export async function callApi(path: string, options?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, options);
  } catch (error) {
    if (options?.signal?.aborted) throw error;
    throw new ApiError("Can't reach Cognio AI. Check your connection, then try again.");
  }
  if (response.ok) return response;

  const body = await response.json().catch(() => null);
  if (typeof body?.detail === "string") throw new ApiError(body.detail, response.status);
  if (response.status === 413) throw new ApiError("This file is too large.", 413);
  throw new ApiError(
    response.status >= 500
      ? "The Cognio AI server isn't responding. Try again in a minute."
      : "The server could not accept that request.",
    response.status,
  );
}

export function postJson(path: string, body: unknown, signal?: AbortSignal): Promise<Response> {
  return callApi(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}
