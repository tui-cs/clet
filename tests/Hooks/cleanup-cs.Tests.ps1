$ErrorActionPreference = 'Stop'
$hook = Join-Path $PSScriptRoot '../../.claude/hooks/cleanup-cs.ps1'

# Run the real hook with deterministic porcelain output and no formatter side effects.
function git {
    switch ($args[0]) {
        'rev-parse' { $PSScriptRoot }
        'status' { $statusLines }
        default { throw "Unexpected git command: $args" }
    }
}

function dotnet {
    $calls.Add($args)
    $global:LASTEXITCODE = if ($args[0] -eq $failAt) { 17 } else { 0 }
}

function Test-CleanupHook([string[]] $statusLines, [string] $expectedFilter, [string] $failAt = '') {
    $calls = [System.Collections.Generic.List[object]]::new()
    $output = & $hook 3>&1 6>&1
    $code = $LASTEXITCODE
    if ($failAt) {
        if ($code -ne 17 -or $calls[-1][0] -ne $failAt -or "$output" -notmatch '17') {
            throw "Expected a visible failure at $failAt with exit 17. Got $code and $output"
        }
        return
    }

    $expected = @('jb', 'cleanupcode', 'Clet.slnx', '--profile=Built-in: Full Cleanup', $expectedFilter, '--no-build')
    if ($code -ne 0 -or $calls.Count -ne 3 -or ($calls[-1] -join '|') -cne ($expected -join '|')) {
        throw "Unexpected cleanup arguments or exit code ($code): $($calls[-1] -join '|')"
    }
}

Push-Location
try {
    Test-CleanupHook @(' M src/A.cs', 'M  src/B.cs', ' M README.md') '--include=src/A.cs;src/B.cs'
    Test-CleanupHook @(' M src/A.cs', '?? "src/Probe B.cs"') '--include=src/A.cs;src/Probe B.cs'
    foreach ($step in 'tool', 'format', 'jb') {
        Test-CleanupHook @(' M src/A.cs') -failAt $step
    }
    Write-Host 'Cleanup hook tests passed.'
} finally {
    Pop-Location
}

# GitHub Actions forwards $LASTEXITCODE, which the final failure case sets to 17.
exit 0
