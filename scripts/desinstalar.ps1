<#
Remove a Caneta de tela do seu usuário do Windows.

Pelo Menu Iniciar: "Desinstalar a Caneta de tela". Pela pasta baixada: dois cliques no Desinstalar.cmd.
Pergunta antes de apagar as preferências. Nunca apaga as imagens que você salvou, nem o Python.
#>
[CmdletBinding()]
param(
    [ValidateSet('perguntar', 'guardar', 'apagar')]
    [string]$Preferencias = 'perguntar',
    [switch]$SemPerguntas,
    [switch]$Pausar
)

$ErrorActionPreference = 'Stop'
$Base = Join-Path $env:USERPROFILE '.caneta-de-tela'
$Programa = Join-Path $Base 'programa'
$Ambiente = Join-Path $Base 'runtime'
$MenuIniciar = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'
$Atalhos = 'Caneta de tela.lnk', 'Mostra Aí (Caneta de tela).lnk', 'Desinstalar a Caneta de tela.lnk', 'Startup\Caneta de tela.lnk'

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

function Fechar-Caneta {
    $editor = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.IndexOf("$Programa\mostra-ai\", [StringComparison]::OrdinalIgnoreCase) -ge 0
    }
    if ($editor) { throw 'Salve o tutorial e feche o Mostra Aí antes de desinstalar.' }
    # Só os processos desta instalação: o caminho da pasta do programa aparece na linha de comando deles
    $abertos = @(Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.IndexOf("$Programa\", [StringComparison]::OrdinalIgnoreCase) -ge 0
    } | ForEach-Object { $_.ProcessId })
    if (-not $abertos) { return }
    Stop-Process -Id $abertos -Force -ErrorAction SilentlyContinue
    Wait-Process -Id $abertos -Timeout 10 -ErrorAction SilentlyContinue
}

function Remover-Atalhos {
    $shell = New-Object -ComObject WScript.Shell
    foreach ($nome in $Atalhos) {
        $atalho = Join-Path $MenuIniciar $nome
        if (-not (Test-Path -LiteralPath $atalho)) { continue }
        $lnk = $shell.CreateShortcut($atalho)
        # Um atalho com o mesmo nome que abre outra pasta não é desta instalação
        if ($lnk.Arguments.IndexOf("$Programa\", [StringComparison]::OrdinalIgnoreCase) -ge 0) {
            Remove-Item -LiteralPath $atalho
        }
    }
}

function Apagar-Pasta([string]$pasta) {
    foreach ($tentativa in 1..6) {
        if (-not (Test-Path -LiteralPath $pasta)) { return }
        try {
            Remove-Item -LiteralPath $pasta -Recurse -Force
            return
        } catch {
            Start-Sleep -Milliseconds 700  # o Windows pode levar um instante para soltar os arquivos
        }
    }
    throw "Não consegui apagar $pasta. Feche o que estiver usando essa pasta e tente de novo."
}

function Remover-Caneta {
    $instalada = (Test-Path -LiteralPath $Programa) -or (Test-Path -LiteralPath $Ambiente)
    $guardadas = @(Get-ChildItem -LiteralPath $Base -File -ErrorAction SilentlyContinue |
                   Where-Object { $_.Name -eq 'palavras.txt' -or $_.Name -like 'config*.json' })
    if (-not $instalada -and -not $guardadas) {
        Write-Host 'A Caneta de tela não está instalada neste usuário.'
        return
    }
    if ($instalada) {
        if (-not $SemPerguntas) {
            Write-Host 'Isto remove a Caneta de tela deste usuário. Se ela estiver aberta, será fechada.'
            if (-not (Perguntar 'Remover a Caneta agora?' $false)) {
                Write-Host 'Nada foi mudado.'
                return
            }
        }
        Fechar-Caneta
        Remover-Atalhos
        Apagar-Pasta $Programa
        Apagar-Pasta $Ambiente
        Apagar-Pasta (Join-Path $Base 'whisper-small')
        Write-Host 'Os projetos, as gravações e as exportações do Mostra Aí foram preservados.'
        foreach ($nome in 'caneta.ico', 'mostra.ico', 'caneta.log', 'caneta.log.1', 'config.tmp') {
            $arquivo = Join-Path $Base $nome
            if (Test-Path -LiteralPath $arquivo) { Remove-Item -LiteralPath $arquivo -Force }
        }
        Write-Host ''
        Write-Host 'A Caneta de tela foi removida.' -ForegroundColor Green
    }
    if ($guardadas) {
        $apagar = $Preferencias -eq 'apagar'
        if ($Preferencias -eq 'perguntar') {
            Write-Host ''
            Write-Host 'Suas preferências (atalhos, cores e palavras aprendidas) servem para uma próxima instalação.'
            $apagar = Perguntar 'Apagar também as preferências?' $false
        }
        if ($apagar) {
            $guardadas | Remove-Item -Force
            Write-Host 'Preferências apagadas.'
        } else {
            Write-Host "Preferências guardadas em $Base"
        }
    }
    if ((Test-Path -LiteralPath $Base) -and -not (Get-ChildItem -LiteralPath $Base -Force)) {
        Remove-Item -LiteralPath $Base
    }
    Write-Host 'As imagens salvas em Imagens\Caneta continuam lá. O Python também ficou: outros programas podem usá-lo.'
}

$codigo = 0
try {
    Set-Location -LiteralPath $env:USERPROFILE  # a janela não pode segurar a pasta que vai ser apagada
    Remover-Caneta
} catch {
    Write-Host ''
    Write-Host $_.Exception.Message -ForegroundColor Yellow
    $codigo = 1
}
if ($Pausar) {
    Write-Host ''
    $null = Read-Host 'Aperte Enter para fechar'
}
exit $codigo
