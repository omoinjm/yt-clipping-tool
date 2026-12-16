"""clipper CLI: long-form video → captioned YouTube Shorts.

Local mode (default): everything runs on this machine, state in SQLite.
Cloud mode: `submit` sends a source to AWS Batch (GPU); `cloud-run` is what the Batch container runs;
clips land in R2 and show up in the Cloudflare dashboard.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import typer

from . import ffmpeg, pipeline
from . import sources as sources_mod
from .config import settings
from .state import ApiState, get_state

app = typer.Typer(no_args_is_help=True, add_completion=False)


def _source_row(src: sources_mod.Source, origin: str | None = None) -> dict:
    return {"id": src.id, "origin": origin or src.origin, "owner": src.owner, "permission": src.permission,
            "proof": src.proof, "credit": src.credit}


def _registered(source_id: str) -> sources_mod.Source:
    src = sources_mod.load(settings.sources_file).get(source_id)
    if src is None:
        raise typer.BadParameter(f"{source_id!r} not in {settings.sources_file}")
    sources_mod.check_permission(src)
    return src


# ───────────────────────── local pipeline ─────────────────────────

@app.command()
def ingest(source_id: str, force: bool = False) -> None:
    """Permission-check, download/copy and normalize a source from sources.yaml."""
    src = _registered(source_id)
    wd = pipeline.workdir(source_id)
    raw = wd / "source.mp4" if (wd / "source.mp4").exists() and not force else sources_mod.fetch(src, wd)
    pipeline.ingest(get_state(), _source_row(src), raw, force=force)


@app.command()
def transcribe(source_id: str, diarize: bool = False, force: bool = False) -> None:
    """WhisperX transcript with word timestamps."""
    pipeline.transcribe(get_state(), source_id, diarize=diarize, force=force)


@app.command()
def scenes(source_id: str, force: bool = False) -> None:
    """PySceneDetect shot boundaries."""
    pipeline.scenes(get_state(), source_id, force=force)


@app.command()
def select(source_id: str, n: int = typer.Option(None, help="clips to keep"), force: bool = True) -> None:
    """Ask Claude for the best moments; snap and store candidates."""
    pipeline.select(get_state(), source_id, n=n, force=force)


@app.command()
def produce(source_id: str, clip: str = typer.Option(None, help="only this clip id"),
            tighten: bool = True, force: bool = False) -> None:
    """Cut → auto-editor → re-transcribe → reframe → Remotion render, per clip."""
    pipeline.produce(get_state(), source_id, clip=clip, tighten=tighten, force=force)


@app.command("generate")
def generate(video_id: str, force: bool = False) -> None:
    """Generate a narrated motion-graphics video from a generated-video row."""
    pipeline.generate_video(get_state(), video_id, force=force)


@app.command()
def run(source_id: str, n: int = typer.Option(None), do_upload: bool = typer.Option(False, "--upload")) -> None:
    """Full pipeline for one source, on this machine."""
    ingest(source_id, force=False)
    pipeline.transcribe(get_state(), source_id)
    pipeline.scenes(get_state(), source_id)
    pipeline.select(get_state(), source_id, n=n)
    pipeline.produce(get_state(), source_id)
    if do_upload:
        upload(source_id, clip=None, privacy="private")


@app.command()
def upload(source_id: str, clip: str = typer.Option(None), privacy: str = "private") -> None:
    """Upload locally rendered clips to YouTube (private by default)."""
    from .upload import build_description, upload as yt_upload

    state = get_state()
    src = state.source(source_id)
    for r in state.clips(source_id, stage="rendered"):
        if clip and r["id"] != clip:
            continue
        tags = json.loads(r["tags"] or "[]")
        desc = build_description(r["description"] or "", src["credit"], tags)
        vid = yt_upload(Path(r["output_path"]), r["title"], desc, tags, privacy)
        state.update_clip(r["id"], stage="uploaded", youtube_id=vid)
        typer.echo(f"✓ {r['id']} → https://youtube.com/shorts/{vid} ({privacy})")


@app.command("list")
def list_clips(source_id: str = typer.Argument(None)) -> None:
    """Show clips and their status."""
    for r in get_state().clips(source_id):
        yt = f" yt={r['youtube_id']}" if r.get("youtube_id") else ""
        typer.echo(f"{r['id']:18} {r['stage']:9} {r['score'] or 0:3.0f} "
                   f"{r['end'] - r['start']:5.1f}s  {r['title']}{yt}")


# ───────────────────────── cloud ─────────────────────────

def _api() -> ApiState:
    url, token = os.environ.get("CLIPPER_API_URL"), os.environ.get("CLIPPER_API_TOKEN")
    if not (url and token):
        raise typer.BadParameter("set CLIPPER_API_URL and CLIPPER_API_TOKEN in .env (see README: Cloud)")
    return ApiState(url, token, os.environ.get("CF_ACCESS_CLIENT_ID"), os.environ.get("CF_ACCESS_CLIENT_SECRET"))


@app.command()
def submit(source_id: str, n: int = typer.Option(None, help="clips to keep")) -> None:
    """Send a source to AWS Batch (GPU). Clips appear in the dashboard when done."""
    import boto3

    from . import storage

    src = _registered(source_id)
    api = _api()
    if src.path:
        local = Path(src.path).expanduser()
        typer.echo(f"uploading {local.name} ({local.stat().st_size / 1e6:.0f} MB) to S3…")
        origin = storage.upload_source(local, source_id)
    else:
        origin = src.url  # downloaded by yt-dlp inside the job
    api.upsert_source(**_source_row(src, origin), stage="queued")

    env = [{"name": "CLIPS_PER_SOURCE", "value": str(n or settings.clips_per_source)}]
    job = boto3.client("batch").submit_job(
        jobName=f"clipper-{source_id}",
        jobQueue=os.environ.get("CLIPPER_BATCH_QUEUE", "clipper-gpu"),
        jobDefinition=os.environ.get("CLIPPER_BATCH_JOBDEF", "clipper"),
        containerOverrides={"command": ["cloud-run", source_id], "environment": env},
    )
    api.set_source_stage(source_id, "queued", batch_job_id=job["jobId"])
    typer.echo(f"✓ submitted {source_id} → Batch job {job['jobId']}")


def _publish_full(api: ApiState, source_id: str, wd: Path) -> None:
    """Keep the full long-form video in R2 and register it with the dashboard. Never fails the job."""
    from . import storage

    try:
        video = wd / "source.mp4"
        thumb = wd / "full.jpg"
        dur = ffmpeg.duration(video)
        if not thumb.exists():
            ffmpeg.thumbnail(video, thumb, at=min(60.0, dur / 3), width=960)
        keys = storage.publish_full(source_id, video, thumb)
        meta_file = wd / "source_meta.json"
        meta = json.loads(meta_file.read_text()) if meta_file.exists() else {}
        api.put_longform(source_id, **keys, duration=dur, title=meta.get("title"),
                         description=meta.get("description"), tags=(meta.get("tags") or [])[:15])
        pipeline.log(f"✓ full video kept: {keys['video_key']} ({int(keys['size']) / 1e9:.2f} GB)")
    except Exception as e:  # the clips matter more; the full video can be backfilled with `clipper publish-full`
        pipeline.log(f"! could not keep the full video: {e}")


@app.command("publish-full")
def publish_full(source_id: str) -> None:
    """Backfill: copy a processed source's full video (work/<id>/source.mp4 in S3) to R2 and register it."""
    import tempfile

    from . import storage

    api = _api()
    with tempfile.TemporaryDirectory() as tmp:
        wd = Path(tmp)
        for name in ("source.mp4", "source_meta.json"):
            try:
                storage.s3().download_file(storage.work_bucket(), f"work/{source_id}/{name}", str(wd / name))
            except Exception as e:
                if name == "source.mp4":
                    raise typer.BadParameter(f"work/{source_id}/source.mp4 isn't in S3 (expired after 30 days?): {e}")
        _publish_full(api, source_id, wd)


@app.command("cloud-run")
def cloud_run(source_id: str) -> None:
    """Runs inside the Batch container: resume from S3, process on GPU, publish clips to R2."""
    from . import storage

    state = get_state()
    row = state.source(source_id)
    wd = pipeline.workdir(source_id)
    pipeline.log(f"restored {storage.pull_workdir(wd, source_id)} files from S3")
    state.set_source_stage(source_id, "running", error=None)

    def checkpoint() -> None:
        storage.push_workdir(wd, source_id)

    def publish(clip_row: dict, final: Path) -> dict:
        thumb = final.with_suffix(".jpg")
        ffmpeg.thumbnail(final, thumb, at=min(1.0, ffmpeg.duration(final) / 2))
        keys = storage.publish_clip(source_id, clip_row["id"], final, thumb)
        # Keep what a CPU re-render needs (new header style without re-running the GPU steps).
        try:
            keys["render_key"] = storage.publish_render_inputs(
                source_id, clip_row["id"], final.parent / "vertical.mp4", final.with_suffix(".props.json"))
        except Exception as e:  # re-render then falls back to a GPU retry
            pipeline.log(f"! could not keep re-render inputs for {clip_row['id']}: {e}")
        return {**keys, "stage": "published"}

    try:
        if not (wd / "source.mp4").exists():
            origin = row["origin"]
            src = sources_mod.Source(id=source_id, owner=row["owner"], permission=row["permission"],
                                     url=None if origin.startswith(("s3://", "r2://")) else origin,
                                     path=origin if origin.startswith(("s3://", "r2://")) else None,
                                     proof=row.get("proof"), credit=row.get("credit"))
            sources_mod.check_permission(src)  # re-checked in the job: the dashboard is not trusted blindly
            if origin.startswith(("s3://", "r2://")):
                raw = storage.download(origin, wd / ("download" + Path(origin).suffix))
            else:
                cookies = None
                if isinstance(state, ApiState):
                    try:
                        cookies = state.yt_cookies()  # saved in the dashboard's Settings page
                    except Exception as e:  # downloads still work for most sites without them
                        pipeline.log(f"! could not load YouTube cookies from the dashboard: {e}")
                raw = sources_mod.fetch(src, wd, cookies)  # verifies the CC BY license for cc_by sources
            pipeline.ingest(state, {k: row[k] for k in ("id", "origin", "owner", "permission", "proof", "credit")}, raw)
            raw.unlink(missing_ok=True)
            checkpoint()
        if isinstance(state, ApiState):
            _publish_full(state, source_id, wd)
        pipeline.transcribe(state, source_id)
        checkpoint()
        pipeline.scenes(state, source_id)
        checkpoint()
        pipeline.select(state, source_id, force=False)
        checkpoint()
        failures = pipeline.produce(state, source_id, on_rendered=publish)
        checkpoint()
    except Exception as e:
        state.set_source_stage(source_id, "failed", error=str(e)[:2000])
        raise
    clips = state.clips(source_id)
    if clips and failures == len(clips):
        sys.exit(1)


@app.command("generated-run")
def generated_run(video_id: str) -> None:
    """Runs a prompt-driven generated video inside the Batch container."""
    from . import storage

    state = get_state()
    row = state.generated_video(video_id)
    wd = pipeline.workdir(video_id)
    pipeline.log(f"restored {storage.pull_workdir(wd, video_id)} files from S3")
    try:
        final = pipeline.generate_video(state, video_id, force=os.environ.get("GENERATED_FORCE") == "1")
        thumb = final.with_suffix(".jpg")
        ffmpeg.thumbnail(final, thumb, at=min(1.0, ffmpeg.duration(final) / 2))
        keys = storage.publish_generated(video_id, final, thumb, wd / "narration.mp3", wd / "storyboard.json")
        state.set_generated_video_stage(video_id, "done", **keys)
    except Exception as exc:
        state.set_generated_video_stage(video_id, "failed", error=str(exc)[:2000])
        raise
    storage.push_workdir(wd, video_id)


@app.command()
def jobs() -> None:
    """Cloud sources and their status."""
    for s in _api()._call("GET", "/sources"):
        typer.echo(f"{s['id']:20} {s['stage']:11} clips={s.get('clip_count', 0):<3} {s.get('error') or ''}")


if __name__ == "__main__":
    app()
