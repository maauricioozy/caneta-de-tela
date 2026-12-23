"""Teste de ponta a ponta da Caneta com mouse e teclado de verdade (SendInput).

Uso:  python testes/teste_real.py <pasta_de_saida>
Feche a Caneta antes (o teste abre a própria, com configuração isolada) e não mexa no mouse
durante o teste (cerca de 2 minutos). Sai com código 0 só se tudo passar.
"""
import ctypes
import json
import math
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

ctypes.windll.shcore.SetProcessDpiAwareness(2)
user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.GetForegroundWindow.restype = wintypes.HWND
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]

AQUI = Path(__file__).resolve().parent
CANETA = AQUI.parent / "caneta.py"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else AQUI / "_saida").resolve()
OUT.mkdir(parents=True, exist_ok=True)
ESTADO = OUT / "estado.json"
ALVO = OUT / "alvo.json"
resultados = []

VK_CTRL, VK_SHIFT, VK_ESC, VK_PRTSC, VK_RCTRL = 0x11, 0x10, 0x1B, 0x2C, 0xA3


# ---------------------------------------------------------------- entrada simulada

def tecla(vk, solta=False, estendida=False):
    user32.keybd_event(vk, 0, (2 if solta else 0) | (1 if estendida else 0), 0)


def combo(*vks):
    for v in vks:
        tecla(v, estendida=v == VK_PRTSC)
        time.sleep(0.03)
    for v in reversed(vks):
        tecla(v, solta=True, estendida=v == VK_PRTSC)
        time.sleep(0.02)
    time.sleep(0.3)


def esc():
    combo(VK_ESC)


def digita(texto):
    for ch in texto.upper():
        tecla(ord(ch))
        tecla(ord(ch), solta=True)
        time.sleep(0.05)
    time.sleep(0.2)


PROCESSOS = {}


def move(x, y):
    # trava de segurança: sem a janela alvo ou a Caneta, os cliques cairiam nos programas abertos
    for nome, proc in PROCESSOS.items():
        if proc.poll() is not None:
            raise RuntimeError(f"{nome} fechou: teste interrompido para não clicar em outras janelas")
    user32.SetCursorPos(int(x), int(y))


def _desliza(x, y, passos=8):
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    for i in range(1, passos + 1):
        move(pt.x + (x - pt.x) * i / passos, pt.y + (y - pt.y) * i / passos)
        time.sleep(0.03)


def passa(x, y):
    """Leva o mouse até o botão como a mão faz: chega perto e entra devagar (a dica precisa de
    movimento dentro da barra; um salto direto de fora não abre dica, nem no uso real)."""
    _desliza(x, y + 60)
    _desliza(x, y + 3)
    _desliza(x, y)


def botao(down, direito=False):
    flags = {(True, False): 0x2, (False, False): 0x4, (True, True): 0x8, (False, True): 0x10}
    user32.mouse_event(flags[(down, direito)], 0, 0, 0, 0)


def roda(n):
    user32.mouse_event(0x800, 0, 0, ctypes.c_uint32(120 * n & 0xFFFFFFFF).value, 0)


def clica(x, y, direito=False):
    move(x, y)
    time.sleep(0.15)
    botao(True, direito)
    time.sleep(0.05)
    botao(False, direito)
    time.sleep(0.35)


def traca(pontos, direito=False, no_meio=None):
    move(*pontos[0])
    time.sleep(0.12)
    botao(True, direito)
    time.sleep(0.06)
    for i, (x, y) in enumerate(pontos[1:], 1):
        move(x, y)
        time.sleep(0.012)
        if no_meio and i == len(pontos) // 2:
            no_meio()
    time.sleep(0.06)
    botao(False, direito)
    time.sleep(0.3)


def arrasta(x0, y0, x1, y1, passos=25, no_meio=None):
    traca([(x0 + (x1 - x0) * i / passos, y0 + (y1 - y0) * i / passos) for i in range(passos + 1)],
          no_meio=no_meio)


def circulo(cx, cy, r, n=36, inicio=-0.8):
    return [(cx + r * math.cos(inicio + 2 * math.pi * i / n), cy + r * math.sin(inicio + 2 * math.pi * i / n))
            for i in range(n + 1)]


def reta(x0, y0, x1, y1, n=15):
    return [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)]


def tracos_de_caneta(palavra, x0, y0, altura):
    """Traços de caneta de uma palavra, pela fonte de traço único Hershey (pip install Hershey-Fonts).
    Sem a fonte, desenha um "ola" simples com círculos e retas."""
    try:
        from HersheyFonts import HersheyFonts
    except ImportError:
        return [circulo(x0 + 30, y0 + 60, 32), reta(x0 + 90, y0, x0 + 90, y0 + 95, 18),
                circulo(x0 + 145, y0 + 60, 30) + reta(x0 + 175, y0 + 30, x0 + 175, y0 + 95, 12)]
    hf = HersheyFonts()
    hf.load_default_font("rowmans")
    hf.normalize_rendering(altura)
    tracos = []
    for (x1, y1), (x2, y2) in hf.lines_for_text(palavra):
        p1, p2 = (x0 + x1, y0 + altura - y1), (x0 + x2, y0 + altura - y2)
        if tracos and abs(tracos[-1][-1][0] - p1[0]) < 0.01 and abs(tracos[-1][-1][1] - p1[1]) < 0.01:
            tracos[-1].append(p2)
        else:
            tracos.append([p1, p2])
    return tracos


# ---------------------------------------------------------------- leitura de estado

def ler(caminho):
    for _ in range(20):
        try:
            return json.loads(caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            time.sleep(0.05)
    return None


def estado():
    return ler(ESTADO)


def espera(cond, timeout=4.0):
    fim = time.time() + timeout
    e = None
    while time.time() < fim:
        e = estado()
        try:
            if e and cond(e):
                return e
        except (KeyError, IndexError, TypeError):
            pass
        time.sleep(0.1)
    return e


def raiz(h):
    return user32.GetAncestor(h, 2) if h else 0


def frente():
    h = raiz(user32.GetForegroundWindow())
    buf = ctypes.create_unicode_buffer(200)
    user32.GetWindowTextW(h, buf, 200)
    return h, buf.value


def janela_em(x, y):
    return raiz(user32.WindowFromPoint(wintypes.POINT(int(x), int(y))))


def check(nome, ok, detalhe=""):
    resultados.append({"teste": nome, "ok": bool(ok), "detalhe": detalhe})
    print(("PASSOU " if ok else "FALHOU ") + nome + (f"  [{detalhe}]" if detalhe and not ok else ""), flush=True)


def itens(e, tela=0):
    return e["telas"][tela]["itens"]


def textos(e, tela=0):
    return e["telas"][tela]["textos"]


def area_de_transferencia():
    try:
        from PIL import ImageGrab
        return ImageGrab.grabclipboard()
    except Exception:  # noqa: BLE001
        return None


def pixels_da_cor(img, cor_hex, tol=40):
    r0, g0, b0 = int(cor_hex[1:3], 16), int(cor_hex[3:5], 16), int(cor_hex[5:7], 16)
    rgb = img.convert("RGB")
    w, h = rgb.size
    n = 0
    for x in range(0, w, 2):
        for y in range(0, h, 2):
            r, g, b = rgb.getpixel((x, y))
            if abs(r - r0) + abs(g - g0) + abs(b - b0) < tol:
                n += 1
    return n


# ---------------------------------------------------------------- janela alvo (um campo de mensagem qualquer)

ALVO_PY = r"""
import ctypes, json, os, sys, tkinter as tk
ctypes.windll.shcore.SetProcessDpiAwareness(2)
root = tk.Tk(); root.title('Alvo do teste da Caneta'); root.geometry('760x520+120+140')
t = tk.Text(root, font=('Segoe UI', 14)); t.pack(fill='both', expand=True)
cliques = [0]
t.bind('<Button-1>', lambda e: cliques.__setitem__(0, cliques[0] + 1), add='+')
def tick():
    try:
        tmp = sys.argv[1] + '.tmp'
        open(tmp, 'w').write(json.dumps({'texto': t.get('1.0', 'end').strip(), 'cliques': cliques[0]}))
        os.replace(tmp, sys.argv[1])
    except OSError:
        pass  # o teste pode estar lendo o arquivo neste instante; grava no próximo ciclo
    root.after(100, tick)
tick(); root.mainloop()
"""


def main():
    for f in (ESTADO, ALVO):
        if f.exists():
            f.unlink()
    env = dict(os.environ, CANETA_DIR=str(OUT / "config"))
    (OUT / "config").mkdir(exist_ok=True)
    (OUT / "config" / "config.json").write_text(json.dumps({
        "versao": 3, "pasta_capturas": str(OUT / "capturas"), "salvar_recortes": True}), encoding="utf-8")
    alvo = subprocess.Popen([sys.executable, "-c", ALVO_PY, str(ALVO)])
    log = open(OUT / "caneta-stderr.txt", "w", encoding="utf-8")
    caneta = subprocess.Popen([sys.executable, str(CANETA), "--estado", str(ESTADO)], env=env,
                              stdout=log, stderr=subprocess.STDOUT, creationflags=0x08000000)
    PROCESSOS.update({"janela alvo": alvo, "Caneta": caneta})
    try:
        rodar()
        e = estado()
        if e:
            (OUT / "eventos.txt").write_text(chr(10).join(e.get("eventos", [])), encoding="utf-8")
    finally:
        caneta.terminate()
        alvo.terminate()
        log.close()
    falhas = [r for r in resultados if not r["ok"]]
    (OUT / "resultado.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{len(resultados) - len(falhas)} de {len(resultados)} passaram")
    sys.exit(1 if falhas else 0)


def rodar():
    for _ in range(50):
        if ALVO.exists() and ler(ALVO):
            break
        time.sleep(0.1)
    e = espera(lambda e: e["barra"]["visivel"], 12)
    check("caneta abriu com a barra visível", e and e["barra"]["visivel"])
    alvo_h = user32.FindWindowW(None, "Alvo do teste da Caneta")
    if not e or not alvo_h:
        check("janela alvo abriu", bool(alvo_h))
        return
    check("todos os atalhos registrados (Ctrl+Q e PrtSc inclusos)", not e["atalhos_falharam"],
          str(e["atalhos_falharam"]))
    btn = e["barra"]["botoes"]
    barra_h = e["barra"]["hwnd"]
    foco_no_alvo = lambda: (frente()[0] == alvo_h, f"frente={frente()} alvo={alvo_h}")

    # 1. modo mouse: clique atravessa e foco na janela alvo
    antes = ler(ALVO)["cliques"]
    clica(500, 400)
    fim = time.time() + 2
    while ler(ALVO)["cliques"] == antes and time.time() < fim:
        time.sleep(0.1)
    check("modo mouse: clique atravessa a tela de desenho", ler(ALVO)["cliques"] == antes + 1,
          f"{antes} -> {ler(ALVO)['cliques']}, janela no ponto={janela_em(500, 400)} alvo={alvo_h}")
    digita("a")
    check("modo mouse: digita na janela de baixo", ler(ALVO)["texto"].endswith("a"), ler(ALVO)["texto"])

    # 2. dica com descrição e atalho ao passar o mouse
    passa(*btn["caneta"])
    e = espera(lambda e: "Ctrl+Shift+2" in e["dica"], 4)
    check("dica da caneta mostra descrição e Ctrl+Shift+2", "Ctrl+Shift+2" in e["dica"] and "Caneta" in e["dica"],
          e["dica"])
    passa(*btn["borracha"])
    e = espera(lambda e: "Ctrl+Shift+3" in e["dica"], 4)
    check("dica da borracha mostra Ctrl+Shift+3", "Ctrl+Shift+3" in e["dica"], e["dica"])
    passa(*btn["recorte"])
    e = espera(lambda e: "Ctrl+Q" in e["dica"], 4)
    check("dica do recorte mostra Ctrl+Q", "Ctrl+Q" in e["dica"], e["dica"])
    move(500, 640)
    time.sleep(0.3)

    # 3. alternar com Ctrl+Shift+1 e desenhar
    combo(VK_CTRL, VK_SHIFT, 0x31)
    e = espera(lambda e: e["desenho"])
    check("Ctrl+Shift+1 liga a caneta", e["desenho"] and not e["telas"][0]["transparente"])
    arrasta(350, 300, 650, 420)
    e = espera(lambda e: len(itens(e)) == 1)
    check("risco com o mouse vira traço", itens(e) == ["caneta"], str(itens(e)))

    # 4. a barra continua clicável depois de escolher ferramenta
    clica(*btn["borracha"])
    e = espera(lambda e: e["ferramenta"] == "borracha")
    check("barra clicável no modo desenho (borracha)", e["ferramenta"] == "borracha", e["ferramenta"])
    check("barra fica por cima da tela de desenho", janela_em(*btn["caneta"]) == barra_h)
    clica(*btn["funil"])
    e = espera(lambda e: e["ferramenta"] == "funil")
    check("barra clicável de novo (funil)", e["ferramenta"] == "funil", e["ferramenta"])
    clica(*btn["caneta"])
    e = espera(lambda e: e["ferramenta"] == "caneta")
    check("barra clicável de novo (caneta)", e["ferramenta"] == "caneta" and e["desenho"])
    clica(*btn["cor3"])
    e = espera(lambda e: e["cor"].upper() == "#00ADEF")
    check("cor pela barra", e["cor"].upper() == "#00ADEF", e["cor"])
    clica(*btn["mais"])
    e = espera(lambda e: e["espessura"] == 5)
    check("espessura pela barra", e["espessura"] == 5, str(e["espessura"]))

    # 5. Esc volta ao mouse e devolve o foco para a janela de antes
    clica(*btn["caneta"])
    esc()
    e = espera(lambda e: not e["desenho"])
    check("Esc volta ao mouse", not e["desenho"] and e["telas"][0]["transparente"])
    time.sleep(0.3)
    check("foco volta para a janela de antes", *foco_no_alvo())
    digita("b")
    check("dá para digitar logo depois", ler(ALVO)["texto"].endswith("ab"), ler(ALVO)["texto"])

    # 6. atalhos globais da caneta e da borracha
    combo(VK_CTRL, VK_SHIFT, 0x32)
    e = espera(lambda e: e["desenho"] and e["ferramenta"] == "caneta")
    check("Ctrl+Shift+2 liga a caneta", e["desenho"] and e["ferramenta"] == "caneta")
    combo(VK_CTRL, VK_SHIFT, 0x32)
    e = espera(lambda e: not e["desenho"])
    check("Ctrl+Shift+2 de novo desliga", not e["desenho"])
    combo(VK_CTRL, VK_SHIFT, 0x33)
    e = espera(lambda e: e["desenho"] and e["ferramenta"] == "borracha")
    check("Ctrl+Shift+3 liga a borracha", e["desenho"] and e["ferramenta"] == "borracha")
    arrasta(380, 260, 620, 460, passos=30)
    e = espera(lambda e: len(itens(e)) == 0)
    check("borracha apaga o traço", itens(e) == [], str(itens(e)))
    combo(VK_CTRL, 0x5A)
    e = espera(lambda e: len(itens(e)) == 1)
    check("Ctrl+Z desfaz a borracha", itens(e) == ["caneta"], str(itens(e)))

    # 7. funil preenchido e vazado, com a roda mudando as etapas
    combo(VK_CTRL, VK_SHIFT, 0x34)
    e = espera(lambda e: e["ferramenta"] == "funil" and e["desenho"])
    check("Ctrl+Shift+4 escolhe o funil", e["ferramenta"] == "funil")
    seta = e["funil_setas"].get("funil")
    check("botão do funil tem a setinha de etapas", bool(seta), str(e["funil_setas"]))
    if seta:
        clica(*seta)
        e = espera(lambda e: e["menu"])
        opcao = next((m for m in (e["menu"] or []) if m[0].startswith("&5")), None)
        check("setinha abre o menu de etapas", bool(opcao), str(e["menu"]))
        if opcao:
            clica(opcao[1], opcao[2])
            e = espera(lambda e: e["etapas_funil"] == 5 and not e["menu"])
            check("escolher 5 etapas no menu", e["etapas_funil"] == 5 and e["ferramenta"] == "funil",
                  f"{e['etapas_funil']} {e['ferramenta']}")
    arrasta(300, 220, 700, 600, passos=30)
    e = espera(lambda e: "funil" in itens(e))
    check("funil desenhado com as 5 etapas escolhidas", e["telas"][0]["etapas"] == [5],
          str(e["telas"][0]["etapas"]))
    combo(VK_CTRL, 0x5A)
    e = espera(lambda e: "funil" not in itens(e))
    arrasta(300, 220, 700, 600, passos=30, no_meio=lambda: (roda(1), time.sleep(0.15)))
    e = espera(lambda e: "funil" in itens(e))
    check("roda do mouse no arraste muda as etapas (5 para 6)", e["telas"][0]["etapas"] == [6],
          str(e["telas"][0]["etapas"]))

    # 7b. ajustar o funil depois de colocado: alças, mover, roda, Ctrl+Z
    fs = e["telas"][0]["funil_sel"]
    check("funil recém-desenhado fica selecionado com alças", bool(fs) and len(fs["alcas"]) == 8, str(fs))
    if fs:
        x0, y0, w0, h0 = fs["ret"]
        bx, by = fs["alcas"]["br"]
        arrasta(bx, by, bx + 80, by + 60, passos=15)
        e = espera(lambda e: e["telas"][0]["funil_sel"] and e["telas"][0]["funil_sel"]["ret"][2] >= w0 + 75)
        r = e["telas"][0]["funil_sel"]["ret"]
        check("puxar o canto aumenta o funil", abs(r[2] - (w0 + 80)) <= 3 and abs(r[3] - (h0 + 60)) <= 3
              and abs(r[0] - x0) <= 2, f"{fs['ret']} -> {r}")
        lx, ly = e["telas"][0]["funil_sel"]["alcas"]["l"]
        arrasta(lx, ly, lx + 50, ly, passos=10)
        e = espera(lambda e: abs(e["telas"][0]["funil_sel"]["ret"][0] - (x0 + 50)) <= 3)
        r2 = e["telas"][0]["funil_sel"]["ret"]
        check("puxar a borda esquerda estreita o funil", abs(r2[0] - (x0 + 50)) <= 3 and abs(r2[2] - (r[2] - 50)) <= 3,
              f"{r} -> {r2}")
        mx, my = e["telas"][0]["funil_sel"]["meio"]
        arrasta(mx, my, mx - 40, my + 30, passos=12)
        e = espera(lambda e: abs(e["telas"][0]["funil_sel"]["ret"][0] - (r2[0] - 40)) <= 3)
        r3 = e["telas"][0]["funil_sel"]["ret"]
        check("arrastar por dentro move o funil sem mudar o tamanho",
              abs(r3[0] - (r2[0] - 40)) <= 3 and abs(r3[1] - (r2[1] + 30)) <= 3 and abs(r3[2] - r2[2]) <= 2, f"{r2} -> {r3}")
        check("nenhum funil novo nasceu ao ajustar", itens(e).count("funil") == 1, str(itens(e)))
        move(*e["telas"][0]["funil_sel"]["meio"])
        time.sleep(0.2)
        roda(1)
        e = espera(lambda e: e["telas"][0]["funil_sel"]["etapas"] == 7)
        check("roda do mouse no funil selecionado muda as etapas (6 para 7)",
              e["telas"][0]["funil_sel"]["etapas"] == 7, str(e["telas"][0]["funil_sel"]))
        for _ in range(4):
            combo(VK_CTRL, 0x5A)
        e = espera(lambda e: e["telas"][0]["etapas"] == [6] and e["telas"][0]["funil_sel"]
                   and e["telas"][0]["funil_sel"]["ret"] == fs["ret"])
        check("Ctrl+Z desfaz cada ajuste até o funil original", e["telas"][0]["etapas"] == [6]
              and (e["telas"][0]["funil_sel"] or {}).get("ret") == fs["ret"], str(e["telas"][0]["funil_sel"]))
        clica(1100, 900)
        e = espera(lambda e: e["telas"][0]["funil_sel"] is None or itens(e).count("funil") == 2)
        combo(VK_CTRL, 0x5A) if itens(e).count("funil") == 2 else None
        e = espera(lambda e: itens(e).count("funil") == 1)
        mx, my = fs["meio"]
        clica(mx, my)
        e = espera(lambda e: e["telas"][0]["funil_sel"] is not None)
        check("clicar num funil pronto seleciona de novo", e["telas"][0]["funil_sel"] is not None)

    # 7c. texto encaixado no funil: faixa, Tab, Enter para número e %, acompanha o funil, Alt solta
    fs = estado()["telas"][0]["funil_sel"]
    if fs:
        x0, y0, w0, h0 = fs["ret"]
        etapas = fs["etapas"]
        faixa = h0 / etapas
        cx = x0 + w0 / 2
        digita("t")
        espera(lambda e: e["ferramenta"] == "texto")
        passa(cx, y0 + faixa / 2)
        e = espera(lambda e: e["telas"][0]["dica_lugar"] == [0, "faixa"])
        check("passar o mouse na faixa mostra o lugar do texto", e["telas"][0]["dica_lugar"] == [0, "faixa"],
              str(e["telas"][0]["dica_lugar"]))
        clica(cx, y0 + faixa / 2)
        digita("imp")
        combo(0x09)  # Tab: faixa de baixo
        digita("cli")
        combo(0x0D)  # Enter: coluna do número
        digita("100")
        combo(0x0D)  # Enter: coluna da %
        digita("10")
        esc()
        e = espera(lambda e: len(e["telas"][0]["encaixados"]) == 4)
        enc = {t[0]: t for t in e["telas"][0]["encaixados"]}
        check("Tab e Enter levam o texto às faixas e colunas",
              [enc.get(k, [None, None, None])[1:3] for k in ("imp", "cli", "100", "10")]
              == [["faixa", 0], ["faixa", 1], ["num", 1], ["pct", 1]], str(e["telas"][0]["encaixados"]))
        if "imp" in enc and "100" in enc and "10" in enc:
            check("rótulo centralizado na faixa", abs(enc["imp"][3] - cx) <= 4, f"{enc['imp'][3]} x {cx}")
            check("número à direita do funil e % mais à direita",
                  enc["100"][3] > x0 + w0 and enc["10"][3] > enc["100"][3], str(enc))
            check("número na altura da faixa", abs(enc["100"][4] - (y0 + 1.5 * faixa)) <= 6,
                  f"{enc['100'][4]} x {y0 + 1.5 * faixa}")
            digita("u")
            espera(lambda e: e["ferramenta"] == "funil")
            arrasta(cx, y0 + 4.5 * faixa, cx + 60, y0 + 4.5 * faixa, passos=12)
            e = espera(lambda e: abs({t[0]: t for t in e["telas"][0]["encaixados"]}["imp"][3] - (cx + 60)) <= 4)
            enc2 = {t[0]: t for t in e["telas"][0]["encaixados"]}
            check("mover o funil leva os textos junto", abs(enc2["imp"][3] - (cx + 60)) <= 4
                  and abs(enc2["100"][3] - (enc["100"][3] + 60)) <= 4, f"{enc['imp'][3]} -> {enc2['imp'][3]}")
            combo(VK_CTRL, 0x5A)
            e = espera(lambda e: abs({t[0]: t for t in e["telas"][0]["encaixados"]}["imp"][3] - cx) <= 4)
            digita("t")
            espera(lambda e: e["ferramenta"] == "texto")
            tecla(0x12)  # Alt segurado: escreve livre
            clica(cx, y0 + 3.5 * faixa)
            tecla(0x12, solta=True)
            digita("x")
            esc()
            e = espera(lambda e: "x" in textos(e))
            check("com Alt o texto fica livre, fora do encaixe", "x" in textos(e)
                  and all(t[0] != "x" for t in e["telas"][0]["encaixados"]), str(e["telas"][0]["encaixados"]))
            # 7d. diminuir um rótulo na alça: os outros do funil e os próximos saem do mesmo tamanho
            enc = {t[0]: t for t in e["telas"][0]["encaixados"]}
            px_imp, px_num = enc["imp"][5], enc["100"][5]
            clica(*enc["imp"][3:5])
            e = espera(lambda e: e["telas"][0]["edicao"] and e["telas"][0]["edicao"]["texto"] == "imp")
            ax, ay = e["telas"][0]["edicao"]["alca"]
            arrasta(ax, ay, ax - 25, ay - 14, passos=10)
            e = espera(lambda e: {t[0]: t for t in e["telas"][0]["encaixados"]}["imp"][5] < px_imp * 0.85)
            enc = {t[0]: t for t in e["telas"][0]["encaixados"]}
            check("puxar a alça diminui o rótulo encaixado", enc["imp"][5] < px_imp * 0.85,
                  f"{px_imp} -> {enc['imp'][5]}")
            check("o outro rótulo do funil acompanha o tamanho", abs(enc["cli"][5] - enc["imp"][5]) <= 1,
                  f"imp {enc['imp'][5]} x cli {enc['cli'][5]}")
            esc()
            clica(cx, y0 + 2.5 * faixa)
            digita("ven")
            esc()
            e = espera(lambda e: "ven" in {t[0] for t in e["telas"][0]["encaixados"]})
            enc = {t[0]: t for t in e["telas"][0]["encaixados"]}
            check("rótulo novo no funil sai no tamanho ajustado", abs(enc["ven"][5] - enc["imp"][5]) <= 1,
                  f"imp {enc['imp'][5]} x ven {enc['ven'][5]}")
            check("número não muda com o rótulo", abs(enc["100"][5] - px_num) <= 0.5, f"{px_num} -> {enc['100'][5]}")
        digita("u")
        espera(lambda e: e["ferramenta"] == "funil")
    combo(VK_SHIFT, 0x55)  # Shift+U
    e = espera(lambda e: e["ferramenta"] == "funil_vazado")
    check("Shift+U escolhe o funil vazado", e["ferramenta"] == "funil_vazado", e["ferramenta"])
    arrasta(760, 220, 1000, 520, passos=25)
    e = espera(lambda e: "funil_vazado" in itens(e))
    check("funil vazado desenhado", "funil_vazado" in itens(e), str(itens(e)))
    clica(*btn["funil_vazado"])
    e = espera(lambda e: e["ferramenta"] == "funil_vazado")
    check("botão do funil vazado na barra", e["ferramenta"] == "funil_vazado")

    # 8. botão direito apaga com qualquer ferramenta
    traca(reta(500, 220, 500, 262, 14), direito=True)
    e = espera(lambda e: "funil" not in itens(e))
    check("botão direito apaga", "funil" not in itens(e), str(itens(e)))
    combo(VK_CTRL, 0x5A)
    e = espera(lambda e: "funil" in itens(e))

    # 9. texto digitado
    digita("t")
    e = espera(lambda e: e["ferramenta"] == "texto")
    check("tecla T escolhe o texto", e["ferramenta"] == "texto", e["ferramenta"])
    clica(260, 660)
    digita("oi")
    e = espera(lambda e: e["telas"][0]["edicao"] and e["telas"][0]["edicao"]["texto"] == "oi")
    ed = e["telas"][0]["edicao"]
    check("texto sai na letra bonita (Ink Free)", ed and ed["fonte"] == "Ink Free", str(ed))
    if ed:
        px0 = ed["px"]
        ax, ay = ed["alca"]
        arrasta(ax, ay, ax + 70, ay + 45, passos=15)
        e = espera(lambda e: e["telas"][0]["edicao"]["px"] > px0 * 1.4)
        ed = e["telas"][0]["edicao"]
        check("puxar o quadradinho do canto aumenta o texto", ed["px"] > px0 * 1.4, f"{px0} -> {ed['px']}")
        ax, ay = ed["alca"]
        arrasta(ax, ay, ax - 30, ay - 20, passos=10)
        e = espera(lambda e: e["telas"][0]["edicao"]["px"] < ed["px"])
        check("puxar de volta diminui o texto", e["telas"][0]["edicao"]["px"] < ed["px"],
              f"{ed['px']} -> {e['telas'][0]['edicao']['px']}")
        ed = e["telas"][0]["edicao"]
        x0 = ed["ret"][0]
        mx, my = ed["meio"]
        arrasta(mx, my, mx + 120, my - 80, passos=15)
        e = espera(lambda e: abs(e["telas"][0]["edicao"]["ret"][0] - (x0 + 120)) <= 3)
        check("arrastar o texto move", abs(e["telas"][0]["edicao"]["ret"][0] - (x0 + 120)) <= 3,
              f"{x0} -> {e['telas'][0]['edicao']['ret'][0]}")
        px1 = e["telas"][0]["edicao"]["px"]
        move(*e["telas"][0]["edicao"]["meio"])
        time.sleep(0.2)
        roda(1)
        e = espera(lambda e: e["telas"][0]["edicao"]["px"] > px1)
        check("roda do mouse no texto muda o tamanho", e["telas"][0]["edicao"]["px"] > px1,
              f"{px1} -> {e['telas'][0]['edicao']['px']}")
        ed = e["telas"][0]["edicao"]
    esc()
    e = espera(lambda e: "oi" in textos(e) and not e["telas"][0]["edicao"])
    check("texto digitado na tela", "oi" in textos(e), str(textos(e)))
    check("Esc no texto só termina o texto", e["desenho"])
    meio_oi = ed["meio"] if ed else None
    if meio_oi:
        clica(*meio_oi)
        e = espera(lambda e: e["telas"][0]["edicao"] and e["telas"][0]["edicao"]["texto"] == "oi")
        check("clicar num texto pronto volta a editar", bool(e["telas"][0]["edicao"]), str(e["telas"][0]["edicao"]))
        digita("s")
        esc()
        e = espera(lambda e: "ois" in textos(e))
        check("editar texto pronto", "ois" in textos(e) and "oi" not in textos(e), str(textos(e)))

    # 10. letra bonita: escrever à mão e virar texto
    digita("h")
    e = espera(lambda e: e["ferramenta"] == "escrita")
    check("tecla H escolhe a letra bonita", e["ferramenta"] == "escrita", e["ferramenta"])
    n_textos = len(textos(e))
    tracos = tracos_de_caneta("funil", 1150, 640, 70)
    for t in tracos:
        traca(t)
    e = espera(lambda e: len(textos(e)) > n_textos and "escrita" not in itens(e), 6)
    novos = textos(e)[n_textos:]
    check("escrita à mão vira texto em letra bonita", bool(novos) and "escrita" not in itens(e),
          f"textos={textos(e)} itens={itens(e)}")
    if len(tracos) > 3:  # traço de caneta de verdade (fonte de traço único): a palavra tem de sair certa
        check("reconheceu a palavra escrita (funil)", novos == ["funil"], str(novos))
    print(f"       (reconhecido: {novos})", flush=True)
    palavras = e["telas"][0]["palavras"]
    check("palavra convertida guarda as sugestões", bool(palavras) and len(palavras[-1][1]) > 1, str(palavras))
    if palavras:
        texto0, alts, px, py = palavras[-1]
        clica(px, py)
        e = espera(lambda e: e["menu"])
        opcao = next((m for m in (e["menu"] or []) if m[0].startswith("&2")), None)
        check("clique na palavra abre as sugestões", bool(opcao), str(e["menu"]))
        if opcao:
            clica(opcao[1], opcao[2])
            e = espera(lambda e: e["telas"][0]["palavras"] and e["telas"][0]["palavras"][-1][0] == alts[1])
            check("escolher a 2ª sugestão troca a palavra", e["telas"][0]["palavras"][-1][0] == alts[1],
                  f"{texto0} -> {e['telas'][0]['palavras'][-1][0]}; sugestões {alts}")
            check("a escolhida entra nas palavras preferidas", alts[1] in e["palavras_aprendidas"],
                  str(e["palavras_aprendidas"]))
        _, _, px, py = e["telas"][0]["palavras"][-1]
        clica(px, py)
        e = espera(lambda e: e["menu"])
        opcao = next((m for m in (e["menu"] or []) if m[0].startswith("&Digitar")), None)
        if opcao:
            clica(opcao[1], opcao[2])
            for _ in range(12):
                combo(0x08)
            digita("lead")
            combo(0x0D)
            e = espera(lambda e: "lead" in textos(e))
        check("digitar a palavra certa corrige", "lead" in textos(e), str(textos(e)))
        check("a palavra digitada entra nas preferidas", "lead" in e["palavras_aprendidas"],
              str(e["palavras_aprendidas"]))
    combo(VK_CTRL, 0x5A)
    e = espera(lambda e: "escrita" in itens(e))
    check("Ctrl+Z volta a escrita à mão", "escrita" in itens(e), str(itens(e)))
    esc()
    e = espera(lambda e: not e["desenho"])

    # 11. segurar Ctrl direito para desenhar, sem roubar o foco
    clica(500, 640)
    n = len(itens(estado()))
    tecla(VK_RCTRL, estendida=True)
    e = espera(lambda e: e["desenho"])
    check("segurar Ctrl direito liga a caneta", e["desenho"])
    arrasta(250, 560, 450, 600)
    tecla(VK_RCTRL, solta=True, estendida=True)
    e = espera(lambda e: not e["desenho"])
    check("soltar Ctrl direito volta ao mouse", not e["desenho"])
    check("segurar Ctrl direito desenhou", len(itens(e)) >= n + 1, str(itens(e)))
    check("segurar não rouba o foco", *foco_no_alvo())

    # 12. recorte com Ctrl+Q: seleção ajustável, seta, texto e Ctrl+C
    clica(500, 640)
    combo(VK_CTRL, 0x51)
    e = espera(lambda e: e["recorte_aberto"])
    check("Ctrl+Q abre o recorte", e["recorte_aberto"])
    arrasta(300, 250, 500, 370)
    e = espera(lambda e: e["recorte"] and e["recorte"]["selecao"] == [300, 250, 200, 120])
    check("seleção feita e ainda aberta (sem copiar sozinha)", e["recorte_aberto"] and
          e["recorte"]["selecao"] == [300, 250, 200, 120], str(e["recorte"]))
    check("barra do recorte apareceu", bool(e["recorte"]["botoes"]))
    arrasta(500, 370, 560, 410, passos=12)
    e = espera(lambda e: e["recorte"]["selecao"] == [300, 250, 260, 160])
    check("ajustar a seleção pela alça do canto", e["recorte"]["selecao"] == [300, 250, 260, 160],
          str(e["recorte"]["selecao"]))
    arrasta(560, 330, 590, 330, passos=10)
    e = espera(lambda e: e["recorte"]["selecao"] == [300, 250, 290, 160])
    check("ajustar a seleção pela borda direita", e["recorte"]["selecao"] == [300, 250, 290, 160],
          str(e["recorte"]["selecao"]))
    arrasta(420, 320, 440, 330, passos=10)
    e = espera(lambda e: e["recorte"]["selecao"] == [320, 260, 290, 160])
    check("mover a seleção arrastando por dentro", e["recorte"]["selecao"] == [320, 260, 290, 160],
          str(e["recorte"]["selecao"]))
    sb = e["recorte"]["botoes"]
    clica(*sb["seta"])
    e = espera(lambda e: e["recorte"]["ferramenta"] == "seta")
    check("escolher seta no recorte", e["recorte"]["ferramenta"] == "seta")
    arrasta(345, 285, 560, 380, passos=15)
    e = espera(lambda e: "seta" in e["recorte"]["itens"])
    check("seta desenhada no recorte", "seta" in e["recorte"]["itens"], str(e["recorte"]["itens"]))
    clica(*sb["texto"])
    clica(350, 380)
    digita("ok")
    e = espera(lambda e: e["recorte"]["edicao"] and e["recorte"]["edicao"]["texto"] == "ok")
    red = e["recorte"]["edicao"]
    check("texto do recorte na letra bonita", red and red["fonte"] == "Ink Free", str(red))
    if red:
        ax, ay = red["alca"]
        arrasta(ax, ay, ax + 30, ay + 20, passos=10)
        e = espera(lambda e: e["recorte"]["edicao"]["px"] > red["px"])
        check("alça muda o tamanho do texto no recorte", e["recorte"]["edicao"]["px"] > red["px"],
              f"{red['px']} -> {e['recorte']['edicao']['px']}")
        check("puxar a alça do texto não mexe na seleção", e["recorte"]["selecao"] == [320, 260, 290, 160],
              str(e["recorte"]["selecao"]))
    esc()
    e = espera(lambda e: "ok" in e["recorte"]["textos"])
    check("texto escrito no recorte", "ok" in e["recorte"]["textos"], str(e["recorte"]))
    check("Esc no texto não fecha o recorte", e["recorte_aberto"])
    cor = e["cor"]
    combo(VK_CTRL, 0x43)
    e = espera(lambda e: not e["recorte_aberto"])
    rec = e["ultimo_recorte"] or {}
    check("Ctrl+C copia e fecha", not e["recorte_aberto"] and (rec.get("largura"), rec.get("altura")) == (290, 160),
          str(rec))
    img = area_de_transferencia()
    check("imagem certa na área de transferência", img is not None and img.size == (290, 160),
          str(getattr(img, "size", img)))
    if img is not None:
        check("anotações saíram na imagem copiada", pixels_da_cor(img, cor) > 20, f"cor {cor}")
    time.sleep(0.3)
    check("foco volta para a janela de antes (pronto para Ctrl+V)", *foco_no_alvo())

    # 13. Esc e botão direito cancelam; Enter copia; PrtSc copia a tela inteira
    combo(VK_CTRL, 0x51)
    e = espera(lambda e: e["recorte_aberto"])
    esc()
    e = espera(lambda e: not e["recorte_aberto"])
    check("Esc cancela o recorte", not e["recorte_aberto"])
    combo(VK_CTRL, 0x51)
    e = espera(lambda e: e["recorte_aberto"])
    clica(600, 400, direito=True)
    e = espera(lambda e: not e["recorte_aberto"])
    check("botão direito cancela o recorte", not e["recorte_aberto"])
    clica(*btn["recorte"])
    e = espera(lambda e: e["recorte_aberto"])
    check("botão de recorte da barra abre o recorte", e["recorte_aberto"])
    arrasta(320, 300, 420, 360)
    combo(0x0D)
    e = espera(lambda e: not e["recorte_aberto"])
    check("Enter copia o recorte", not e["recorte_aberto"] and (e["ultimo_recorte"] or {}).get("largura") == 100)
    combo(VK_PRTSC)
    e = espera(lambda e: e["ultima_captura"])
    cap = e["ultima_captura"] or {}
    check("PrtSc não abre o recorte", not e["recorte_aberto"])
    img = area_de_transferencia()
    check("PrtSc põe a tela inteira na área de transferência", img is not None and img.size == (1920, 1080),
          str(getattr(img, "size", img)))
    check("PrtSc também guarda o arquivo", bool(cap.get("arquivo")) and Path(cap["arquivo"]).exists(), str(cap))
    # aviso visível do print: sem ele, não dá para saber se a captura aconteceu
    e = espera(lambda e: any(a["tipo"] == "cartao" and a["opacidade"] > 0.9 for a in e["aviso"]))
    cartao = next((a for a in e["aviso"] if a["tipo"] == "cartao"), None)
    check("PrtSc mostra o cartão com a miniatura", cartao and cartao["titulo"] == "Print copiado", str(e["aviso"]))
    check("PrtSc pisca a tela", any(a["tipo"] == "piscada" for a in e["aviso"]) or "piscada" in str(e["eventos"]))

    def verde_no_cartao(img):
        x0, y0, x1, y1 = cartao["fisico"]
        return pixels_da_cor(img.crop((x0, y0, x1, y1)), "#22c55e", 30)
    try:
        from PIL import ImageGrab
        tela = ImageGrab.grab(all_screens=True)
    except Exception:  # noqa: BLE001
        tela = None
    if cartao:
        check("cartão aparece de verdade na tela (selo verde)", tela is not None and verde_no_cartao(tela) > 10,
              str(tela and verde_no_cartao(tela)))
    combo(VK_SHIFT, VK_PRTSC)
    e = espera(lambda e: (e["ultima_captura"] or {}).get("arquivo") != cap.get("arquivo"))
    check("Shift+PrtSc também captura a tela inteira",
          (e["ultima_captura"] or {}).get("arquivo") != cap.get("arquivo"))
    novo = (e["ultima_captura"] or {}).get("arquivo")
    if cartao and novo and Path(novo).exists():
        from PIL import Image
        check("o cartão do print anterior não sai no print seguinte", verde_no_cartao(Image.open(novo)) == 0,
              str(verde_no_cartao(Image.open(novo))))
    e = espera(lambda e: not e["aviso"], 7)
    check("o cartão some sozinho", not e["aviso"], str(e["aviso"]))

    # 14. configurações: trocar o atalho da caneta
    clica(*btn["config"])
    e = espera(lambda e: e["configuracoes"] and e["configuracoes"]["campos"].get("caneta:0"), 6)
    check("engrenagem abre as configurações", bool(e["configuracoes"]))
    h_cfg = user32.FindWindowW(None, "Caneta: configurações")
    if h_cfg:  # minimizada (Win+D) e engrenagem de novo: tem de voltar
        user32.ShowWindow(h_cfg, 6)
        time.sleep(0.6)
        passa(*btn["config"])
        clica(*btn["config"])
        time.sleep(0.6)
        check("engrenagem traz de volta a janela minimizada", not user32.IsIconic(h_cfg)
              and raiz(user32.GetForegroundWindow()) == h_cfg, f"minimizada={user32.IsIconic(h_cfg)}")
        e = espera(lambda e: e["configuracoes"] and e["configuracoes"]["campos"].get("caneta:0"), 6)
    if e["configuracoes"]:
        cfg = e["configuracoes"]
        clica(*cfg["campos"]["caneta:0"])
        combo(VK_CTRL, VK_SHIFT, 0x50)
        e = espera(lambda e: e["configuracoes"]["valores"]["caneta"] == "ctrl+shift+p")
        check("campo grava Ctrl+Shift+P", e["configuracoes"]["valores"]["caneta"] == "ctrl+shift+p",
              str(e["configuracoes"]["valores"].get("caneta")))
        clica(*cfg["campos"]["borracha:0"])
        combo(VK_CTRL, VK_SHIFT, 0x31)  # já é do "ligar/desligar": tem que acusar conflito
        e = espera(lambda e: e["configuracoes"]["conflito"])
        check("atalho repetido é acusado", bool(e["configuracoes"]["conflito"]), e["configuracoes"]["conflito"])
        clica(*cfg["campos"]["borracha:0"])
        combo(VK_CTRL, VK_SHIFT, 0x33)
        e = espera(lambda e: not e["configuracoes"]["conflito"])
        clica(*cfg["botoes"]["salvar"])
        e = espera(lambda e: not e["configuracoes"] and e["atalhos"]["caneta"] == "ctrl+shift+p")
        check("salvar aplica na hora", not e["configuracoes"] and e["atalhos"]["caneta"] == "ctrl+shift+p",
              str(e["atalhos"].get("caneta")))
        clica(500, 640)
        combo(VK_CTRL, VK_SHIFT, 0x50)
        e = espera(lambda e: e["desenho"] and e["ferramenta"] == "caneta")
        check("novo atalho Ctrl+Shift+P liga a caneta", e["desenho"] and e["ferramenta"] == "caneta")
        combo(VK_CTRL, VK_SHIFT, 0x50)
        e = espera(lambda e: not e["desenho"])
        combo(VK_CTRL, VK_SHIFT, 0x32)
        time.sleep(0.5)
        e = estado()
        check("atalho antigo Ctrl+Shift+2 parou", not e["desenho"])
        passa(*btn["caneta"])
        e = espera(lambda e: "Ctrl+Shift+P" in e["dica"], 4)
        check("dica mostra o atalho novo", "Ctrl+Shift+P" in e["dica"], e["dica"])

    # 15. barra na lateral: arrastar até a borda deixa em pé
    e = estado()
    grip = e["barra"]["botoes"]["grip"]
    arrasta(grip[0], grip[1], 12, 500, passos=30)
    e = espera(lambda e: e["barra"]["orientacao"] == "vertical")
    r = e["barra"]["retangulo"]
    check("barra encostada na lateral fica em pé", e["barra"]["orientacao"] == "vertical" and r[0] <= 10
          and r[3] > r[2], str(e["barra"]["retangulo"]))
    check("barra em pé cabe na altura da tela", r[1] >= 0 and r[1] + r[3] <= 1080, str(r))
    vb = e["barra"]["botoes"]
    clica(*vb["borracha"])
    e = espera(lambda e: e["desenho"] and e["ferramenta"] == "borracha")
    check("botões da barra em pé funcionam", e["ferramenta"] == "borracha" and e["desenho"])
    check("barra em pé por cima da tela de desenho", janela_em(*vb["caneta"]) == e["barra"]["hwnd"])
    esc()
    espera(lambda e: not e["desenho"])
    grip = e["barra"]["botoes"]["grip"]
    arrasta(grip[0], grip[1], 960, 30, passos=30)
    e = espera(lambda e: e["barra"]["orientacao"] == "horizontal")
    check("arrastar para o meio deixa deitada", e["barra"]["orientacao"] == "horizontal",
          str(e["barra"]["retangulo"]))
    btn = e["barra"]["botoes"]

    # 16. recolher a barra numa bolinha e reabrir
    lugar_barra = estado()["barra"]["retangulo"]
    clica(*btn["minimizar"])
    e = espera(lambda e: e["bolha"]["visivel"] and not e["barra"]["visivel"])
    check("minimizar vira bolinha visível", e["bolha"]["visivel"] and not e["barra"]["visivel"])
    centro = e["bolha"]["centro"]
    check("bolinha fica por cima de tudo", janela_em(*centro) == e["bolha"]["hwnd"])
    clica(*centro)
    e = espera(lambda e: e["barra"]["visivel"])
    check("clique na bolinha reabre a barra", e["barra"]["visivel"] and not e["bolha"]["visivel"])
    # barra no topo, recolhe, leva a bolinha para a lateral, reabre: a barra volta ao topo
    clica(*e["barra"]["botoes"]["minimizar"])
    e = espera(lambda e: e["bolha"]["visivel"])
    bx, by = e["bolha"]["centro"]
    arrasta(bx, by, 1850, 700, passos=20)
    e = espera(lambda e: abs(e["bolha"]["centro"][0] - 1850) <= 4)
    check("bolinha arrastada para a lateral", abs(e["bolha"]["centro"][0] - 1850) <= 4, str(e["bolha"]["centro"]))
    clica(*e["bolha"]["centro"])
    e = espera(lambda e: e["barra"]["visivel"])
    check("barra reabre no lugar dela, não onde a bolinha estava", e["barra"]["retangulo"] == lugar_barra,
          f"{lugar_barra} -> {e['barra']['retangulo']}")
    clica(*e["barra"]["botoes"]["minimizar"])
    e = espera(lambda e: e["bolha"]["visivel"])
    check("bolinha volta para o lugar dela (lateral)", abs(e["bolha"]["centro"][0] - 1850) <= 4
          and abs(e["bolha"]["centro"][1] - 700) <= 4, str(e["bolha"]["centro"]))
    clica(*e["bolha"]["centro"])
    e = espera(lambda e: e["barra"]["visivel"])
    check("fontes de letra à mão disponíveis (Caveat, Kalam...)", len(e["fontes"]) >= 10
          and {"Caveat", "Kalam", "Patrick Hand"} <= set(e["fontes"]), str(e["fontes"]))

    # 17. segundo monitor
    if len(e["telas"]) > 1:
        combo(VK_CTRL, VK_SHIFT, 0x50)  # o atalho novo da caneta (passo 14)
        espera(lambda e: e["desenho"] and e["ferramenta"] == "caneta")
        arrasta(2300, 400, 2600, 500)
        e = espera(lambda e: len(itens(e, 1)) == 1)
        check("desenha no segundo monitor", len(itens(e, 1)) == 1, str(itens(e, 1)))
        esc()
        espera(lambda e: not e["desenho"])

    # 18. limpar e desfazer globais
    combo(VK_CTRL, VK_SHIFT, 0x37)
    e = espera(lambda e: all(not t["itens"] for t in e["telas"]))
    check("Ctrl+Shift+7 limpa tudo", all(not t["itens"] for t in e["telas"]))
    combo(VK_CTRL, VK_SHIFT, 0x36)
    e = espera(lambda e: any(t["itens"] for t in e["telas"]))
    check("Ctrl+Shift+6 desfaz a limpeza", any(t["itens"] for t in e["telas"]))
    combo(VK_CTRL, VK_SHIFT, 0x37)


if __name__ == "__main__":
    main()
