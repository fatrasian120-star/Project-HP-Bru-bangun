#!/usr/bin/env bash
set -euo pipefail

# Render still preview terlebih dahulu
blender --background --python src/build_and_preview.py

# Opsional: gabungkan audio jika file voiceover tersedia di assets/audio/
if [ -f "assets/audio/voiceover.mp3" ]; then
  echo "Voiceover ditemukan: assets/audio/voiceover.mp3"
elif [ -f "assets/audio/voiceover.wav" ]; then
  echo "Voiceover ditemukan: assets/audio/voiceover.wav"
else
  echo "Belum ada file voiceover di assets/audio/. Gunakan narasi_tts_tags.txt untuk generate suara terlebih dahulu."
fi
