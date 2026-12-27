import Link from "next/link";

const workspaces = [
  { href: "/incident", title: "Incident intelligence", copy: "Generate a scenario, inspect the incident passport and review a simulated dispatch." },
  { href: "/joint", title: "Joint dispatch", copy: "Compare A–D and allocate a shared fleet across competing incidents." },
  { href: "/coverage", title: "Coverage and routing", copy: "Inspect routes and remaining coverage on the synthetic network or offline Hyderabad roads." },
  { href: "/traffic", title: "Intersection replay", copy: "Compare signal phases, emergency passage and civilian queues under identical demand." },
];

export default function Command() {
  return <main className="command-main">
    <header className="command-hero"><div><h1>Command centre</h1><p>Incident response, fleet allocation and traffic simulation</p></div><span className="badge">SIMULATION ONLY</span></header>
    <div className="command-grid">{workspaces.map(({href, title, copy}) =>
      <Link key={href} href={href} className="command-card"><h2>{title}</h2><p>{copy}</p><span>Open workspace →</span></Link>)}</div>
  </main>;
}
