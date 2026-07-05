import { NextRequest, NextResponse } from "next/server";
import { getAdminToken } from "../../../../lib/auth";
import { ADMIN_COOKIE } from "../../../../lib/constants";

export async function POST(request: NextRequest) {
  const form = await request.formData();
  const token = String(form.get("token") ?? "");
  const next = String(form.get("next") ?? "/dashboard");
  if (!getAdminToken() || token !== getAdminToken()) {
    return NextResponse.redirect(new URL(`/login?error=1&next=${encodeURIComponent(next)}`, request.url), 303);
  }
  const response = NextResponse.redirect(new URL(next, request.url), 303);
  response.cookies.set(ADMIN_COOKIE, token, { httpOnly: true, sameSite: "lax", secure: process.env.NODE_ENV === "production", path: "/" });
  return response;
}
