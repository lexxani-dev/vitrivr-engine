# @author Vajihe Ansari
# @version 1.0.0
param(
    [string]$Root = 'D:\vitrivr-iart',
    [string]$Python = 'python'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
& $Python -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 11) else "Python 3.11 is required for the pinned local tagging dependencies.")'
if ($LASTEXITCODE -ne 0) { throw 'Select a Python 3.11 interpreter with -Python.' }
Get-Command curl.exe -ErrorAction Stop | Out-Null

$revision = '4e918250230594c7c09f26ab96cd664b7a392870'
$archiveSize = 2052221907L
$rootPath = [System.IO.Path]::GetFullPath($Root)
if ([System.IO.Path]::GetPathRoot($rootPath) -ine 'D:\' -or $rootPath.TrimEnd('\') -ieq 'D:') {
    throw 'The iART model, environment, and cache root must be on drive D:.'
}
if (-not (Test-Path -LiteralPath 'D:\' -PathType Container)) {
    throw 'Drive D: is unavailable.'
}

function New-LocalDirectory([string]$Path) {
    $absolute = [System.IO.Path]::GetFullPath($Path)
    $prefix = $rootPath.TrimEnd('\') + '\'
    if ($absolute -ine $rootPath -and -not $absolute.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Path escapes the iART root: $absolute"
    }
    $cursor = $absolute
    while ($cursor -and $cursor -ine 'D:\') {
        if (Test-Path -LiteralPath $cursor) {
            $item = Get-Item -LiteralPath $cursor -Force
            if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
                throw "Refusing to write through a reparse point: $cursor"
            }
        }
        $cursor = [System.IO.Path]::GetDirectoryName($cursor)
    }
    New-Item -ItemType Directory -Path $absolute -Force | Out-Null
}

function Get-OriginalArchive([string]$Url, [string]$Destination, [long]$ExpectedSize = 0) {
    if (Test-Path -LiteralPath $Destination) {
        $item = Get-Item -LiteralPath $Destination -Force
        if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
            throw "Refusing to write through a reparse point: $Destination"
        }
        if (($ExpectedSize -gt 0 -and $item.Length -eq $ExpectedSize) -or
            ($ExpectedSize -eq 0 -and $item.Length -gt 0)) {
            return
        }
        if ($ExpectedSize -gt 0 -and $item.Length -gt $ExpectedSize) {
            throw "Existing archive exceeds the original size: $Destination"
        }
    }
    & curl.exe --fail --location --retry 3 --continue-at - --output $Destination $Url
    if ($LASTEXITCODE -ne 0) {
        throw "Archive download failed. The partial file is retained for resuming: $Destination"
    }
    if ($ExpectedSize -gt 0 -and (Get-Item -LiteralPath $Destination).Length -ne $ExpectedSize) {
        throw "Archive size differs from the original: $Destination"
    }
}

New-LocalDirectory $rootPath
New-LocalDirectory (Join-Path $rootPath 'sources')
New-LocalDirectory (Join-Path $rootPath 'models')
New-LocalDirectory (Join-Path $rootPath 'cache')
$lockPath = Join-Path $rootPath 'setup.lock'
if ((Test-Path -LiteralPath $lockPath) -and
    ((Get-Item -LiteralPath $lockPath -Force).Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
    throw 'The setup lock cannot be a reparse point.'
}
$lock = [System.IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
try {
    $sourceZip = Join-Path $rootPath 'sources\indexer.zip'
    $modelArchive = Join-Path $rootPath 'models\models_cpu.tar.gz'
    Get-OriginalArchive "https://codeload.github.com/TIBHannover/iart-indexer/zip/$revision" $sourceZip
    Get-OriginalArchive 'https://tib.eu/cloud/s/idRNbs6EJ5LKea6/download/models_cpu.tar.gz' $modelArchive $archiveSize

    $assetScript = @'
import hashlib
import json
import os
import shutil
import stat
import sys
import tarfile
import uuid
import zipfile
from pathlib import Path, PurePosixPath

root = Path(sys.argv[1]).resolve()
revision = sys.argv[2]
if root.drive.upper() != "D:":
    raise RuntimeError("Resolved iART root must remain on drive D:")

required = {
    "iconclass_clip/clip_image.pt",
    "iconclass_clip/text_kw_txt_embedding.pl",
    "iconclass_lstm/iconclass_lstm.pt",
    "iconclass_lstm/labels.jsonl",
    "iconclass_lstm/classifiers.jsonl",
    "kaggle_classifier/kaggle_classifier.pt",
    "kaggle_classifier/mapping.jsonl",
    "imet2020/imet2020_resnet.pt",
    "imet2020/labels.csv",
    "imagenet_resnet/imagenet_resnet.pt",
    "imagenet_resnet/imagenet_mapping.json",
}
inventory = {"indexer_revision": revision, "files": [], "license_notices": []}

def checked_name(name):
    if "\\" in name or ":" in name or "\x00" in name:
        raise RuntimeError(f"Unsafe archive member: {name!r}")
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts:
        raise RuntimeError(f"Unsafe archive member: {name!r}")
    return path

def destination(relative):
    path = root.joinpath(*PurePosixPath(relative).parts)
    if not path.resolve().is_relative_to(root):
        raise RuntimeError(f"Destination escapes root: {path}")
    cursor = path
    while cursor != root:
        if cursor.is_symlink() or (cursor.exists() and cursor.resolve() != cursor.absolute()):
            raise RuntimeError(f"Destination is redirected: {cursor}")
        cursor = cursor.parent
    return path

def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()

def save_file(source, target, expected_size):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".iart-extract-" + uuid.uuid4().hex)
    try:
        with temporary.open("xb") as output:
            shutil.copyfileobj(source, output, length=1024 * 1024)
        if temporary.stat().st_size != expected_size:
            raise RuntimeError(f"Incomplete archive member: {target}")
        checksum = digest(temporary)
        if target.exists():
            if target.stat().st_size != expected_size or digest(target) != checksum:
                raise RuntimeError(f"Existing file differs; preserve or relocate it before setup: {target}")
        else:
            # Windows rename fails if a destination appears concurrently.
            temporary.rename(target)
        inventory["files"].append({"path": target.relative_to(root).as_posix(), "bytes": expected_size, "sha256": checksum})
    finally:
        temporary.unlink(missing_ok=True)

source_zip = destination("sources/indexer.zip")
prefix = "iart-indexer-" + revision
with zipfile.ZipFile(source_zip) as archive:
    for member in archive.infolist():
        name = checked_name(member.filename)
        if not name.parts or name.parts[0] != prefix:
            raise RuntimeError(f"Unexpected source revision prefix: {member.filename}")
        if stat.S_ISLNK(member.external_attr >> 16):
            raise RuntimeError(f"Source archive contains a symbolic link: {member.filename}")
    if archive.testzip() is not None:
        raise RuntimeError("Pinned source ZIP failed its integrity check")
    for member in archive.infolist():
        if member.is_dir():
            continue
        name = checked_name(member.filename)
        target = destination("sources/indexer/" + name.as_posix())
        with archive.open(member) as source:
            save_file(source, target, member.file_size)
        if name.name.lower().startswith(("license", "copying", "notice")):
            inventory["license_notices"].append(target.relative_to(root).as_posix())

model_archive = destination("models/models_cpu.tar.gz")
selected = {}
notices = []
with tarfile.open(model_archive, "r:gz") as archive:
    members = archive.getmembers()
    for member in members:
        name = checked_name(member.name)
        if member.issym() or member.islnk() or not (member.isdir() or member.isfile()):
            raise RuntimeError(f"Unsupported model archive member: {member.name}")
        if not member.isfile():
            continue
        for relative in required:
            suffix = PurePosixPath(relative).parts
            if name.parts[-len(suffix):] == suffix:
                if relative in selected:
                    raise RuntimeError(f"Ambiguous model archive member: {relative}")
                selected[relative] = member
        if name.name.lower().startswith(("license", "copying", "notice")):
            if member.size > 1024 * 1024:
                raise RuntimeError(f"Unexpectedly large license notice: {member.name}")
            notices.append(member)
    required_bytes = sum(member.size for relative, member in selected.items()
                         if not destination("models/" + relative).exists())
    if shutil.disk_usage(root).free < required_bytes + 512 * 1024 * 1024:
        raise RuntimeError("Insufficient free space on drive D: for model extraction")
    extraction = [(member, destination("models/" + relative)) for relative, member in selected.items()]
    for member in notices:
        target = destination("licenses/models/" + checked_name(member.name).as_posix())
        extraction.append((member, target))
        inventory["license_notices"].append(target.relative_to(root).as_posix())
    # Follow archive order so gzip extraction needs only one forward pass.
    for member, target in sorted(extraction, key=lambda item: item[0].offset_data):
        with archive.extractfile(member) as source:
            save_file(source, target, member.size)

inventory["archives"] = [{"path": p.relative_to(root).as_posix(), "bytes": p.stat().st_size, "sha256": digest(p)}
                         for p in (source_zip, model_archive)]
inventory["missing_original_assets"] = sorted(required - selected.keys())
inventory["license_review_required"] = True
destination("sha256-inventory.json").write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
if inventory["missing_original_assets"]:
    raise RuntimeError("Original CPU archive lacks required assets: " + ", ".join(inventory["missing_original_assets"]))
print("Verified original assets and wrote " + str(root / "sha256-inventory.json"))
print("License notices found: " + str(len(inventory["license_notices"])))
'@

    $helper = Join-Path $rootPath ('cache\setup-assets-' + [guid]::NewGuid().ToString('N') + '.py')
    Set-Content -LiteralPath $helper -Value $assetScript -Encoding utf8
    & $Python $helper $rootPath $revision
    if ($LASTEXITCODE -ne 0) {
        throw 'Original iART asset verification failed. See the D: inventory for missing assets and notices.'
    }

    $requirements = Join-Path $PSScriptRoot '..\services\iart-tagging\requirements.txt'
    if (-not (Test-Path -LiteralPath $requirements -PathType Leaf)) {
        throw "Tagging service requirements are missing: $requirements"
    }
    $cacheVariables = @{
        PIP_CACHE_DIR = 'cache\pip'
        HF_HOME = 'cache\huggingface'
        TORCH_HOME = 'cache\torch'
        XDG_CACHE_HOME = 'cache'
        TEMP = 'cache\tmp'
        TMP = 'cache\tmp'
    }
    $previousEnvironment = @{}
    try {
        foreach ($name in $cacheVariables.Keys) {
            $previousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
            $path = Join-Path $rootPath $cacheVariables[$name]
            New-LocalDirectory $path
            [Environment]::SetEnvironmentVariable($name, $path, 'Process')
        }
        $venvPython = Join-Path $rootPath 'venv\Scripts\python.exe'
        New-LocalDirectory (Join-Path $rootPath 'venv')
        if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
            & $Python -m venv (Join-Path $rootPath 'venv')
            if ($LASTEXITCODE -ne 0) { throw 'Could not create the D: Python environment.' }
        }
        if ((Get-Item -LiteralPath $venvPython -Force).Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
            throw 'The D: Python environment cannot redirect its interpreter through a reparse point.'
        }
        & $venvPython -m pip install --requirement $requirements
        if ($LASTEXITCODE -ne 0) { throw 'iART tagging dependency installation failed.' }
        Write-Host "Original iART assets are under $rootPath\models"
        Write-Host "Pinned indexer source is under $rootPath\sources\indexer\iart-indexer-$revision"
        Write-Host "Python environment is $venvPython"
        Write-Host "Review $rootPath\sha256-inventory.json and its license notices before redistribution."
    } finally {
        foreach ($name in $previousEnvironment.Keys) {
            [Environment]::SetEnvironmentVariable($name, $previousEnvironment[$name], 'Process')
        }
    }
} finally {
    $lock.Dispose()
}
