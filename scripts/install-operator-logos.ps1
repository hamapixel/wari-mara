$ErrorActionPreference = 'Stop'
$target = Join-Path $PSScriptRoot '..\frontend\public\operators'
New-Item -ItemType Directory -Path $target -Force | Out-Null
$logos = [ordered]@{
    'orange-money.png' = 'https://www.orangemali.com/particuliers/resources/img/logo-orange-money2_3.png'
    'moov-money.png' = 'https://play-lh.googleusercontent.com/rrtXo5je30mHdNDiosjZx-9UXEdpIUIEX1qj2ZcuvXvbKFsF5UJ0fWqvdej2LQtboTZdw_nzYzomYQhSebjQ=w240-h480'
    'wave.png' = 'https://play-lh.googleusercontent.com/Ww3DM3gzdtQM-NW_fvF_T3Qx9b3ibO_xS6me6N1zr3kV3nwqtkLNiTZ9mPuNU76mFYIxapl2jF5sJRaTQy_GbQ=w240-h480'
}
foreach ($entry in $logos.GetEnumerator()) {
    $file = Join-Path $target $entry.Key
    $temp = $file + '.download'
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $entry.Value -Headers @{ Accept = 'image/png' } -OutFile $temp -TimeoutSec 30
        $bytes = [IO.File]::ReadAllBytes($temp)
        if ($bytes.Length -lt 24 -or $bytes.Length -gt 2000000 -or [BitConverter]::ToString($bytes,0,8) -ne '89-50-4E-47-0D-0A-1A-0A') {
            throw 'Fichier PNG non valide. Utilisez un visuel PNG officiel fourni par votre operateur.'
        }
        Move-Item -Path $temp -Destination $file -Force
        Write-Host "OK : $($entry.Key)" -ForegroundColor Green
    } catch {
        Write-Warning "$($entry.Key) : $($_.Exception.Message)"
        Remove-Item $temp -ErrorAction SilentlyContinue
    }
}
Write-Host 'Verifiez les images et les droits d utilisation avant diffusion. Les initiales restent disponibles si une image manque.'
