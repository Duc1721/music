import os
import re
import tempfile
import unicodedata
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
import yt_dlp

app = FastAPI(title="Vitero Lite Backend API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

AUDIO_BITRATE = os.environ.get("AUDIO_BITRATE", "64k")


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "song").encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9\s-]", "", text).strip().lower()
    text = re.sub(r"[-\s]+", "_", text)
    return text or "song"


def format_duration(seconds) -> str:
    if not seconds:
        return "--:--"
    m, s = divmod(int(seconds), 60)
    return f"{m}:{s:02d}"


def cleanup_dir(path: str):
    try:
        for f in os.listdir(path):
            os.remove(os.path.join(path, f))
        os.rmdir(path)
    except Exception:
        pass


@app.get("/")
def root():
    return {"status": "ok", "service": "Vitero Lite API", "bitrate": AUDIO_BITRATE}


@app.get("/search")
def search_songs(q: str = Query(..., min_length=1), limit: int = Query(5, ge=1, le=10)):
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
    }
    results = []
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"ytsearch{limit}:{q}", download=False)
            for entry in (info.get("entries") or []):
                if not entry:
                    continue
                vid_id = entry.get("id") or ""
                url = entry.get("url") or (f"https://www.youtube.com/watch?v={vid_id}" if vid_id else "")
                if not url:
                    continue
                results.append({
                    "id": vid_id,
                    "title": entry.get("title") or "Unknown",
                    "artist": entry.get("uploader") or entry.get("channel") or "Internet",
                    "duration": format_duration(entry.get("duration")),
                    "url": url,
                })
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search error: {e}")

    return {"query": q, "results": results}


@app.get("/download")
def download_mp3(url: str = Query(..., min_length=5), title: str = Query("song")):
    tmpdir = tempfile.mkdtemp(prefix="vitero_")
    safe_name = slugify(title)
    out_template = os.path.join(tmpdir, f"{safe_name}.%(ext)s")

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": out_template,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": AUDIO_BITRATE.replace("k", ""),
            }
        ],
        "postprocessor_args": ["-ar", "44100", "-ac", "2", "-b:a", AUDIO_BITRATE],
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except Exception as e:
        cleanup_dir(tmpdir)
        raise HTTPException(status_code=500, detail=f"Download error: {e}")

    mp3_path = os.path.join(tmpdir, f"{safe_name}.mp3")
    if not os.path.exists(mp3_path):
        # Fallback: find any .mp3 created in tmpdir
        found = [os.path.join(tmpdir, f) for f in os.listdir(tmpdir) if f.lower().endswith(".mp3")]
        if not found:
            cleanup_dir(tmpdir)
            raise HTTPException(status_code=500, detail="Khong tao duoc file MP3")
        mp3_path = found[0]

    return FileResponse(
        path=mp3_path,
        media_type="audio/mpeg",
        filename=f"{safe_name}.mp3",
        background=BackgroundTask(cleanup_dir, tmpdir),
    )
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "https://duc1721.github.io",
    ],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)