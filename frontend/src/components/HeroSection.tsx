export function HeroSection() {
  return (
    <section className="hero" id="top">
      <div className="container hero-inner">
        <div className="hero-badge">
          Quote-Verified Scoping for Freelancers &amp; Small Teams
        </div>
        <h1 className="hero-title">
          Turn vague client requests into{" "}
          <span className="hero-accent">verifiable project briefs</span>.
        </h1>
        <p className="hero-subtitle">
          Paste any messy client email or chat message. BriefReady separates what
          is truly confirmed from what is vague or missing—backed strictly by
          exact quotes verified in Python.
        </p>

        <div className="hero-pillars">
          <article className="pillar-card">
            <span className="pillar-kicker">01 &middot; Strict Proof</span>
            <h2>NO QUOTE, NO CLAIM</h2>
            <p>
              Nothing is marked Confirmed unless the exact supporting words exist
              verbatim in the client&apos;s original message.
            </p>
          </article>

          <article className="pillar-card">
            <span className="pillar-kicker">02 &middot; Clear Readiness</span>
            <h2>Price &amp; Start Gates</h2>
            <p>
              Website requests track 10 decisions (1&ndash;6 for{" "}
              <strong>Ready to give a price</strong>, all 10 for{" "}
              <strong>Ready to start</strong>). Non-website work uses a focused
              5-decision checklist.
            </p>
          </article>

          <article className="pillar-card">
            <span className="pillar-kicker">03 &middot; Actionable Output</span>
            <h2>Brief &amp; Client Questions</h2>
            <p>
              Get prioritized questions to ask the client, an interactive
              deliverables checklist, and an editable, copyable brief.
            </p>
          </article>
        </div>
      </div>
    </section>
  );
}
