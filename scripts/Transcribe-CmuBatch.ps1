[CmdletBinding()]
param(
    [ValidateRange(0, 2147483647)]
    [int] $Limit = 0,
    [ValidatePattern('^[a-zA-Z0-9]+$')]
    [string[]] $ArchiveItem,
    [string] $Collection,
    [string] $Config = 'local/config.json',
    [switch] $PlanOnly,
    [ValidatePattern('^[a-zA-Z0-9]+$')]
    [string] $RetryInterruptedItem,
    [switch] $RetryInterrupted
)

$project = Split-Path -Parent $PSScriptRoot
$python = Join-Path $project '.venv/Scripts/python.exe'
$command = @("$PSScriptRoot/run_cmu_batch.py", '--limit', $Limit, '--config', $Config)
foreach ($node in $ArchiveItem) { $command += @('--archive-item', $node) }
if ($Collection) { $command += @('--collection', $Collection) }
if ($PlanOnly) { $command += '--plan-only' }
if ($RetryInterruptedItem) { $command += @('--retry-interrupted-item', $RetryInterruptedItem) }
if ($RetryInterrupted) { $command += '--retry-interrupted' }

Push-Location -LiteralPath $project
try {
    & $python @command
    $result = $LASTEXITCODE
}
finally {
    Pop-Location
}
exit $result
