"""Etapa opcional do instalador. Recebe somente a pasta do modelo."""
import hashlib
import os
import sys
from pathlib import Path

REVISAO = "536b0662742c02347bc0e980a01041f333bce120"
ARQUIVOS = {
    "config.json": "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
    "model.bin": "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}


def conferir(pasta):
    for nome, esperado in ARQUIVOS.items():
        if not (pasta / nome).is_file():
            return False
        with (pasta / nome).open("rb") as arquivo:
            if hashlib.file_digest(arquivo, "sha256").hexdigest() != esperado:
                return False
    return True


def instalar(pasta):
    pasta.mkdir(parents=True, exist_ok=True)
    pronto = pasta / "pronto"
    if not conferir(pasta):
        pronto.unlink(missing_ok=True)
        os.environ.update(HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
                          HF_HUB_DISABLE_XET="1")
        from huggingface_hub import snapshot_download
        snapshot_download("Systran/faster-whisper-small", revision=REVISAO,
                          local_dir=pasta, allow_patterns=list(ARQUIVOS), token=False)
        if not conferir(pasta):
            raise RuntimeError("Os arquivos baixados não passaram na conferência.")
    pronto.write_text(REVISAO, encoding="ascii")


if __name__ == "__main__":
    instalar(Path(sys.argv[1]))
