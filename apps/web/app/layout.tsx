import type { ReactNode } from "react";
import Link from "next/link";
import "./style.css";

export default function Layout({children}: {children: ReactNode}) {
  return <html lang="en"><body>
    <nav className="command-nav" aria-label="Workspaces">
      <Link href="/command" className="command-brand">ResQGrid</Link>
      <Link href="/incident">Incidents</Link><Link href="/joint">Dispatch</Link>
      <Link href="/coverage">Coverage</Link><a href="/traffic">Traffic</a>
    </nav>
    {children}
  </body></html>;
}
