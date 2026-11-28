#!/usr/bin/env python3
"""Voix off féminine française, gratuite et locale, pour les Reels (type 2 d'abord).

Moteur : Kokoro-82M en ONNX (licence Apache 2.0, usage commercial permis), voix « ff_siwis » (française, féminine).
Tout tourne dans la session, sans clé ni service payant. Les modèles (~350 Mo) sont téléchargés une fois dans
reels/.modeles/ (non versionné) depuis les « releases » GitHub de kokoro-onnx. Prononciation : espeak-ng.

    pip install kokoro-onnx soundfile   (+ apt-get install -y espeak-ng)

Utilisé par render_reel_type2.py quand le script contient « voix » :
  "voix": {"voix": "ff_siwis", "vitesse": 1.0,
           "phrases": [{"debut": 0.2, "texte": "Chaque rue de votre ville cache un secret.",
                        "sous_titres": ["Chaque rue", "de votre **ville**", "cache un **secret**."]}, …]}
Chaque phrase est dite d'une traite (intonation naturelle) ; ses sous-titres sont répartis sur sa durée réelle.
"""
import hashlib, subprocess, urllib.request
from pathlib import Path
import numpy as np

ICI = Path(__file__).resolve().parent
MODELES = ICI / ".modeles"
URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FICHIERS = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
SR = 44100
_k = None


def moteur():
    global _k
    if _k is None:
        MODELES.mkdir(exist_ok=True)
        for f in FICHIERS:
            if not (MODELES / f).exists():
                print(f"téléchargement du modèle de voix {f}…", flush=True)
                urllib.request.urlretrieve(URL + f, MODELES / f)
        from kokoro_onnx import Kokoro
        _k = Kokoro(str(MODELES / FICHIERS[0]), str(MODELES / FICHIERS[1]))
    return _k


def dire(texte, dossier: Path, voix="ff_siwis", vitesse=1.0):
    """renvoie le signal mono 44,1 kHz (mis en cache dans dossier/voix/)"""
    dossier.mkdir(parents=True, exist_ok=True)
    cle = hashlib.sha1(f"{voix}|{vitesse:.3f}|{texte}".encode()).hexdigest()[:12]
    f = dossier / f"{cle}.wav"
    if not f.exists():
        s, sr = moteur().create(texte, voice=voix, speed=vitesse, lang="fr-fr")
        import soundfile as sf
        tmp = dossier / f"{cle}.24k.wav"
        sf.write(tmp, s, sr)
        # rééchantillonnage + nettoyage : silences de début/fin coupés, léger adoucissement des aigus, voix « posée »
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af",
                        "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                        "highpass=f=70,equalizer=f=3500:t=q:w=1:g=-2,acompressor=threshold=-18dB:ratio=2.5:attack=5:release=80",
                        "-ar", str(SR), "-ac", "1", str(f)], check=True)
        tmp.unlink()
    import soundfile as sf
    x, _ = sf.read(f, dtype="float32")
    return x


def preparer(script, dossier: Path):
    """génère les phrases, ajuste la vitesse pour tenir dans le créneau, calcule les sous-titres.
    Renvoie (pistes [(debut, signal)], sous_titres [{debut, fin, texte}], reperes {(i, j): instant})."""
    V = script["voix"]; ph = V["phrases"]
    pistes, st, rep = [], [], {}
    for i, p in enumerate(ph):
        lim = (ph[i + 1]["debut"] if i + 1 < len(ph) else script["duree"] - .3) - p["debut"] - .15
        vit = V.get("vitesse", 1.0)
        x = dire(p["texte"], dossier, V.get("voix", "ff_siwis"), vit)
        while len(x) / SR > lim and vit < 1.3:        # trop long pour son créneau : on accélère un peu
            vit = round(vit + .05, 2)
            x = dire(p["texte"], dossier, V.get("voix", "ff_siwis"), vit)
        d = len(x) / SR
        if d > lim:
            print(f"⚠ phrase {i + 1} trop longue ({d:.1f} s pour {lim:.1f} s) : raccourcir le texte")
        pistes.append((p["debut"], x))
        morceaux = p.get("sous_titres") or []
        poids = [max(1, len(m.replace("**", ""))) for m in morceaux]
        t = p["debut"]
        for j, (m, w) in enumerate(zip(morceaux, poids)):
            dt = d * w / sum(poids)
            rep[(i, j)] = t
            st.append({"debut": round(t, 3), "fin": round(t + dt + (.25 if j == len(morceaux) - 1 else 0), 3), "texte": m})
            t += dt
        rep[(i, "fin")] = p["debut"] + d
        print(f"  voix {i + 1} : {d:.1f} s (vitesse {vit})")
    return pistes, st, rep
