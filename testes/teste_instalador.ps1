<#
Instala, abre, atualiza e remove a Caneta em um usuário inventado, dentro da pasta temporária.

USERPROFILE e APPDATA apontam para essa pasta só durante o teste. A instalação de verdade e o Menu
Iniciar de quem roda não são tocados. Precisa de internet (ou dos pacotes no cache do pip).
#>
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
$powershell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$temporaria = if ($env:RUNNER_TEMP) { $env:RUNNER_TEMP } else { $env:TEMP }
# Espaço e acento de propósito. Nome curto porque o Qt tem arquivos de caminho longo e o Windows para em 260 letras.
$perfil = Join-Path $temporaria ('Zé ' + [guid]::NewGuid().ToString('N').Substring(0, 4))
$menu = Join-Path $perfil 'AppData\Roaming\Microsoft\Windows\Start Menu\Programs'
$base = Join-Path $perfil '.caneta-de-tela'
$programa = Join-Path $base 'programa'
$pythonw = Join-Path $base 'runtime\Scripts\pythonw.exe'
$guardado = @{ USERPROFILE = $env:USERPROFILE; APPDATA = $env:APPDATA; CANETA_DIR = $env:CANETA_DIR }
$processos = @()

function Conferir([bool]$certo, [string]$oque) {
    if (-not $certo) { throw "Falhou: $oque" }
    Write-Host "  certo: $oque"
}

function Ler-Atalho([string]$nome) {
    (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $menu $nome))
}

function Mesmo-Python([string]$destino) {
    # O Windows pode expandir um nome 8.3 no TargetPath de um atalho salvo.
    if (-not $destino -or -not (Test-Path -LiteralPath $destino)) { return $false }
    $comparar = 'import sys; from pathlib import Path; sys.exit(Path(sys.argv[1]).resolve() != Path(sys.argv[2]).resolve())'
    & (Join-Path $base 'runtime\Scripts\python.exe') -I -c $comparar $destino $pythonw
    return ($LASTEXITCODE -eq 0)
}

function Existe([string]$caminho) { Test-Path -LiteralPath $caminho }

function Abrir-Fingida([string]$python, [string]$caminho) {
    # Um processo parado com a mesma linha de comando da Caneta, sem abrir janela nem registrar atalho
    $argumentos = '-c "import time; time.sleep(600)" "{0}"' -f $caminho
    $processo = Start-Process -FilePath $python -ArgumentList $argumentos -PassThru -WindowStyle Hidden
    $script:processos += $processo
    $processo
}

try {
    # Sem a pasta Local, o PowerShell grava o cache dele na pasta de onde o teste foi chamado
    $null = New-Item -ItemType Directory -Force -Path "$menu\Startup", (Join-Path $perfil 'AppData\Local')
    $env:USERPROFILE = $perfil
    $env:APPDATA = Join-Path $perfil 'AppData\Roaming'

    Write-Host '1. Computador sem Python'
    & {
        . (Join-Path $raiz 'scripts\instalar.ps1')
        $pedidos = New-Object System.Collections.ArrayList
        function Listar-Pythons { }
        function Write-Host { }
        function winget { $null = $pedidos.Add($args -join ' ') }
        function Read-Host { $resposta }
        function Tentar { try { Preparar-Ambiente; '' } catch { $_.Exception.Message } }
        $resposta = 'n'
        $recusou = Tentar
        $semPedido = $pedidos.Count -eq 0
        $resposta = 's'
        $aceitou = Tentar
        Remove-Item Function:\Write-Host
        Conferir ($recusou -like '*falta o Python*' -and $semPedido) 'sem o seu sim, nada é instalado'
        Conferir ($pedidos.Count -eq 1 -and $pedidos[0] -eq
            'install --id Python.Python.3.13 --exact --source winget --scope user') 'com o sim, o winget recebe um pedido só, no seu usuário'
        Conferir ($aceitou -like '*falta o Python*' -and -not (Test-Path -LiteralPath $Ambiente)) 'se ainda faltar Python, para sem deixar resto'
        Conferir (-not (Testar-Python "$env:LOCALAPPDATA\Microsoft\WindowsApps\python.exe")) 'o atalho da Microsoft Store não conta como Python'
    }

    Write-Host '2. Instalação do zero, pelo Instalar.cmd'
    $null | & (Join-Path $raiz 'Instalar.cmd') -SemPerguntas -AbrirComWindows sim -NaoAbrir
    Conferir ($LASTEXITCODE -eq 0) 'terminou sem erro'
    foreach ($nome in 'caneta.py', 'reconhecedor.py', 'desinstalar.ps1', 'LICENSE', 'LICENCAS-DE-TERCEIROS.md') {
        Conferir (Existe (Join-Path $programa $nome)) "copiou $nome"
    }
    Conferir (@(Get-ChildItem -LiteralPath (Join-Path $programa 'fontes') -Filter *.ttf).Count -eq 7) 'copiou as 7 letras'
    Conferir ((Get-Item -LiteralPath (Join-Path $base 'caneta.ico')).Length -gt 0) 'desenhou o ícone'
    foreach ($nome in 'Caneta de tela.lnk', 'Startup\Caneta de tela.lnk') {
        $lnk = Ler-Atalho $nome
        Conferir ((Mesmo-Python $lnk.TargetPath) -and $lnk.Arguments -eq "`"$programa\caneta.py`"") "o atalho $nome abre a Caneta"
    }
    $editor = Ler-Atalho 'Mostra Aí (Caneta de tela).lnk'
    Conferir ((Mesmo-Python $editor.TargetPath) -and $editor.Arguments -eq ('-B -E -s "{0}\mostra-ai\mostra_ai.py"' -f $programa)) 'atalho independente do editor'
    Conferir ((Existe "$programa\mostra-ai\mostra_ai.py") -and (Existe "$base\mostra.ico")) 'editor e ícone instalados'
    Conferir (-not (Existe "$base\whisper-small")) 'sem download de modelo na instalação silenciosa'
    $config = Join-Path $base 'config.json'
    $preferencias = Get-Content -LiteralPath $config -Raw -Encoding UTF8 | ConvertFrom-Json
    Conferir ($preferencias.iniciar_com_windows) 'gravou a escolha de abrir com o Windows'

    Write-Host '3. A Caneta instalada abre'
    & (Join-Path $base 'runtime\Scripts\python.exe') (Join-Path $PSScriptRoot 'abrir.py') $pythonw (Join-Path $programa 'caneta.py')
    Conferir ($LASTEXITCODE -eq 0) 'mostrou a barra, sem erro no registro'

    & (Join-Path $base 'runtime\Scripts\python.exe') (Join-Path $PSScriptRoot 'teste_botao.py') --fonte $programa
    Conferir ($LASTEXITCODE -eq 0) 'o botão da Caneta instalada abre o editor sem começar a gravar'
    $exemplo = Join-Path $base 'mostra-ai\Projetos\Exemplo'
    $null = New-Item -ItemType Directory -Force -Path $exemplo
    $indice = Join-Path $exemplo 'tutorial.mostra'
    [IO.File]::WriteAllText($indice, 'projeto de teste')

    Write-Host '4. Atualização com a Caneta aberta'
    $texto = (Get-Content -LiteralPath $config -Raw -Encoding UTF8) -replace '"espessura": \d+', '"espessura": 9'
    [IO.File]::WriteAllText($config, $texto)
    [IO.File]::WriteAllText((Join-Path $base 'palavras.txt'), "Kiwi`n")
    [IO.File]::WriteAllText((Join-Path $programa 'resto-antigo.txt'), 'versão anterior')
    $nossa = Abrir-Fingida $pythonw (Join-Path $programa 'caneta.py')
    $alheia = Abrir-Fingida $pythonw (Join-Path $perfil 'outra pasta\caneta.py')
    & $powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $raiz 'scripts\instalar.ps1') -SemPerguntas -AbrirComWindows nao -NaoAbrir
    Conferir ($LASTEXITCODE -eq 0) 'terminou sem erro'
    Conferir ($nossa.HasExited) 'fechou a Caneta aberta'
    Conferir (-not $alheia.HasExited) 'não encostou em outro programa em Python'
    $preferencias = Get-Content -LiteralPath $config -Raw -Encoding UTF8 | ConvertFrom-Json
    Conferir ($preferencias.espessura -eq 9 -and -not $preferencias.iniciar_com_windows) 'preservou as preferências e mudou só a escolha pedida'
    Conferir (-not (Existe (Join-Path $programa 'resto-antigo.txt'))) 'trocou o programa inteiro'
    Conferir (-not (Existe "$menu\Startup\Caneta de tela.lnk")) 'parou de abrir com o Windows'
    Stop-Process -Id $alheia.Id -Force
    $alheia.WaitForExit()

    Write-Host '5. Remoção pelo atalho do Menu Iniciar, guardando as preferências'
    $outro = Ler-Atalho 'Startup\Caneta de tela.lnk'  # mesmo nome, mas de outro programa
    $outro.TargetPath = "$env:SystemRoot\System32\notepad.exe"
    $outro.Save()
    $lnk = Ler-Atalho 'Desinstalar a Caneta de tela.lnk'
    Conferir ($lnk.TargetPath -eq $powershell -and $lnk.Arguments -like '*-Pausar') 'o atalho chama o desinstalador'
    $argumentos = $lnk.Arguments -replace '-Pausar', '-SemPerguntas -Preferencias guardar'
    $saida = Start-Process -FilePath $lnk.TargetPath -ArgumentList $argumentos -WorkingDirectory $lnk.WorkingDirectory -NoNewWindow -Wait -PassThru
    Conferir ($saida.ExitCode -eq 0) 'terminou sem erro'
    Conferir (-not (Existe $programa) -and -not (Existe (Join-Path $base 'runtime'))) 'apagou o programa e o ambiente'
    Conferir (-not (Existe "$menu\Mostra Aí (Caneta de tela).lnk")) 'removeu o atalho do editor'
    Conferir ((Existe $config) -and (Existe (Join-Path $base 'palavras.txt'))) 'guardou as preferências'
    Conferir (-not (Existe "$menu\Caneta de tela.lnk") -and -not (Existe "$menu\Desinstalar a Caneta de tela.lnk")) 'tirou os atalhos do Menu Iniciar'
    Conferir (Existe "$menu\Startup\Caneta de tela.lnk") 'não apagou um atalho de outro programa'

    Write-Host '6. Remoção das preferências, pelo Desinstalar.cmd'
    $null | & (Join-Path $raiz 'Desinstalar.cmd') -SemPerguntas -Preferencias apagar
    Conferir ($LASTEXITCODE -eq 0 -and -not (Existe $config)) 'apagou as preferências'
    Conferir ((Existe $indice) -and [IO.File]::ReadAllText($indice) -eq 'projeto de teste') 'preservou o projeto na atualização e na desinstalação'
    $null | & (Join-Path $raiz 'Desinstalar.cmd') -SemPerguntas
    Conferir ($LASTEXITCODE -eq 0) 'rodar de novo sem nada instalado não dá erro'

    Write-Host 'Instalador aprovado' -ForegroundColor Green
} finally {
    foreach ($processo in $processos) {
        if (-not $processo.HasExited) { Stop-Process -Id $processo.Id -Force -ErrorAction SilentlyContinue }
    }
    foreach ($nome in $guardado.Keys) { Set-Item -Path "Env:$nome" -Value $guardado[$nome] }
    if (Test-Path -LiteralPath $perfil) { Remove-Item -LiteralPath $perfil -Recurse -Force }
}
