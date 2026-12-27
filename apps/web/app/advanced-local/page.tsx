import Link from "next/link";

export default function AdvancedLocal() {
  return <main>
    <h1>Advanced laboratories</h1>
    <section><h2>Run the original interactive labs locally</h2>
      <p>The incident intelligence, joint dispatch and coverage laboratories use the local session server.</p>
      <p><a href="https://github.com/sksharma903231/ResQGrid/tree/unified-simulator#run-the-submission-build-locally">Local setup instructions</a></p>
    </section>
    <p><Link href="/">Hyderabad Command Centre</Link> · <Link href="/prototype">Original unified simulator</Link> · <Link href="/traffic">Traffic replay</Link></p>
  </main>;
}
