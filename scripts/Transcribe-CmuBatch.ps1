[CmdletBinding()]
param(
    [ValidateSet('Wyoming', 'All')]
    [string] $Scope = 'All',
    [ValidateRange(0, 1142)]
    [int] $Limit = 0,
    [ValidatePattern('^\d{5}$')]
    [string[]] $ArchiveItem,
    [string] $Config = 'local/config.json',
    [switch] $PlanOnly,
    [switch] $RetryInterrupted
)

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$work = 'local/cmu-diplodocus-douglass'
$batch = 'Diplodocus and Earl Douglass'
$python = Join-Path $project '.venv/Scripts/python.exe'
Push-Location -LiteralPath $project
try {
    if (-not (Test-Path -LiteralPath "$work/manifest.json")) {
        throw 'The CMU source manifest is unavailable.'
    }
    $viewer = Get-Content -LiteralPath 'local/full-exports/viewer.json' -Raw -Encoding utf8 | ConvertFrom-Json
    $manifest = Get-Content -LiteralPath "$work/manifest.json" -Raw -Encoding utf8 | ConvertFrom-Json
    $preflight = @{}
    if (Test-Path -LiteralPath "$work/pending-preflight.tsv") {
        foreach ($row in Import-Csv -LiteralPath "$work/pending-preflight.tsv" -Delimiter "`t") {
            $preflight[$row.'CMU item'] = $row.'Default preflight'
        }
    }
    $useDefaultPreflight = -not $ArchiveItem -and -not $PSBoundParameters.ContainsKey('Config')
    $pending = @{}
    foreach ($record in $viewer.letters) {
        if ($record.active -and $record.hints.folder -eq $batch -and $record.execution -ne 'complete') {
            $pending[$record.letter_id] = $record
        }
    }
    $queue = foreach ($item in $manifest.items) {
        if (-not $item.catalogue_id -or -not $pending.ContainsKey($item.catalogue_id)) { continue }
        if ($ArchiveItem -and $item.node -notin $ArchiveItem) { continue }
        $requestStatus = $preflight[[string] $item.node]
        if ($useDefaultPreflight -and $requestStatus -eq 'BLOCKED') { continue }
        $year = $item.metadata.Date -match '\b(1899|1900)\b'
        $wyoming = $item.collection -eq 'diplodocus' -and ($year -or $item.node -in '87142', '87186')
        if ($Scope -eq 'Wyoming' -and -not $wyoming) { continue }
        $genre = $item.metadata.Genre -join ' '
        $guide = if ($genre -match 'photograph') { 'photo' }
            elseif ($genre -match 'map|drawing') { 'map' }
            elseif ($genre -match 'financial|claims|receipt' -or $item.title -match 'Proof of labor|Bill of lading') { 'form' }
            elseif ($genre -match 'report|list|schedule') { 'report' }
            elseif ($genre -match 'clipping|publication|press release') { 'print' }
            else { 'letter' }
        $sourceBytes = ($item.pages | Measure-Object -Property bytes -Sum).Sum
        [PSCustomObject]@{
            ArchiveItem = $item.node
            Letter = $item.catalogue_id
            Pages = $item.pages.Count
            SourceMiB = [math]::Round($sourceBytes / 1MB, 1)
            DefaultPreflight = $requestStatus
            Guide = $guide
            Priority = if ($wyoming) { 0 } else { 1 }
            Title = $item.title
        }
    }
    $queue = @($queue | Sort-Object Priority, ArchiveItem)
    if ($Limit -gt 0) { $queue = @($queue | Select-Object -First $Limit) }
    if (-not $queue.Count) { Write-Output 'This scope has no pending records ready for the selected configuration.'; return }
    $queue | Format-Table ArchiveItem, Pages, SourceMiB, DefaultPreflight, Guide, Letter, Title -AutoSize
    if ($PlanOnly) { return }

    $command = @('-m', 'correspondence', '--store', 'local/full-collection', '--config', $Config,
        '--local-exports-only', 'transcribe', '--env-file', '.env', '--output', 'local/full-exports')
    if ($RetryInterrupted) { $command += '--retry-interrupted' }
    foreach ($priority in $queue | Group-Object Priority) {
        foreach ($group in $priority.Group | Group-Object Guide) {
            $selection = foreach ($record in $group.Group) { '--letter'; $record.Letter }
            $guidePath = Join-Path $PSScriptRoot "cmu-reading-guides/$($group.Name).txt"
            & $python @command @selection --reading-guide $guidePath
            if ($LASTEXITCODE -ne 0) {
                throw 'The transcription pipeline paused or reported an error. Saved results and quota counters remain available. Rerun to select current pending records.'
            }
        }
    }
}
finally {
    Pop-Location
}
