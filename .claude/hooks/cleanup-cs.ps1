# Stop hook: run code cleanup on .cs files changed in the working tree.
# Cheap when nothing changed; bounded when something did. Output is ≤5 lines so we
# don't pollute the agent's transcript.
#
# Order matters:
#   1. dotnet format (fast, .editorconfig-driven)
#   2. dotnet jb cleanupcode (slower, ReSharper-driven; catches what dotnet format misses —
#      var preferences, expression-bodied members, XML doc spacing, using sorting)
#
# Skips itself entirely if the working tree has no modified .cs files.

$ErrorActionPreference = 'Stop'

$repo = & git rev-parse --show-toplevel 2>$null
if (-not $repo) { exit 0 }
Set-Location $repo

# Modified .cs files (staged + unstaged + untracked).
$changed = & git status --porcelain |
    ForEach-Object { ($_ -replace '^...', '').Trim('"') } |
    Where-Object { $_ -like '*.cs' }

if (-not $changed) { exit 0 }

function Invoke-DotnetStep([string[]] $Arguments) {
    & dotnet @Arguments *> $null
    $code = $LASTEXITCODE
    if ($code -ne 0) {
        Write-Warning "dotnet $($Arguments[0]) $($Arguments[1]) failed with exit code $code."
        exit $code
    }
}

Invoke-DotnetStep @('tool', 'restore', '--tool-manifest', '.config/dotnet-tools.json')
Invoke-DotnetStep @('format', 'Clet.slnx', '--no-restore')

# CleanupCode honors only the last --include. Keep paths with spaces in one argument.
Invoke-DotnetStep @(
    'jb', 'cleanupcode', 'Clet.slnx',
    '--profile=Built-in: Full Cleanup',
    "--include=$($changed -join ';')",
    '--no-build'
)

Write-Host "Code cleanup completed for $($changed.Count) C# file(s)."
exit 0
