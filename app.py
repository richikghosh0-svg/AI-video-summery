import os
import tempfile
from datetime import datetime
from pathlib import Path

import streamlit as st
from summarizer import YT_ID, get_transcript, summarize

st.set_page_config(page_title="AI Video Summarizer", page_icon="🎙️", layout="wide")

# ---------- look and feel ----------
st.markdown(
    """
<style>
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.6rem; max-width: 1280px; }

.app-header {
    display: flex; align-items: center; gap: 14px;
    padding: 2px 0 18px; margin-bottom: 22px;
    border-bottom: 1px solid #232b3b;
}
.app-logo {
    width: 40px; height: 40px; border-radius: 11px; font-size: 21px;
    display: flex; align-items: center; justify-content: center;
    background: linear-gradient(135deg, #8b5cf6, #22d3ee);
}
.app-title { font-size: 1.35rem; font-weight: 700; line-height: 1.1; }
.app-sub { font-size: .82rem; opacity: .6; }

.st-key-input_card, .st-key-settings_card, .st-key-result_card {
    background: #121823; border: 1px solid #252e40;
    border-radius: 16px; padding: 1.3rem 1.4rem;
}
.st-key-settings_card { margin-top: 1rem; }

.stTextInput input {
    border-radius: 12px; padding: .75rem .9rem;
    border: 1px solid #3b4660;
}
.stTextInput input:focus { border-color: #8b5cf6; box-shadow: 0 0 0 2px rgba(139,92,246,.35); }

.stButton > button { width: 100%; }
.stButton > button[kind="primary"],
button[data-testid="stBaseButton-primary"] {
    background: linear-gradient(90deg, #8b5cf6, #22d3ee);
    border: 0; color: #fff; font-weight: 600;
    padding: .7rem 1rem; border-radius: 12px;
}
.stButton > button[kind="primary"]:hover,
button[data-testid="stBaseButton-primary"]:hover { filter: brightness(1.1); color: #fff; }

.thumb { width: 100%; border-radius: 12px; margin-bottom: .6rem; }
.perk { padding: .25rem 0; opacity: .85; font-size: .93rem; }
</style>
""",
    unsafe_allow_html=True,
)

st.markdown(
    """
<div class="app-header">
  <div class="app-logo">🎙️</div>
  <div>
    <div class="app-title">AI Video Summarizer</div>
    <div class="app-sub">YouTube links and audio/video files → summaries, meeting notes, action items</div>
  </div>
</div>
""",
    unsafe_allow_html=True,
)

# ---------- options ----------
SOURCES = ["▶️ YouTube Link", "⬆️ Upload File"]
MODES = {"📝 Video Summary": "summary", "📋 Meeting Notes": "meeting", "✅ Action Items Only": "actions"}
FILE_NAMES = {"summary": "summary.md", "meeting": "meeting_notes.md", "actions": "action_items.md"}
WHISPER = {
    "Base (fast)": "base",
    "Small (balanced)": "small",
    "Medium (accurate)": "medium",
    "Large-v3 (best, slow)": "large-v3",
}
# On Streamlit Community Cloud (or if HOSTED_MODE=1) use lighter settings
HOSTED = os.getenv("HOSTED_MODE") == "1" or Path("/mount/src").exists()
if HOSTED:
    WHISPER = {k: v for k, v in WHISPER.items() if v in ("base", "small")}
LANGS = ["English", "Hindi", "Bengali", "Tamil", "Telugu", "Marathi", "Spanish", "French", "German"]

if "history" not in st.session_state:
    st.session_state.history = []
if "current" not in st.session_state:
    st.session_state.current = None

left, right = st.columns([1.55, 1], gap="large")

# ---------- left: input + settings ----------
with left:
    with st.container(key="input_card"):
        st.markdown("### Summarize Video or Audio")
        st.caption("Turn long videos and recordings into clear, timestamped notes.")
        source = st.segmented_control(
            "Source", SOURCES, default=SOURCES[0], label_visibility="collapsed"
        ) or SOURCES[0]

        url, upload = "", None
        if source == SOURCES[0]:
            url = st.text_input(
                "YouTube URL",
                placeholder="Paste YouTube URL (e.g., https://www.youtube.com/watch?v=...)",
                label_visibility="collapsed",
            )
            if HOSTED:
                st.caption(
                    "Heads up: YouTube often blocks cloud servers, so links may fail here. "
                    "Uploading the file always works."
                )
        else:
            upload = st.file_uploader(
                "Upload a video or audio file",
                type=["mp4", "mp3", "wav", "m4a", "mkv", "webm"],
                label_visibility="collapsed",
            )
            st.caption("Supports MP4, MP3, WAV, M4A, MKV, WEBM (up to 200 MB)")

    with st.container(key="settings_card"):
        st.markdown("#### Advanced settings")
        c1, c2 = st.columns(2)
        with c1:
            whisper_label = st.selectbox(
                "Whisper model",
                list(WHISPER),
                help="Used for uploaded files, and for YouTube videos without captions. "
                "Bigger models are more accurate but slower. Use Small or larger for non-English audio.",
            )
        with c2:
            language = st.selectbox("Output language", LANGS)

        mode_label = st.segmented_control(
            "Output type", list(MODES), default=list(MODES)[0]
        ) or list(MODES)[0]
        mode = MODES[mode_label]

        generate = st.button("✨ Generate Summary", type="primary", width="stretch")

    # ---------- run ----------
    if generate:
        if source == SOURCES[0] and not url.strip():
            st.warning("Paste a YouTube link first.")
        elif source == SOURCES[1] and upload is None:
            st.warning("Upload a file first.")
        else:
            try:
                with st.status("Working...", expanded=True) as status:
                    st.write("Getting the transcript (uploads and long videos can take a few minutes)...")
                    thumb = None
                    if source == SOURCES[1]:
                        with tempfile.TemporaryDirectory() as tmp:
                            path = Path(tmp) / upload.name
                            path.write_bytes(upload.getbuffer())
                            segments = get_transcript(str(path), WHISPER[whisper_label])
                        title = upload.name
                    else:
                        segments = get_transcript(url.strip(), WHISPER[whisper_label])
                        m = YT_ID.search(url)
                        title = f"YouTube video {m.group(1)}" if m else url.strip()
                        if m:
                            thumb = f"https://img.youtube.com/vi/{m.group(1)}/hqdefault.jpg"

                    if not segments:
                        status.update(label="No speech found", state="error")
                        st.error("No speech found in this video or file.")
                    else:
                        st.write(f"Transcript ready ({len(segments)} segments). Summarizing...")
                        result = summarize(segments, mode, language)
                        status.update(label="Done", state="complete", expanded=False)
                        entry = {
                            "title": title,
                            "mode": mode_label,
                            "file_name": FILE_NAMES[mode],
                            "language": language,
                            "time": datetime.now().strftime("%H:%M"),
                            "thumb": thumb,
                            "result": result,
                        }
                        st.session_state.history.insert(0, entry)
                        st.session_state.current = entry
            except SystemExit as e:  # summarizer.py exits with a message on errors
                st.error(str(e))
            except Exception as e:  # anything unexpected: show a short message, not a traceback
                name = type(e).__name__
                if name in ("DownloadError", "ExtractorError", "RequestBlocked", "IpBlocked"):
                    st.error(
                        "YouTube refused this request. It often blocks cloud servers, and some "
                        "videos are private or restricted. Please upload the audio/video file "
                        "instead, or run the app on your own PC."
                    )
                else:
                    st.error(f"Something went wrong: {name}: {e}")

# ---------- right: results ----------
with right:
    with st.container(key="result_card"):
        tab_preview, tab_recent = st.tabs(["Live Preview", "Recent Summaries"])

        with tab_preview:
            cur = st.session_state.current
            if cur is None:
                st.info("Your summary will appear here.")
                st.markdown(
                    '<div class="perk">✨ Key points and topics</div>'
                    '<div class="perk">🕒 Timestamped notes</div>'
                    '<div class="perk">🌐 Output in your language</div>'
                    '<div class="perk">⬇️ Download as Markdown</div>',
                    unsafe_allow_html=True,
                )
            else:
                if cur["thumb"]:
                    st.markdown(f'<img class="thumb" src="{cur["thumb"]}">', unsafe_allow_html=True)
                st.markdown(f"**{cur['title']}**")
                st.caption(f"{cur['mode']} · {cur['language']} · {cur['time']}")
                st.markdown(cur["result"])
                st.download_button(
                    "⬇️ Download Markdown", cur["result"], cur["file_name"], key="dl_current"
                )

        with tab_recent:
            history = st.session_state.history
            if not history:
                st.caption("Nothing yet. Summaries from this session will be listed here.")
            else:
                for i, e in enumerate(history[:10]):
                    with st.expander(f"{e['title']} · {e['mode']} · {e['time']}"):
                        st.markdown(e["result"])
                        st.download_button(
                            "⬇️ Download Markdown", e["result"], e["file_name"], key=f"dl_{i}"
                        )
                if st.button("Clear history"):
                    st.session_state.history = []
                    st.session_state.current = None
                    st.rerun()