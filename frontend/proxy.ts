import { NextResponse, type NextRequest } from "next/server";

/**
 * Optimistic route protection: send visitors without a session hint to /login.
 * This is a UX convenience only; every API call is authorised by the backend.
 */
export function proxy(request: NextRequest) {
  if (!request.cookies.has("qc_session")) {
    const login = new URL("/login", request.url);
    login.searchParams.set("next", request.nextUrl.pathname);
    return NextResponse.redirect(login);
  }
  return NextResponse.next();
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/quizzes/:path*",
    "/documents/:path*",
    "/generations/:path*",
    "/attempts/:path*",
    "/history/:path*",
    "/profile/:path*",
  ],
};
