param(
    [Parameter(Mandatory = $true)]
    [string]$InputHtml,

    [Parameter(Mandatory = $true)]
    [string]$OutputPdf
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $InputHtml)) {
    Write-Error "Input HTML file not found: $InputHtml"
    exit 1
}

$resolvedInput = (Resolve-Path -LiteralPath $InputHtml).Path
$fullOutput = [System.IO.Path]::GetFullPath($OutputPdf)
$outputDir = [System.IO.Path]::GetDirectoryName($fullOutput)

if (-not (Test-Path -LiteralPath $outputDir)) {
    New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
}

# Prefer Edge (pre-installed on Windows), fall back to Chrome
$browserCandidates = @(
    "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "C:\Program Files\Google\Chrome\Application\chrome.exe",
    "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
)

$browserExe = $browserCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $browserExe) {
    Write-Error "No Chromium browser (Edge or Chrome) found. Install Microsoft Edge or Google Chrome."
    exit 4
}

# Stage temp profile & ASCII PDF inside outputDir so sandboxed runs never hit restricted system temp paths
$runId = [System.Guid]::NewGuid().ToString("N").Substring(0, 10)
$tempProfile = Join-Path $outputDir "_pdfmake_prof_$runId"
$tempAsciiPdf = Join-Path $outputDir "_pdfmake_out_$runId.pdf"
$inputUri = [System.Uri]::new($resolvedInput).AbsoluteUri

try {
    New-Item -ItemType Directory -Path $tempProfile -Force | Out-Null

    $argsList = @(
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--user-data-dir=$tempProfile",
        "--print-to-pdf=$tempAsciiPdf",
        $inputUri
    )

    $proc = Start-Process -FilePath $browserExe -ArgumentList $argsList -Wait -PassThru -NoNewWindow

    if ($proc.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $tempAsciiPdf)) {
        Write-Error "Headless PDF render failed (exit code: $($proc.ExitCode), browser: $browserExe)."
        exit 2
    }

    if ((Get-Item -LiteralPath $tempAsciiPdf).Length -eq 0) {
        Write-Error "Generated PDF is empty (0 bytes)."
        exit 2
    }

    Move-Item -LiteralPath $tempAsciiPdf -Destination $fullOutput -Force
    Write-Output $fullOutput
}
finally {
    if (Test-Path -LiteralPath $tempAsciiPdf) {
        Remove-Item -LiteralPath $tempAsciiPdf -Force -ErrorAction SilentlyContinue
    }
    if (Test-Path -LiteralPath $tempProfile) {
        Remove-Item -LiteralPath $tempProfile -Recurse -Force -ErrorAction SilentlyContinue
    }
}
