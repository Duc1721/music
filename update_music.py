import os
import re
import json
import subprocess
import sys
import unicodedata

SONGS_FILE = "songs.txt"
MUSIC_DIR = "MUSIC"
APP_JS_FILE = "app.js"
AUDIO_BITRATE = "64k"  # 64k hoac 96k de nhe cho Nokia HMD 105 4G

def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9\s-]", "", text).strip().lower()
    text = re.sub(r"[-\s]+", "_", text)
    return text or "song"

def parse_songs_file(path):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("# Cu phap moi dong: Ten bai hat | Ca si | Album | (tuy chon: link YouTube/MP4/MP3)\n")
            f.write("# Vi du:\n")
            f.write("Blue | Yung Kai | Singles\n")
        print(f"Da tao file mau '{path}'. Hay them danh sach bai hat vao file nay roi chay lai.")
        return []

    songs = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split("|")]
            title = parts[0] if len(parts) > 0 else "Unknown"
            artist = parts[1] if len(parts) > 1 and parts[1] else "Unknown"
            album = parts[2] if len(parts) > 2 and parts[2] else "Singles"
            target = parts[3] if len(parts) > 3 and parts[3] else f"ytsearch1:{title} {artist} audio"
            filename = f"{slugify(artist)}_{slugify(title)}.mp3"
            songs.append({
                "title": title,
                "artist": artist,
                "album": album,
                "target": target,
                "filename": filename
            })
    return songs

def download_song(song):
    os.makedirs(MUSIC_DIR, exist_ok=True)
    out_path = os.path.join(MUSIC_DIR, song["filename"])
    if os.path.exists(out_path):
        print(f"[BO QUA] Da co san: {out_path}")
        return True

    print(f"[DANG TAI] {song['title']} - {song['artist']}...")
    out_template = os.path.join(MUSIC_DIR, f"{slugify(song['artist'])}_{slugify(song['title'])}.%(ext)s")

    cmd = [
        sys.executable, "-m", "yt_dlp",
        "-x",
        "--audio-format", "mp3",
        "--audio-quality", AUDIO_BITRATE,
        "--no-playlist",
        "--postprocessor-args", f"ffmpeg:-ar 44100 -ac 2 -b:a {AUDIO_BITRATE}",
        "-o", out_template,
        song["target"]
    ]
    try:
        subprocess.run(cmd, check=True)
        return os.path.exists(out_path)
    except Exception as e:
        print(f"[LOI] Khong tai duoc '{song['title']}': {e}")
        return False

def load_existing_songs_from_app_js(content):
    existing = []
    m = re.search(r"var\s+ALL_SONGS\s*=\s*(\[.*?\]);", content, flags=re.S)
    if not m:
        return existing
    raw = m.group(1)
    try:
        # Thu parse JSON chuan truoc
        data = json.loads(raw)
        if isinstance(data, list):
            return data
    except Exception:
        pass
    # Fallback cho JS object literals
    for match in re.finditer(
        r"\{\s*title\s*:\s*\"([^\"]*)\"\s*,\s*artist\s*:\s*\"([^\"]*)\"\s*,\s*album\s*:\s*\"([^\"]*)\"\s*,\s*src\s*:\s*\"([^\"]*)\"\s*\}",
        raw
    ):
        existing.append({
            "title": match.group(1),
            "artist": match.group(2),
            "album": match.group(3),
            "src": match.group(4)
        })
    return existing

def update_app_js(songs, keep_existing=True):
    if not os.path.exists(APP_JS_FILE):
        print(f"[CANH BAO] Khong tim thay {APP_JS_FILE}.")
        return

    with open(APP_JS_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    merged = []
    seen_keys = set()

    if keep_existing:
        for item in load_existing_songs_from_app_js(content):
            src = item.get("src", "")
            # Giu neu file ton tai trong MUSIC/ hoac la URL ngoai
            if src.startswith("http") or (src and os.path.exists(src.replace("/", os.sep))):
                key = (item.get("title", "").lower(), item.get("artist", "").lower())
                if key not in seen_keys:
                    seen_keys.add(key)
                    merged.append(item)

    for s in songs:
        rel_src = f"{MUSIC_DIR}/{s['filename']}"
        if os.path.exists(rel_src):
            key = (s["title"].lower(), s["artist"].lower())
            if key not in seen_keys:
                seen_keys.add(key)
                merged.append({
                    "title": s["title"],
                    "artist": s["artist"],
                    "album": s["album"],
                    "src": rel_src
                })

    albums_set = []
    for item in merged:
        alb = item.get("album") or "Singles"
        if alb not in albums_set:
            albums_set.append(alb)

    songs_js = json.dumps(merged, ensure_ascii=False, indent=2)
    albums_js = json.dumps(albums_set, ensure_ascii=False, indent=2)

    content_new = re.sub(
        r"var\s+ALL_SONGS\s*=\s*\[.*?\];",
        f"var ALL_SONGS = {songs_js};",
        content,
        flags=re.S
    )
    content_new = re.sub(
        r"var\s+ALBUMS\s*=\s*\[.*?\];",
        f"var ALBUMS = {albums_js};",
        content_new,
        flags=re.S
    )

    with open(APP_JS_FILE, "w", encoding="utf-8") as f:
        f.write(content_new)

    print(f"[XONG] Da cap nhat {len(merged)} bai hat va {len(albums_set)} album vao {APP_JS_FILE}.")

def main():
    keep_existing = "--replace" not in sys.argv
    songs = parse_songs_file(SONGS_FILE)
    if not songs:
        return
    for s in songs:
        download_song(s)
    update_app_js(songs, keep_existing=keep_existing)

if __name__ == "__main__":
    main()
