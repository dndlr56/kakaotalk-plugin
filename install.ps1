param(
    [switch]$PluginOnly,
    [switch]$SkillsOnly,
    [switch]$SkipProbe,
    [switch]$NoInstallUv
)

$ErrorActionPreference = 'Stop'

if ($PluginOnly -and $SkillsOnly) {
    throw 'Cannot specify both -PluginOnly and -SkillsOnly.'
}

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$ConfigRoot = Join-Path $env:USERPROFILE '.gemini\config'

function Find-UvExe {
    $cmd = Get-Command uv -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $candidates = @(
        (Join-Path $env:USERPROFILE '.local\bin\uv.exe'),
        (Join-Path $env:USERPROFILE '.cargo\bin\uv.exe')
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { return $c }
    }
    return $null
}

function Find-Python312 {
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        try {
            & $pyLauncher.Source -3.12 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                return @{ Exe = $pyLauncher.Source; PrefixArgs = @('-3.12') }
            }
        } catch {}
    }

    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCmd) {
        try {
            & $pythonCmd.Source -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                return @{ Exe = $pythonCmd.Source; PrefixArgs = @() }
            }
        } catch {}
    }
    return $null
}

function Test-VenvPython {
    param([string]$VenvPythonPath)
    if (-not (Test-Path $VenvPythonPath)) { return $false }
    try {
        & $VenvPythonPath -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

$installedPlugin = $false
$installedSkills = @()

if (-not $SkillsOnly) {
    $SourcePlugin = Join-Path $RepoRoot 'plugins\kakaotalk'
    if (-not (Test-Path $SourcePlugin)) {
        throw "Plugin source folder not found: $SourcePlugin"
    }

    $PluginsDir = Join-Path $ConfigRoot 'plugins'
    $TargetPlugin = Join-Path $PluginsDir 'kakaotalk'
    New-Item -ItemType Directory -Force -Path $TargetPlugin | Out-Null

    Write-Host '[1/3] 카카오톡 플러그인 파일 복사 중...'
    foreach ($fileName in @('plugin.json', 'mcp_config.json', 'pyproject.toml', 'README.md')) {
        $srcFile = Join-Path $SourcePlugin $fileName
        if (Test-Path $srcFile) {
            Copy-Item -Path $srcFile -Destination (Join-Path $TargetPlugin $fileName) -Force
        }
    }
    foreach ($dirName in @('skills', 'src', 'tests')) {
        $srcDir = Join-Path $SourcePlugin $dirName
        $dstDir = Join-Path $TargetPlugin $dirName
        if (Test-Path $dstDir) {
            Remove-Item -Path $dstDir -Recurse -Force
        }
        if (Test-Path $srcDir) {
            Copy-Item -Path $srcDir -Destination $dstDir -Recurse -Force
        }
    }

    Write-Host '[2/3] Python 3.12 가상환경(.venv) 및 패키지 설정 중...'
    $VenvDir = Join-Path $TargetPlugin '.venv'
    $VenvPython = Join-Path $VenvDir 'Scripts\python.exe'
    if ((Test-Path $VenvDir) -and -not (Test-VenvPython -VenvPythonPath $VenvPython)) {
        Write-Host '기존 .venv가 손상되었거나 버전이 맞지 않아 새로 생성합니다...'
        Remove-Item -Path $VenvDir -Recurse -Force
    }

    $uvExe = Find-UvExe
    if ($uvExe) {
        if (-not (Test-Path $VenvPython)) {
            & $uvExe venv --python 3.12 $VenvDir
            if ($LASTEXITCODE -ne 0) { throw 'uv venv 생성에 실패했습니다.' }
        }
        & $uvExe pip install --python $VenvPython -e $TargetPlugin
        if ($LASTEXITCODE -ne 0) { throw 'uv pip install에 실패했습니다.' }
    } else {
        $pyInfo = Find-Python312
        if ($pyInfo) {
            if (-not (Test-Path $VenvPython)) {
                $venvArgs = @($pyInfo.PrefixArgs) + @('-m', 'venv', $VenvDir)
                & $pyInfo.Exe @venvArgs
                if ($LASTEXITCODE -ne 0) { throw 'python venv 생성에 실패했습니다.' }
            }
            & $VenvPython -m pip install --upgrade pip
            & $VenvPython -m pip install -e $TargetPlugin
            if ($LASTEXITCODE -ne 0) { throw 'pip install에 실패했습니다.' }
        } else {
            if ($NoInstallUv) {
                throw 'Python 3.12+ 또는 uv가 설치되어 있지 않습니다. (-NoInstallUv 옵션으로 자동 설치가 건너뛰어졌습니다.)'
            }
            Write-Host 'Python 3.12+ 또는 uv가 없어 uv를 자동으로 설치합니다...'
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            Invoke-Expression (Invoke-RestMethod -Uri 'https://astral.sh/uv/install.ps1')
            $localBin = Join-Path $env:USERPROFILE '.local\bin'
            if (Test-Path $localBin) {
                $env:Path = "$localBin;$env:Path"
            }
            $uvExe = Find-UvExe
            if (-not $uvExe) {
                throw 'uv 자동 설치 후 실행 파일을 찾지 못했습니다. 새 터미널에서 다시 시도해 주세요.'
            }
            & $uvExe venv --python 3.12 $VenvDir
            if ($LASTEXITCODE -ne 0) { throw 'uv venv 생성에 실패했습니다.' }
            & $uvExe pip install --python $VenvPython -e $TargetPlugin
            if ($LASTEXITCODE -ne 0) { throw 'uv pip install에 실패했습니다.' }
        }
    }

    $McpConfigPath = Join-Path $TargetPlugin 'mcp_config.json'
    $PythonCommand = $VenvPython -replace '\\', '/'
    $McpConfigObj = [ordered]@{
        mcpServers = [ordered]@{
            kakaotalk = [ordered]@{
                command = $PythonCommand
                args    = @('-m', 'kakaotalk_mcp.adapters.inbound.mcp_server')
            }
        }
    }
    $McpJson = $McpConfigObj | ConvertTo-Json -Depth 4
    [System.IO.File]::WriteAllText($McpConfigPath, $McpJson + "`r`n", (New-Object System.Text.UTF8Encoding($false)))

    if (-not $SkipProbe) {
        Write-Host '[3/3] 카카오톡 연동 상태 점검 (probe)...'
        try {
            & $VenvPython -m kakaotalk_mcp.adapters.inbound.cli probe
            if ($LASTEXITCODE -ne 0) {
                Write-Warning 'probe 점검에서 경고가 발생했습니다. 카카오톡 PC 앱이 실행/로그인 상태인지 확인해 주세요.'
            }
        } catch {
            Write-Warning "probe 실행 중 안내: $($_.Exception.Message) (카카오톡 PC 앱을 켠 뒤 다시 확인해 보세요.)"
        }
    }

    $installedPlugin = $true
}

if (-not $PluginOnly) {
    $SourceSkills = Join-Path $RepoRoot 'skills'
    $TargetSkillsRoot = Join-Path $ConfigRoot 'skills'
    New-Item -ItemType Directory -Force -Path $TargetSkillsRoot | Out-Null

    if (Test-Path $SourceSkills) {
        Write-Host '커스텀 스킬 복사 중...'
        Get-ChildItem -Path $SourceSkills -Directory | ForEach-Object {
            $destSkill = Join-Path $TargetSkillsRoot $_.Name
            if (Test-Path $destSkill) {
                Remove-Item -Path $destSkill -Recurse -Force
            }
            Copy-Item -Path $_.FullName -Destination $destSkill -Recurse -Force
            $installedSkills += $_.Name
        }
    }
}

Write-Host ''
Write-Host '========================================' -ForegroundColor Green
Write-Host ' 설치가 완료되었습니다!' -ForegroundColor Green
Write-Host '========================================' -ForegroundColor Green
if ($installedPlugin) {
    Write-Host "- 카카오톡 플러그인 경로: $(Join-Path $ConfigRoot 'plugins\kakaotalk')"
}
if ($installedSkills.Count -gt 0) {
    Write-Host "- 설치된 커스텀 스킬 ($($installedSkills.Count)개): $($installedSkills -join ', ')"
}
Write-Host ''
Write-Host '다음 단계:'
Write-Host '1. Antigravity를 재시작하거나 Customizations > Plugins에서 "KakaoTalk Assistant"가 활성화되어 있는지 확인하세요.'
Write-Host '2. Windows PC 카카오톡에 로그인한 상태에서 Antigravity에 "열려 있는 카톡방 목록 확인해줘"라고 말해보세요.'
