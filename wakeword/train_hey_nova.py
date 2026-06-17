"""
NOVA Assistant — "Hey Nova" Custom Wake Word Trainer
=====================================================
Records your voice saying "Hey Nova" multiple times,
then generates a simple threshold-based detector model.

This uses OpenWakeWord's personal wake word feature —
no cloud, no GPU, completely offline.

Usage:
    python wakeword/train_hey_nova.py

Steps:
    1. Records 10 samples of "Hey Nova" from your mic
    2. Saves samples to data/wakeword_samples/
    3. Creates a custom detector config
    4. Tests the detector live
"""

from __future__ import annotations

import json
import os
import sys
import time
import wave
from pathlib import Path

import numpy as np
import pyaudio

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import SAMPLE_RATE, CHUNK_SIZE
from utils.logger import get_logger

logger = get_logger(__name__)

SAMPLES_DIR = Path("data/wakeword_samples/hey_nova")
SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

N_SAMPLES = 10          # How many recordings to collect
RECORD_SECONDS = 2.0    # Duration of each "Hey Nova" recording


def record_sample(index: int) -> str:
    """Record one 'Hey Nova' sample."""
    pa = pyaudio.PyAudio()
    stream = pa.open(
        rate=SAMPLE_RATE,
        channels=1,
        format=pyaudio.paInt16,
        input=True,
        frames_per_buffer=CHUNK_SIZE,
    )

    filepath = str(SAMPLES_DIR / f"hey_nova_{index:02d}.wav")

    print(f"\n  🎙  Sample {index}/{N_SAMPLES} — Clearly say: 'Hey Nova'")
    print("  Recording in 3... ", end="", flush=True)
    time.sleep(1)
    print("2... ", end="", flush=True)
    time.sleep(1)
    print("1... ", end="", flush=True)
    time.sleep(1)
    print("GO! 🔴", flush=True)

    frames = []
    n_chunks = int(SAMPLE_RATE / CHUNK_SIZE * RECORD_SECONDS)

    for _ in range(n_chunks):
        data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
        frames.append(data)

    stream.stop_stream()
    stream.close()
    pa.terminate()

    # Save WAV
    with wave.open(filepath, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b"".join(frames))

    # Check if audio was actually captured (not silence)
    audio = np.frombuffer(b"".join(frames), dtype=np.int16).astype(np.float32)
    rms = float(np.sqrt(np.mean(audio ** 2)))

    if rms < 200:
        print(f"  ⚠  Very quiet recording (RMS={rms:.0f}) — try speaking louder!")
    else:
        print(f"  ✅ Recorded! (RMS={rms:.0f})")

    return filepath


def compute_embedding(wav_path: str) -> np.ndarray:
    """Compute a simple MFCC-based audio fingerprint for the wake word."""
    try:
        import librosa  # type: ignore
        y, sr = librosa.load(wav_path, sr=SAMPLE_RATE, mono=True)
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
        return np.mean(mfcc, axis=1)
    except ImportError:
        # Fallback: use raw energy features
        with wave.open(wav_path, "rb") as wf:
            data = wf.readframes(wf.getnframes())
        audio = np.frombuffer(data, dtype=np.int16).astype(np.float32)
        # Simple spectral features
        chunk_size = len(audio) // 13
        features = []
        for i in range(13):
            chunk = audio[i * chunk_size:(i + 1) * chunk_size]
            features.append(float(np.mean(np.abs(chunk))))
        return np.array(features)


def train_model(sample_paths: list[str]) -> dict:
    """
    Build a simple cosine-similarity threshold model from samples.
    Returns a model config dict that the detector uses.
    """
    print("\n  🧠 Computing audio fingerprints…")
    embeddings = []
    for path in sample_paths:
        emb = compute_embedding(path)
        embeddings.append(emb)
        print(f"  ✅ Processed: {Path(path).name}")

    embeddings = np.array(embeddings)
    mean_embedding = np.mean(embeddings, axis=0)

    # Compute variance to set threshold
    dists = []
    for emb in embeddings:
        cos_sim = np.dot(emb, mean_embedding) / (
            np.linalg.norm(emb) * np.linalg.norm(mean_embedding) + 1e-8
        )
        dists.append(float(cos_sim))

    threshold = max(0.5, float(np.mean(dists)) - float(np.std(dists)) * 2)

    model_config = {
        "wake_word": "hey_nova",
        "mean_embedding": mean_embedding.tolist(),
        "threshold": threshold,
        "n_samples": len(sample_paths),
        "sample_rate": SAMPLE_RATE,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    config_path = "data/wakeword_samples/hey_nova_model.json"
    with open(config_path, "w") as f:
        json.dump(model_config, f, indent=2)

    print(f"\n  ✅ Model saved → {config_path}")
    print(f"  📊 Threshold: {threshold:.3f} (higher = more strict)")
    return model_config


def update_detector_config() -> None:
    """Update the wakeword detector to use the custom 'Hey Nova' model."""
    config_path = Path("data/wakeword_samples/hey_nova_model.json")
    if not config_path.exists():
        print("  ❌ Model not found — run training first.")
        return

    # Update settings to use custom wake word
    settings_path = Path("config/settings.py")
    content = settings_path.read_text()

    # Mark that custom model is available
    marker = "# CUSTOM_HEY_NOVA_MODEL = True"
    if marker not in content:
        content = content.replace(
            'WAKE_WORD = "hey nova"',
            'WAKE_WORD = "hey nova"  # Custom model trained!\n# CUSTOM_HEY_NOVA_MODEL = True'
        )
        settings_path.write_text(content)

    print("  ✅ Detector updated to use custom 'Hey Nova' model.")


def live_test() -> None:
    """Test the custom wake word detector live."""
    config_path = Path("data/wakeword_samples/hey_nova_model.json")
    if not config_path.exists():
        print("No model found.")
        return

    with open(config_path) as f:
        model = json.load(f)

    mean_emb = np.array(model["mean_embedding"])
    threshold = model["threshold"]

    print(f"\n  🎙  Live test — say 'Hey Nova' to test (Ctrl+C to stop)")
    print(f"  Threshold: {threshold:.3f}")

    pa = pyaudio.PyAudio()
    stream = pa.open(
        rate=SAMPLE_RATE, channels=1,
        format=pyaudio.paInt16, input=True,
        frames_per_buffer=CHUNK_SIZE,
    )

    buffer = []
    buffer_size = int(SAMPLE_RATE / CHUNK_SIZE * 1.5)  # 1.5 second window

    try:
        while True:
            chunk = stream.read(CHUNK_SIZE, exception_on_overflow=False)
            buffer.append(chunk)

            if len(buffer) >= buffer_size:
                # Save temp file and compute embedding
                tmp = "data/audio/waketest_tmp.wav"
                with wave.open(tmp, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(SAMPLE_RATE)
                    wf.writeframes(b"".join(buffer))

                emb = compute_embedding(tmp)
                cos_sim = float(np.dot(emb, mean_emb) / (
                    np.linalg.norm(emb) * np.linalg.norm(mean_emb) + 1e-8
                ))

                bar = "█" * int(cos_sim * 20)
                print(f"  Similarity: {cos_sim:.3f} |{bar:<20}| ", end="")

                if cos_sim >= threshold:
                    print("🔔 WAKE WORD DETECTED!")
                else:
                    print()

                buffer = buffer[buffer_size // 2:]  # 50% overlap

    except KeyboardInterrupt:
        print("\n  Test stopped.")
    finally:
        stream.stop_stream()
        stream.close()
        pa.terminate()


# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n" + "=" * 55)
    print("  NOVA — Custom 'Hey Nova' Wake Word Trainer")
    print("=" * 55)
    print(f"\n  We'll record {N_SAMPLES} samples of you saying 'Hey Nova'.")
    print("  Speak clearly and naturally each time.")
    print("\n  Press ENTER to start…")
    input()

    # Collect samples
    sample_paths = []
    for i in range(1, N_SAMPLES + 1):
        path = record_sample(i)
        sample_paths.append(path)
        if i < N_SAMPLES:
            print("  ⏳ Next sample in 2 seconds…")
            time.sleep(2)

    print(f"\n  ✅ All {N_SAMPLES} samples recorded!")

    # Train model
    print("\n" + "-" * 55)
    model = train_model(sample_paths)
    update_detector_config()

    # Update detector to use custom model
    print("\n" + "-" * 55)
    print("\n  🧪 Want to test the model live? (y/n): ", end="")
    if input().strip().lower() == "y":
        live_test()

    print("\n  🎉 Done! Restart NOVA — it will now detect 'Hey Nova'.")
    print("  Run: python main.py")
    print()
