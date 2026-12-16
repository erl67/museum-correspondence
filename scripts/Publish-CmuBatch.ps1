[CmdletBinding(DefaultParameterSetName = 'Prepare')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Publish')]
    [switch] $Publish,
    [Parameter(Mandatory, ParameterSetName = 'PublishLayout')]
    [switch] $PublishLayout,
    [Parameter(Mandatory, ParameterSetName = 'Verify')]
    [switch] $Verify
)

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$python = Join-Path $project '.venv/Scripts/python.exe'
$work = 'local/cmu-diplodocus-douglass'

function Invoke-CmuPython {
    & $python @args
    if ($LASTEXITCODE -ne 0) { throw "The CMU release command exited with code $LASTEXITCODE." }
}

Push-Location -LiteralPath $project
try {
    if ($PublishLayout) {
        Invoke-CmuPython scripts/publish_cmu_release.py publish-layout
        return
    }
    if ($Publish) {
        Invoke-CmuPython scripts/publish_cmu_release.py publish
    }
    if ($Verify -or $Publish) {
        Invoke-CmuPython scripts/verify_cmu_release.py --require-all-pages
        Invoke-CmuPython "$work/batch.py" manifest
        return
    }
    $pipeline = @('-m', 'correspondence', '--store', 'local/full-collection', '--config', 'local/config.json', '--local-exports-only')
    Invoke-CmuPython @pipeline match
    Invoke-CmuPython @pipeline export --output local/full-exports
    Invoke-CmuPython scripts/publish_cmu_release.py prepare --require-all-pages
    Write-Output "Prepared locally. Review $work/batch-website-upload.json before running with -Publish."
}
finally {
    Pop-Location
}
