$file = "src\App.jsx"

if (!(Test-Path $file)) {
    Write-Host "ERROR: App.jsx not found."
    exit 1
}

$content = Get-Content $file -Raw

$importLine = 'import CytoscapeComponent from "react-cytoscapejs";'
$newImport = 'import IpdrNetwork from "./IpdrNetwork";'

if (!$content.Contains($importLine)) {
    Write-Host "ERROR: Cytoscape import not found."
    exit 1
}

if (!$content.Contains($newImport)) {
    $content = $content.Replace(
        $importLine,
        $importLine + "`r`n" + $newImport
    )
}

$pattern = '(?s)(\s*<section className="content-card">\s*<div className="section-heading">\s*<div>\s*<h2>\s*<Network size=\{19\} /> Unified investigation overview)'

$matches = [regex]::Matches($content, $pattern)

if ($matches.Count -ne 1) {
    Write-Host "ERROR: Could not uniquely locate Unified investigation overview."
    exit 1
}

$ipdrSection = @"
<section className="content-card">
  <div className="section-heading">
    <div>
      <h2><Network size={19} /> IPDR subscriber network</h2>
      <p>Subscriber-to-IP relationships and recorded data sessions.</p>
    </div>
    <span className="mode-label">
      {unified?.ipdr_subscriber_matches?.length ?? 0} IPDR SESSIONS
    </span>
  </div>

  <IpdrNetwork records={unified?.ipdr_subscriber_matches || []} />
</section>

"@

Copy-Item $file "$file.backup-before-ipdr" -Force

$content = [regex]::Replace(
    $content,
    $pattern,
    [System.Text.RegularExpressions.MatchEvaluator]{
        param($match)
        return $ipdrSection + $match.Value
    },
    1
)

Set-Content -Path $file -Value $content -Encoding utf8

Write-Host ""
Write-Host "SUCCESS: IPDR network connected!"
Write-Host "Backup created: src\App.jsx.backup-before-ipdr"
