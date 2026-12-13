#!/usr/bin/env python3
"""AI Video Summarizer: YouTube link or local video/audio file -> AI summary
(free Gemini key, or Claude if you have one).

Usage:
    python summarizer.py "https://youtu.be/VIDEO_ID"
    python summarizer.py lecture.mp4 -o summary.md
    python summarizer.py meeting.mp4 --mode meeting -o notes.md
    python summarizer.py meeting.mp4 --mode actions -o actions.md
    python summarizer.py lecture.mp4 --language Hindi -o summary_hi.md
"""
import argparse
import os
import re
import sys
import tempfile
import time
from pathlib import Path

CLAUDE_MODEL = "claude-sonnet-5-5"
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")  # override: set GEMINI_MODEL=...
CHUNK_CHARS = 12000  # transcript characters per summarization call
CAPTION_LANGS = ["en", "hi", "bn", "ta", "te", "mr", "gu", "ur", "es", "fr", "de", "pt", "ja", "ko", "ar"]
YT_ID = re.compile(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})")


def ts(seconds: float) -> str:
    s = int(seconds)
    h, m, s = s // 3600, (s % 3600) // 60, s % 60
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


# ---------- transcript sources ----------

def youtube_captions(video_id: str):
    from youtube_transcript_api import YouTubeTranscriptApi

    proxy = os.getenv("YT_PROXY")  # optional, e.g. http://user:pass@host:port
    if proxy:
        from youtube_transcript_api.proxies import GenericProxyConfig

        api = YouTubeTranscriptApi(proxy_config=GenericProxyConfig(http_url=proxy, https_url=proxy))
    else:
        api = YouTubeTranscriptApi()
    fetched = api.fetch(video_id, languages=CAPTION_LANGS)
    return [(snip.start, snip.text.replace("\n", " ")) for snip in fetched]


def transcribe_file(path: Path, model_size: str = "base"):
    from faster_whisper import WhisperModel

    print(f"Transcribing {path.name} with Whisper ({model_size})...", file=sys.stderr)
    model = WhisperModel(model_size, compute_type="int8")
    segments, _ = model.transcribe(str(path))
    return [(seg.start, seg.text.strip()) for seg in segments]


def _cookie_file():
    """Write YT_COOKIES (Netscape cookies.txt content) to a temp file, if set."""
    cookies = os.getenv("YT_COOKIES")
    if not cookies:
        return None
    f = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    f.write(cookies)
    f.close()
    return f.name


def download_audio(url: str, out_dir: Path) -> Path:
    import yt_dlp

    opts = {
        "format": "bestaudio/best",
        "outtmpl": str(out_dir / "audio.%(ext)s"),
        "quiet": True,
        "noplaylist": True,
        "retries": 3,
    }
    if os.getenv("YT_PROXY"):
        opts["proxy"] = os.getenv("YT_PROXY")
    cookie_path = _cookie_file()
    if cookie_path:
        opts["cookiefile"] = cookie_path
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            return Path(ydl.prepare_filename(info))
    finally:
        if cookie_path:
            try:
                os.remove(cookie_path)
            except OSError:
                pass


TS_LINE = re.compile(r"^\s*\[?(\d{1,2}):(\d{2})(?::(\d{2}))?\]?\s*[-:]?\s*(.+)$")


def parse_timestamped(text: str):
    """Turn lines like '[01:23] some words' into [(seconds, text), ...]."""
    segments = []
    for line in text.splitlines():
        m = TS_LINE.match(line)
        if not m:
            continue
        a, b, c, words = m.groups()
        secs = int(a) * 3600 + int(b) * 60 + int(c) if c else int(a) * 60 + int(b)
        segments.append((float(secs), words.strip()))
    if not segments and text.strip():  # model ignored the format
        segments = [(0.0, para.strip()) for para in text.split("\n\n") if para.strip()]
    return segments


def gemini_youtube_transcript(url: str):
    """Let Google's servers read the (public) YouTube video, so YouTube never
    sees our cloud server's IP. Returns [(seconds, text), ...]."""
    from google import genai
    from google.genai import types

    print("Asking Gemini to read the YouTube video directly...", file=sys.stderr)
    client = genai.Client()
    prompt = (
        "Transcribe the spoken content of this video as accurately as possible. "
        "Output one line per segment of roughly 10-30 seconds in exactly this format:\n"
        "[mm:ss] spoken text\n"
        "Use [h:mm:ss] after the first hour. No introduction, no commentary, no headings."
    )
    resp = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=types.Content(parts=[
            types.Part(file_data=types.FileData(file_uri=url)),
            types.Part(text=prompt),
        ]),
    )
    return parse_timestamped(resp.text or "")


def get_transcript(source: str, model_size: str):
    match = YT_ID.search(source)
    if match:
        # 1) captions (fastest)
        try:
            return youtube_captions(match.group(1))
        except Exception as e:  # no captions, disabled, blocked, etc.
            print(f"No captions ({type(e).__name__}).", file=sys.stderr)

        # 2) Gemini reads the public video itself (works on cloud hosts)
        if os.getenv("GEMINI_API_KEY"):
            try:
                segments = gemini_youtube_transcript(source)
                if segments:
                    return segments
            except Exception as e:
                print(f"Gemini could not read the video ({type(e).__name__}).", file=sys.stderr)

        # 3) download audio with yt-dlp (cookies/proxy if configured) + Whisper
        try:
            with tempfile.TemporaryDirectory() as tmp:
                return transcribe_file(download_audio(source, Path(tmp)), model_size)
        except Exception as e2:
            hint = "" if os.getenv("YT_COOKIES") or os.getenv("YT_PROXY") else (
                " (Tip for the app owner: set YT_COOKIES or YT_PROXY in the app secrets.)"
            )
            sys.exit(
                "Could not get this YouTube video "
                f"({type(e2).__name__}). The video may be private, age-restricted or blocked, "
                "or the daily free Gemini limit may be used up. Try uploading the "
                f"audio/video file instead, or run the app on your own PC.{hint}"
            )
    path = Path(source)
    if not path.is_file():
        sys.exit(f"Not a YouTube link or existing file: {source}")
    return transcribe_file(path, model_size)


# ---------- summarization ----------

def chunk_transcript(segments):
    chunks, current, size = [], [], 0
    for start, text in segments:
        line = f"[{ts(start)}] {text}"
        if size + len(line) > CHUNK_CHARS and current:
            chunks.append("\n".join(current))
            current, size = [], 0
        current.append(line)
        size += len(line) + 1
    if current:
        chunks.append("\n".join(current))
    return chunks


def make_client():
    """Use Gemini (free) if GEMINI_API_KEY is set, otherwise Claude."""
    if os.getenv("GEMINI_API_KEY"):
        from google import genai
        return "gemini", genai.Client()
    if os.getenv("ANTHROPIC_API_KEY"):
        import anthropic
        return "claude", anthropic.Anthropic()
    sys.exit("Set GEMINI_API_KEY (free) or ANTHROPIC_API_KEY first.")


def ask(client, prompt: str) -> str:
    provider, c = client
    for attempt in range(4):
        try:
            if provider == "gemini":
                return c.models.generate_content(model=GEMINI_MODEL, contents=prompt).text
            resp = c.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=1500,
                messages=[{"role": "user", "content": prompt}],
            )
            return "".join(b.text for b in resp.content if b.type == "text")
        except Exception as e:
            code = getattr(e, "code", None) or getattr(e, "status_code", None)
            # Retry only rate limits / temporary server errors. Anything else
            # (bad key, wrong model name, bad request) will never succeed.
            if code not in (429, 500, 502, 503, 504) or attempt == 3:
                sys.exit(f"\nAPI error {code}: {e}\n(model: {GEMINI_MODEL if provider == 'gemini' else CLAUDE_MODEL})")
            print(f"Rate limit/server busy ({code}); retrying in 20s...", file=sys.stderr)
            time.sleep(20)


FINAL_FORMAT = """Format the result in Markdown:
## Summary
(3-5 sentences)
## Topics
(3-6 short topic tags, comma-separated)
## Key points
(bullets, each starting with its [mm:ss] timestamp)
## Takeaways
(2-4 bullets)"""

MEETING_FORMAT = """Format the result as Markdown meeting notes:
## Meeting overview
(2-3 sentences: purpose and outcome)
## Topics discussed
(bullets, each starting with its [mm:ss] timestamp)
## Decisions made
(bullets; write "None stated" if there are none)
## Action items
(a Markdown table with columns: Task | Owner | Deadline. Use "Unassigned" or "Not stated" when the transcript doesn't say. Never invent names or dates.)
## Open questions
(bullets; write "None" if there are none)"""


ACTIONS_FORMAT = """Format the result as Markdown:
## Action items
(a Markdown table with columns: # | Task | Owner | Deadline | Time, one row per action item.
Task = what must be done, as a short imperative phrase.
Owner = the person responsible if named, otherwise "Unassigned".
Deadline = the date or time frame if stated, otherwise "Not stated".
Time = the [mm:ss] timestamp where it was mentioned.
If the transcript contains no action items, write exactly "No action items found." instead of a table.
Never invent tasks, owners or deadlines.)"""

ACTION_RULE = (
    "An action item is a concrete task that someone commits to, is assigned, or is asked to do "
    "(for example: \"I'll send the report\", \"can you book the room\", \"we need to fix this by Friday\"). "
    "Opinions, general discussion, and things already done are not action items."
)

MODES = {
    "summary": dict(
        fmt=FINAL_FORMAT,
        task="Summarize this video transcript.",
        part="Summarize this part of a longer video transcript in concise bullets.",
        what="video",
    ),
    "meeting": dict(
        fmt=MEETING_FORMAT,
        task="Turn this meeting transcript into structured meeting notes.",
        part=("From this part of a longer meeting transcript, list topics discussed, decisions made, "
              "action items (with owner and deadline only if stated), and open questions as concise bullets."),
        what="meeting",
    ),
    "actions": dict(
        fmt=ACTIONS_FORMAT,
        task=f"Find every action item in this transcript. {ACTION_RULE}",
        part=(f"List every action item in this part of a longer transcript as concise bullets "
              f"(task, owner if named, deadline if stated). {ACTION_RULE} If there are none, write 'None'."),
        what="transcript",
    ),
}


def summarize(segments, mode: str = "summary", language: str = "English") -> str:
    cfg = MODES[mode]
    client = make_client()
    lang = (f"Write the entire output in {language}, including the section headings. "
            "Keep [mm:ss] timestamps and any names exactly as they are.")
    chunks = chunk_transcript(segments)
    if len(chunks) == 1:
        return ask(client, f"{cfg['task']}\n{lang}\n{cfg['fmt']}\n\nTranscript:\n{chunks[0]}")

    partials = []
    for i, chunk in enumerate(chunks, 1):
        print(f"Processing part {i}/{len(chunks)}...", file=sys.stderr)
        partials.append(ask(client, f"{cfg['part']} Keep [mm:ss] timestamps.\n\n{chunk}"))
    combined = "\n\n".join(f"Part {i}:\n{p}" for i, p in enumerate(partials, 1))
    return ask(client, f"These are notes from consecutive parts of one {cfg['what']}. "
                       f"Merge them into a single result and remove duplicates.\n{lang}\n{cfg['fmt']}\n\n{combined}")


def main():
    p = argparse.ArgumentParser(description="Summarize a YouTube video or local media file.")
    p.add_argument("source", help="YouTube URL or path to a video/audio file")
    p.add_argument("-o", "--output", help="write the summary to this file")
    p.add_argument("--whisper-model", default="base", help="tiny/base/small/medium/large-v3")
    p.add_argument("--mode", choices=list(MODES), default="summary", help="summary, meeting notes, or actions only")
    p.add_argument("--language", default="English", help="language of the output, e.g. Hindi, Bengali, Spanish")
    args = p.parse_args()

    segments = get_transcript(args.source, args.whisper_model)
    if not segments:
        sys.exit("Transcript came back empty.")
    result = summarize(segments, args.mode, args.language)

    if args.output:
        Path(args.output).write_text(result, encoding="utf-8")
        print(f"Saved to {args.output}", file=sys.stderr)
    else:
        print(result)


if __name__ == "__main__":
    main()