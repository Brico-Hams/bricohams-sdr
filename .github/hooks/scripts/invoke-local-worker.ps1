[CmdletBinding()]
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateNotNullOrEmpty()]
    [string]$Prompt
)

$repoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\..'))
$modelName = 'qwen2.5-coder:7b'
$ollamaTags = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5
$installedModels = @($ollamaTags.models | ForEach-Object { $_.name })
if ($installedModels -notcontains $modelName) {
    throw "The required local Ollama model '$modelName' is not installed."
}

$applicationData = [Environment]::GetFolderPath([Environment+SpecialFolder]::ApplicationData)
$cliRoot = Join-Path $applicationData 'ai.opencode.desktop\cli'
$cliCandidates = @(
    foreach ($directory in (Get-ChildItem -LiteralPath $cliRoot -Directory -ErrorAction SilentlyContinue)) {
        $versionText = ($directory.Name -split '-')[0]
        try {
            $version = [version]$versionText
        }
        catch {
            continue
        }

        $executable = Join-Path $directory.FullName 'opencode-cli.exe'
        if ((Test-Path -LiteralPath $executable -PathType Leaf) -and $version.Major -eq 2) {
            [pscustomobject]@{
                Path = $executable
                Version = $version
            }
        }
    }
)

$cli = $cliCandidates | Sort-Object Version -Descending | Select-Object -First 1
if (-not $cli) {
    throw 'OpenCode Desktop v2 CLI was not found. Install or update OpenCode Desktop; a v1 CLI is not compatible.'
}

$arguments = @(
    'run',
    '--standalone',
    '--model', "ollama/$modelName",
    '--agent', 'bricohams-local-worker',
    '--format', 'json',
    $Prompt
)

Push-Location -LiteralPath $repoRoot
try {
    & $cli.Path @arguments
    if ($LASTEXITCODE -ne 0) {
        throw "The local OpenCode worker exited with code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}