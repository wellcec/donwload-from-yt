# Cria um atalho "Baixar do YouTube" que abre a interface sem janela de terminal.
# Uso:  .\criar_atalho.ps1                 (atalho na pasta do projeto)
#       .\criar_atalho.ps1 -AreaDeTrabalho  (também na Área de Trabalho)
param([switch]$AreaDeTrabalho)

$projeto = $PSScriptRoot
# O atalho abre o iniciar.ps1 (que confere o Python antes) com o PowerShell
# do Windows, que sempre existe; assim ele funciona mesmo se o Python faltar.
$powershell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"

$destinos = @(Join-Path $projeto "Baixar do YouTube.lnk")
if ($AreaDeTrabalho) {
    $destinos += Join-Path ([Environment]::GetFolderPath("Desktop")) "Baixar do YouTube.lnk"
}

$shell = New-Object -ComObject WScript.Shell
foreach ($destino in $destinos) {
    $atalho = $shell.CreateShortcut($destino)
    $atalho.TargetPath = $powershell
    $atalho.Arguments = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + (Join-Path $projeto "iniciar.ps1") + '"'
    $atalho.WorkingDirectory = $projeto
    $atalho.WindowStyle = 7  # minimizado, para não piscar a janela do PowerShell
    $atalho.IconLocation = "$env:SystemRoot\System32\shell32.dll,115"
    $atalho.Description = "Baixar vídeos e áudios do YouTube"
    $atalho.Save()
    Write-Host "Atalho criado: $destino"
}
