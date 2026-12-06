$ErrorActionPreference = "Continue"

$repoRoot = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $repoRoot "frontend"
$backend = Join-Path $repoRoot "backend"
$checks = @(
    @{ Name = "frontend lint";        WorkingDirectory = $frontend; Command = "pnpm"; Arguments = @("lint") },
    @{ Name = "frontend format";      WorkingDirectory = $frontend; Command = "pnpm"; Arguments = @("format:check") },
    @{ Name = "frontend typecheck";   WorkingDirectory = $frontend; Command = "pnpm"; Arguments = @("typecheck") },
    @{ Name = "frontend tests";       WorkingDirectory = $frontend; Command = "pnpm"; Arguments = @("test") },
    @{ Name = "frontend audit";       WorkingDirectory = $frontend; Command = "pnpm"; Arguments = @("audit", "--prod", "--audit-level", "high") },
    @{ Name = "frontend build";       WorkingDirectory = $frontend; Command = "pnpm"; Arguments = @("build") },
    @{ Name = "backend lint";         WorkingDirectory = $backend;  Command = "uv";   Arguments = @("run", "ruff", "check", "app", "tests") },
    @{ Name = "backend format";       WorkingDirectory = $backend;  Command = "uv";   Arguments = @("run", "ruff", "format", "--check", "app", "tests") },
    @{ Name = "backend typecheck";    WorkingDirectory = $backend;  Command = "uv";   Arguments = @("run", "mypy", "app") },
    @{ Name = "backend tests";        WorkingDirectory = $backend;  Command = "uv";   Arguments = @("run", "pytest", "-q", "-p", "no:cacheprovider") },
    @{ Name = "backend audit";        WorkingDirectory = $backend;  Command = "uv";   Arguments = @("run", "pip-audit", ".", "--desc", "off", "--aliases", "off") }
)

$results = @()

foreach ($check in $checks) {
    Write-Host ""
    Write-Host "==> $($check.Name)"
    $started = Get-Date
    Push-Location $check.WorkingDirectory
    try {
        $arguments = [string[]]$check.Arguments
        & $check.Command @arguments
        $exitCode = $LASTEXITCODE
    }
    finally {
        Pop-Location
    }
    $duration = ((Get-Date) - $started).TotalSeconds
    $result = if ($exitCode -eq 0) { "PASS" } else { "FAIL" }
    $results += [PSCustomObject]@{
        Name = $check.Name
        Result = $result
        ExitCode = $exitCode
        DurationSeconds = [Math]::Round($duration, 2)
    }
    Write-Host "<== $result $($check.Name) exit=$exitCode duration=$([Math]::Round($duration, 2))s"
}

Write-Host ""
Write-Host "Verification summary"
$results | Format-Table -AutoSize

$failed = @($results | Where-Object { $_.Result -eq "FAIL" })
if ($failed.Count -gt 0) {
    Write-Error "$($failed.Count) verification check(s) failed."
    exit 1
}

Write-Host "All GloryPicks verification checks passed."
