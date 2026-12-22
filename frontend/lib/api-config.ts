const RENDER_API_URL = "https://prakalp-ijxl.onrender.com";
const VERCEL_APP_URL = "https://prakalp-delta.vercel.app";

function clean(value: string | undefined): string | undefined {
  const trimmed = value?.trim().replace(/\/+$/, "");
  return trimmed || undefined;
}

export function isHosted(): boolean {
  return Boolean(process.env.VERCEL) || process.env.NODE_ENV === "production";
}

export function getFastApiUrl(): string {
  const configured = clean(process.env.FASTAPI_URL) ?? clean(process.env.NEXT_PUBLIC_API_URL);
  if (configured) {
    if (isHosted() && configured.includes("localhost")) return RENDER_API_URL;
    return configured;
  }
  return isHosted() ? RENDER_API_URL : "http://localhost:8000";
}

export function getAuthBaseUrl(baseUrl?: string): string {
  const configured = clean(process.env.AUTH_URL);
  if (configured) {
    if (isHosted() && configured.includes("localhost")) return VERCEL_APP_URL;
    return configured;
  }
  if (baseUrl && !(isHosted() && baseUrl.includes("localhost"))) return baseUrl.replace(/\/+$/, "");
  return isHosted() ? VERCEL_APP_URL : "http://localhost:3000";
}
