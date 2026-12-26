[CmdletBinding(DefaultParameterSetName = 'Prepare')]
param(
    [Parameter(ParameterSetName = 'Prepare')]
    [string[]] $IncludeCollection,
    [Parameter(Mandatory, ParameterSetName = 'Publish')]
    [Alias('PublishAll')]
    [switch] $Publish,
    [Parameter(ParameterSetName = 'Publish')]
    [switch] $UsePrepared,
    [Parameter(Mandatory, ParameterSetName = 'PublishLayout')]
    [switch] $PublishLayout,
    [Parameter(Mandatory, ParameterSetName = 'PrepareSnapshot')]
    [switch] $PrepareSnapshot,
    [Parameter(Mandatory, ParameterSetName = 'Verify')]
    [switch] $Verify,
    [Parameter(Mandatory, ParameterSetName = 'Cleanup')]
    [switch] $Cleanup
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
        $arguments = @('scripts/publish_cmu_release.py', 'publish', '--verify')
        if (-not $UsePrepared) { $arguments += '--latest' }
        Invoke-CmuPython @arguments
        return
    }
    if ($Verify) {
        Invoke-CmuPython scripts/publish_cmu_release.py verify
        return
    }
    if ($Cleanup) {
        Invoke-CmuPython scripts/publish_cmu_release.py cleanup
        return
    }
    if ($PrepareSnapshot) {
        Invoke-CmuPython scripts/publish_cmu_release.py prepare --require-all-pages --snapshot
        Write-Output "Prepared from a fixed working export. To publish this exact snapshot, review $work/batch-website-upload.json and use -Publish -UsePrepared."
        return
    }
    $pipeline = @('-m', 'correspondence', '--store', 'local/full-collection', '--config', 'local/config.json', '--local-exports-only')
    Invoke-CmuPython @pipeline match
    Invoke-CmuPython @pipeline export --output local/full-exports
    $prepare = @('scripts/publish_cmu_release.py', 'prepare', '--require-all-pages')
    foreach ($collection in $IncludeCollection) { $prepare += @('--include-collection', $collection) }
    Invoke-CmuPython @prepare
    Write-Output "Prepared locally. Review $work/batch-website-upload.json before running with -Publish."
}
finally {
    Pop-Location
}
