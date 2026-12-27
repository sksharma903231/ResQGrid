import type { ReactNode } from "react";
import Link from "next/link";
import "./style.css";

export default function Layout({children}: {children: ReactNode}) {
  return <html lang="en"><body>
    <nav className="command-nav" aria-label="Workspaces">
      <Link href="/command" className="command-brand">ResQGrid</Link>
      <Link href="/">Incidents</Link><Link href="/joint">Dispatch</Link>
      <Link href="/coverage">Coverage</Link><Link href="/traffic">Traffic</Link>
    </nav>
    {children}
  </body></html>;
}
