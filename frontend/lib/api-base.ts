const DEFAULT_API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "";

const LOOPBACK_HOSTS = new Set(["localhost", "127.0.0.1", "[::1]"]);

export function resolveApiBase(configuredBase?: string): string {
  let apiBase = configuredBase ?? DEFAULT_API_BASE;

  if (typeof window !== "undefined" && configuredBase === undefined) {
    apiBase = window.localStorage.getItem("sweep-api-base") || apiBase;
  }

  apiBase = apiBase.trim().replace(/\/$/, "");
  if (!apiBase) return "";

  try {
    const hostname = new URL(apiBase).hostname.toLowerCase();
    if (LOOPBACK_HOSTS.has(hostname)) return "";
  } catch {
    return apiBase;
  }

  return apiBase;
}
