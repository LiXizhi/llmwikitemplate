<#
.SYNOPSIS
  Re-create the local cloud-drive raw folders inside this git checkout as
  directory junctions, so the repo has the same layout as the synced
  cloud root -- but with its .git OUTSIDE the cloud drive (no more sync
  conflicts on .git).

  Windows default: WPS. On Mac, run scripts/link-cloud-drive.sh
  (see .github/skills/link-cloud-drive/SKILL.md). Pass -CloudDrive to
  point at OneDrive, Google Drive for desktop, or any other local root.

.DESCRIPTION
  This repo only tracks the curated content (_wiki, _docs, _draft,
  AGENTS.md, .github, scripts, notes). The bulk raw sources (我的文档,
  Documents, Books, …) live in a cloud client and are git-ignored.
  This script junction-links every *git-ignored* top-level cloud-drive
  folder into the repo root -- EXCEPT the folders in -CopyInstead
  (.claude, .obsidian, .venv), which are COPIED so the checkout owns an
  independent copy (config/venv state must not be shared live with the cloud).

  It also creates a few explicit SUB-folder junctions (see -SubJunctions,
  e.g. notes\account) that live inside a git-tracked parent but are
  themselves git-ignored -- so credentials stay cloud-backed without
  entering git.

  Safe by design:
    * Only touches folders that git IGNORES in this repo (so git status
      stays clean -- a git-TRACKED folder like notes/ is never linked;
      a git-ignored SUB-folder like notes\account IS linked via
      -SubJunctions).
    * Never overwrites a real folder that already exists in the repo.
    * Idempotent -- re-running reports already-present links/copies; a
      stale junction for a -CopyInstead folder is auto-converted into a
      real copy.
    * Uses directory junctions (mklink /J equivalent) => NO admin / no
      Developer Mode required, and WSL follows them transparently.

  Cross-machine: the WPS drive lives under %USERPROFILE% (only the
  Windows user name differs). The WPS account id subfolder is
  auto-detected, so it is not hard-coded.

.PARAMETER CloudDrive
  Full path to the local cloud root (WPS云盘, OneDrive folder, Google
  Drive for desktop, …). Optional -- auto-detected from
  %USERPROFILE%\WPSDrive\<id>\WPS云盘 or
  %USERPROFILE%\Documents\WPSDrive\<id>\WPS云盘 when omitted.
  You can also set the WIKI_CLOUD_DRIVE environment variable instead.

.PARAMETER Unlink
  Remove the junctions this script would create (leaves the cloud drive
  and any real folders untouched). Use to cleanly undo.

.PARAMETER SubJunctions
  Repo-relative sub-folder paths to junction-link to the same relative
  path in the cloud drive (default: notes\account). Each must be
  git-ignored and have a matching folder in the cloud drive, else it is
  reported as skipped.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\link-cloud-drive.ps1
.EXAMPLE
  .\scripts\link-cloud-drive.ps1 -CloudDrive "D:\WPSDrive\123\WPS云盘"
.EXAMPLE
  .\scripts\link-cloud-drive.ps1 -Unlink
#>
[CmdletBinding()]
param(
    [string]$CloudDrive = "",
    [switch]$Unlink,
    # These folders are COPIED into the repo (an independent local copy)
    # instead of junction-linked. They hold machine/config state that must NOT
    # be shared live with the cloud drive: a Python venv bakes in absolute
    # paths, and Claude/Obsidian config should be per-checkout.
    [string[]]$CopyInstead = @('.claude', '.obsidian', '.venv'),
    # Specific SUB-folder junctions (not top-level). Each lives INSIDE a
    # git-tracked parent (e.g. notes\) but is itself git-IGNORED, so it must be
    # a junction to the cloud copy rather than tracked content. The top-level
    # loop never touches it (the tracked parent already exists). Each entry is a
    # repo-relative path that maps to the SAME relative path under the cloud
    # drive (e.g. notes\account holds credentials -- cloud-backed, never in git).
    [string[]]$SubJunctions = @('notes\account')
)

$ErrorActionPreference = 'Stop'
# Make sure Chinese folder names render/compare correctly.
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

# Repo root = parent of this script's folder (scripts\ lives directly under repo).
$RepoRoot = Split-Path -Parent $PSScriptRoot

function Resolve-CloudDrive {
    if ($CloudDrive) {
        if (Test-Path -LiteralPath $CloudDrive -PathType Container) {
            return (Resolve-Path -LiteralPath $CloudDrive).Path
        }
        throw "Specified -CloudDrive not found: $CloudDrive"
    }
    if ($env:WIKI_CLOUD_DRIVE -and (Test-Path -LiteralPath $env:WIKI_CLOUD_DRIVE -PathType Container)) {
        return (Resolve-Path -LiteralPath $env:WIKI_CLOUD_DRIVE).Path
    }
    # WPS puts the account-id folder either directly under %USERPROFILE%\WPSDrive
    # or under %USERPROFILE%\Documents\WPSDrive, depending on install/version --
    # try both. A base that exists but holds no real account subfolder (e.g. just
    # a "NotLoginPage" placeholder when WPS hasn't logged in yet) contributes no hits.
    $bases = @(
        (Join-Path $env:USERPROFILE 'WPSDrive'),
        (Join-Path $env:USERPROFILE 'Documents\WPSDrive')
    ) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -Unique
    if ($bases.Count -eq 0) {
        throw "No WPSDrive folder found under $env:USERPROFILE (checked WPSDrive and Documents\WPSDrive).`nPass -CloudDrive '<path to WPS云盘 / OneDrive / Google Drive>' explicitly, or set WIKI_CLOUD_DRIVE."
    }
    # Account-id subfolder differs per account; look inside each for the
    # personal cloud root. Prefer the exact "WPS云盘" folder (this file is
    # saved UTF-8 with BOM so the literal is read correctly); only if that is
    # absent fall back to a "WPS*" glob -- which also matches an English
    # "WPS Cloud", but may also catch "WPS企业云盘" (enterprise), so the glob
    # path stays ambiguous on purpose and asks for -CloudDrive.
    $accountDirs = @($bases | ForEach-Object { Get-ChildItem -LiteralPath $_ -Directory -ErrorAction SilentlyContinue })
    $hits = @(
        $accountDirs |
            ForEach-Object { Join-Path $_.FullName 'WPS云盘' } |
            Where-Object { Test-Path -LiteralPath $_ -PathType Container }
    )
    if ($hits.Count -eq 0) {
        $hits = @(
            $accountDirs |
                ForEach-Object {
                    Get-ChildItem -LiteralPath $_.FullName -Directory -Filter 'WPS*' -ErrorAction SilentlyContinue
                } |
                ForEach-Object { $_.FullName }
        )
    }
    if ($hits.Count -eq 0) { throw ("No cloud folder found under: " + ($bases -join ', ') + "`nPass -CloudDrive explicitly.") }
    if ($hits.Count -gt 1) {
        Write-Host "Multiple cloud drives found:" -ForegroundColor Yellow
        $hits | ForEach-Object { Write-Host "  $_" }
        throw "Ambiguous -- re-run with -CloudDrive '<the right one>'."
    }
    return (Resolve-Path -LiteralPath $hits[0]).Path
}

function Test-GitIgnored([string]$name) {
    # True if git would ignore '<name>' in the repo (i.e. NOT tracked).
    Push-Location $RepoRoot
    try {
        & git check-ignore -q -- $name 2>$null
        return ($LASTEXITCODE -eq 0)
    } finally { Pop-Location }
}

function Get-LinkType([string]$path) {
    try { (Get-Item -LiteralPath $path -Force).LinkType } catch { $null }
}

$Cloud = Resolve-CloudDrive
Write-Host ""
Write-Host "Repo root  : $RepoRoot"
Write-Host "Cloud drive: $Cloud"
Write-Host ("Mode       : " + $(if ($Unlink) { "UNLINK" } else { "LINK" }))
Write-Host ""

$created = 0; $removed = 0; $present = 0; $copied = 0
$skipped = New-Object System.Collections.Generic.List[string]

Get-ChildItem -LiteralPath $Cloud -Directory -Force | Sort-Object Name | ForEach-Object {
    $name   = $_.Name
    $target = $_.FullName
    $link   = Join-Path $RepoRoot $name

    if ($name -eq '.git') { return }   # never touch the git directory

    $exists     = Test-Path -LiteralPath $link
    $isJunction = $exists -and ((Get-LinkType $link) -eq 'Junction')
    $shouldCopy = $CopyInstead -contains $name

    if ($Unlink) {
        if ($isJunction) {
            # Removing a junction deletes only the link, never the target contents.
            [System.IO.Directory]::Delete($link, $false)
            $removed++; Write-Host ("UNLINK  {0}" -f $name) -ForegroundColor DarkYellow
        }
        return
    }

    if ($exists) {
        if ($shouldCopy -and $isJunction) {
            # Stale junction where we now want an independent copy: drop the
            # junction (contents are safe -- it's the cloud target) then copy.
            [System.IO.Directory]::Delete($link, $false)
            $exists = $false
        }
        elseif ($shouldCopy) {
            $present++; Write-Host ("ok      {0}  (copy already present)" -f $name); return
        }
        elseif ($isJunction) {
            $present++; Write-Host ("ok      {0}  (junction already present)" -f $name); return
        }
        else {
            $skipped.Add("$name  (a real folder already exists in the repo -- left untouched)"); return
        }
    }

    if (-not (Test-GitIgnored $name)) {
        $skipped.Add("$name  (git-tracked / whitelisted -- skipped, would create git noise)")
        return
    }

    if ($shouldCopy) {
        Write-Host ("COPY    {0}  (copying, may take a moment)..." -f $name) -ForegroundColor Cyan
        Copy-Item -LiteralPath $target -Destination $link -Recurse -Force
        $copied++; Write-Host ("        {0}  copied <- {1}" -f $name, $target) -ForegroundColor Green
    } else {
        New-Item -ItemType Junction -Path $link -Target $target | Out-Null
        $created++; Write-Host ("LINK    {0}  ->  {1}" -f $name, $target) -ForegroundColor Green
    }
}

# --- Sub-folder junctions (e.g. notes\account) -------------------------------
# These sit inside a git-TRACKED parent (notes\), so the top-level loop above
# never touches them. The sub-folder itself must be git-IGNORED (else we'd
# create git noise); we junction it to the matching relative path in the cloud
# so its contents (credentials) are cloud-backed but never committed.
foreach ($rel in $SubJunctions) {
    $link   = Join-Path $RepoRoot $rel
    $target = Join-Path $Cloud $rel
    $exists     = Test-Path -LiteralPath $link
    $isJunction = $exists -and ((Get-LinkType $link) -eq 'Junction')

    if ($Unlink) {
        if ($isJunction) {
            # Removing a junction deletes only the link, never the target contents.
            [System.IO.Directory]::Delete($link, $false)
            $removed++; Write-Host ("UNLINK  {0}" -f $rel) -ForegroundColor DarkYellow
        }
        continue
    }

    if ($isJunction) {
        $present++; Write-Host ("ok      {0}  (junction already present)" -f $rel); continue
    }
    if ($exists) {
        $skipped.Add("$rel  (a real folder already exists in the repo -- left untouched)"); continue
    }
    if (-not (Test-GitIgnored ($rel -replace '\\','/'))) {
        $skipped.Add("$rel  (NOT git-ignored -- would create git noise; add it to .gitignore first)")
        continue
    }
    if (-not (Test-Path -LiteralPath $target -PathType Container)) {
        $skipped.Add("$rel  (no matching folder in the cloud drive: $target)")
        continue
    }
    # The git-tracked parent normally exists; create it if a fresh checkout lacks it.
    $parent = Split-Path -Parent $link
    if (-not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    New-Item -ItemType Junction -Path $link -Target $target | Out-Null
    $created++; Write-Host ("LINK    {0}  ->  {1}" -f $rel, $target) -ForegroundColor Green
}

Write-Host ""
if ($Unlink) {
    Write-Host ("Removed {0} junction(s)." -f $removed)
} else {
    Write-Host ("Created {0} junction(s); copied {1} folder(s); {2} already present." -f $created, $copied, $present)
}
if ($skipped.Count -gt 0) {
    Write-Host ""
    Write-Host "Skipped:" -ForegroundColor Yellow
    $skipped | ForEach-Object { Write-Host "  - $_" }
}
Write-Host ""
