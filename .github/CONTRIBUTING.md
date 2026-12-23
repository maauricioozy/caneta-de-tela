# Como contribuir

Toda ajuda vale: contar o que não funcionou, sugerir uma ideia, corrigir um texto ou escrever código.

## Contar um problema ou dar uma ideia

Abra uma [issue](https://github.com/maauricioozy/caneta-de-tela/issues/new/choose) e escolha o formulário. Escreva com as suas palavras. Um print ajuda, desde que você cubra nomes e dados pessoais. A tarja da própria Caneta serve para isso. Falha de segurança tem um caminho próprio, em [SECURITY.md](SECURITY.md).

## Mudar o código

1. Faça um fork e crie um ramo.
2. Prepare o ambiente como em [Rodar do código](../README.md#rodar-do-código), com a Caneta instalada fechada.
3. Faça a mudança e veja funcionando na tela. Se mexeu em janela ou menu, olhe no claro e no escuro.
4. Rode os [testes](../README.md#testes). O do instalador só é preciso quando a mudança mexe nele.
5. Abra o pull request contando o que muda para quem usa.

Para a Caneta continuar simples e segura:

- Biblioteca nova só quando ela elimina mais código do que traz. Hoje são só o Qt e o acesso ao reconhecedor de escrita do Windows.
- O programa não acessa a internet. Só o instalador baixa alguma coisa.
- O leitor de teclas olha o `PrtSc` e deixa todas as outras passarem. Nada do que a pessoa digita pode ser guardado.
- Instalar e usar não podem pedir administrador.
- Os arquivos `.ps1` são gravados em UTF-8 com BOM. Sem ele, o PowerShell do Windows troca os acentos.
- Dados de exemplo são inventados. Se a tela mudou, refaça as imagens com `python docs\gerar_imagens.py`. O GIF precisa do [ffmpeg](https://ffmpeg.org).

### Testar sem atrapalhar quem está usando

Duas variáveis de ambiente separam o teste do uso normal:

- `CANETA_DIR` aponta para outra pasta de dados. Com ela, o programa não cria nem remove atalhos no Menu Iniciar.
- `CANETA_DESKTOP_TESTE` permite abrir a Caneta em uma área de trabalho separada do Windows, invisível para quem está usando o computador, sem registrar atalhos. O nome precisa começar com `CanetaTeste`, e a pasta de dados não pode ser a padrão. O `testes\abrir.py` mostra como montar isso.

### O teste com mouse e teclado de verdade

`testes\teste_real.py` abre a Caneta na sua tela e usa o mouse e o teclado como uma pessoa usaria, por cerca de dois minutos. Ele cobre o que os outros não alcançam: atalhos registrados no Windows, cliques que atravessam o desenho e a imagem que chega à área de transferência.

1. Salve o que estiver aberto e feche a Caneta.
2. Instale o Pillow, que ele usa para conferir a imagem copiada: `.venv\Scripts\python -m pip install pillow`.
3. Rode `.venv\Scripts\python testes\teste_real.py` e não toque no computador até acabar.

Ao participar, você concorda com o [código de conduta](CODE_OF_CONDUCT.md).
