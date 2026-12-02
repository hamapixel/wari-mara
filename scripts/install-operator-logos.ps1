param(
    [ValidateSet('all','orange','moov','wave')]
    [string]$Operator = 'all'
)
$ErrorActionPreference = 'Stop'
$target = Join-Path $PSScriptRoot '..\frontend\public\operators'
New-Item -ItemType Directory -Path $target -Force | Out-Null
$logos = [ordered]@{
    orange = @{
        File = 'orange-money.png'
        Sources = @(
            'https://play-lh.googleusercontent.com/OmYzzXUMetKABnxIBd22aZhSLtBlwUFKIWJhA_uLtiPmL8a-gPoemMT_B-s2uhMvWih6cwLGRiZbxmKnMqWnXg=w240-h480',
            'https://www.orangemali.com/particuliers/resources/img/logo-orange-money2_3.png'
        )
    }
    moov = @{
        File = 'moov-money.png'
        Sources = @('https://play-lh.googleusercontent.com/rrtXo5je30mHdNDiosjZx-9UXEdpIUIEX1qj2ZcuvXvbKFsF5UJ0fWqvdej2LQtboTZdw_nzYzomYQhSebjQ=w240-h480')
    }
    wave = @{
        File = 'wave.png'
        Sources = @('https://play-lh.googleusercontent.com/Ww3DM3gzdtQM-NW_fvF_T3Qx9b3ibO_xS6me6N1zr3kV3nwqtkLNiTZ9mPuNU76mFYIxapl2jF5sJRaTQy_GbQ=w240-h480')
    }
}
Add-Type -AssemblyName System.Drawing
$failures = @()
foreach ($entry in $logos.GetEnumerator()) {
    if ($Operator -ne 'all' -and $Operator -ne $entry.Key) { continue }
    $file = Join-Path $target $entry.Value.File
    $temp = $file + '.download'
    $png = $file + '.converted.download'
    $installed = $false
    foreach ($source in $entry.Value.Sources) {
        try {
            Invoke-WebRequest -UseBasicParsing -Uri $source -Headers @{ Accept = 'image/png,image/jpeg;q=0.9' } -OutFile $temp -TimeoutSec 30
            $bytes = [IO.File]::ReadAllBytes($temp)
            if ($bytes.Length -lt 24 -or $bytes.Length -gt 2000000) { throw 'Taille de fichier invalide.' }
            $image = $null
            try {
                $image = [System.Drawing.Image]::FromFile($temp)
                if ($image.Width -lt 16 -or $image.Height -lt 16 -or $image.Width -gt 2048 -or $image.Height -gt 2048) { throw 'Dimensions invalides.' }
                $image.Save($png, [System.Drawing.Imaging.ImageFormat]::Png)
            } finally {
                if ($null -ne $image) { $image.Dispose() }
            }
            Move-Item -LiteralPath $png -Destination $file -Force
            Write-Host "OK : $($entry.Value.File)" -ForegroundColor Green
            $installed = $true
            break
        } catch {
            Write-Warning "$($entry.Value.File) : $($_.Exception.Message)"
        } finally {
            Remove-Item -LiteralPath $temp,$png -ErrorAction SilentlyContinue
        }
    }
    if (-not $installed) {
        $failures += $entry.Value.File
        Write-Warning "Installation impossible : $($entry.Value.File). Le fichier existant, s'il existe, est conserve."
    }
}
if ($failures.Count -gt 0) {
    Write-Warning 'Placez les PNG officiels autorises manuellement dans frontend/public/operators.'
    exit 1
}
Write-Host 'Verifiez les images et les droits d utilisation avant diffusion.'
