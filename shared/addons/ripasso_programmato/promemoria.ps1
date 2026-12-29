# Avviso dei ripassi con Anki chiuso (vedi windows.py). Legge user_files\avvisi.json, scritto da Anki.
param([switch]$Prova)
$ErrorActionPreference = 'Stop'
$dati = Join-Path $PSScriptRoot 'user_files'
$ultimo = Join-Path $dati 'ultimo.txt'
if ($Prova) {
    $avviso = [pscustomobject]@{ quando = 0; titolo = 'Notifiche attive'; testo = 'Gli avvisi dei ripassi arriveranno qui.' }
} else {
    # estensione spenta da Strumenti > Componenti aggiuntivi
    $meta = Join-Path $PSScriptRoot 'meta.json'
    if ((Test-Path $meta) -and (Get-Content $meta -Raw -Encoding UTF8 | ConvertFrom-Json).disabled) { exit }
    $elenco = Join-Path $dati 'avvisi.json'
    if (-not (Test-Path $elenco)) { exit }
    $adesso = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    $visto = 0
    if (Test-Path $ultimo) { $visto = [long](Get-Content $ultimo -Raw) }
    $avviso = (Get-Content $elenco -Raw -Encoding UTF8 | ConvertFrom-Json).avvisi |
        Where-Object { $_.quando -le $adesso + 60 -and $_.quando -gt $adesso - 72000 -and $_.quando -gt $visto } |
        Select-Object -Last 1
    if (-not $avviso) { exit }
}
$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$null = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime]
$t = [Security.SecurityElement]::Escape($avviso.titolo)
$c = [Security.SecurityElement]::Escape($avviso.testo)
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml("<toast><visual><binding template=`"ToastGeneric`"><text>$t</text><text>$c</text><text placement=`"attribution`">Anki - Ripasso programmato</text></binding></visual></toast>")
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AF5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show((New-Object Windows.UI.Notifications.ToastNotification $xml))
if (-not $Prova) { Set-Content $ultimo $avviso.quando }
