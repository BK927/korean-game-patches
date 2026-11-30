param(
    [string]$GamePath = ""
)

$ErrorActionPreference = "Stop"
$PackageRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$StringsRelative = "Shadows of Doubt_Data\StreamingAssets\Strings"
$MarkerName = ".korean-patch.json"
$PrefsKey = "HKCU:\Software\ColePowered Games\Shadows of Doubt"
$LanguageValue = "language_h1730749655"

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
    $root = Find-GameRoot $GamePath
    Write-Host "게임 폴더: $root"
    if (Get-Process -Name "Shadows of Doubt" -ErrorAction SilentlyContinue) { throw "게임을 먼저 종료하세요." }
    $target = Join-Path $root "$StringsRelative\Korean"

    if (Test-Path -LiteralPath $target) {
        if (-not (Test-Path -LiteralPath (Join-Path $target $MarkerName))) {
            throw "이 패치로 설치하지 않은 Korean 폴더입니다. 직접 확인한 뒤 삭제하세요: $target"
        }
        Remove-Item -LiteralPath $target -Recurse -Force
        Write-Host "한국어 언어 폴더를 삭제했습니다."
    } else {
        Write-Host "설치된 한국어 패치가 없습니다."
    }

    # 게임 언어가 한국어로 남아 있으면 영어로 되돌립니다.
    if (Test-Path -LiteralPath $PrefsKey) {
        $key = Get-Item -LiteralPath $PrefsKey
        $value = $key.GetValue($LanguageValue)
        if ($value -is [byte[]] -and ([System.Text.Encoding]::ASCII.GetString($value).TrimEnd([char]0) -eq "Korean")) {
            $bytes = [System.Text.Encoding]::ASCII.GetBytes("English") + [byte]0
            Set-ItemProperty -LiteralPath $PrefsKey -Name $LanguageValue -Value ([byte[]]$bytes) -Type Binary
            Write-Host "게임 언어를 영어로 되돌렸습니다."
        }
    }

    Write-Host "복구를 완료했습니다. 이 패치는 원본 게임 파일을 수정하지 않았습니다."
    exit 0
} catch {
    Write-Host ""
    Write-Host "복구 실패: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
