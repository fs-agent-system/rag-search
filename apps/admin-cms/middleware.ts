import { NextRequest, NextResponse } from "next/server";
import { ADMIN_COOKIE } from "./lib/constants";

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  if (pathname.startsWith("/login") || pathname.startsWith("/api/auth") || pathname.startsWith("/_next")) {
    return NextResponse.next();
  }

  const expected = process.env.HERMES_BRAIN_ADMIN_TOKEN ?? process.env.RAG_ADMIN_TOKEN;
  const actual = request.cookies.get(ADMIN_COOKIE)?.value;
  if (!expected || actual !== expected) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.searchParams.set("next", pathname);
    return NextResponse.redirect(url);
  }

  return NextResponse.next();
}

export const config = { matcher: ["/((?!favicon.ico).*)"] };
