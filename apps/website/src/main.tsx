import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

function App() {
  return (
    <main className="page">
      <nav className="nav">
        <strong className="brand">clipper</strong>
        <a className="nav-link" href="/dashboard">Open dashboard</a>
      </nav>
      <section className="hero">
        <p className="eyebrow">From long-form to short-form</p>
        <h1>Make every idea<br />ready for vertical video.</h1>
        <p className="lede">
          Clip the moments that matter or turn a brief into a polished,
          captioned motion-graphics video.
        </p>
        <a className="button" href="/dashboard">Start creating</a>
      </section>
      <section className="features">
        <article><span>01</span><h2>Find the hook</h2><p>Transcribe, select, reframe, and caption your best moments.</p></article>
        <article><span>02</span><h2>Describe the story</h2><p>Give Claude a brief and build a visual storyboard with narration.</p></article>
        <article><span>03</span><h2>Publish everywhere</h2><p>Review your videos and send them to the channels you manage.</p></article>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode><App /></StrictMode>,
);
