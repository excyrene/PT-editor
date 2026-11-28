# Prepare this repo for publishing: set identity, rewrite history emails,
# add the remote. Does NOT push (create the empty repo on github.com first).
# Keep this file ASCII-only: Windows PowerShell 5.1 misreads UTF-8 without BOM.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File tools\publish.ps1 -User yourname
#   powershell -ExecutionPolicy Bypass -File tools\publish.ps1 -User yourname -Email you@example.com
#   powershell -ExecutionPolicy Bypass -File tools\publish.ps1 -User yourname -DryRun

param(
    [Parameter(Mandatory = $true)][string]$User,
    [string]$Email = "",
    [string]$RepoName = "pt-editor",
    [string]$Remote = "origin",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not $Email) {
    $Email = "$User@users.noreply.github.com"
}

$url = "https://github.com/$User/$RepoName.git"

Write-Host "identity : $User <$Email>"
Write-Host "remote   : $Remote -> $url"

if ($DryRun) {
    Write-Host "dry run, nothing changed"
    exit 0
}

git config user.name $User
git config user.email $Email

# Rewrite every commit so the placeholder address never reaches the public history.
$hasPlaceholder = git log --all --format=%ae | Select-String -SimpleMatch "users.noreply.local"
if ($hasPlaceholder) {
    Write-Host "rewriting history emails..."
    $env:FILTER_BRANCH_SQUELCH_WARNING = "1"
    $env:GIT_AUTHOR_NAME = $User
    $env:GIT_AUTHOR_EMAIL = $Email
    $env:GIT_COMMITTER_NAME = $User
    $env:GIT_COMMITTER_EMAIL = $Email
    git filter-branch -f --env-filter "export GIT_AUTHOR_NAME='$User'; export GIT_AUTHOR_EMAIL='$Email'; export GIT_COMMITTER_NAME='$User'; export GIT_COMMITTER_EMAIL='$Email'" --tag-name-filter cat -- --all
    if ($LASTEXITCODE -ne 0) { throw "filter-branch failed" }
    Remove-Item -Recurse -Force .git\refs\original -ErrorAction SilentlyContinue
} else {
    Write-Host "no placeholder emails left, skipping rewrite"
}

# Annotated tag objects carry their own tagger identity, and filter-branch keeps
# the original one. Without this step the placeholder address survives inside
# the public tag object even though every commit looks clean.
if ($hasPlaceholder) {
    $retagScript = @'
import os
import subprocess
import tempfile


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8")


refs = git("for-each-ref", "--format=%(refname:short) %(objecttype) %(*objectname)", "refs/tags").stdout
for line in refs.splitlines():
    parts = line.split(" ")
    if len(parts) < 3 or parts[1] != "tag":
        continue
    name, target = parts[0], parts[2]
    message = git("tag", "-l", "--format=%(contents)", name).stdout
    git("tag", "-d", name)
    fd, path = tempfile.mkstemp(suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(message)
    git("tag", "-a", name, target, "-F", path)
    os.unlink(path)
    print("retagged", name)
'@
    $retagFile = Join-Path ([System.IO.Path]::GetTempPath()) "pt-editor-retag.py"
    Set-Content -Path $retagFile -Value $retagScript -Encoding ASCII
    $py = "python"
    if (Test-Path (Join-Path $root ".venv\Scripts\python.exe")) {
        $py = Join-Path $root ".venv\Scripts\python.exe"
    }
    & $py $retagFile
    if ($LASTEXITCODE -ne 0) { throw "retag failed" }
    Remove-Item $retagFile -Force
}

# `git remote get-url` writes to stderr and returns non-zero when the remote is
# missing, which aborts the script under $ErrorActionPreference = "Stop".
$existing = git config --get "remote.$Remote.url"
if ($LASTEXITCODE -eq 0 -and $existing) {
    git remote set-url $Remote $url
} else {
    git remote add $Remote $url
}

Write-Host ""
Write-Host "Now:"
Write-Host "  1. create an EMPTY repo at https://github.com/new (name: $RepoName, no README)"
Write-Host "  2. push:"
Write-Host "     git push -u $Remote main --tags"
