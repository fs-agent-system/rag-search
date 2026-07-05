import "./globals.css";
import Link from "next/link";
import { isAuthenticated } from "../lib/auth";

const nav = [
  ["Dashboard", "/dashboard"],
  ["Index Jobs", "/index-jobs"],
  ["Search Inspector", "/search-inspector"],
  ["Logs", "/logs"],
  ["Integrations", "/integrations"],
  ["Settings", "/settings"]
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  const authed = isAuthenticated();
  return (
    <html lang="vi">
      <body>
        {authed ? <div className="shell"><aside className="nav"><h1>RAG Admin CMS</h1>{nav.map(([label, href]) => <Link key={href} href={href}>{label}</Link>)}<form action="/api/auth/logout" method="post"><button>Logout</button></form></aside><main>{children}</main></div> : children}
      </body>
    </html>
  );
}
