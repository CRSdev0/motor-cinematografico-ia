"""Componentes nativos del kit: primero la copia incluida, después PATH."""
import os
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
EXE = ".exe" if os.name == "nt" else ""
BUNDLED = {
    "ffmpeg": [ROOT/"offline"/"bin"/f"ffmpeg{EXE}"],
    "ffprobe": [ROOT/"offline"/"bin"/f"ffprobe{EXE}"],
    "espeak-ng": [ROOT/"offline"/"espeak-ng"/f"espeak-ng{EXE}"],
}
MISSING = {
    "ffmpeg": "Falta ffmpeg. Usa el kit Windows offline o instálalo en PATH",
    "ffprobe": "Falta ffprobe. Usa el kit Windows offline o instálalo en PATH",
    "espeak-ng": "Falta eSpeak NG. Usa el kit Windows offline, instálalo en PATH o exporta sin voz",
}


def find(name):
    """Devuelve la ruta absoluta del ejecutable o None si no está disponible."""
    for path in BUNDLED[name]:
        if path.is_file():
            return str(path)
    return shutil.which(name)


def executable(name):
    """Ruta lista para subprocess; falla con una indicación accionable si falta."""
    path = find(name)
    if path is None:
        raise ValueError(MISSING[name])
    return path
