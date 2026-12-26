$ErrorActionPreference = "Stop"
$ServerStarted = $false

$Project = Split-Path -Parent $PSScriptRoot
$Pg = Join-Path $Project "standalone\postgresql"
$Bin = Join-Path $Pg "bin"
$AppData = Join-Path $env:LOCALAPPDATA "AIInvestigationSystem"
$Data = Join-Path $AppData "postgres-data"
$SecretFile = Join-Path $AppData "database-password.dpapi"
$Port = 55440
$Database = "investigation_db"
$AppRole = "investigation_app"
$OwnerRole = "investigation_owner"

function Require-ExitCode($Message) {
    if ($LASTEXITCODE -ne 0) {
        throw $Message
    }
}

try {
    foreach ($file in @("initdb.exe", "pg_ctl.exe", "psql.exe", "createdb.exe")) {
        if (!(Test-Path (Join-Path $Bin $file))) {
            throw "Missing PostgreSQL executable: $file"
        }
    }

    if (!(Test-Path (Join-Path $Project "database\001_phase1.sql"))) {
        throw "Migration files were not found."
    }

    if (Test-Path $Data) {
        throw "Database directory already exists. Refusing to overwrite it: $Data"
    }

    New-Item -ItemType Directory -Force $AppData | Out-Null

    $CurrentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    icacls $AppData /inheritance:r /grant:r "${CurrentUser}:(OI)(CI)F" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not secure application data directory." }

    $OwnerPassword = [guid]::NewGuid().ToString("N") + "Aa9!"
    $AppPassword = [guid]::NewGuid().ToString("N") + "Bb8!"

    $TempPasswordFile = Join-Path $AppData ("pg-init-" + [guid]::NewGuid().ToString("N") + ".txt")
    [IO.File]::WriteAllText(
        $TempPasswordFile,
        $OwnerPassword,
        [Text.UTF8Encoding]::new($false)
    )

    Write-Host "Initializing private UTF-8 PostgreSQL database..."

    & "$Bin\initdb.exe" -D "$Data" -U $OwnerRole `
        --pwfile="$TempPasswordFile" `
        --encoding=UTF8 --locale=C `
        --auth-local=scram-sha-256 `
        --auth-host=scram-sha-256 `
        --no-instructions

    Require-ExitCode "PostgreSQL initialization failed."
    Remove-Item $TempPasswordFile -Force
    $TempPasswordFile = $null

    Write-Host "Starting private PostgreSQL instance..."

    $ServerStarted = $true
    & "$Bin\pg_ctl.exe" -D "$Data" `
        -o "-h 127.0.0.1 -p $Port" -w start

    Require-ExitCode "PostgreSQL startup failed."

    $env:PGPASSWORD = $OwnerPassword

    & "$Bin\createdb.exe" -h 127.0.0.1 -p $Port `
        -U $OwnerRole -E UTF8 -T template0 $Database

    Require-ExitCode "Database creation failed."

    Write-Host "Creating restricted application role..."

    $RoleSQLFile = Join-Path $AppData "create-runtime-role.sql"
    $CreateRoleSQL = "CREATE ROLE $AppRole LOGIN PASSWORD '$AppPassword' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;"
    [IO.File]::WriteAllText($RoleSQLFile, $CreateRoleSQL, [Text.UTF8Encoding]::new($false))

    & "$Bin\psql.exe" -h 127.0.0.1 -p $Port `
        -U $OwnerRole -d $Database -v ON_ERROR_STOP=1 -f $RoleSQLFile

    Require-ExitCode "Application role creation failed."
    Remove-Item $RoleSQLFile -Force
    $RoleSQLFile = $null

    Require-ExitCode "Application role creation failed."

    & "$Bin\psql.exe" -h 127.0.0.1 -p $Port `
        -U $OwnerRole -d $Database -v ON_ERROR_STOP=1 `
        -c "REVOKE ALL ON DATABASE $Database FROM PUBLIC; GRANT CONNECT ON DATABASE $Database TO $AppRole; REVOKE CREATE ON SCHEMA public FROM PUBLIC; GRANT USAGE ON SCHEMA public TO $AppRole;"

    Require-ExitCode "Database permissions configuration failed."

    Write-Host "Applying database migrations..."

    for ($i = 1; $i -le 9; $i++) {
        $migration = Get-ChildItem (Join-Path $Project "database") -Filter ("{0:D3}_*.sql" -f $i) | Select-Object -First 1

        if (!$migration) {
            throw "Migration $i is missing."
        }

        Write-Host "Applying $($migration.Name)..."

        & "$Bin\psql.exe" -h 127.0.0.1 -p $Port `
            -U $OwnerRole -d $Database -v ON_ERROR_STOP=1 `
            -f $migration.FullName

        Require-ExitCode "Migration failed: $($migration.Name)"
    }

    $PermissionMigration = Join-Path $Project "database\010_runtime_permissions.sql"
    if (!(Test-Path $PermissionMigration)) {
        throw "Runtime permissions migration 010 is missing."
    }

    & "$Bin\psql.exe" -h 127.0.0.1 -p $Port `
        -U $OwnerRole -d $Database -v ON_ERROR_STOP=1 `
        -f $PermissionMigration

    Require-ExitCode "Runtime permissions migration failed."

    $EncryptedPassword = ConvertFrom-SecureString (ConvertTo-SecureString $AppPassword -AsPlainText -Force)
    [IO.File]::WriteAllText($SecretFile, $EncryptedPassword, [Text.UTF8Encoding]::new($false))

    Write-Host ""
    Write-Host "PRIVATE DATABASE PROVISIONED SUCCESSFULLY." -ForegroundColor Green
    Write-Host "Database: $Database"
    Write-Host "Port: $Port"
    Write-Host "Runtime password stored using Windows DPAPI."
    Write-Host "Owner password will not be saved."

}
catch {
    Write-Host ""
    Write-Host "PROVISIONING FAILED: $($_.Exception.Message)" -ForegroundColor Red
    throw
}
finally {
    if ($ServerStarted) {
        & "$Bin\pg_ctl.exe" -D "$Data" -m fast -w stop
        $ServerStarted = $false
    }
    $env:PGPASSWORD = $null
    if ($RoleSQLFile -and (Test-Path $RoleSQLFile)) {
        Remove-Item $RoleSQLFile -Force
    }
    if ($TempPasswordFile -and (Test-Path $TempPasswordFile)) {
        Remove-Item $TempPasswordFile -Force
    }
    $OwnerPassword = $null
    $AppPassword = $null
}






