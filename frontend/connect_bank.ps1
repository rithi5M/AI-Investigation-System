$file = "src\App.jsx"
$content = Get-Content $file -Raw

# Add import
$newImport = 'import BankNetwork from "./BankNetwork";'
$importLine = 'import IpdrNetwork from "./IpdrNetwork";'

if (!$content.Contains($newImport)) {
    if (!$content.Contains($importLine)) {
        Write-Host "ERROR: IPDR import not found."
        exit 1
    }

    $content = $content.Replace(
        $importLine,
        $importLine + "`r`n" + $newImport
    )
}

# Prevent duplicate insertion
if ($content.Contains("<BankNetwork records=")) {
    Write-Host "Bank network section already exists."
    exit 0
}

# Find the unified overview section
$marker = '<Network size={19} /> Unified investigation overview'
$index = $content.IndexOf($marker)

if ($index -lt 0) {
    Write-Host "ERROR: Unified overview heading not found."
    exit 1
}

$sectionStart = $content.LastIndexOf(
    '<section className="content-card">',
    $index
)

if ($sectionStart -lt 0) {
    Write-Host "ERROR: Could not locate overview section."
    exit 1
}

$bankSection = @"
<section className="content-card">
  <div className="section-heading">
    <div>
      <h2><Network size={19} /> Bank transaction network</h2>
      <p>Account-to-account relationships from recorded transactions.</p>
    </div>
    <span className="mode-label">
      {unified?.bank_transactions?.length ?? 0} TRANSACTIONS
    </span>
  </div>

  <BankNetwork records={unified?.bank_transactions || []} />
</section>

"@

Copy-Item $file "$file.backup-before-bank" -Force

$content = $content.Insert($sectionStart, $bankSection)

Set-Content -Path $file -Value $content -Encoding utf8

Write-Host "SUCCESS: Bank network connected!"
Write-Host "Backup created: src\App.jsx.backup-before-bank"
