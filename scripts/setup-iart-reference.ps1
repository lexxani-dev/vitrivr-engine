# @author Vajihe Ansari
# @version 1.0.0
param(
    [string]$Root = 'D:\vitrivr-iart',
    [string]$Python = 'python',
    [string]$Container = 'iart-original-redisai',
    [int]$Port = 6380
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$image = 'redislabs/redisai@sha256:91bdcdaba683ecb3de6e481fde735fa93670679a5cdcdad518ebd4b79653232b'
$rootPath = [IO.Path]::GetFullPath($Root)
if ([IO.Path]::GetPathRoot($rootPath) -ine 'D:\' -or $rootPath.TrimEnd('\') -ieq 'D:') {
    throw 'Keep the reference environment, outputs and caches under a directory on D:.'
}
if ($Container -notmatch '^iart-original-redisai(?:-[a-z0-9]+)?$') {
    throw 'Use an explicit dedicated iART reference container name.'
}
if ($Port -lt 1024 -or $Port -gt 65535) { throw 'Choose an unprivileged local port.' }
& $Python -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 11) else "Python 3.11 is required")'
if ($LASTEXITCODE -ne 0) { throw 'Select Python 3.11 with -Python.' }

$settingsPath = Join-Path $env:APPDATA 'Docker\settings-store.json'
if (Test-Path -LiteralPath $settingsPath) {
    $settings = Get-Content -LiteralPath $settingsPath -Raw | ConvertFrom-Json
    if ($settings.PSObject.Properties.Name -notcontains 'CustomWslDistroDir' -or
        [IO.Path]::GetPathRoot($settings.CustomWslDistroDir) -ine 'D:\') {
        throw 'Verify Docker Desktop stores its large image cache on D: before pulling the reference runtime.'
    }
} else {
    throw 'Cannot verify Docker Desktop image-cache location. Confirm its D: storage before running this setup.'
}

$cachePath = Join-Path $rootPath 'cache\reference'
New-Item -ItemType Directory -Path $cachePath -Force | Out-Null
$variables = @{
    PIP_CACHE_DIR = (Join-Path $rootPath 'cache\pip-reference')
    TEMP = (Join-Path $rootPath 'cache\tmp')
    TMP = (Join-Path $rootPath 'cache\tmp')
    PYTHONDONTWRITEBYTECODE = '1'
    PYTHONUTF8 = '1'
}
$previous = @{}
try {
    foreach ($name in $variables.Keys) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $variables[$name], 'Process')
    }
    $venv = Join-Path $rootPath 'reference-venv'
    $venvPython = Join-Path $venv 'Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
        & $Python -m venv $venv
        if ($LASTEXITCODE -ne 0) { throw 'Reference environment creation failed.' }
    }
    $requirements = Join-Path $PSScriptRoot '..\services\iart-comparison\reference_requirements.txt'
    & $venvPython -m pip install -r $requirements
    if ($LASTEXITCODE -ne 0) { throw 'Reference dependency installation failed.' }

    & docker pull $image
    if ($LASTEXITCODE -ne 0) { throw 'The original RedisAI image could not be downloaded.' }
    $existing = & docker inspect $Container 2>$null
    if ($LASTEXITCODE -eq 0) {
        $detail = ($existing | ConvertFrom-Json)[0]
        $actualImage = (& docker image inspect $detail.Image | ConvertFrom-Json)[0]
        if ($actualImage.RepoDigests -notcontains $image) {
            throw 'The existing container is not the pinned original RedisAI image. It has been preserved.'
        }
        $bindings = $detail.HostConfig.PortBindings.'6379/tcp'
        if (-not ($bindings | Where-Object { $_.HostIp -eq '127.0.0.1' -and $_.HostPort -eq [string]$Port })) {
            throw 'The existing container uses a different port binding. It has been preserved.'
        }
        if (-not $detail.State.Running) {
            & docker start $Container
            if ($LASTEXITCODE -ne 0) { throw 'Could not start the existing dedicated RedisAI reference.' }
        }
    } else {
        $models = Join-Path $rootPath 'models'
        if (-not (Test-Path -LiteralPath $models -PathType Container)) {
            throw 'Install the unchanged original model archive first with setup-iart-tagging.ps1.'
        }
        # JSON-form Docker arguments preserve the empty save setting on Windows.
        $create = @{
            image = $image
            name = $Container
            port = $Port
            models = $models
        } | ConvertTo-Json -Compress
        $helper = @'
import json, subprocess, sys
c=json.load(sys.stdin)
subprocess.run([
    'docker','run','-d','--name',c['name'],
    '--label','org.vitrivr.iart.reference=true',
    '--publish',f"127.0.0.1:{c['port']}:6379",'--cpus','4','--memory','6g',
    '--env','OMP_NUM_THREADS=4','--env','MKL_NUM_THREADS=4',
    '--mount',f"type=bind,source={c['models']},target=/data/models,readonly",
    c['image'],'/usr/local/bin/redis-server',
    '--loadmodule','/usr/lib/redis/modules/redisai.so',
    '--proto-max-bulk-len','1073741824','--save','','--appendonly','no'
],check=True)
'@
        $helperPath = Join-Path $cachePath ('create-reference-' + [guid]::NewGuid().ToString('N') + '.py')
        Set-Content -LiteralPath $helperPath -Value $helper -Encoding utf8
        $create | & $venvPython $helperPath
        if ($LASTEXITCODE -ne 0) { throw 'Reference container creation failed.' }
    }
    # Redis defaults to 512 MiB bulks, smaller than the unchanged original
    # 606 MB CLIP model. This only changes model transport capacity.
    & docker exec $Container redis-cli CONFIG SET proto-max-bulk-len 1073741824
    if ($LASTEXITCODE -ne 0) { throw 'Could not set the original-model transport capacity.' }
    Write-Host "Independent original RedisAI reference: 127.0.0.1:$Port ($Container)"
    Write-Host "Reference Python: $venvPython"
    Write-Host 'No model, label, scoring, threshold or preprocessing settings were changed.'
    Write-Host 'reference.py refuses stale loaded models; use a fresh dedicated container name for a new run.'
} finally {
    foreach ($name in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
    }
}
