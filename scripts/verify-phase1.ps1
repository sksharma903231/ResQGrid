# Document integrity check only. No application behavior is tested.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location -LiteralPath $root
try {
    $required = @(
        'PROJECT.md','AGENTS.md','README.md',
        'docs/product-requirements.md','docs/requirements-traceability.md',
        'docs/source-registry.md','docs/architecture.md','docs/simulation-methodology.md',
        'docs/decision-log.md','docs/risks-and-limitations.md','docs/development-roadmap.md',
        'evidence/lifecycle-log.md','evidence/model-usage.md','evidence/capability-usage.md'
    )
    foreach ($path in $required) {
        if (!(Test-Path -LiteralPath $path -PathType Leaf) -or (Get-Item -LiteralPath $path).Length -le 0) {
            throw "Missing or empty: $path"
        }
    }
    Write-Output ("PASS required files: {0}/{0}" -f $required.Count)
    $expectedHash = 'D9FB91A66F1E75B29AFDE3D0D2939D424F3DD963C769A4C9EF08D9704AC1507C'
    $actualHash = (Get-FileHash -LiteralPath 'PROJECT.md' -Algorithm SHA256).Hash
    if ($actualHash -ne $expectedHash -or (Get-Content -LiteralPath 'PROJECT.md' -Encoding utf8).Count -ne 335) {
        throw 'PROJECT.md differs from initial preserved snapshot; review source revision'
    }
    Write-Output 'PASS specification SHA256 and 335 lines'
    $rtm = Get-Content -LiteralPath 'docs/requirements-traceability.md' -Raw -Encoding utf8
    $reqIds = @([regex]::Matches($rtm, '(?m)^\| (RQ-\d{2}) P[01] \|') | ForEach-Object { $_.Groups[1].Value })
    $testIds = @([regex]::Matches($rtm, '\b(AT-\d{2})\b') | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique)
    $sources = Get-Content -LiteralPath 'docs/source-registry.md' -Raw -Encoding utf8
    $sourceIds = @([regex]::Matches($sources, '(?m)^\| (R\d+) \|') | ForEach-Object { $_.Groups[1].Value })
    $adr = Get-Content -LiteralPath 'docs/decision-log.md' -Raw -Encoding utf8
    $adrIds = @([regex]::Matches($adr, '(?m)^\| (ADR-\d{3}) \|') | ForEach-Object { $_.Groups[1].Value })
    function Assert-ExactSet($name, $actual, $expected) {
        if ($actual.Count -ne $expected.Count -or @($actual | Sort-Object -Unique).Count -ne $actual.Count -or
            @(Compare-Object -ReferenceObject ($expected | Sort-Object) -DifferenceObject ($actual | Sort-Object)).Count -ne 0) {
            throw "Invalid $name IDs"
        }
        Write-Output ("PASS {0}: {1} unique IDs" -f $name, $actual.Count)
    }
    Assert-ExactSet 'requirements' $reqIds @(1..19 | ForEach-Object { 'RQ-{0:00}' -f $_ })
    Assert-ExactSet 'acceptance IDs' $testIds @(1..19 | ForEach-Object { 'AT-{0:00}' -f $_ })
    Assert-ExactSet 'sources' $sourceIds @(1..43 | ForEach-Object { 'R{0}' -f $_ })
    Assert-ExactSet 'ADRs' $adrIds @(1..17 | ForEach-Object { 'ADR-{0:000}' -f $_ })
    # Check local Markdown links in key docs (external research links excluded).
    $linksChecked = 0
    foreach ($path in @('README.md','evidence/README.md')) {
        $body = Get-Content -LiteralPath $path -Raw -Encoding utf8
        $dir = Split-Path -Parent (Join-Path $root $path)
        foreach ($match in [regex]::Matches($body,'\[[^\]]+\]\(([^)]+)\)')) {
            $target = $match.Groups[1].Value
            if ($target -match '^https?://') { continue }
            if (!(Test-Path -LiteralPath (Join-Path $dir $target))) { throw "Missing local link in ${path}: $target" }
            $linksChecked++
        }
    }
    Write-Output "PASS local README links: $linksChecked"
    $projectChanges = git diff HEAD -- PROJECT.md
    if ($LASTEXITCODE -ne 0 -or $projectChanges) { throw 'PROJECT.md changed from original source commit' }
    Write-Output 'PASS source unchanged from Git HEAD'
    Write-Output 'PASS Phase 1 document checks only; no application tests or benchmarks executed.'
} finally {
    Pop-Location
}
