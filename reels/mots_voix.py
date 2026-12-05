#!/usr/bin/env python3
"""Horodatage mot par mot d'une voix off (faster-whisper « small », local et gratuit).
    python3 reels/mots_voix.py sorties/<dossier>/voix-b.mp3 > sorties/<dossier>/mots.json"""
import json, os, subprocess, sys
from pathlib import Path
os.environ.setdefault("HF_HOME", str(Path(__file__).resolve().parent / ".modeles/hf"))
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
import numpy as np
from faster_whisper import WhisperModel
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", sys.argv[1], "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
m = WhisperModel("small", device="cpu", compute_type="int8")
segs, _ = m.transcribe(np.frombuffer(raw, np.float32), language="fr", word_timestamps=True)
print(json.dumps([{"mot": w.word.strip(), "debut": round(w.start, 2), "fin": round(w.end, 2)} for s in segs for w in s.words], ensure_ascii=False, indent=0))
