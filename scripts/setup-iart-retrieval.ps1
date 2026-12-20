# @author Vajihe Ansari
# @version 1.0.0
param(
    [string]$Root = 'D:\vitrivr-iart',
    [string]$Python = 'python'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$rootPath = [IO.Path]::GetFullPath($Root)
if ([IO.Path]::GetPathRoot($rootPath) -ine 'D:\' -or $rootPath.TrimEnd('\') -ieq 'D:') {
    throw 'Keep original retrieval assets, environments and caches on drive D:.'
}

& $Python (Join-Path $repository 'services\iart-retrieval\prepare_assets.py') --root $rootPath
if ($LASTEXITCODE -ne 0) { throw 'Original retrieval asset extraction/verification failed.' }

# Reuse the tested reference setup; use separate dedicated namespaces and ports.
# Existing tagging containers, configurations, source and inventories are retained.
& (Join-Path $PSScriptRoot 'setup-iart-reference.ps1') -Root $rootPath -Python $Python -Container 'iart-original-redisai-retrieval' -Port 6381
& (Join-Path $PSScriptRoot 'setup-iart-reference.ps1') -Root $rootPath -Python $Python -Container 'iart-original-redisai-retrievalref' -Port 6382

$previous = @{}
try {
    foreach ($entry in @{
        PIP_CACHE_DIR = (Join-Path $rootPath 'cache\pip-reference')
        TEMP = (Join-Path $rootPath 'cache\tmp')
        TMP = (Join-Path $rootPath 'cache\tmp')
        PYTHONDONTWRITEBYTECODE = '1'
        PYTHONUTF8 = '1'
    }.GetEnumerator()) {
        $previous[$entry.Key] = [Environment]::GetEnvironmentVariable($entry.Key, 'Process')
        [Environment]::SetEnvironmentVariable($entry.Key, $entry.Value, 'Process')
    }
    $venvPython = Join-Path $rootPath 'reference-venv\Scripts\python.exe'
    & $venvPython -m pip install --requirement (Join-Path $repository 'services\iart-retrieval\requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Original tokenizer runtime dependency installation failed.' }
    Write-Host 'Retrieval RedisAI: implementation 127.0.0.1:6381, independent reference 127.0.0.1:6382'
    Write-Host "Python environment: $venvPython"
    Write-Host 'No classifier model, threshold, score or mapping was changed.'
} finally {
    foreach ($name in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
    }
}
