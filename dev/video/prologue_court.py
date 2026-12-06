# The Grand Maître without the birthday (6/12/2026: the quests are for every occasion; the birthday is only named
# when the parent chose « Anniversaire »). Cut from the recorded clips, in their pauses, so nothing is recorded again:
#   python3 dev/video/prologue_court.py  ->  audio/voix/prologue-autre-{dehors,maison}-{m,f}.mp3 (the opening without
#   « Aujourd'hui, c'est ton anniversaire, ») and audio/voix/nomme-autre-{m,f}.mp3 (the knighting without « Joyeux anniversaire ! »)
# The times were found with a speech-to-text pass (faster-whisper, word times) and the pauses with ffmpeg silencedetect.
import subprocess
from pathlib import Path

VOIX = Path(__file__).resolve().parent.parent.parent / "audio" / "voix"
# clip: (end of the kept start, inside the pause after « l'ouvrir. » / « maison ! »; start of the kept end, just before « et j'ai besoin »)
CUTS = {
    "dehors-m": (21.19, 24.00),
    "dehors-f": (20.315, 22.97),
    "maison-m": (22.84, 25.80),
    "maison-f": (25.317, 28.44),
}
for clip, (a, b) in CUTS.items():
    src, out = VOIX / f"prologue-{clip}.mp3", VOIX / f"prologue-autre-{clip}.mp3"
    f = (f"[0:a]atrim=0:{a},asetpts=PTS-STARTPTS,afade=t=out:st={a - 0.02}:d=0.02[x];"
         f"[0:a]atrim=start={b},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.02[y];[x][y]concat=n=2:v=0:a=1[o]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-filter_complex", f, "-map", "[o]",
                    "-ac", "1", "-ar", "48000", "-c:a", "libmp3lame", "-b:a", "56k", str(out)], check=True)
    print(out.name)

# The knighting at the end: kept up to the pause after « du Temple », a short silence left at the end.
for clip, a in {"m": 5.67, "f": 5.89}.items():
    src, out = VOIX / f"nomme-{clip}.mp3", VOIX / f"nomme-autre-{clip}.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", f"atrim=0:{a},afade=t=out:st={a - 0.03}:d=0.03",
                    "-ac", "1", "-ar", "48000", "-c:a", "libmp3lame", "-b:a", "56k", str(out)], check=True)
    print(out.name)
