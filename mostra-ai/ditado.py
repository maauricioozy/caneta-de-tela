"""Processo de transcrição descartável. Não baixa pesos nem chama serviços."""
import json
import os
import sys
import wave
import numpy as np
from pathlib import Path

os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TRANSFORMERS_OFFLINE="1")
from faster_whisper import WhisperModel


def executar(arquivos):
    local = Path(sys.argv[1]).resolve(strict=True)
    motor = WhisperModel(str(local), device="cpu", compute_type="int8", local_files_only=True)
    resultado = []
    for arquivo in arquivos:
        with wave.open(arquivo, "rb") as w:
            if (w.getframerate(), w.getsampwidth(), w.getnchannels()) != (48000, 2, 1):
                raise ValueError("Voz fora do padrão do projeto")
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32)
        # FIR passa-baixas antes da decimação 48 kHz para 16 kHz.
        h = np.sinc(.308 * np.arange(-48, 49)) * np.hamming(97)
        audio = np.convolve(x, (h / h.sum()).astype(np.float32), mode="same")[::3].copy() / 32768
        partes, _ = motor.transcribe(audio, language="pt", beam_size=5, word_timestamps=True,
                                     condition_on_previous_text=False, vad_filter=True,
                                     vad_parameters={"min_silence_duration_ms": 550, "speech_pad_ms": 250})
        palavras = [[w.word.strip(), round(w.start, 3), round(w.end, 3)] for s in partes
                    for w in s.words if w.word.strip()]
        resultado.append(palavras)
    return resultado


if __name__ == "__main__":
    sys.stdout.buffer.write(json.dumps(executar(json.load(sys.stdin))).encode("utf-8"))
