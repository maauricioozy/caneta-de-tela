<#
Instala ou atualiza a Caneta de tela só para o seu usuário do Windows, sem pedir administrador.

O jeito simples é dar dois cliques no Instalar.cmd, que chama este arquivo. Ele:
  1. acha um Python compatível ou, se não houver, explica e oferece instalar um;
  2. cria um ambiente só da Caneta em %USERPROFILE%\.caneta-de-tela\runtime;
  3. copia o programa para %USERPROFILE%\.caneta-de-tela\programa;
  4. põe a Caneta no Menu Iniciar e pergunta se ela deve abrir junto com o Windows.
Rodar de novo atualiza o programa e preserva as preferências.
#>
[CmdletBinding()]
param(
    [ValidateSet('perguntar', 'sim', 'nao')]
    [string]$AbrirComWindows = 'perguntar',
    [ValidateSet('perguntar', 'sim', 'nao')]
    [string]$Transcricao = 'perguntar',
    [switch]$NaoAbrir,
    [switch]$SemPerguntas
)

$ErrorActionPreference = 'Stop'
$Origem = Split-Path -Parent $PSScriptRoot
$Base = Join-Path $env:USERPROFILE '.caneta-de-tela'
$Programa = Join-Path $Base 'programa'
$Ambiente = Join-Path $Base 'runtime'
$PythonDaCaneta = Join-Path $Ambiente 'Scripts\python.exe'
$Icone = Join-Path $Base 'caneta.ico'
$MenuIniciar = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'
$AtalhoMenu = Join-Path $MenuIniciar 'Caneta de tela.lnk'
$AtalhoTutorial = Join-Path $MenuIniciar 'Mostra Aí (Caneta de tela).lnk'
$IconeTutorial = Join-Path $Base 'mostra.ico'
$Modelo = Join-Path $Base 'whisper-small'
$AtalhoRemover = Join-Path $MenuIniciar 'Desinstalar a Caneta de tela.lnk'
$AtalhoInicio = Join-Path $MenuIniciar 'Startup\Caneta de tela.lnk'
$Arquivos = 'caneta.py', 'reconhecedor.py', 'requisitos.txt', 'fontes', 'scripts\desinstalar.ps1',
            'LICENSE', 'docs\LICENCAS-DE-TERCEIROS.md', 'mostra-ai'
$Versoes = '3.13', '3.14', '3.12', '3.11'  # na ordem de preferência
$env:CANETA_DIR = $null  # a instalação usa sempre a pasta padrão

function Escrever-Passo([string]$texto) {
    Write-Host ''
    Write-Host $texto -ForegroundColor Cyan
}

function Perguntar([string]$pergunta, [bool]$padrao) {
    if ($SemPerguntas) { return $padrao }
    $enter = if ($padrao) { 'sim' } else { 'não' }
    while ($true) {
        $resposta = "$(Read-Host "$pergunta Digite S ou N (Enter = $enter)")".Trim().ToLowerInvariant()
        if ($resposta -eq '') { return $padrao }
        if ($resposta -in 's', 'sim') { return $true }
        if ($resposta -in 'n', 'nao', 'não') { return $false }
    }
}

# ---------------------------------------------------------------- Python

function Listar-Pythons {
    # O registro vem primeiro: todo instalador do Python se anota nele, e ele já mostra o recém-instalado,
    # que só entra no PATH da próxima janela.
    foreach ($raiz in 'HKCU:\Software\Python', 'HKLM:\Software\Python') {
        foreach ($chave in @(Get-Item "$raiz\*\*\InstallPath" -ErrorAction SilentlyContinue)) {
            $exe = $chave.GetValue('ExecutablePath')
            if (-not $exe -and $chave.GetValue('')) { $exe = Join-Path $chave.GetValue('') 'python.exe' }
            $exe
        }
    }
    # O lançador py só lista. Pedir uma versão que falta faria o lançador novo baixar uma por conta própria.
    if (Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue) {
        foreach ($linha in @($null | & py.exe -0p)) {
            if ($linha -match '([A-Za-z]:\\.+\.exe)\s*$') { $Matches[1] }
        }
    }
    foreach ($comando in @(Get-Command python.exe -CommandType Application -All -ErrorAction SilentlyContinue)) {
        $comando.Source
    }
}

function Testar-Python([string]$exe) {
    # Os python.exe de WindowsApps são atalhos da Microsoft Store: existem até sem Python nenhum, e o Python
    # da loja guarda os arquivos numa área só dele, onde o Menu Iniciar não enxerga os atalhos.
    if (-not $exe -or $exe -like '*\WindowsApps\*' -or -not (Test-Path -LiteralPath $exe)) { return $null }
    $ErrorActionPreference = 'SilentlyContinue'
    # Py_GIL_DISABLED marca a edição experimental sem trava global, para a qual o Qt não tem pacote
    $teste = "import struct, sys, sysconfig, venv, ensurepip; print('%d.%d' % sys.version_info[:2], " +
             "struct.calcsize('P') * 8, sysconfig.get_config_var('Py_GIL_DISABLED') or 0)"
    try { $saida = "$(& $exe -I -c $teste 2>$null)".Trim() } catch { return $null }
    if ($saida -match '^(\d+\.\d+) 64 0$' -and $Versoes -contains $Matches[1]) {
        return [pscustomobject]@{ Exe = $exe; Versao = $Matches[1] }
    }
}

function Achar-Python {
    $bons = @(Listar-Pythons | Select-Object -Unique | ForEach-Object { Testar-Python $_ } | Where-Object { $_ })
    foreach ($versao in $Versoes) {
        foreach ($python in $bons) { if ($python.Versao -eq $versao) { return $python } }
    }
}

function Explicar-PythonManual {
    Write-Host ''
    Write-Host 'Para instalar o Python você mesmo:'
    Write-Host '  1. Abra https://www.python.org/downloads/windows/'
    Write-Host '  2. Baixe o Python 3.13, na opção "Windows installer (64-bit)", e instale.'
    Write-Host '  3. Dê dois cliques no Instalar.cmd de novo.'
}

function Oferecer-Python {
    Write-Host ''
    Write-Host 'A Caneta precisa do Python, um programa gratuito que faz ela funcionar.'
    Write-Host 'Não achei neste computador uma versão que sirva (de 3.11 a 3.14, 64 bits).'
    if ($SemPerguntas -or -not (Get-Command winget -ErrorAction SilentlyContinue)) { return }
    Write-Host ''
    Write-Host 'Posso instalar o Python 3.13 agora pelo winget, o instalador de programas do próprio Windows.'
    Write-Host 'Ele vem do site oficial (python.org) e fica só no seu usuário, sem pedir administrador.'
    if (Perguntar 'Instalar o Python 3.13 agora?' $false) {
        winget install --id Python.Python.3.13 --exact --source winget --scope user
    }
}

# ---------------------------------------------------------------- Caneta

function Achar-CanetaAberta {
    # Só os processos desta instalação: o caminho da pasta do programa aparece na linha de comando deles
    @(Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.IndexOf("$Programa\", [StringComparison]::OrdinalIgnoreCase) -ge 0
    } | ForEach-Object { $_.ProcessId })
}

function Fechar-Caneta {
    $editor = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.IndexOf("$Programa\mostra-ai\", [StringComparison]::OrdinalIgnoreCase) -ge 0
    }
    if ($editor) { throw 'Salve o tutorial e feche o Mostra Aí antes de atualizar.' }
    $abertos = Achar-CanetaAberta
    if (-not $abertos) { return }
    Write-Host ''
    Write-Host 'A Caneta está aberta e precisa fechar para ser atualizada. Desenhos na tela serão perdidos.'
    if (-not (Perguntar 'Fechar a Caneta agora?' $true)) { throw 'Feche a Caneta quando puder e rode o Instalar.cmd de novo.' }
    Stop-Process -Id $abertos -Force -ErrorAction SilentlyContinue
    Wait-Process -Id $abertos -Timeout 10 -ErrorAction SilentlyContinue
}

function Preparar-Ambiente {
    # Reaproveita o ambiente se ele ainda funciona; se o Python de origem foi removido, refaz
    if ((Test-Path -LiteralPath $Ambiente) -and -not (Testar-Python $PythonDaCaneta)) {
        Remove-Item -LiteralPath $Ambiente -Recurse -Force
    }
    if (-not (Test-Path -LiteralPath $Ambiente)) {
        Escrever-Passo 'Procurando o Python...'
        $python = Achar-Python
        if (-not $python) {
            Oferecer-Python
            $python = Achar-Python
        }
        if (-not $python) {
            Explicar-PythonManual
            throw 'A instalação parou porque falta o Python. Nada foi mudado no computador.'
        }
        Write-Host "Python $($python.Versao) em $($python.Exe)"
        Escrever-Passo 'Criando o ambiente da Caneta...'
        & $python.Exe -m venv $Ambiente
        if ($LASTEXITCODE -ne 0) {
            Remove-Item -LiteralPath $Ambiente -Recurse -Force -ErrorAction SilentlyContinue
            throw 'O Python não conseguiu criar o ambiente da Caneta.'
        }
    }
    Escrever-Passo 'Baixando os componentes de desenho, áudio e vídeo...'
    Write-Host 'As linhas em inglês são do pip, o instalador de componentes do Python. É normal.'
    & $PythonDaCaneta -m pip install --disable-pip-version-check --no-input -r (Join-Path $Origem 'requisitos.txt')
    if ($LASTEXITCODE -ne 0) {
        throw 'Não consegui instalar os componentes. O motivo está nas linhas em inglês acima; o mais comum é falta de internet. Depois, rode o Instalar.cmd de novo.'
    }
}

function Preparar-Transcricao {
    $pronto = Test-Path -LiteralPath (Join-Path $Modelo 'pronto')
    if ($pronto -and $Transcricao -ne 'sim') { return }
    $baixar = $Transcricao -eq 'sim'
    if ($Transcricao -eq 'perguntar') {
        Write-Host 'A transcrição opcional transforma a voz em texto no seu computador. Sem ela, digite as frases.'
        $baixar = Perguntar 'Baixar agora o modelo de português e outros idiomas do Hugging Face (486 MB)?' $false
    }
    if (-not $baixar) { return }
    Escrever-Passo 'Preparando a transcrição local...'
    & $PythonDaCaneta -B -I -X utf8 (Join-Path $Programa 'mostra-ai\preparar_modelo.py') $Modelo
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'A transcrição ficou pendente. Você pode gravar, digitar e exportar. Rode Instalar.cmd de novo para tentar baixar o modelo.' -ForegroundColor Yellow
    } else {
        Write-Host 'Transcrição pronta para usar sem internet.'
    }
}

function Copiar-Programa {
    Escrever-Passo 'Copiando o programa...'
    $novo = "$Programa.novo"
    if (Test-Path -LiteralPath $novo) { Remove-Item -LiteralPath $novo -Recurse -Force }
    $null = New-Item -ItemType Directory -Path $novo
    foreach ($nome in $Arquivos) {
        Copy-Item -LiteralPath (Join-Path $Origem $nome) -Destination $novo -Recurse
    }
    # O programa antigo só sai depois que o novo está inteiro no disco
    if (Test-Path -LiteralPath $Programa) { Remove-Item -LiteralPath $Programa -Recurse -Force }
    Move-Item -LiteralPath $novo -Destination $Programa
}

function Gravar-Preferencia([bool]$abrir) {
    # Pelo código da própria Caneta: confere que ela carrega, desenha o ícone e grava a escolha.
    # O texto vai pela entrada padrão, que no PowerShell 5.1 é ASCII, por isso não tem acento.
    $codigo = @'
import os, sys
sys.path.insert(0, sys.argv[1])
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import caneta
from PySide6.QtWidgets import QApplication
app = QApplication([])
sys.path.insert(0, os.path.join(sys.argv[1], "mostra-ai"))
from mostra_ai import icone
from projeto import ferramenta
if not os.path.isfile(ferramenta("ffmpeg")) or not icone().pixmap(128).save(sys.argv[4], "ICO"):
    sys.exit(1)
cfg, aviso, gravavel = caneta.open_preferences()
if gravavel:
    cfg["iniciar_com_windows"] = sys.argv[2] == "sim"
    caneta.save_config(cfg)
sys.exit(0 if caneta.make_icon_pixmap("app", 64).save(sys.argv[3], "ICO") else 1)
'@
    $escolha = if ($abrir) { 'sim' } else { 'nao' }
    $codigo | & $PythonDaCaneta -B - $Programa $escolha $Icone $IconeTutorial
    if ($LASTEXITCODE -ne 0) { throw 'A Caneta foi copiada, mas não abriu no teste. Rode o Instalar.cmd de novo.' }
}

function Criar-Atalho([string]$atalho, [string]$alvo, [string]$argumentos, [string]$pasta, [string]$descricao, [string]$imagem = $Icone) {
    $null = New-Item -ItemType Directory -Force -Path (Split-Path -Parent $atalho)
    $lnk = (New-Object -ComObject WScript.Shell).CreateShortcut($atalho)
    $lnk.TargetPath = $alvo
    $lnk.Arguments = $argumentos
    $lnk.WorkingDirectory = $pasta
    $lnk.IconLocation = $imagem
    $lnk.Description = $descricao
    $lnk.Save()
}

function Instalar-Caneta {
    Write-Host 'Caneta de tela: instalação só para o seu usuário, sem administrador.' -ForegroundColor White
    foreach ($nome in $Arquivos) {
        if (-not (Test-Path -LiteralPath (Join-Path $Origem $nome))) {
            throw "Falta o arquivo $nome. Extraia o ZIP inteiro e rode o Instalar.cmd de novo."
        }
    }
    Fechar-Caneta
    Preparar-Ambiente
    Copiar-Programa
    Preparar-Transcricao

    $abrir = Test-Path -LiteralPath $AtalhoInicio
    if ($AbrirComWindows -eq 'perguntar') {
        Write-Host ''
        $abrir = Perguntar 'Abrir a Caneta sozinha quando o Windows ligar?' $abrir
    } else {
        $abrir = $AbrirComWindows -eq 'sim'
    }
    Gravar-Preferencia $abrir

    Escrever-Passo 'Criando os atalhos...'
    $pythonw = Join-Path $Ambiente 'Scripts\pythonw.exe'
    $argumento = '"{0}"' -f (Join-Path $Programa 'caneta.py')
    Criar-Atalho $AtalhoMenu $pythonw $argumento $Programa 'Caneta de tela'
    $editor = Join-Path $Programa 'mostra-ai'
    $argumentoTutorial = '-B -E -s "{0}"' -f (Join-Path $editor 'mostra_ai.py')
    Criar-Atalho $AtalhoTutorial $pythonw $argumentoTutorial $editor 'Gravar e editar um tutorial' $IconeTutorial
    if ($abrir) {
        Criar-Atalho $AtalhoInicio $pythonw $argumento $Programa 'Caneta de tela'
    } elseif (Test-Path -LiteralPath $AtalhoInicio) {
        Remove-Item -LiteralPath $AtalhoInicio
    }
    $remover = '-NoProfile -ExecutionPolicy Bypass -File "{0}" -Pausar' -f (Join-Path $Programa 'desinstalar.ps1')
    Criar-Atalho $AtalhoRemover "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" $remover `
        $env:USERPROFILE 'Remove a Caneta de tela deste usuário'

    Write-Host ''
    Write-Host 'Pronto. Caneta de tela e Mostra Aí estão no Menu Iniciar.' -ForegroundColor Green
    if (-not $NaoAbrir) {
        Start-Process -FilePath $pythonw -ArgumentList $argumento -WorkingDirectory $Programa
        Write-Host 'Ela está abrindo agora: procure a barra no alto da tela e o ícone perto do relógio.'
    }
}

if ($MyInvocation.InvocationName -ne '.') {  # com ponto na frente, o teste carrega só as funções
    try {
        Instalar-Caneta
    } catch {
        Write-Host ''
        Write-Host $_.Exception.Message -ForegroundColor Yellow
        exit 1
    }
}
