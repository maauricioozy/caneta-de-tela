<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/capa-escuro.png">
    <img src="docs/capa-claro.png" alt="Caneta de tela. Risque, explique e copie qualquer coisa da tela.">
  </picture>
</p>

Risque por cima de qualquer janela do Windows, recorte a parte que interessa ou grave uma explicação. Com o **Mostra Aí**, cada clique vira um passo que você pode corrigir antes de salvar o guia e o vídeo.

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licen%C3%A7a-MIT-0f7b6c?style=flat-square" alt="Licença MIT"></a>
  <img src="https://img.shields.io/badge/Windows%2011-141416?style=flat-square" alt="Windows 11">
  <a href="https://github.com/maauricioozy/caneta-de-tela/releases/latest"><img src="https://img.shields.io/github/v/release/maauricioozy/caneta-de-tela?style=flat-square&label=vers%C3%A3o&color=0f7b6c" alt="Versão mais recente"></a>
  <a href="https://github.com/maauricioozy/caneta-de-tela/actions/workflows/testes.yml"><img src="https://img.shields.io/github/actions/workflow/status/maauricioozy/caneta-de-tela/testes.yml?branch=main&style=flat-square&label=testes&color=0f7b6c" alt="Situação dos testes"></a>
</p>

**[Baixar](https://github.com/maauricioozy/caneta-de-tela/releases/latest/download/caneta-de-tela.zip)** · **[Instalar](#instalar)** · **[Como usar](#como-usar)** · **[English](README.en.md)**

<p align="center">
  <img src="docs/demo.gif" alt="Uma entrega atrasada é circulada e recortada. O recorte ganha números e uma tarja. O editor abre o segundo passo do tutorial.">
</p>

## O que ela faz

### Grava um tutorial com a sua voz

Clique em **Gravar tutorial**, escolha a janela ou desenhe uma área e selecione o microfone. Só depois de **Iniciar gravação** o Mostra Aí começa a acompanhar os cliques. Diga uma frase curta a cada passo. A barra mostra a gravação e permite pausar ou encerrar.

![Mostra Aí com o segundo de três passos selecionado. A instrução pede para procurar o selo Atrasado. Os contatos estão cobertos.](docs/telas/tutorial.png)

Ao encerrar, selecione um passo para trocar a captura, ajustar o zoom, desenhar, cobrir dados ou regravar só aquela frase. **Prévia** mostra os dois formatos. **Exportar os dois** cria um guia ilustrado e um MP4 vertical com a sua voz e legendas. O guia sai em PNG até seis passos e em PDF a partir de sete.

### Risca por cima das janelas

Caneta, marca-texto, seta, formas e texto aparecem sobre o que já está na tela, sem mexer no programa de baixo. Um atalho liga a caneta e o `Esc` devolve o mouse.

![Página de pedidos com a data de entrega marcada em amarelo, a situação Atrasado circulada e uma seta com o recado ligar para a Ana hoje.](docs/telas/desenho.png)

### Recorta, numera e esconde

`Ctrl` + `Q` recorta só o pedaço que interessa. Dentro do recorte, a tecla `N` põe um número a cada clique, e a tecla `X` cobre e-mail, telefone ou senha com uma tarja de cor sólida.

![Recorte de uma tabela com os passos 1, 2 e 3 numerados e quatro e-mails cobertos por tarjas pretas.](docs/telas/recorte.png)

### Passa sua letra a limpo

Escreva com o mouse, do jeito que sair: quando você para, a Caneta troca os rabiscos por uma letra caprichada. Leu errado? Clique na palavra e escolha a certa.

| Você escreve | Ela passa a limpo |
|---|---|
| ![As palavras entrega hoje escritas à mão, tortas.](docs/telas/letra-antes.png) | ![As mesmas palavras em letra caprichada.](docs/telas/letra-depois.png) |

### Monta funis e faz a conta

Funil é o desenho que mostra quantas pessoas passam de uma etapa para a outra. Digite as quantidades, e a Caneta sugere a porcentagem entre elas.

![Funil com 1.000 visitas, 140 orçamentos, que são 14%, e 37 vendas, com a sugestão de 26,43% esperando para ser aceita.](docs/telas/funil.png)

### Vira um quadro

A tecla `W` cobre a tela de branco, e a `B`, de preto, para você explicar uma ideia do zero. A mesma tecla traz a tela de volta.

![Quadro branco com o título Plano da semana, três caixas ligadas por setas, uma lista de tarefas e o desenho de um kiwi.](docs/telas/quadro-branco.png)

### Aceita os seus atalhos

Todo atalho pode ser trocado, e a janela avisa quando dois estão repetidos. Na aba **Opções** ficam a letra, a posição da barra e o que fazer com as imagens.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/telas/configuracoes-escuro.png">
    <img src="docs/telas/configuracoes-claro.png" width="600" alt="Janela de configurações na aba Atalhos, com cada ação, a explicação dela e dois campos de atalho.">
  </picture>
</p>

E mais: laser que some sozinho, tinta que desaparece em três segundos, captura da tela inteira com o `PrtSc` e barra que vira uma bolinha ou uma aba no canto.

## Instalar

Use o Windows 11 de 64 bits e uma conexão durante a instalação. Reserve cerca de 2 GB livres para instalar com a transcrição opcional, além de espaço para suas gravações. Não precisa de senha de administrador.

1. Baixe o [caneta-de-tela.zip](https://github.com/maauricioozy/caneta-de-tela/releases/latest/download/caneta-de-tela.zip).
2. Clique com o botão direito no arquivo, abra **Propriedades**, marque **Desbloquear** e clique em **OK**. O Windows costuma barrar instalador que vem da internet sem assinatura digital paga, e este passo avisa que você confia no arquivo.
3. Clique com o botão direito de novo, escolha **Extrair Tudo** e abra a pasta que aparecer.
4. Dê dois cliques em **Instalar**.
5. Escolha se quer baixar o modelo de transcrição local (486 MB) e se quer abrir a Caneta junto com o Windows. Digite `S` ou `N`. Você pode gravar e digitar as frases sem o modelo. Para adicioná-lo depois, execute **Instalar** de novo.

A barra aparece no alto da tela. O Menu Iniciar ganha dois atalhos, **Caneta de tela** e **Mostra Aí (Caneta de tela)**.

> **E se faltar o Python?** É a linguagem em que a Caneta foi escrita. O instalador avisa e pergunta se pode instalar. Sem o seu sim, ele só mostra onde baixar.

### Atualizar e desinstalar

- Para atualizar, salve o tutorial, feche o editor e a Caneta e repita a instalação com o ZIP novo. Seus atalhos e preferências continuam.
- Para remover, abra **Desinstalar a Caneta de tela** no Menu Iniciar. Os projetos, gravações e arquivos exportados permanecem no computador.

## Como usar

![A barra da Caneta com os grupos de botões, ferramentas, formas e funis, cores, espessura, tinta que some e quadros, e ações.](docs/telas/barra.png)

Pare o mouse sobre um botão para ver o que ele faz e qual é o atalho.

| Você quer | Faça assim |
|---|---|
| Riscar na tela | `Ctrl` + `Shift` + `2`. Para voltar ao mouse, `Esc` |
| Riscar só por um instante | Segure o `Ctrl` da direita, risque e solte |
| Apagar um traço | Com a caneta ligada, passe sobre ele com o botão direito apertado |
| Apagar tudo | `Ctrl` + `Shift` + `7`. Foi sem querer? `Ctrl` + `Shift` + `6` |
| Gravar um tutorial | Câmera de ponto vermelho na barra ou **Gravar tutorial** no menu junto ao relógio |
| Copiar um pedaço da tela | `Ctrl` + `Q`, arraste, anote e aperte `Ctrl` + `C` |
| Copiar a tela inteira | `PrtSc` |
| Tirar a barra da frente | `Ctrl` + `Shift` + `0`. O mesmo atalho traz de volta |
| Trocar atalhos e opções | A engrenagem da barra |
| Fechar a Caneta | Botão direito no ícone perto do relógio, **Sair** |

<details>
<summary><b>Todos os atalhos de teclado</b></summary>

Estes valem em qualquer programa enquanto a Caneta está aberta. Todos podem ser trocados.

| Atalho | O que faz |
|---|---|
| `Ctrl` + `Shift` + `1` | Liga ou desliga a caneta |
| `Ctrl` + `Shift` + `2` | Caneta |
| `Ctrl` + `Shift` + `3` | Borracha |
| `Ctrl` + `Shift` + `4` | Funil |
| `Ctrl` + `Shift` + `5` | Laser |
| `Ctrl` + `Shift` + `6` | Desfaz |
| `Ctrl` + `Shift` + `7` | Limpa tudo |
| `Ctrl` + `Shift` + `8` | Quadro branco |
| `Ctrl` + `Shift` + `9` | Esconde ou mostra os desenhos |
| `Ctrl` + `Shift` + `0` | Recolhe ou abre a barra |
| `Ctrl` + `Q` | Recorta a tela |
| `PrtSc` ou `Shift` + `PrtSc` | Copia a tela inteira, com os desenhos |
| `Ctrl` da direita, segurando | Desenha até você soltar |

Com a caneta ligada:

| Tecla | O que faz |
|---|---|
| `P`, `M`, `E`, `K` | Caneta, marca-texto, borracha e laser |
| `H`, `T` | Letra bonita e texto digitado |
| `L`, `A` | Linha e seta. Com `Shift`, travam em 45° |
| `R`, `O` | Retângulo e elipse. Com `Shift`, quadrado e círculo |
| `U`, `Shift` + `U` | Funil preenchido e funil vazado |
| `F` | Liga a tinta que some |
| `W`, `B` | Quadro branco e quadro negro |
| `1` a `6` | Cores |
| `[` e `]`, ou a roda do mouse | Espessura |
| `Ctrl` + `Z`, `Ctrl` + `Y` | Desfaz e refaz |
| `Delete` | Apaga o funil selecionado. Sem seleção, limpa tudo |
| `Esc` | Volta ao mouse |

No recorte, as letras das ferramentas são as mesmas, e entram estas:

| Tecla | O que faz |
|---|---|
| `N` | Numera um passo a cada clique |
| `X` | Tarja |
| `V` | Volta a mover e ajustar a seleção |
| `Ctrl` + `C` ou `Enter` | Copia e fecha |
| `Ctrl` + `S` | Copia, salva e fecha |
| `Esc` | Fecha sem copiar |

</details>

<details>
<summary><b>Texto, letra bonita e funil, com calma</b></summary>

- **Texto:** clique e digite. `Shift` + `Enter` quebra a linha. Puxe o quadradinho do canto para mudar o tamanho e arraste para mover. `Esc` termina, e um clique no texto pronto volta a editar.
- **Letra bonita:** escreva grande e espere pouco mais de um segundo. As palavras da mesma linha saem do mesmo tamanho. Ao clicar em uma palavra, você escolhe entre as sugestões, digita a certa ou volta ao traço. A Caneta guarda o que você corrige e dá preferência a essas palavras depois.
- **Funil:** arraste da boca até a ponta. Puxe os quadradinhos para ajustar e gire a roda do mouse para mudar o número de etapas, de 2 a 7.
- **Texto no funil:** com a ferramenta de texto, clique em uma faixa e digite. `Enter` vai do nome para a quantidade, dela para a porcentagem e depois para a próxima faixa. Quando a sugestão de porcentagem aparecer, a seta para a direita aceita.

</details>

### Revisar um tutorial

- Aguarde **REC**. Use **+ Passo** para registrar o resultado mesmo sem clicar nele. Deixe uma pequena pausa entre as frases para facilitar a divisão da voz.
- Para montar passo a passo, escolha **Começar com captura** no editor e use **Adicionar captura** ou **Importar imagem**. As setas mudam a ordem dos passos.
- Clique em **Foco** e marque o ponto de interesse. **Cobrir dados** aplica uma tarja opaca nas duas saídas. Confira a posição das tarjas novamente se trocar a imagem.
- Corrigir a frase altera o guia e a legenda. Para corrigir o áudio, use **Regravar frase** ou **Usar áudio**. Revise a transcrição em português antes de exportar.
- A edição é salva automaticamente em `%USERPROFILE%\.caneta-de-tela\mostra-ai\Projetos`. Para reabrir, procure o projeto na tela inicial ou escolha `tutorial.mostra` em **Abrir projeto**. Guarde a pasta inteira.

## Privacidade

- Tudo acontece no seu computador. Quem lê a sua letra é o reconhecedor do próprio Windows. Não há conta, cadastro nem estatística, e o programa não acessa a internet.
- Na instalação, os componentes vêm do [PyPI](https://pypi.org) e o modelo opcional vem do [Hugging Face](https://huggingface.co/Systran/faster-whisper-small). A transcrição é feita neste computador, inclusive sem placa de vídeo dedicada.
- O modo **Janela** inclui só a área interna da janela escolhida. Menus separados e janelas minimizadas podem ficar de fora. O modo **Área** inclui tudo o que aparecer no retângulo, inclusive avisos. O microfone capta o ambiente. **Pausar** interrompe a captura e o microfone.
- O editor guarda as capturas originais e a narração localmente. Ele monta o vídeo a partir dos passos. Tarjas protegem as exportações, e os originais continuam no projeto. Para enviar o tutorial, use só os arquivos da pasta **Exportações**, ao lado de **Projetos**.
- Preferências, palavras aprendidas e registro de erros ficam na pasta `.caneta-de-tela`, dentro da pasta do seu usuário.
- O `PrtSc` copia a tela e guarda uma cópia em `Imagens\Caneta`. O recorte só é salvo se você pedir. As duas coisas mudam em **Opções**.
- Se o OneDrive copia a sua pasta Imagens para a nuvem, as capturas salvas vão junto.
- Para atender o `PrtSc`, a Caneta recebe do Windows o aviso de cada tecla apertada enquanto está aberta. Ela confere só se é o `PrtSc` e não guarda o que você digita.

## Limites

- Só funciona no Windows, e a tela está só em português do Brasil.
- Foi testada no Windows 11 de 64 bits. No Windows 10 e em computador com processador ARM, não foi testada.
- Em chamada de vídeo, compartilhe a tela inteira. O desenho é uma janela por cima das outras e fica de fora quando você mostra uma janela só. Cada programa de chamada, um por um, não foi testado.
- Os desenhos somem quando você fecha a Caneta. Para guardar, copie ou salve a imagem.
- Os atalhos dela passam na frente dos outros programas. O `Ctrl` + `Q`, que fecha alguns deles, vira recorte enquanto a Caneta está aberta. Dá para trocar.
- A letra bonita erra mais com letra pequena ou emendada.
- A conta do funil só entende número inteiro, como 1000 ou 1.000. Com "1,5 mil", a porcentagem fica por sua conta.
- Mesa digitalizadora, tela de toque e jogo em tela cheia não foram testados. A pressão da caneta não muda o traço.
- A instalação do Python pelo próprio instalador não foi testada em um computador zerado.

## Perguntas comuns

<details>
<summary><b>Preciso saber programar?</b></summary>

Não. É baixar, extrair e dar dois cliques.
</details>

<details>
<summary><b>O Windows não deixou abrir o instalador.</b></summary>

Faltou o passo 2. Apague a pasta extraída, volte ao arquivo ZIP, marque **Desbloquear** em **Propriedades** e extraia de novo.
</details>

<details>
<summary><b>A barra sumiu.</b></summary>

Aperte `Ctrl` + `Shift` + `0` ou clique no ícone da Caneta, perto do relógio. Se o ícone não estiver à vista, ele está na setinha que mostra os ícones ocultos.
</details>

<details>
<summary><b>Quero o <code>PrtSc</code> do Windows de volta.</b></summary>

Na engrenagem, aba **Atalhos**, procure **Capturar a tela inteira**. Clique no campo, aperte `Delete` e depois **Salvar**.
</details>

<details>
<summary><b>Aperto o <code>Ctrl</code> da direita e ela começa a desenhar.</b></summary>

É o modo de riscar só por um instante. Para trocar a tecla ou desligar, vá na engrenagem, aba **Opções**, **Segurar para desenhar**.
</details>

<details>
<summary><b>A letra bonita não troca o que eu escrevi, ou troca por palavras de outro idioma.</b></summary>

Falta o reconhecimento de escrita em português, que é do Windows. Abra **Configurações**, **Hora e idioma**, **Idioma e região**. Nos três pontinhos de **Português (Brasil)**, entre em **Opções de idioma** e baixe **Manuscrito**. Depois feche e abra a Caneta.
</details>

<details>
<summary><b>Funciona com dois monitores?</b></summary>

Sim. Você risca em todos, e o recorte pode passar de um para o outro. O `PrtSc` copia o monitor onde está o mouse, e em **Opções** você pode pedir todos em uma imagem só.
</details>

<details>
<summary><b>Algo deu errado. Onde eu vejo o que foi?</b></summary>

No arquivo `caneta.log`, dentro da pasta `.caneta-de-tela`. Ele ajuda muito quando você [conta o problema](https://github.com/maauricioozy/caneta-de-tela/issues/new/choose). Leia antes de enviar, porque ele pode mostrar o nome do seu usuário do Windows.
</details>

## Para quem programa

Python de 3.11 a 3.14 e PySide6 (Qt), sem etapa de build.

```text
mostra-ai/        gravador, editor, transcrição local e exportação do guia e do vídeo
caneta.py         o programa: janelas, ferramentas, atalhos e configurações
reconhecedor.py   processo à parte que conversa com o reconhecedor de escrita do Windows
scripts/          instalar.ps1 e desinstalar.ps1; os .cmd da raiz só chamam estes dois
fontes/           as letras incluídas, cada uma com a sua licença
testes/           ensaios sem tela, ciclo do instalador e um teste com mouse de verdade
docs/             as imagens desta página, o roteiro que tira todas elas e as licenças de terceiros
```

### Rodar do código

```powershell
git clone https://github.com/maauricioozy/caneta-de-tela
cd caneta-de-tela
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requisitos.txt
$env:CANETA_DIR = "$PWD\.dados"
.venv\Scripts\python caneta.py
```

O `CANETA_DIR` separa os dados do desenvolvimento dos seus e evita que o código crie atalhos no Menu Iniciar. Só uma Caneta abre por vez, então feche a instalada antes.

### Testes

```powershell
.venv\Scripts\python testes\teste_auditoria.py
.venv\Scripts\python testes\teste_travessia_foco.py
.venv\Scripts\python testes\teste_mostra_ai.py
powershell -ExecutionPolicy Bypass -File testes\teste_instalador.ps1
```

Os testes cobrem desenho, letra, atalhos, recorte entre monitores, edição, tarjas e exportação do tutorial. O último instala, abre, testa o botão **Gravar tutorial**, atualiza e remove a Caneta em um perfil temporário. Todos rodam no GitHub a cada mudança.

O `testes\teste_real.py` fica de fora, porque usa o mouse e o teclado de verdade. Antes de rodar, leia o [CONTRIBUTING.md](.github/CONTRIBUTING.md).

As fotos e o GIF desta página são o app de verdade sobre uma página inventada, e `python docs\gerar_imagens.py` refaz todos. A letra torta da foto é traçada pelo roteiro. Quem lê é o reconhecedor do Windows.

Quer melhorar alguma coisa? Comece pelo [CONTRIBUTING.md](.github/CONTRIBUTING.md). Achou uma falha de segurança? Veja o [SECURITY.md](.github/SECURITY.md).

## Licença e créditos

Código aberto sob a [licença MIT](LICENSE): use, mude e distribua, mantendo o aviso de autoria. As janelas são feitas com o Qt, e sete das letras vêm do Google Fonts. Autores, links e licenças completas estão em [LICENCAS-DE-TERCEIROS.md](docs/LICENCAS-DE-TERCEIROS.md).

Feito por Maurício Ribeiro.

<!-- outros-projetos -->
## Outros projetos

Todos de graça, em português e com o código aberto.

<table>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/voz-local"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/voz-local/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/voz-local/main/docs/capa-claro.png" alt="Voz Local: Fale. O texto aparece onde o cursor está."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/limites-das-ias"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/limites-das-ias/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/limites-das-ias/main/docs/capa-claro.png" alt="Limites das IAs: Quanto ainda resta no Claude, no Codex e no Antigravity."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/pagina-inteira"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/pagina-inteira/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/pagina-inteira/main/docs/capa-claro.png" alt="Página Inteira: A página toda em uma imagem só."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/dublador-ao-vivo"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/capa-claro.png" alt="Dublador ao Vivo: O vídeo fala inglês. Você ouve em português."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/vigia-de-sites"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/vigia-de-sites/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/vigia-de-sites/main/docs/capa-claro.png" alt="Vigia de Sites: Seu site caiu? Você fica sabendo antes do cliente."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/kanban-atividades"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/capa-claro.png" alt="Kanban de atividades: Tudo o que você precisa fazer, em um quadro só."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/invictus-prospect-template"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/capa-claro.png" alt="Prospecção B2B (Invictus): Uma lista de empresas da cidade pronta para ligar."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/negativacao-ia"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/negativacao-ia/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/negativacao-ia/main/docs/capa-claro.png" alt="Negativação IA: O termo que só gasta sai da campanha com o seu ok."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/agent-skills-ptbr"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/capa-claro.png" alt="Skills em português: Métodos prontos para o seu agente trabalhar melhor."></picture></a></td>
</tr>
</table>
<!-- fim-outros-projetos -->
