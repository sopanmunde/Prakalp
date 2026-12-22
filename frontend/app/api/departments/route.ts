import { NextResponse } from "next/server";
import { getFastApiUrl } from "@/lib/api-config";

const FASTAPI_URL = getFastApiUrl();

export async function GET() {
  try {
    const upstream = await fetch(`${FASTAPI_URL}/api/v1/auth/departments`, {
      headers: { "Content-Type": "application/json" },
      cache: "no-store",
    });
    const text = await upstream.text();
    return new NextResponse(text, {
      status: upstream.status,
      headers: { "Content-Type": upstream.headers.get("content-type") ?? "application/json" },
    });
  } catch {
    return NextResponse.json(
      { detail: `FastAPI backend is unreachable at ${FASTAPI_URL}.` },
      { status: 502 }
    );
  }
}

