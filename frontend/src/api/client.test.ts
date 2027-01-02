import { AxiosError, type AxiosResponse } from "axios";
import { describe, expect, it } from "vitest";
import { ApiError, toApiError } from "./client";

function axiosError(status: number, data: unknown): AxiosError {
  const response = { status, data } as AxiosResponse;
  return new AxiosError("failed", "ERR_BAD_REQUEST", undefined, undefined, response);
}

describe("toApiError", () => {
  it("uses the message and code of the API error envelope", () => {
    const error = toApiError(
      axiosError(409, { error: { code: "conflict", message: "Already connected." } }),
    );

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ message: "Already connected.", status: 409, code: "conflict" });
  });

  it("falls back to the status when the body has no envelope", () => {
    expect(toApiError(axiosError(500, "<html>"))).toMatchObject({
      message: "Request failed with status 500.",
      code: "http_error",
    });
  });

  it("reports network failures", () => {
    expect(toApiError(new AxiosError("Network Error"))).toMatchObject({
      status: null,
      code: "network_error",
    });
  });

  it("passes through existing ApiErrors and wraps anything else", () => {
    const original = new ApiError("x", 400, "bad_request");
    expect(toApiError(original)).toBe(original);
    expect(toApiError(new Error("boom")).message).toBe("boom");
  });
});
