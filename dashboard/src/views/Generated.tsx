import { raw } from "hono/html";
import type { GeneratedVideoRow } from "../db";
import { Pill } from "./Layout";

const CSS = `
.gen-form{display:grid;gap:16px;max-width:720px}.gen-form fieldset{display:grid;gap:12px;border:1px solid var(--line);border-radius:12px;padding:16px}.gen-form legend{color:var(--muted);font-size:13px;padding:0 6px}
.gen-form textarea{min-height:130px}.gen-list{display:grid;gap:10px}.gen-row{display:grid;grid-template-columns:1fr auto auto;gap:18px;align-items:center;padding:16px;border:1px solid var(--line);border-radius:12px;text-decoration:none;color:inherit}.gen-row:hover{border-color:var(--accent)}
`;

export function GeneratedList(props: { videos: GeneratedVideoRow[] }) {
  return (
    <>
      <style>{raw(CSS)}</style>
      {props.videos.length ? <div class="gen-list">{props.videos.map((v) => (
        <a class="gen-row" href={`/generated/${v.id}`}>
          <div><b>{v.id}</b><div class="muted small">{v.brief.slice(0, 120)}</div></div>
          <Pill v={v.stage} />
          <span class="muted small">{v.template} · {Math.round(v.duration)}s</span>
        </a>
      ))}</div> : <div class="empty">No generated videos yet.</div>}
    </>
  );
}

export function GeneratedForm(props: { values?: Partial<GeneratedVideoRow>; errors?: string[] }) {
  const v = { id: "", brief: "", template: "collage", duration: 45, voice: "Joanna", ...props.values };
  return (
    <>
      <style>{raw(CSS)}</style>
      {props.errors?.length ? <div class="errs"><ul>{props.errors.map((e) => <li>{e}</li>)}</ul></div> : null}
      <form class="gen-form edit" method="post" action="/generated/new">
        <fieldset>
          <legend>Brief</legend>
          <label>ID<input name="id" required pattern="[a-z0-9][a-z0-9_-]{1,40}" value={v.id ?? ""} placeholder="sleep-explainer" /></label>
          <label>What should the video explain?
            <textarea name="brief" required maxlength={4000} placeholder="Explain why sleep improves learning for a curious teenager.">{v.brief ?? ""}</textarea>
          </label>
        </fieldset>
        <fieldset>
          <legend>Style and narration</legend>
          <label>Template<select name="template">
            {["collage", "kinetic", "data-card", "sketch"].map((x) => <option value={x} selected={v.template === x}>{x}</option>)}
          </select></label>
          <label>Duration (seconds)<input name="duration" type="number" min="10" max="90" value={String(v.duration)} /></label>
          <label>Amazon Polly voice<input name="voice" value={v.voice ?? "Joanna"} /></label>
        </fieldset>
        <button class="primary" type="submit">Generate storyboard and video</button>
      </form>
    </>
  );
}

export function GeneratedDetail(props: { video: GeneratedVideoRow; messages: { role: string; content: string; created_at: string }[] }) {
  const { video } = props;
  return (
    <>
      <style>{raw(CSS)}</style>
      <div class="page-head"><div><h1>{video.id}</h1><p class="sub">{video.brief}</p></div><Pill v={video.stage} /></div>
      {video.error ? <div class="err">{video.error}</div> : null}
      <div class="fold"><div class="body">
        <p><b>Template:</b> {video.template} · <b>Duration:</b> {Math.round(video.duration)}s · <b>Voice:</b> {video.voice}</p>
        {video.video_key ? <p><a class="btn primary" href={`/media/${video.video_key}`}>Download video</a></p> : null}
      </div></div>
      <div class="fold"><h2>Revision conversation</h2><div class="body">
        {props.messages.map((m) => <p><b>{m.role}:</b> {m.content}</p>)}
        <form method="post" action={`/generated/${video.id}/revise`} class="edit">
          <textarea name="message" required placeholder="Make the opening more surprising and use fewer words." />
          <button class="primary" type="submit">Revise storyboard</button>
        </form>
      </div></div>
    </>
  );
}
