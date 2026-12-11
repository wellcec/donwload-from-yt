# Lançador do "Baixar do YouTube": confere se o Python está instalado e abre a interface.
# O resto (yt-dlp, FFmpeg, Node/Deno) é conferido pelo próprio programa (verificar.py).
Add-Type -AssemblyName System.Windows.Forms

$projeto = $PSScriptRoot
$titulo = "Baixar do YouTube"
$siteDoPython = "https://www.python.org/downloads/"

function Show-Aviso($mensagem, $abrirSite) {
    if ($abrirSite) {
        $r = [System.Windows.Forms.MessageBox]::Show(
            "$mensagem`n`nAbrir o site do Python agora?", $titulo, "YesNo", "Warning")
        if ($r -eq "Yes") { Start-Process $siteDoPython }
    } else {
        [System.Windows.Forms.MessageBox]::Show($mensagem, $titulo, "OK", "Warning") | Out-Null
    }
    exit 1
}

# Procura o Python no PATH. O python.exe da pasta WindowsApps é só um atalho
# para a Microsoft Store (não é o Python de verdade), então é ignorado.
$candidatos = foreach ($nome in "py", "python") {
    Get-Command $nome -All -CommandType Application -ErrorAction SilentlyContinue |
        Where-Object { $_.Source -notlike "*\WindowsApps\*" } |
        ForEach-Object { $_.Source }
}

$python = $null
$versaoAntiga = $null
foreach ($c in $candidatos) {
    $saida = & $c -c "import sys; print(sys.executable); print(sys.version.split()[0]); print(int(sys.version_info >= (3, 10)))" 2>$null
    if ($LASTEXITCODE -ne 0 -or $saida.Count -lt 3) { continue }
    if ($saida[2] -eq "1") { $python = $saida[0]; break }
    $versaoAntiga = $saida[1]
}

if (-not $python) {
    if ($versaoAntiga) {
        Show-Aviso "O Python instalado é a versão $versaoAntiga, mas o programa precisa do Python 3.10 ou mais novo.`n`nInstale uma versão nova pelo site python.org." $true
    }
    Show-Aviso "O Python não foi encontrado neste computador.`n`nInstale pelo site python.org e, na instalação, marque a opção `"Add python.exe to PATH`". Depois abra o programa de novo." $true
}

& $python -c "import tkinter" 2>$null
if ($LASTEXITCODE -ne 0) {
    Show-Aviso "O Python foi encontrado ($python), mas está sem o Tkinter, que é usado para desenhar a janela.`n`nRode o instalador do Python de novo, escolha `"Modify`" e marque a opção `"tcl/tk and IDLE`"." $true
}

$pythonw = Join-Path (Split-Path $python) "pythonw.exe"
if (-not (Test-Path $pythonw)) { $pythonw = $python }

Start-Process -FilePath $pythonw -ArgumentList "`"$(Join-Path $projeto 'interface.py')`"" -WorkingDirectory $projeto
