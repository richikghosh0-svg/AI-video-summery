<<<<<<< HEAD
# AI Video Summarizer

Turn a YouTube link or an uploaded video/audio file into a structured summary, meeting notes, or a list of action items, in the language you choose.

It works from the command line and through a simple web interface built with Streamlit.

## Features

| Level | Feature | Status |
|---|---|---|
| Beginner | Video / audio upload | Done |
| Beginner | Transcript generation | Done (YouTube captions, or Whisper for files) |
| Beginner | Summary creation | Done |
| Intermediate | Topic extraction | Done (`Topics` section in the summary) |
| Intermediate | Timestamp generation | Done (`[mm:ss]` on key points) |
| Intermediate | Multi-language support | Done (output language option; Whisper auto-detects the spoken language) |
| Advanced | YouTube URL summarization | Done |
| Advanced | Meeting notes generator | Done (`--mode meeting`) |
| Advanced | Action item detection | Done (`--mode actions`) |
| Advanced | Speaker identification | Future work |

## How it works

```
YouTube link ──► captions (youtube-transcript-api)
                    │ no captions? download audio (yt-dlp)
                    ▼
Local file ────► Whisper (faster-whisper, runs on your PC) ──► timestamped transcript
                                                                     │
                                                          split into chunks if long
                                                                     ▼
                                              Gemini API ──► summary / meeting notes / action items
```

- Short transcripts are summarized in a single call.
- Long transcripts are split into chunks, each chunk is processed separately, and the partial results are merged into one output.
- The summarizer uses Gemini when `GEMINI_API_KEY` is set. The code can also use Claude if `ANTHROPIC_API_KEY` is set instead.

## Requirements

- Windows, macOS, or Linux
- **Python 3.12** (faster-whisper's dependencies do not yet install on newer Python versions)
- **ffmpeg**
- A free Gemini API key from https://aistudio.google.com/apikey

## Setup (Windows, cmd)

```
cd "path\to\project"
py -3.12 -m venv venv312
venv312\Scripts\activate.bat
pip install -r requirements.txt
```

Install ffmpeg once, then open a **new** cmd window so it is found:

```
winget install Gyan.FFmpeg
```

Set your key and model in the same window (`setx` makes them permanent for new windows):

```
set GEMINI_API_KEY=your_key_here
set GEMINI_MODEL=gemini-3.5-flash-lite
```

If you skip `GEMINI_MODEL`, the code defaults to `gemini-2.5-flash`.

## Usage

### Web app

```
streamlit run app.py
```

Open http://localhost:8501, paste a YouTube link or upload a file, choose the output type and language, and click **Summarize**. The result can be downloaded as a Markdown file.

### Command line

```
python summarizer.py "https://www.youtube.com/watch?v=VIDEO_ID"
python summarizer.py "talk.mp3" -o summary.md
python summarizer.py "meeting.mp4" --mode meeting -o notes.md
python summarizer.py "meeting.mp4" --mode actions -o actions.md
python summarizer.py "lecture.mp4" --language Hindi -o summary_hi.md
```

| Option | Meaning |
|---|---|
| `-o FILE` | Save the result to a file instead of printing it |
| `--mode summary` | Summary, topics, key points, takeaways (default) |
| `--mode meeting` | Overview, topics, decisions, action items, open questions |
| `--mode actions` | Action items only, as a table with owner, deadline, and timestamp |
| `--language NAME` | Output language, for example `Hindi`, `Bengali`, `Spanish` |
| `--whisper-model SIZE` | `tiny`, `base` (default), `small`, `medium`, `large-v3` |

Use `small` or larger for non-English audio. It is slower but noticeably more accurate.

## Project structure

```
summarizer.py       core logic: transcript sources, chunking, Gemini calls, command line
app.py              Streamlit web interface
requirements.txt    pinned dependencies
README.md           this file
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `open() got an unexpected keyword argument 'metadata_errors'` | The `av` package is too new. Run `pip install "av<16"`. |
| `ffmpeg is not recognized` | Open a **new** cmd window after installing ffmpeg, or restart the PC. |
| `KeyError: 'GEMINI_API_KEY'` or "Set GEMINI_API_KEY" | `set` only lasts for that cmd window. Set the key again, or use `setx`. |
| Transcript is empty or garbled | The file has no clear speech (music, noise). Use a recording with spoken content. |
| Hindi or other non-Latin text shows as boxes in cmd | cmd's font cannot draw it. Use `-o file.md` and open the file in a text editor, or use the web app. |
| Installing faster-whisper fails with a build error | Make sure the virtual environment is Python 3.12 (`python --version`). |

## Limitations

- Music and noisy audio produce poor or empty transcripts. Whisper's silence filters discard them on purpose.
- Transcription runs on the CPU, so long uploads can take several minutes.
- The web app accepts uploads up to 200 MB by default (a Streamlit setting).
- Section headings stay in English even when the content is in another language.
- Summary quality depends on the model and the transcript quality.
- There is no speaker identification yet. Action item owners only appear when someone is named in the conversation.

## Future work

- **Speaker identification** with a diarization library such as pyannote.audio (needs a Hugging Face token and extra models).
- Translated section headings.
- Export to PDF or Word.
=======
# AI-video-summery
>>>>>>> db8a63f746277a88547e811968def701d32b6360
