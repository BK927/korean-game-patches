param(
    [string]$GamePath = "",
    [switch]$Force,
    [switch]$KeepLanguageSetting
)

$ErrorActionPreference = "Stop"
$PackageRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$PayloadRoot = Join-Path $PackageRoot "Korean"
$Manifest = Get-Content -LiteralPath (Join-Path $PackageRoot "patch-manifest.json") -Raw -Encoding UTF8 | ConvertFrom-Json
$StringsRelative = "Shadows of Doubt_Data\StreamingAssets\Strings"
$MarkerName = ".korean-patch.json"
$PrefsKey = "HKCU:\Software\ColePowered Games\Shadows of Doubt"
$LanguageValue = "language_h1730749655"

function Get-Sha256([string]$Path) {
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToUpperInvariant()
}

function Add-Candidate([System.Collections.Generic.List[string]]$Candidates, [string]$Path) {
    if (-not [string]::IsNullOrWhiteSpace($Path) -and -not $Candidates.Contains($Path)) {
        $Candidates.Add($Path)
    }
}

function Test-GameRoot([string]$Path) {
    return (Test-Path -LiteralPath (Join-Path $Path "Shadows of Doubt.exe")) -and
           (Test-Path -LiteralPath (Join-Path $Path "$StringsRelative\English"))
}

function Find-GameRoot([string]$RequestedPath) {
    $candidates = [System.Collections.Generic.List[string]]::new()
    Add-Candidate $candidates ($RequestedPath.Trim('"'))
    Add-Candidate $candidates (Split-Path -Parent $PackageRoot)
    if (${env:ProgramFiles(x86)}) { Add-Candidate $candidates (Join-Path ${env:ProgramFiles(x86)} "Steam\steamapps\common\Shadows of Doubt") }
    if ($env:ProgramFiles) { Add-Candidate $candidates (Join-Path $env:ProgramFiles "Steam\steamapps\common\Shadows of Doubt") }
    try {
        $steamRoot = (Get-ItemProperty -LiteralPath "HKCU:\Software\Valve\Steam" -ErrorAction Stop).SteamPath
        if ($steamRoot) {
            Add-Candidate $candidates (Join-Path $steamRoot "steamapps\common\Shadows of Doubt")
            $libraryFile = Join-Path $steamRoot "steamapps\libraryfolders.vdf"
            if (Test-Path -LiteralPath $libraryFile) {
                $content = Get-Content -Raw -LiteralPath $libraryFile
                foreach ($match in [regex]::Matches($content, '"path"\s+"([^"]+)"')) {
                    $library = $match.Groups[1].Value.Replace('\\', '\')
                    Add-Candidate $candidates (Join-Path $library "steamapps\common\Shadows of Doubt")
                }
            }
        }
    } catch {}
    foreach ($candidate in $candidates) {
        if (Test-GameRoot $candidate) { return (Resolve-Path -LiteralPath $candidate).Path }
    }
    $entered = (Read-Host "Shadows of Doubt 게임 폴더 경로를 입력하세요").Trim('"')
    if ($entered -and (Test-GameRoot $entered)) { return (Resolve-Path -LiteralPath $entered).Path }
    throw "게임 폴더를 찾지 못했습니다. 'Shadows of Doubt.exe'가 있는 폴더를 지정하세요."
}

try {
    Write-Host "Shadows of Doubt 한국어 패치 v$($Manifest.patchVersion)"
    if (-not (Test-Path -LiteralPath $PayloadRoot)) { throw "패치 데이터 폴더(Korean)가 없습니다. 압축을 완전히 풀었는지 확인하세요." }

    # 1. 패치 데이터 무결성 확인
    foreach ($file in $Manifest.files) {
        $path = Join-Path $PayloadRoot $file.name
        if (-not (Test-Path -LiteralPath $path)) { throw "패치 파일이 없습니다: $($file.name)" }
        if ((Get-Sha256 $path) -ne $file.sha256) { throw "패치 파일이 손상되었습니다: $($file.name)" }
    }

    $root = Find-GameRoot $GamePath
    Write-Host "게임 폴더: $root"
    if (Get-Process -Name "Shadows of Doubt" -ErrorAction SilentlyContinue) { throw "게임을 먼저 종료하세요." }
    $stringsRoot = Join-Path $root $StringsRelative

    # 2. 지원 버전 확인 (영어 원문 해시)
    $mismatch = @()
    foreach ($source in $Manifest.supportedSource) {
        $path = Join-Path $stringsRoot $source.path
        $observed = if (Test-Path -LiteralPath $path) { Get-Sha256 $path } else { "(없음)" }
        if ($observed -ne $source.sha256) { $mismatch += $source.path }
    }
    if ($mismatch.Count -gt 0) {
        Write-Warning "지원 빌드($($Manifest.supportedGameBuild))와 영어 원문이 다릅니다: $($mismatch -join ', ')"
        Write-Warning "게임이 업데이트되었다면 새로 추가된 문구는 영어로 표시될 수 있습니다. 원본 파일은 수정하지 않습니다."
        if (-not $Force) {
            $answer = Read-Host "그래도 설치하시겠습니까? (Y/N)"
            if ($answer -notmatch '^[Yy]') { throw "설치를 취소했습니다." }
        }
    }

    # 3. 기존 Korean 폴더 처리
    #    게임은 Strings 아래의 모든 폴더를 언어로 인식하므로, 백업과 임시 폴더는 반드시 Strings 밖에 둡니다.
    $workRoot = Join-Path $root ".korean-patch-backup\shadows-of-doubt"
    New-Item -ItemType Directory -Force -Path $workRoot | Out-Null
    $target = Join-Path $stringsRoot "Korean"
    if (Test-Path -LiteralPath $target) {
        if (Test-Path -LiteralPath (Join-Path $target $MarkerName)) {
            Remove-Item -LiteralPath $target -Recurse -Force
        } else {
            $backup = Join-Path $workRoot ("Korean-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
            Move-Item -LiteralPath $target -Destination $backup
            Write-Host "이 패치가 설치하지 않은 기존 Korean 폴더를 보관했습니다: $backup"
        }
    }

    # 4. 임시 폴더에 복사 후 검증하고 교체
    $temporary = Join-Path $workRoot "staging"
    if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Recurse -Force }
    New-Item -ItemType Directory -Path $temporary | Out-Null
    foreach ($file in $Manifest.files) {
        Copy-Item -LiteralPath (Join-Path $PayloadRoot $file.name) -Destination (Join-Path $temporary $file.name)
        if ((Get-Sha256 (Join-Path $temporary $file.name)) -ne $file.sha256) { throw "복사 검증 실패: $($file.name)" }
    }
    $marker = [ordered]@{
        patch = "BK927/korean-game-patches shadows-of-doubt"
        patchVersion = $Manifest.patchVersion
        installedAt = (Get-Date).ToUniversalTime().ToString("o")
    }
    $marker | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $temporary $MarkerName) -Encoding UTF8
    Move-Item -LiteralPath $temporary -Destination $target

    # 5. 게임 언어를 한국어로 지정
    if (-not $KeepLanguageSetting) {
        if (-not (Test-Path -LiteralPath $PrefsKey)) { New-Item -Path $PrefsKey -Force | Out-Null }
        $bytes = [System.Text.Encoding]::ASCII.GetBytes("Korean") + [byte]0
        Set-ItemProperty -LiteralPath $PrefsKey -Name $LanguageValue -Value ([byte[]]$bytes) -Type Binary
        Write-Host "게임 언어를 한국어로 설정했습니다."
    }

    Write-Host ""
    Write-Host "설치를 완료했습니다: $target"
    Write-Host "게임 안에서는 설정 > 인터페이스 > 언어에서 '한국어'를 선택할 수 있습니다."
    exit 0
} catch {
    Write-Host ""
    Write-Host "설치 실패: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
