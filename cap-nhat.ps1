# Cập nhật Công cụ Quản trị SEO từ GitHub mà KHÔNG ghi đè dữ liệu người dùng.
# Hoạt động cho CẢ người dùng tải bằng `git clone` lẫn người dùng tải file ZIP từ GitHub.
param(
    [string]$RepoUrl = "https://github.com/hoangviet-skrrrtev-2301/seo-audit-tool",
    [string]$Branch = "main",
    [string]$ZipPath = "",
    [switch]$SkipPip
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Root = (Resolve-Path $PSScriptRoot).Path
Set-Location $Root

Write-Host "Thu muc cong cu: $Root" -ForegroundColor Cyan

# Danh sách file / thư mục riêng của người dùng — TUYỆT ĐỐI KHÔNG GHI ĐÈ
$ProtectedNames = @(
    ".env",
    "cau-hinh.yaml",
    "du-lieu",
    "bao-cao",
    ".venv",
    "node_modules",
    ".git",
    ".claude",
    ".gemini"
)

function Test-ProtectedPath([string]$RelPath) {
    $norm = $RelPath.Replace("/", "\").TrimStart("\")
    if (-not $norm) { return $true }
    $top = ($norm -split "\\")[0]
    if ($ProtectedNames -contains $top) { return $true }
    if ($top -like "service-account*.json") { return $true }
    if ($norm -like "*.log") { return $true }
    return $false
}

# 1. Sao lưu nhanh cau-hinh.yaml (nếu có) trước khi cập nhật
$CfgFile = Join-Path $Root "cau-hinh.yaml"
$CfgBackup = $null
if (Test-Path $CfgFile) {
    $bakDir = Join-Path $Root "du-lieu\sao-luu-cai-dat"
    New-Item -ItemType Directory -Force -Path $bakDir | Out-Null
    $ts = Get-Date -Format "yyyyMMdd-HHmmss"
    $CfgBackup = Join-Path $bakDir "cau-hinh-truoc-cap-nhat-$ts.yaml"
    Copy-Item -Force $CfgFile $CfgBackup
    Write-Host "[1/3] Da sao luu cau-hinh.yaml -> $CfgBackup" -ForegroundColor DarkGray
}

$ReqFile = Join-Path $Root "requirements.txt"
$OldReqHash = if (Test-Path $ReqFile) { (Get-FileHash $ReqFile -Algorithm SHA256).Hash } else { "" }

# 2. Thực hiện cập nhật mã nguồn (ưu tiên git pull nếu là repo git và không truyền ZipPath)
$HasGitDir = Test-Path (Join-Path $Root ".git")
$HasGitCmd = [bool](Get-Command git -ErrorAction SilentlyContinue)

if ($HasGitDir -and $HasGitCmd -and (-not $ZipPath)) {
    Write-Host "[2/3] Phat hien kho Git -> dang tai ban moi bang git pull..." -ForegroundColor Yellow
    $cfgTemp = $null
    if (Test-Path $CfgFile) {
        $cfgTemp = Join-Path $env:TEMP ("seo-cfg-keep-" + [guid]::NewGuid().ToString("N") + ".yaml")
        Copy-Item -Force $CfgFile $cfgTemp
        # Nếu cau-hinh.yaml bị git theo dõi và có thay đổi cục bộ, hoàn tác tạm để git pull không bị xung đột
        & git checkout -- "cau-hinh.yaml" 2>$null
    }
    try {
        & git pull --ff-only origin $Branch
        if ($LASTEXITCODE -ne 0) {
            throw "git pull that bai (ma loi $LASTEXITCODE). Neu ban co sua ma nguon cuc bo, hay luu lai roi thu lai."
        }
    } finally {
        if ($cfgTemp -and (Test-Path $cfgTemp)) {
            Copy-Item -Force $cfgTemp $CfgFile
            Remove-Item -Force -ErrorAction SilentlyContinue $cfgTemp
        }
    }
    Write-Host "      Da cap nhat xong bang Git!" -ForegroundColor Green
} else {
    Write-Host "[2/3] Dang tai goi cap nhat moi nhat tu GitHub ($Branch)..." -ForegroundColor Yellow
    $WorkDir = Join-Path $env:TEMP ("seo-audit-update-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null
    try {
        $LocalZip = Join-Path $WorkDir "update.zip"
        if ($ZipPath) {
            Copy-Item -Force $ZipPath $LocalZip
        } else {
            $ZipUrl = "$($RepoUrl.TrimEnd('/'))/archive/refs/heads/$Branch.zip"
            Invoke-WebRequest -Uri $ZipUrl -OutFile $LocalZip -UseBasicParsing -TimeoutSec 90
        }

        $ExtractDir = Join-Path $WorkDir "extracted"
        Expand-Archive -Path $LocalZip -DestinationPath $ExtractDir -Force
        $InnerDirs = Get-ChildItem -Path $ExtractDir -Directory
        $SrcRoot = if ($InnerDirs.Count -eq 1) { $InnerDirs[0].FullName } else { $ExtractDir }

        $Copied = 0
        $Skipped = 0
        $AllFiles = Get-ChildItem -Path $SrcRoot -Recurse -File
        foreach ($f in $AllFiles) {
            $rel = $f.FullName.Substring($SrcRoot.Length).TrimStart("\", "/")
            if (Test-ProtectedPath $rel) {
                $Skipped++
                continue
            }
            $dst = Join-Path $Root $rel
            $dstDir = Split-Path -Parent $dst
            if (-not (Test-Path $dstDir)) {
                New-Item -ItemType Directory -Force -Path $dstDir | Out-Null
            }
            Copy-Item -Force $f.FullName $dst
            $Copied++
        }
        Write-Host "      Da cap nhat $Copied tep ma nguon (giu nguyen $Skipped tep cau hinh/du lieu rieng)." -ForegroundColor Green
    } finally {
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $WorkDir
    }
}

# 3. Cài bổ sung thư viện Python nếu requirements.txt thay đổi
$NewReqHash = if (Test-Path $ReqFile) { (Get-FileHash $ReqFile -Algorithm SHA256).Hash } else { "" }
$PipExe = Join-Path $Root ".venv\Scripts\pip.exe"
if ((-not $SkipPip) -and (Test-Path $PipExe) -and ($NewReqHash -ne $OldReqHash)) {
    Write-Host "[3/3] Phat hien thu vien moi trong requirements.txt -> dang cai bo sung..." -ForegroundColor Yellow
    & $PipExe install -q -r $ReqFile
    if ($LASTEXITCODE -eq 0) {
        Write-Host "      Da cai xong thu vien moi!" -ForegroundColor Green
    } else {
        Write-Host "      Canh bao: pip install tra ma $LASTEXITCODE, ban co the chay lai CAI-DAT.bat neu thieu thu vien." -ForegroundColor Red
    }
} else {
    Write-Host "[3/3] Khong co thu vien moi can cai them." -ForegroundColor DarkGray
}

Write-Host ""
Write-Host "HOAN TAT CAP NHAT! Du lieu (.env, du-lieu, bao-cao, cau-hinh.yaml) duoc giu nguyen 100%." -ForegroundColor Green
Write-Host "Neu cong cu dang mo, hay dong cua so den cu roi mo lai MO-CONG-CU-SEO.bat." -ForegroundColor Cyan
