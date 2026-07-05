import "./globals.css";
import Link from "next/link";
import { isAuthenticated } from "../lib/auth";

const mainNav = [
  ["Wiki Recall", "/wiki-recall"],
  ["Wiki Pages", "/wiki-pages"],
  ["Source Ingest", "/source-ingest"],
  ["Patch Proposals", "/patch-proposals"],
  ["Wiki Lint", "/wiki-lint"],
  ["Claim Verification", "/claim-verification"],
  ["Audit/Metadata", "/audit-metadata"]
];

const legacyNav = [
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
        {authed ? (
          <div className="shell">
            <aside className="nav">
              <h1>Hermes Brain CMS</h1>
              <p className="nav-group">Wiki-first</p>
              {mainNav.map(([label, href]) => <Link key={href} href={href}>{label}</Link>)}
              <p className="nav-group">Legacy RAG</p>
              {legacyNav.map(([label, href]) => <Link key={href} href={href}>{label}</Link>)}
              <form action="/api/auth/logout" method="post"><button>Logout</button></form>
            </aside>
            <main>{children}</main>
          </div>
        ) : children}
      </body>
    </html>
  );
}
