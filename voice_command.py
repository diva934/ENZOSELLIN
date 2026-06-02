import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import sounddevice as sd
import whisper
from scipy.io.wavfile import write as write_wav


ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent
COWORK = ROOT / "cowork_local.py"
VOICE_DIR = ROOT / "voice-data"
AUDIO_DIR = VOICE_DIR / "recordings"
MODEL_DIR = VOICE_DIR / "whisper-models"


def list_devices() -> None:
    print(sd.query_devices())


def record_wav(seconds: float, samplerate: int, device: int | None):
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    path = AUDIO_DIR / f"voice-{timestamp}.wav"
    print(f"[Voix] Enregistrement micro {seconds:.1f}s...")
    audio = sd.rec(
        int(seconds * samplerate),
        samplerate=samplerate,
        channels=1,
        dtype="float32",
        device=device,
    )
    sd.wait()
    write_wav(path, samplerate, audio)
    print(f"[Voix] Audio sauvegarde: {path}")
    return path, audio[:, 0]


def record_until_enter(samplerate: int, device: int | None):
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    path = AUDIO_DIR / f"voice-{timestamp}.wav"
    chunks: list[np.ndarray] = []

    def callback(indata, frames, time_info, status):
        if status:
            print(f"[Voix] Statut micro: {status}")
        chunks.append(indata.copy())

    print("[Voix] Enregistrement en cours. Appuie sur Entree pour arreter.")
    with sd.InputStream(samplerate=samplerate, channels=1, dtype="float32", device=device, callback=callback):
        input()

    if chunks:
        audio_2d = np.concatenate(chunks, axis=0)
    else:
        audio_2d = np.zeros((0, 1), dtype=np.float32)
    write_wav(path, samplerate, audio_2d)
    print(f"[Voix] Audio sauvegarde: {path}")
    return path, audio_2d[:, 0]


def load_local_model(model_name: str):
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[Whisper] Chargement local du modele: {model_name}")
    print(f"[Whisper] Cache modeles: {MODEL_DIR}")
    return whisper.load_model(model_name, download_root=str(MODEL_DIR))


def transcribe(model, audio, language: str) -> str:
    print("[Whisper] Transcription locale...")
    result = model.transcribe(
        audio,
        language=language,
        fp16=False,
        verbose=False,
    )
    text = (result.get("text") or "").strip()
    print(f"[Voix -> texte] {text or '(rien compris)'}")
    return text


def send_to_agent(text: str) -> int:
    print("[Voix] Transmission au cerveau de l'agent...")
    completed = subprocess.run([sys.executable, str(COWORK), text], cwd=str(ROOT), text=True)
    return completed.returncode


def run_once(args, model) -> int:
    _wav_path, audio = record_wav(args.seconds, args.samplerate, args.device)
    text = transcribe(model, audio, args.language)
    if not text:
        print("[Voix] Aucune commande detectee.")
        return 0
    if args.print_only:
        return 0
    return send_to_agent(text)


def main() -> None:
    parser = argparse.ArgumentParser(description="Commande vocale locale: micro -> Whisper -> Cowork Local")
    parser.add_argument("--list-devices", action="store_true", help="Affiche les micros disponibles.")
    parser.add_argument("--text", help="Mode test: envoie ce texte directement a l'agent sans micro.")
    parser.add_argument("--model", default=os.environ.get("WHISPER_MODEL", "base"), help="Modele Whisper local: tiny, base, small, medium, large.")
    parser.add_argument("--language", default=os.environ.get("WHISPER_LANGUAGE", "fr"))
    parser.add_argument("--seconds", type=float, default=float(os.environ.get("VOICE_SECONDS", "5")))
    parser.add_argument("--samplerate", type=int, default=int(os.environ.get("VOICE_SAMPLERATE", "16000")))
    parser.add_argument("--device", type=int, default=None, help="Index du micro sounddevice.")
    parser.add_argument("--loop", action="store_true", help="Relance une ecoute apres chaque commande.")
    parser.add_argument("--print-only", action="store_true", help="Transcrit sans envoyer a l'agent.")
    args = parser.parse_args()

    if args.list_devices:
        list_devices()
        return

    if args.text:
        raise SystemExit(send_to_agent(args.text))

    model = load_local_model(args.model)
    if args.loop:
        print("[Voix] Mode boucle. Ctrl+C pour quitter.")
        while True:
            run_once(args, model)
            print()
    else:
        raise SystemExit(run_once(args, model))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130)
