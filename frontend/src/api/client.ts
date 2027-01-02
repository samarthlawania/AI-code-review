import axios, { AxiosError } from "axios";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number | null,
    readonly code: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface ErrorEnvelope {
  error?: { code?: string; message?: string };
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (axios.isAxiosError(error)) {
    const { response } = error as AxiosError<ErrorEnvelope>;
    if (!response) {
      return new ApiError("The API could not be reached.", null, "network_error");
    }
    const body = response.data?.error;
    return new ApiError(
      body?.message ?? `Request failed with status ${response.status}.`,
      response.status,
      body?.code ?? "http_error",
    );
  }
  return new ApiError(
    error instanceof Error ? error.message : "Unexpected error.",
    null,
    "unknown_error",
  );
}

export const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "/api/v1",
  timeout: 30_000,
});

http.interceptors.response.use(
  (response) => response,
  (error: unknown) => Promise.reject(toApiError(error)),
);
