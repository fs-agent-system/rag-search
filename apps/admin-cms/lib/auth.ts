import { cookies } from "next/headers";
import { ADMIN_COOKIE } from "./constants";

export function getAdminToken(): string {
  return process.env.HERMES_BRAIN_ADMIN_TOKEN ?? process.env.RAG_ADMIN_TOKEN ?? "";
}

export function isAuthenticated(): boolean {
  const expected = getAdminToken();
  const actual = cookies().get(ADMIN_COOKIE)?.value;
  return Boolean(expected && actual === expected);
}
