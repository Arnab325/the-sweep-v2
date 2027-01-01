<<<<<<< HEAD

import { resolveApiBase } from "./api-base";

function getAuthErrorMessage(result: unknown, status: number): string {
  if (typeof result === "object" && result !== null && "detail" in result) {
    const detail = result.detail;

    if (typeof detail === "string") {
      return detail;
    }

    if (Array.isArray(detail)) {
      const messages = detail
        .map((item: unknown) => {
          if (typeof item !== "object" || item === null) {
            return "";
          }

          const field = "loc" in item && Array.isArray(item.loc)
            ? item.loc.at(-1)
            : null;
          const message = "msg" in item && typeof item.msg === "string"
            ? item.msg
            : "";

          if (!message) {
            return "";
          }

          return typeof field === "string"
            ? `${field}: ${message}`
            : message;
        })
        .filter(Boolean);

      if (messages.length > 0) {
        return messages.join(" ");
      }
    }

    if (
      typeof detail === "object" &&
      detail !== null &&
      "error" in detail &&
      typeof detail.error === "object" &&
      detail.error !== null &&
      "message" in detail.error &&
      typeof detail.error.message === "string"
    ) {
      return detail.error.message;
    }
  }

  if (
    typeof result === "object" &&
    result !== null &&
    "message" in result &&
    typeof result.message === "string"
  ) {
    return result.message;
  }

  return `Authentication failed (HTTP ${status}). Please check your details and try again.`;
}

export async function authRequest(
  endpoint: string,
  data?: Record<string, string>
) {
  const response = await fetch(
    `${resolveApiBase()}/api/v1/auth${endpoint}`,
    {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data ?? {}),
    }
  );

  const result = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(getAuthErrorMessage(result, response.status));
  }

  return result;
}

export async function checkSession() {
  const token = sessionStorage.getItem("sweep-access-token");

  if (!token) {
    return false;
  }

  const response = await fetch(
    `${resolveApiBase()}/api/v1/auth/me`,
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      credentials: "include",
      cache: "no-store",
    }
  );

  return response.ok;
}

export async function logoutRequest() {
  return authRequest("/logout");
}
=======

import { resolveApiBase } from "./api-base";

function getAuthErrorMessage(result: unknown, status: number): string {
  if (typeof result === "object" && result !== null && "detail" in result) {
    const detail = result.detail;

    if (typeof detail === "string") {
      return detail;
    }

    if (Array.isArray(detail)) {
      const messages = detail
        .map((item: unknown) => {
          if (typeof item !== "object" || item === null) {
            return "";
          }

          const field = "loc" in item && Array.isArray(item.loc)
            ? item.loc.at(-1)
            : null;
          const message = "msg" in item && typeof item.msg === "string"
            ? item.msg
            : "";

          if (!message) {
            return "";
          }

          return typeof field === "string"
            ? `${field}: ${message}`
            : message;
        })
        .filter(Boolean);

      if (messages.length > 0) {
        return messages.join(" ");
      }
    }

    if (
      typeof detail === "object" &&
      detail !== null &&
      "error" in detail &&
      typeof detail.error === "object" &&
      detail.error !== null &&
      "message" in detail.error &&
      typeof detail.error.message === "string"
    ) {
      return detail.error.message;
    }
  }

  if (
    typeof result === "object" &&
    result !== null &&
    "message" in result &&
    typeof result.message === "string"
  ) {
    return result.message;
  }

  return `Authentication failed (HTTP ${status}). Please check your details and try again.`;
}

export async function authRequest(
  endpoint: string,
  data?: Record<string, string>
) {
  const response = await fetch(
    `${resolveApiBase()}/api/v1/auth${endpoint}`,
    {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data ?? {}),
    }
  );

  const result = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(getAuthErrorMessage(result, response.status));
  }

  return result;
}

export async function checkSession() {
  const token = sessionStorage.getItem("sweep-access-token");

  if (!token) {
    return false;
  }

  const response = await fetch(
    `${resolveApiBase()}/api/v1/auth/me`,
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      credentials: "include",
      cache: "no-store",
    }
  );

  return response.ok;
}

export async function logoutRequest() {
  return authRequest("/logout");
}
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
