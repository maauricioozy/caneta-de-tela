<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/cover-dark.png">
    <img src="docs/cover-light.png" alt="Caneta de tela. Draw, explain and copy anything on your screen.">
  </picture>
</p>

Draw on any Windows app, snip part of the screen or record a walkthrough. **Mostra Aí** turns clicks into editable steps and exports an illustrated guide and a vertical video.

The name means "screen pen". The interface is in Brazilian Portuguese only, so this page gives the original label and the translation whenever you need one.

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0f7b6c?style=flat-square" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/Windows%2011-141416?style=flat-square" alt="Windows 11">
  <a href="https://github.com/maauricioozy/caneta-de-tela/releases/latest"><img src="https://img.shields.io/github/v/release/maauricioozy/caneta-de-tela?style=flat-square&label=version&color=0f7b6c" alt="Latest version"></a>
  <a href="https://github.com/maauricioozy/caneta-de-tela/actions/workflows/testes.yml"><img src="https://img.shields.io/github/actions/workflow/status/maauricioozy/caneta-de-tela/testes.yml?branch=main&style=flat-square&label=tests&color=0f7b6c" alt="Test status"></a>
</p>

**[Download](https://github.com/maauricioozy/caneta-de-tela/releases/latest/download/caneta-de-tela.zip)** · **[Install](#install)** · **[How to use it](#how-to-use-it)** · **[Português](README.md)**

<p align="center">
  <img src="docs/demo.gif" alt="A late order is circled and snipped. The user adds numbered steps and a redaction, then opens the tutorial editor.">
</p>

## What it does

### Record a narrated walkthrough

Select **Gravar tutorial** (Record tutorial), choose a window or draw a rectangle and pick your microphone. Click **Iniciar gravação** (Start recording) and wait for **REC**. Say one short sentence per click, with a brief pause between steps. The floating toolbar lets you pause and stop.

![The second of three steps in Mostra Aí. The caption points to the late order and the contact details are covered.](docs/telas/tutorial.png)

Choose any step to replace its screenshot, adjust the focus, annotate it, hide details or record just that sentence again. Check **Prévia** (Preview), then click **Exportar os dois** (Export both). You get a guide and a vertical MP4 with your voice and captions. The guide is a PNG for up to six steps and a PDF for longer tutorials.

### Draws on top of your windows

Pen, highlighter, arrow, shapes and text show up over whatever is on the screen, without touching the program underneath. One shortcut turns the pen on and `Esc` gives you the mouse back.

![Orders page with a delivery date highlighted in yellow, the late status circled and an arrow with a handwritten note.](docs/telas/desenho.png)

### Snips, numbers and hides

`Ctrl` + `Q` snips only the part that matters. Inside the snip, the `N` key drops a number with each click, and the `X` key covers an e-mail address, phone number or password with a solid bar.

![Snip of a table with steps 1, 2 and 3 numbered and four e-mail addresses covered by black bars.](docs/telas/recorte.png)

### Tidies up your handwriting

Write with the mouse, however it comes out: when you stop, the scribble turns into neat lettering. Did it misread you? Click the word and pick the right one.

| You write | It tidies up |
|---|---|
| ![Two crooked handwritten words, entrega hoje, Portuguese for delivery today.](docs/telas/letra-antes.png) | ![The same words in neat lettering.](docs/telas/letra-depois.png) |

### Builds funnels and does the math

A funnel is the drawing that shows how many people make it from one stage to the next. Type the amounts and the app suggests the percentage between them.

![Funnel with 1,000 visits, 140 quotes, which is 14%, and 37 sales, with a suggested 26.43% waiting to be accepted.](docs/telas/funil.png)

### Turns into a board

The `W` key covers the screen in white and `B` in black, so you can explain an idea from scratch. The same key brings your screen back.

![Whiteboard with a weekly plan: three boxes linked by arrows, a checklist and a drawing of a kiwi.](docs/telas/quadro-branco.png)

### Takes your own shortcuts

Every shortcut can be changed, and the window warns you when two of them clash. The **Opções** (Options) tab holds the lettering, the toolbar position and what happens to your pictures.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/telas/configuracoes-escuro.png">
    <img src="docs/telas/configuracoes-claro.png" width="600" alt="Settings window on the shortcuts tab, listing each action, what it does and two shortcut fields.">
  </picture>
</p>

There is more: a laser pointer that fades by itself, ink that disappears in three seconds, full screen capture with `PrtSc` and a toolbar that shrinks to a bubble or a tab in the corner.

## Install

Use 64-bit Windows 11 with internet access during setup. Allow about 2 GB of free space for setup with optional transcription, plus space for your recordings. No administrator password is needed.

1. Download [caneta-de-tela.zip](https://github.com/maauricioozy/caneta-de-tela/releases/latest/download/caneta-de-tela.zip).
2. Right-click the file, open **Properties**, tick **Unblock** and click **OK**. Windows tends to stop installers that come from the internet without a paid digital signature, and this step tells it that you trust the file.
3. Right-click it again, choose **Extract All** and open the folder that appears.
4. Double-click **Instalar** (Install).
5. Choose whether to download the optional transcription model (486 MB), then whether to start the pen with Windows. Type `S` for yes or `N` for no. You can record your voice and type captions without the model. Run **Instalar** again to add it later.

The toolbar appears at the top of your screen. You can open **Caneta de tela** and **Mostra Aí (Caneta de tela)** separately from the Start menu.

> [!NOTE]
> If Python, the language the app is written in, is missing, the installer says so and asks before installing it. Without your yes, it only shows where to download it.

### Update and uninstall

- To update, save your project, close both apps and run the installer from the new ZIP. Your shortcuts and preferences stay.
- To uninstall, open **Desinstalar a Caneta de tela** from the Start menu. Projects, recordings and exports stay on your computer.

## How to use it

![The toolbar with a label under each group of buttons: tools, shapes and funnels, colors, thickness, fading ink and boards, and actions.](docs/telas/barra.png)

From left to right: tools (mouse, pen, highlighter, eraser, laser, neat lettering and text), shapes and funnels, colors, thickness, fading ink and boards, and actions (undo, redo, clear, snip, capture, settings and collapse). Rest the mouse on a button to see its shortcut.

| You want to | Do this |
|---|---|
| Draw on the screen | `Ctrl` + `Shift` + `2`. Press `Esc` to get the mouse back |
| Draw just for a moment | Hold the right `Ctrl`, draw and let go |
| Erase a stroke | With the pen on, drag over it with the right mouse button |
| Erase everything | `Ctrl` + `Shift` + `7`. Did not mean to? `Ctrl` + `Shift` + `6` |
| Record a tutorial | The video camera with a red dot or **Gravar tutorial** in the tray menu |
| Copy part of the screen | `Ctrl` + `Q`, drag, annotate and press `Ctrl` + `C` |
| Copy the whole screen | `PrtSc` |
| Get the toolbar out of the way | `Ctrl` + `Shift` + `0`. The same shortcut brings it back |
| Change shortcuts and options | The gear on the toolbar |
| Close the app | Right-click the icon near the clock, **Sair** (Quit) |

<details>
<summary><b>All keyboard shortcuts</b></summary>

These work in any program while the app is open. All of them can be changed.

| Shortcut | What it does |
|---|---|
| `Ctrl` + `Shift` + `1` | Turns the pen on or off |
| `Ctrl` + `Shift` + `2` | Pen |
| `Ctrl` + `Shift` + `3` | Eraser |
| `Ctrl` + `Shift` + `4` | Funnel |
| `Ctrl` + `Shift` + `5` | Laser |
| `Ctrl` + `Shift` + `6` | Undo |
| `Ctrl` + `Shift` + `7` | Clear everything |
| `Ctrl` + `Shift` + `8` | Whiteboard |
| `Ctrl` + `Shift` + `9` | Hides or shows the drawings |
| `Ctrl` + `Shift` + `0` | Collapses or opens the toolbar |
| `Ctrl` + `Q` | Snips the screen |
| `PrtSc` or `Shift` + `PrtSc` | Copies the whole screen, drawings included |
| Right `Ctrl`, held down | Draws until you let go |

With the pen on:

| Key | What it does |
|---|---|
| `P`, `M`, `E`, `K` | Pen, highlighter, eraser and laser |
| `H`, `T` | Neat lettering and typed text |
| `L`, `A` | Line and arrow. `Shift` locks them at 45° |
| `R`, `O` | Rectangle and ellipse. `Shift` makes a square and a circle |
| `U`, `Shift` + `U` | Filled funnel and outlined funnel |
| `F` | Turns fading ink on |
| `W`, `B` | Whiteboard and blackboard |
| `1` to `6` | Colors |
| `[` and `]`, or the mouse wheel | Thickness |
| `Ctrl` + `Z`, `Ctrl` + `Y` | Undo and redo |
| `Delete` | Deletes the selected funnel. With nothing selected, clears everything |
| `Esc` | Back to the mouse |

Inside a snip the tool letters are the same, plus these:

| Key | What it does |
|---|---|
| `N` | Numbers a step with each click |
| `X` | Solid bar |
| `V` | Back to moving and resizing the selection |
| `Ctrl` + `C` or `Enter` | Copies and closes |
| `Ctrl` + `S` | Copies, saves and closes |
| `Esc` | Closes without copying |

</details>

<details>
<summary><b>Text, neat lettering and funnels, step by step</b></summary>

- **Text:** click and type. `Shift` + `Enter` breaks the line. Pull the small square in the corner to resize it and drag to move it. `Esc` finishes, and a click on finished text edits it again.
- **Neat lettering:** write large and wait a little over a second. Words on the same line come out the same size. Click a word to choose another suggestion, type the right one or go back to your strokes. The app keeps your corrections and prefers those words next time.
- **Funnel:** drag from the mouth to the tip. Pull the small squares to adjust it and turn the mouse wheel to change the number of stages, from 2 to 7.
- **Text in a funnel:** with the text tool, click a stage and type. `Enter` goes from the name to the amount, then to the percentage and on to the next stage. When a percentage is suggested, the right arrow key accepts it.

</details>

### Review a walkthrough

- Use **+ Passo** to add a step without clicking the target. To work one screenshot at a time, use **Começar com captura** and **Adicionar captura** or import images with **Importar imagem**. The arrows reorder the steps.
- Use **Foco** to choose where to zoom and **Cobrir dados** to draw an opaque cover in both exports. Check the covers again if you replace the image.
- Editing a sentence changes the guide and captions. To change the audio, click **Regravar frase** or **Usar áudio**. Review the Portuguese transcript before exporting.
- The editor saves to `%USERPROFILE%\.caneta-de-tela\mostra-ai\Projetos`. Reopen a recent project or select `tutorial.mostra` using **Abrir projeto**. Keep the entire project folder.

## Privacy

- Everything happens on your computer. Your handwriting is read by the recognizer built into Windows. There is no account, sign-up or statistics, and the app does not use the internet.
- The installer downloads packages from [PyPI](https://pypi.org) and the optional model from [Hugging Face](https://huggingface.co/Systran/faster-whisper-small). Transcription runs on your CPU.
- Window mode records the inside of the chosen window. Separate menus and minimized windows may be missing. Area mode includes anything that appears inside the rectangle, including notifications. The microphone picks up nearby voices. **Pausar** stops both capture and microphone input.
- Mostra Aí saves original screenshots and audio locally and builds the video from the steps. Redactions cover the exports. Originals remain in the project. Only share the exported files in **Exportações** next to **Projetos**.
- Preferences, learned words and the error log live in the `.caneta-de-tela` folder, inside your user folder.
- `PrtSc` copies the screen and keeps a copy in the `Caneta` folder inside Pictures. A snip is only saved if you ask. You can change both in **Opções** (Options).
- If OneDrive backs up your Pictures folder, the saved captures go along with it.
- To catch `PrtSc`, the app is told by Windows about every key you press while it is open. It only checks whether the key is `PrtSc` and does not keep what you type.

## Limits

- It only runs on Windows, and the interface is only in Brazilian Portuguese.
- It was tested on 64-bit Windows 11. It was not tested on Windows 10 or on computers with an ARM processor.
- In a video call, share the whole screen. The drawing is a window on top of the others, so it is left out when you share a single window. The call programs themselves were not tested one by one.
- Drawings are gone when you close the app. To keep one, copy or save the picture.
- Its shortcuts come before those of other programs. `Ctrl` + `Q`, which quits some of them, becomes the snip while the app is open. You can change it.
- Neat lettering makes more mistakes with small or joined-up writing.
- Handwriting is read as Portuguese when Windows has that recognizer installed. Without it, the default language of your Windows is used. Only Portuguese was tested.
- The funnel only does the math with whole numbers, such as 1000 or 1.000 (the Brazilian way to write one thousand).
- Drawing tablets, touch screens and full screen games were not tested. Pen pressure does not change the stroke.
- Installing Python through the installer was not tested on a brand new computer.

## Common questions

<details>
<summary><b>Do I need to know how to code?</b></summary>

No. Download, extract and double-click.
</details>

<details>
<summary><b>Windows did not let me open the installer.</b></summary>

Step 2 is missing. Delete the extracted folder, go back to the ZIP file, tick **Unblock** in **Properties** and extract it again.
</details>

<details>
<summary><b>The toolbar is gone.</b></summary>

Press `Ctrl` + `Shift` + `0` or click the app icon near the clock. If you cannot see the icon, it is behind the small arrow that shows hidden icons.
</details>

<details>
<summary><b>I want the Windows <code>PrtSc</code> back.</b></summary>

Click the gear, open the **Atalhos** (Shortcuts) tab and look for **Capturar a tela inteira** (Capture the whole screen). Click the field, press `Delete` and then **Salvar** (Save).
</details>

<details>
<summary><b>I press the right <code>Ctrl</code> and it starts drawing.</b></summary>

That is the mode for drawing just for a moment. To change the key or turn it off, click the gear, open **Opções** (Options) and look for **Segurar para desenhar** (Hold to draw).
</details>

<details>
<summary><b>Neat lettering does not replace what I wrote, or replaces it with words in another language.</b></summary>

Windows is missing its handwriting recognition for Portuguese. Open **Settings**, **Time & language**, **Language & region**. Add **Português (Brasil)** if it is not there, click the three dots next to it, open **Language options** and download **Handwriting**. Then close the app and open it again.
</details>

<details>
<summary><b>Does it work with two monitors?</b></summary>

Yes. You can draw on all of them, and a snip can cross from one to the other. `PrtSc` copies the monitor where the mouse is, and in **Opções** (Options) you can ask for all of them in a single picture.
</details>

<details>
<summary><b>Something went wrong. Where can I see what happened?</b></summary>

In the `caneta.log` file, inside the `.caneta-de-tela` folder. It helps a lot when you [report the problem](https://github.com/maauricioozy/caneta-de-tela/issues/new/choose). Read it before sending, because it may show your Windows user name.
</details>

## For developers

Python 3.11 to 3.14 and PySide6 (Qt), with no build step. Code, comments and tests are in Portuguese.

```text
mostra-ai/        recorder, editor, local transcription and guide and video export
caneta.py         the app: windows, tools, shortcuts and settings
reconhecedor.py   separate process that talks to the Windows handwriting recognizer
scripts/          instalar.ps1 and desinstalar.ps1; the .cmd files at the root only call these two
fontes/           the bundled lettering, each with its own license
testes/           offscreen tests, installer cycle and one test that uses the real mouse
docs/             the pictures on this page, the script that takes all of them and the third-party licenses
```

### Run from source

```powershell
git clone https://github.com/maauricioozy/caneta-de-tela
cd caneta-de-tela
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requisitos.txt
$env:CANETA_DIR = "$PWD\.dados"
.venv\Scripts\python caneta.py
```

`CANETA_DIR` keeps your development data apart from your own and stops the code from creating shortcuts in the Start menu. Only one copy of the app runs at a time, so close the installed one first.

### Tests

```powershell
.venv\Scripts\python testes\teste_auditoria.py
.venv\Scripts\python testes\teste_travessia_foco.py
.venv\Scripts\python testes\teste_mostra_ai.py
powershell -ExecutionPolicy Bypass -File testes\teste_instalador.ps1
```

Tests cover drawing, recognition, shortcuts, multi-monitor snipping, editing, redactions and exports. The last test installs, opens, checks the **Gravar tutorial** button, updates and removes the app in an isolated profile. All run on GitHub for every change.

`testes\teste_real.py` is left out because it uses the real mouse and keyboard. Read [CONTRIBUTING.md](.github/CONTRIBUTING.md) before you run it.

The pictures and the GIF on this page show the real app over a made-up page, and `python docs\gerar_imagens.py` takes all of them again. The crooked handwriting in the picture is drawn by the script. The Windows recognizer is what reads it.

Want to improve something? Start with [CONTRIBUTING.md](.github/CONTRIBUTING.md). Found a security flaw? See [SECURITY.md](.github/SECURITY.md).

## License and credits

Open source under the [MIT license](LICENSE): use it, change it and share it, keeping the copyright notice. The windows are made with Qt, and seven of the lettering fonts come from Google Fonts. Authors, links and full licenses are in [LICENCAS-DE-TERCEIROS.md](docs/LICENCAS-DE-TERCEIROS.md).

Made by Maurício Ribeiro.

<!-- outros-projetos -->
## Other projects

All free and open source. The apps speak Portuguese.

<table>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/voz-local"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/voz-local/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/voz-local/main/docs/cover-light.png" alt="Voz Local: Speak. The text shows up where your cursor is."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/limites-das-ias"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/limites-das-ias/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/limites-das-ias/main/docs/cover-light.png" alt="Limites das IAs: How much is left on Claude, Codex and Antigravity."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/pagina-inteira"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/pagina-inteira/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/pagina-inteira/main/docs/cover-light.png" alt="Página Inteira: The whole page in one single image."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/dublador-ao-vivo"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/cover-light.png" alt="Dublador ao Vivo: The video speaks English. You hear Portuguese."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/vigia-de-sites"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/vigia-de-sites/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/vigia-de-sites/main/docs/cover-light.png" alt="Vigia de Sites: Site down? You find out before your customers."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/kanban-atividades"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/cover-light.png" alt="Kanban de atividades: Everything you need to do, on one single board."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/invictus-prospect-template"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/cover-light.png" alt="Prospecção B2B (Invictus): A list of local businesses, ready to call."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/negativacao-ia"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/negativacao-ia/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/negativacao-ia/main/docs/cover-light.png" alt="Negativação IA: Wasteful search terms leave your ads with your ok."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/agent-skills-ptbr"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/cover-light.png" alt="Skills em português: Ready-made methods that help your agent work better."></picture></a></td>
</tr>
</table>
<!-- fim-outros-projetos -->
