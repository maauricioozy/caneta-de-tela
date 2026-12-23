"""Processo auxiliar da Caneta: reconhece escrita à mão com o reconhecedor do próprio Windows (local).

O reconhecedor do Windows não termina quando chamado de dentro do processo do Qt (a Caneta travava),
então ele roda aqui, num processo à parte. Protocolo, uma linha JSON por pedido:
  entrada: {"tracos": [[[x, y], ...], ...]}
  saída:   {"palavras": [[texto, [x, y, w, h], [candidatos...]], ...]}  ou  {"erro": "..."}
"""
import asyncio
import json
import sys

from winrt.windows.foundation import Point
from winrt.windows.ui.input.inking import (InkRecognitionTarget, InkRecognizerContainer, InkStrokeBuilder,
                                           InkStrokeContainer)

RECOGNIZER = InkRecognizerContainer()
for _r in RECOGNIZER.get_recognizers():
    if "Portugu" in _r.name:
        RECOGNIZER.set_default_recognizer(_r)
        break


async def recognize(strokes):
    builder, container = InkStrokeBuilder(), InkStrokeContainer()
    for pts in strokes:
        pts = [Point(x, y) for x, y in pts]
        if len(pts) == 1:
            pts.append(Point(pts[0].x + 0.6, pts[0].y + 0.6))
        container.add_stroke(builder.create_stroke(pts))
    words = []
    for r in await RECOGNIZER.recognize_async(container, InkRecognitionTarget.ALL):
        cands = list(r.get_text_candidates())
        br = r.bounding_rect
        if cands and cands[0].strip():
            words.append([cands[0], [br.x, br.y, br.width, br.height], cands])
    return words


def main():
    # acentos (reunião, próximo): sem isto o Windows grava em cp1252 e a Caneta não lê
    sys.stdin.reconfigure(encoding="utf-8-sig")  # aceita também entrada com BOM (PowerShell)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(json.dumps({"pronto": True}) + "\n")
    sys.stdout.flush()
    for line in sys.stdin:
        try:
            req = json.loads(line)
            out = {"palavras": asyncio.run(recognize(req["tracos"]))}
        except Exception as exc:  # noqa: BLE001
            out = {"erro": repr(exc)}
        sys.stdout.write(json.dumps(out) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
