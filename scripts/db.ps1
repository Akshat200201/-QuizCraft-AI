<#
.SYNOPSIS
  Manage the project-local PostgreSQL used for non-Docker development.

.DESCRIPTION
  Uses portable PostgreSQL binaries in .local\pgsql (git-ignored) and a data
  directory in .local\pgdata. The server listens on 127.0.0.1 only.

  init    Create the cluster, the app role and the quizcraft / quizcraft_test databases.
  start   Start the server (logs to .local\pg.log).
  stop    Stop the server (fast shutdown).
  status  Show whether the server is running.
  psql    Open psql as the app role on the main database.

  Development-only credentials: role quizcraft / password quizcraft. Never reuse elsewhere.

.EXAMPLE
  ./scripts/db.ps1 init; ./scripts/db.ps1 start
#>
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("init", "start", "stop", "status", "psql")]
    [string]$Command,
    [int]$Port = 5432
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$bin = Join-Path $root ".local\pgsql\bin"
$data = Join-Path $root ".local\pgdata"
$log = Join-Path $root ".local\pg.log"

if (-not (Test-Path (Join-Path $bin "pg_ctl.exe"))) {
    Write-Error "PostgreSQL binaries not found in $bin. See README 'Local PostgreSQL (no Docker)'."
}

$AppRole = "quizcraft"
$AppPassword = "quizcraft"

function Invoke-PgCtl([string[]]$PgArgs) {
    # pg_ctl's postmaster child inherits stdout handles, which keeps a calling
    # terminal/pipe open forever on Windows. Run it hidden and wait for pg_ctl only.
    $proc = Start-Process -FilePath (Join-Path $bin "pg_ctl.exe") -ArgumentList $PgArgs `
        -WindowStyle Hidden -PassThru
    $null = $proc.Handle  # cache the handle so ExitCode is available after exit
    $proc.WaitForExit()
    if ($proc.ExitCode -ne 0) { throw "pg_ctl $($PgArgs[0]) failed (exit $($proc.ExitCode)); see $log" }
}

function Invoke-Psql([string]$Database, [string]$Sql) {
    $env:PGPASSWORD = "postgres"
    & (Join-Path $bin "psql.exe") -h 127.0.0.1 -p $Port -U postgres -d $Database -v ON_ERROR_STOP=1 -q -c $Sql
    if ($LASTEXITCODE -ne 0) { throw "psql failed: $Sql" }
}

switch ($Command) {
    "init" {
        if (Test-Path (Join-Path $data "PG_VERSION")) {
            Write-Output "Cluster already initialised at $data"
            break
        }
        $pwFile = New-TemporaryFile
        try {
            Set-Content -Path $pwFile -Value "postgres" -NoNewline -Encoding ascii
            & (Join-Path $bin "initdb.exe") -D $data -U postgres --pwfile=$pwFile `
                --auth-local=scram-sha-256 --auth-host=scram-sha-256 -E UTF8 --locale=C
            if ($LASTEXITCODE -ne 0) { throw "initdb failed" }
        }
        finally { Remove-Item $pwFile -Force }

        # Listen on loopback only.
        Add-Content -Path (Join-Path $data "postgresql.conf") -Value "`nlisten_addresses = '127.0.0.1'`nport = $Port`n"

        Invoke-PgCtl @("start", "-D", "`"$data`"", "-l", "`"$log`"", "-w")
        Invoke-Psql "postgres" "CREATE ROLE $AppRole LOGIN PASSWORD '$AppPassword';"
        Invoke-Psql "postgres" "CREATE DATABASE quizcraft OWNER $AppRole;"
        Invoke-Psql "postgres" "CREATE DATABASE quizcraft_test OWNER $AppRole;"
        Write-Output "Initialised. Server is running on 127.0.0.1:$Port (databases: quizcraft, quizcraft_test)."
    }
    "start" {
        Invoke-PgCtl @("start", "-D", "`"$data`"", "-l", "`"$log`"", "-w")
        Write-Output "PostgreSQL running on 127.0.0.1:$Port"
    }
    "stop" {
        Invoke-PgCtl @("stop", "-D", "`"$data`"", "-m", "fast", "-w")
        Write-Output "PostgreSQL stopped"
    }
    "status" {
        & (Join-Path $bin "pg_ctl.exe") -D $data status
    }
    "psql" {
        $env:PGPASSWORD = $AppPassword
        & (Join-Path $bin "psql.exe") -h 127.0.0.1 -p $Port -U $AppRole -d quizcraft
    }
}
