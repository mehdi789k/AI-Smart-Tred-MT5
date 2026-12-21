[CmdletBinding()]
param(
    [ValidateSet('Check', 'Start', 'Stop', 'Install', 'Guide', 'StartApi', 'StartWorker', 'StartWeb', 'StartAll', 'StartLiveWorker', 'Status', 'Open', 'Register')]
    [string]$Action = 'Check',
    [switch]$Register
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
$Logs = Join-Path $Root 'logs'
if (-not (Test-Path $Logs)) {
    New-Item -ItemType Directory -Path $Logs | Out-Null
}
$LogFile = Join-Path $Logs 'runtime.log'
$VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
$WebDir = Join-Path $Root 'web'
$TaskName = 'AI Smart MT5 Stack'

function Write-Log {
    param([string]$Message)
    $line = '{0} {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
    Write-Host $line
}

function Test-Port {
    param([int]$Port)
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Wait-Ready {
    param([int]$TimeoutSeconds = 60)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/ready' -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -eq 200) {
                return $true
            }
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    return $false
}

function Start-RecordedProcess {
    param(
        [string]$Name,
        [string]$FilePath,
        [string]$Arguments,
        [string]$WorkingDirectory,
        [string]$StdOut,
        [string]$StdErr
    )
    $out = Join-Path $Logs $StdOut
    $err = Join-Path $Logs $StdErr
    $process = Start-Process -FilePath $FilePath -ArgumentList $Arguments -WorkingDirectory $WorkingDirectory `
        -RedirectStandardOutput $out -RedirectStandardError $err -WindowStyle Hidden
    Write-Log "started $Name (PID $($process.Id))"
}

function Get-WorkerProcesses {
    $processes = Get-CimInstance -ClassName Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" -ErrorAction SilentlyContinue
    return @($processes | Where-Object { $_.CommandLine -match 'workers\.(live_)?runtime' })
}

function Get-WorkerKinds {
    $processes = Get-WorkerProcesses
    $workerPids = @($processes | ForEach-Object { [int]$_.ProcessId })
    $owners = @($processes | Where-Object { $workerPids -notcontains [int]$_.ParentProcessId })
    $children = @($processes | Where-Object { $workerPids -contains [int]$_.ParentProcessId })
    $live = @($owners | Where-Object { $_.CommandLine -match 'workers\.live_runtime' })
    $paper = @($owners | Where-Object {
            $_.CommandLine -match 'workers\.runtime' -and
            $_.CommandLine -notmatch 'workers\.live_runtime'
        })
    return [pscustomobject]@{
        Live = $live.Count
        Paper = $paper.Count
        Owners = $owners.Count
        Children = $children.Count
        Total = $processes.Count
    }
}

function Test-WorkerRunning {
    return @(Get-WorkerProcesses).Count -gt 0
}

function Start-Api {
    if (Test-Port -Port 8000) {
        Write-Log 'API already listening on 8000'
        return $true
    }
    if (-not (Test-Path $VenvPython)) {
        Write-Log 'ERROR: .venv\Scripts\python.exe not found; run --install first'
        return $false
    }
    Start-RecordedProcess -Name 'API' -FilePath $VenvPython `
        -Arguments '-m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000' `
        -WorkingDirectory $Root -StdOut 'api.out' -StdErr 'api.err'
    if (Wait-Ready -TimeoutSeconds 60) {
        Write-Log 'API ready on http://127.0.0.1:8000'
        return $true
    }
    Write-Log 'ERROR: API did not become ready; see logs/api.err'
    return $false
}

function Start-Worker {
    Remove-ShutdownFlag
    $kinds = Get-WorkerKinds
        if ($kinds.Owners -gt 1) {
            Write-Log "ERROR: multiple worker owners are running (paper=$($kinds.Paper), live=$($kinds.Live), children=$($kinds.Children)); refusing to start a new worker"
            return $false
        }
        if ($kinds.Live -gt 0) {
            Write-Log 'live worker is running; use --stop or --start-live'
            return $false
        }
        if ($kinds.Paper -gt 0) {
            Write-Log "paper worker already running (owners=$($kinds.Owners), children=$($kinds.Children))"
            return $true
        }
    if (-not (Test-Path $VenvPython)) {
        Write-Log 'ERROR: .venv\Scripts\python.exe not found; run --install first'
        return $false
    }
    Start-RecordedProcess -Name 'Worker' -FilePath $VenvPython `
        -Arguments '-m','workers.runtime','--interval','60','--sync' `
        -WorkingDirectory (Join-Path $Root 'backend') -StdOut 'worker.out' -StdErr 'worker.err'
    $deadline = (Get-Date).AddSeconds(8)
    while ((Get-Date) -lt $deadline) {
        $kinds = Get-WorkerKinds
                if ($kinds.Owners -eq 1 -and $kinds.Paper -eq 1) {
                    Write-Log "paper worker running (1 owner, $($kinds.Children) child; DB lock protects duplicate cycles)"
                    return $true
                }
        Start-Sleep -Milliseconds 500
    }
    Write-Log 'ERROR: paper worker did not stay running; see logs/worker.err'
    return $false
}

function Start-LiveWorker {
    Remove-ShutdownFlag
    if (-not (Get-Process -Name terminal64 -ErrorAction SilentlyContinue)) {
        Write-Log 'ERROR: MT5 terminal64 is not running; start the terminal/account first'
        return $false
    }
    $check = & $VenvPython -c "import sys; sys.path.insert(0, r'$Root\backend'); from app.core.config import get_settings; from app.services.risk.live_config import live_execution_gate; g=live_execution_gate(get_settings()); print('allowed=' + str(g.allowed).lower() + ' code=' + g.code)" 2>$null
    if ("$check" -notmatch 'allowed=true') {
        Write-Log "ERROR: live gate is not allowed: $check"
        return $false
    }
    if (-not (Test-Path $VenvPython)) {
        Write-Log 'ERROR: .venv\Scripts\python.exe not found; run --install first'
        return $false
    }
    $kinds = Get-WorkerKinds
        if ($kinds.Total -gt 0) {
            Write-Log "stopping existing worker(s) (paper=$($kinds.Paper), live=$($kinds.Live)) to switch to live"
            if (-not (Stop-Worker)) {
                Write-Log 'ERROR: could not stop existing worker(s)'
                return $false
            }
            Start-Sleep -Seconds 1
        }
    Start-RecordedProcess -Name 'LiveWorker' -FilePath $VenvPython `
        -Arguments '-m','workers.live_runtime','--interval','60' `
        -WorkingDirectory (Join-Path $Root 'backend') -StdOut 'live_worker.out' -StdErr 'live_worker.err'
    $deadline = (Get-Date).AddSeconds(10)
    while ((Get-Date) -lt $deadline) {
        $kinds = Get-WorkerKinds
                if ($kinds.Owners -eq 1 -and $kinds.Live -eq 1) {
                    Write-Log "live worker running (1 owner, $($kinds.Children) child; paper worker stopped)"
                    return $true
                }
        Start-Sleep -Milliseconds 500
    }
    Write-Log 'ERROR: live worker did not stay running; see logs/live_worker.err'
    return $false
}

function Start-Web {
    if (Test-Port -Port 4173) {
        Write-Log 'web already listening on 4173'
        return $true
    }
    if (-not (Test-Path (Join-Path $WebDir 'dist'))) {
        Write-Log 'ERROR: web/dist missing; run --install first'
        return $false
    }
    $npmCommand = Get-Command npm -ErrorAction Stop
    $npm = $npmCommand.Source
    if ($npm -like '*.ps1') {
        $npm = Join-Path (Split-Path $npm) 'npm.cmd'
    }
    if (-not (Test-Path $npm)) {
        $npm = 'npm.cmd'
    }
    Start-RecordedProcess -Name 'Web' -FilePath $npm `
        -Arguments 'run','preview','--','--host','127.0.0.1','--port','4173' `
        -WorkingDirectory $WebDir -StdOut 'web.out' -StdErr 'web.err'
    $deadline = (Get-Date).AddSeconds(15)
    while ((Get-Date) -lt $deadline) {
        if (Test-Port -Port 4173) {
            Write-Log 'web ready on http://127.0.0.1:4173'
            return $true
        }
        Start-Sleep -Milliseconds 500
    }
    Write-Log 'ERROR: web did not listen on 4173; see logs/web.err'
    return $false
}

function Stop-Port {
    param([int]$Port)
    $pids = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($procId in $pids) {
        if ($procId -gt 0) {
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
            Write-Log "stopped process on port $Port (PID $procId)"
        }
    }
}

function New-ShutdownFlag {
    $runtime = Join-Path $Root 'runtime'
    if (-not (Test-Path $runtime)) {
        New-Item -ItemType Directory -Path $runtime | Out-Null
    }
    Set-Content -Path (Join-Path $runtime 'shutdown.flag') -Value (Get-Date -Format 'o') -Encoding UTF8
    Write-Log 'shutdown flag set; workers will finish the current cycle'
}

function Remove-ShutdownFlag {
    Remove-Item -Path (Join-Path $Root 'runtime\shutdown.flag') -ErrorAction SilentlyContinue
}

function Wait-WorkersStopped {
    param([int]$TimeoutSeconds = 20)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (@(Get-WorkerProcesses).Count -eq 0) {
            return $true
        }
        Start-Sleep -Milliseconds 500
    }
    return @(Get-WorkerProcesses).Count -eq 0
}

function Stop-Worker {
    param([int]$TimeoutSeconds = 20)
    New-ShutdownFlag
    if (Wait-WorkersStopped -TimeoutSeconds $TimeoutSeconds) {
        Remove-ShutdownFlag
        Write-Log 'worker stopped gracefully (current cycle committed)'
        return $true
    }
    $processes = Get-CimInstance -ClassName Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" -ErrorAction SilentlyContinue
    $targets = @($processes | Where-Object { $_.CommandLine -match 'workers\.(live_)?runtime' })
    foreach ($process in $targets) {
        Stop-Process -Id $process.ProcessId -Force -ErrorAction SilentlyContinue
        Write-Log "force fallback: stopped worker (PID $($process.ProcessId)) after graceful timeout"
    }
    Remove-ShutdownFlag
    $remaining = @(Get-WorkerProcesses)
    if ($remaining.Count -gt 0) {
        Write-Log "ERROR: worker still running after force fallback ($($remaining.Count))"
        return $false
    }
    Write-Log 'worker stopped after graceful timeout/force fallback'
    return $true
}

function Stop-All {
    $oldEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        New-ShutdownFlag
        schtasks /Change /TN $TaskName /DISABLE 2>$null | Out-Null
        if (-not (Stop-Worker -TimeoutSeconds 20)) {
            Write-Log 'WARN: worker did not stop gracefully; continuing with port/process cleanup'
        }
        schtasks /End /TN $TaskName 2>$null | Out-Null
        schtasks /Delete /TN $TaskName /F 2>$null | Out-Null
    } finally {
        $ErrorActionPreference = $oldEap
    }
    Stop-Port -Port 4173
    Stop-Port -Port 8000
    Start-Sleep -Seconds 1
    $remaining = @()
    if (Test-Port -Port 4173) { $remaining += 'web:4173' }
    if (Test-Port -Port 8000) { $remaining += 'api:8000' }
    if (Test-WorkerRunning) { $remaining += 'worker' }
    if ($remaining.Count -gt 0) {
        Write-Log "WARN: still running: $($remaining -join ', ')"
        return $false
    }
    Write-Log 'stop complete; data/backups were not touched'
    return $true
}

function Check-All {
    $script:failures = 0
    function Check-Item {
        param([string]$Name, [bool]$Ok, [string]$Detail = '')
        if ($Ok) {
            Write-Host ("[OK]   {0} {1}" -f $Name, $Detail)
        } else {
            Write-Host ("[FAIL] {0} {1}" -f $Name, $Detail)
            $script:failures++
        }
    }

    Check-Item 'Python venv' (Test-Path $VenvPython) $VenvPython
    $pyVersion = ''
    if (Test-Path $VenvPython) {
        $pyVersion = (& $VenvPython -c "import sys; print(str(sys.version_info.major) + '.' + str(sys.version_info.minor))" 2>$null)
    }
    Check-Item 'Python version' ($pyVersion -in @('3.13', '3.14')) "$pyVersion"
    Check-Item 'Node/npm' ([bool](Get-Command npm -ErrorAction SilentlyContinue)) ''
    Check-Item 'PostgreSQL port' (Test-Port -Port 5432) 'localhost:5432'
    if (Get-Process -Name terminal64 -ErrorAction SilentlyContinue) {
        Check-Item 'MT5 terminal' $true 'terminal64.exe'
    } else {
        Write-Host '[WARN] MT5 terminal64 is not running (needed for live; paper can start)'
    }
    $oldEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $current = & $VenvPython -m alembic -c alembic.ini current 2>$null
    } finally {
        $ErrorActionPreference = $oldEap
    }
    Check-Item 'Migrations head' ($current -match '\(head\)') 'alembic current'
    Check-Item 'Web build' (Test-Path (Join-Path $WebDir 'dist')) 'web/dist'
    if (Test-Port -Port 8000) {
        Write-Host '[OK]   API is listening on 8000'
        try {
            $ready = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/ready' -UseBasicParsing -TimeoutSec 3
            Check-Item 'API /ready' ($ready.StatusCode -eq 200) "HTTP $($ready.StatusCode)"
        } catch {
            Check-Item 'API /ready' $false $_.Exception.Message
        }
    } else {
        Write-Host '[WARN] API is not running (start with option 3)'
    }
    if (Test-Port -Port 4173) {
        Write-Host '[OK]   Web preview is listening on 4173'
    } else {
        Write-Host '[WARN] Web preview is not running (start with option 3)'
    }
    $kinds = Get-WorkerKinds
        if ($kinds.Owners -gt 1) {
            Check-Item 'Worker ownership' $false "multiple owners (paper=$($kinds.Paper), live=$($kinds.Live), children=$($kinds.Children))"
        } elseif ($kinds.Owners -eq 1) {
            if ($kinds.Live -eq 1) {
                Check-Item 'Worker' $true "Live worker running (1 owner, $($kinds.Children) child)"
            } else {
                Check-Item 'Worker' $true "Paper worker running (1 owner, $($kinds.Children) child)"
            }
        } elseif ($kinds.Total -gt 0) {
            Check-Item 'Worker ownership' $false "orphan worker processes (owners=0, total=$($kinds.Total))"
        } else {
            Write-Host '[WARN] No worker is running (start with option 3)'
        }
    if (Test-Path (Join-Path $Root '.env')) {
        Write-Host '[OK]   .env present'
    } else {
        Write-Host '[WARN] .env missing; run --install (it copies .env.example) or create it'
    }
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        if ($task) {
            Write-Host '[OK]   Logon task registered: AI Smart MT5 Stack'
            $actionArgs = $task.Actions[0].Arguments
            $quotedPath = '"' + $PSCommandPath.Replace('"', '\"') + '"'
            if ($actionArgs -notmatch ('-File\s+' + [regex]::Escape($quotedPath))) {
                Write-Host '[WARN] Logon task action does not quote the script path; re-register with an elevated --install/--register'
            }
        } else {
            Write-Host '[WARN] Logon task not registered; run --install with elevation or --register (manual --start works)'
        }
    $backupDir = Join-Path $Root 'backups'
    if (Test-Path $backupDir) {
        $latest = Get-ChildItem -Path $backupDir -Filter *.dump -File -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if ($latest) {
            $ageHours = [math]::Round(((Get-Date) - $latest.LastWriteTime).TotalHours, 1)
            if ($ageHours -le 26) {
                Write-Host "[OK]   Latest backup: $($latest.Name) (${ageHours}h old)"
            } else {
                Write-Host "[WARN] Latest backup is ${ageHours}h old (target <=26h)"
            }
        } else {
            Write-Host '[WARN] No backup dump found in backups; run a backup/restore drill'
        }
    } else {
        Write-Host '[WARN] backups directory missing'
    }

    if ($script:failures -gt 0) {
        Write-Log "check failed with $($script:failures) error(s)"
        return 2
    }
    Write-Log 'check passed'
    return 0
}

function New-VenvIfMissing {
    if (Test-Path $VenvPython) { return $true }
    $baseExe = $null
    $baseArgs = @()
    $pyCmd = Get-Command py -ErrorAction SilentlyContinue
    if ($pyCmd) {
        foreach ($spec in @('-3.14', '-3.13')) {
            & py $spec -c "import sys; raise SystemExit(0 if (3,13) <= sys.version_info[:2] < (3,15) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) { $baseExe = 'py'; $baseArgs = @($spec); break }
        }
    }
    if (-not $baseExe) {
        $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
        if ($pythonCmd) {
            & python -c "import sys; raise SystemExit(0 if (3,13) <= sys.version_info[:2] < (3,15) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) { $baseExe = 'python'; $baseArgs = @() }
        }
    }
    if (-not $baseExe) {
        Write-Log 'ERROR: Python 3.13/3.14 not found; install one and retry'
        return $false
    }
    Write-Log "creating virtual environment with $baseExe $($baseArgs -join ' ')"
    & $baseExe @baseArgs -m venv (Join-Path $Root '.venv')
    if ($LASTEXITCODE -ne 0) {
        Write-Log 'ERROR: python -m venv failed; install Python 3.13/3.14 and retry'
        return $false
    }
    return $true
}

function Register-Task {
    try {
        $action = New-ScheduledTaskAction -Execute 'powershell.exe' `
                    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$($PSCommandPath)`" -Action StartAll"
        $trigger = New-ScheduledTaskTrigger -AtLogOn
        $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
            -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
        Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
        Write-Log "registered logon task $TaskName (restart on failure x3)"
        return $true
    } catch {
        Write-Log "ERROR: could not register scheduled task: $($_.Exception.Message)"
        return $false
    }
}

function Install-All {
    $ErrorActionPreference = 'Continue'
    if (-not (New-VenvIfMissing)) { return 2 }

    Write-Log 'pip upgrade'
    $out = & $VenvPython -m pip install --upgrade pip 2>&1
    $code = $LASTEXITCODE
    $out | ForEach-Object { Write-Host $_ }
    $out | Add-Content -Path $LogFile -Encoding UTF8
    if ($code -ne 0) { Write-Log 'ERROR: pip upgrade failed'; return 2 }

    Write-Log 'pip install -e .[dev,mt5]'
    $out = & $VenvPython -m pip install -e ".[dev,mt5]" 2>&1
    $code = $LASTEXITCODE
    $out | ForEach-Object { Write-Host $_ }
    $out | Add-Content -Path $LogFile -Encoding UTF8
    if ($code -ne 0) { Write-Log 'ERROR: pip install failed; inspect the output above'; return 2 }

    Push-Location $WebDir
    try {
        Write-Log 'npm install'
        $out = & npm install 2>&1
        $code = $LASTEXITCODE
        $out | ForEach-Object { Write-Host $_ }
        $out | Add-Content -Path $LogFile -Encoding UTF8
        if ($code -ne 0) { Write-Log 'ERROR: npm install failed'; return 2 }

        Write-Log 'npm run build'
        $out = & npm run build 2>&1
        $code = $LASTEXITCODE
        $out | ForEach-Object { Write-Host $_ }
        $out | Add-Content -Path $LogFile -Encoding UTF8
        if ($code -ne 0) { Write-Log 'ERROR: web build failed'; return 2 }
    } finally {
        Pop-Location
    }

    Write-Log 'alembic upgrade head'
    $out = & $VenvPython -m alembic -c alembic.ini upgrade head 2>&1
    $code = $LASTEXITCODE
    $out | ForEach-Object { Write-Host $_ }
    $out | Add-Content -Path $LogFile -Encoding UTF8
    if ($code -ne 0) { Write-Log 'ERROR: alembic upgrade failed'; return 2 }

    $envFile = Join-Path $Root '.env'
    if (-not (Test-Path $envFile)) {
        Copy-Item (Join-Path $Root '.env.example') $envFile
        Write-Log 'created .env from .env.example; fill DATABASE_URL/MT5 values before start'
    } else {
        Write-Log '.env exists (not overwritten)'
    }

    if ($Register) {
        if (-not (Register-Task)) {
            Write-Log 'install/update complete; logon registration needs elevation/permissions (run --register elevated or schtasks manually)'
            return 5
        }
    }
    Write-Log 'install/update complete'
    return 0
}

function Start-Runtime {
    $ok = $true
    if (-not (Start-Api)) { $ok = $false }
    if (-not (Start-Worker)) { $ok = $false }
    if (-not (Start-Web)) { $ok = $false }
    if ($ok) { Write-Log 'start complete'; return $true }
    Write-Log 'start completed with errors'
    return $false
}

function Status-All {
    $ok = $true
    if (Test-Port -Port 8000) {
        try {
            $ready = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/ready' -UseBasicParsing -TimeoutSec 3
            if ($ready.StatusCode -eq 200) {
                Write-Host '[OK]   API is listening on 8000 (/ready 200)'
            } else {
                Write-Host "[--]   API is listening but /ready is $($ready.StatusCode)"
                $ok = $false
            }
        } catch {
            Write-Host "[--]   API port 8000 is open but /ready failed: $($_.Exception.Message)"
            $ok = $false
        }
    } else {
        Write-Host '[--]   API is not running (start with option 3 or --start)'
        $ok = $false
    }
    if (Test-Port -Port 4173) {
        Write-Host '[OK]   Web preview is listening on 4173'
    } else {
        Write-Host '[--]   Web preview is not running (start with option 3 or --start)'
        $ok = $false
    }
    $kinds = Get-WorkerKinds
        if ($kinds.Owners -gt 1) {
            Write-Host "[FAIL] Multiple worker owners are running (paper=$($kinds.Paper), live=$($kinds.Live), children=$($kinds.Children))"
            $ok = $false
        } elseif ($kinds.Owners -eq 1) {
            if ($kinds.Live -eq 1) {
                Write-Host "[OK]   Live worker is running (1 owner, $($kinds.Children) child)"
            } else {
                Write-Host "[OK]   Paper worker is running (1 owner, $($kinds.Children) child)"
            }
        } elseif ($kinds.Total -gt 0) {
            Write-Host "[FAIL] Orphan worker processes (owners=0, total=$($kinds.Total))"
            $ok = $false
        } else {
            Write-Host '[--]   No worker is running (start with option 3 or --start)'
            $ok = $false
        }
    if ($ok) { Write-Log 'status: all running'; return 0 }
    Write-Log 'status: not all running'
    return 3
}

function Open-Web {
    if (-not (Start-Runtime)) { return 3 }
    Start-Process 'http://127.0.0.1:4173'
    Write-Log 'opened http://127.0.0.1:4173'
    return 0
}

switch ($Action) {
    'Check' { exit (Check-All) }
    'Start' { if (Start-Runtime) { exit 0 } else { exit 3 } }
    'Stop' { if (Stop-All) { exit 0 } else { exit 4 } }
    'Install' { exit (Install-All) }
    'Guide' {
        Write-Host "README: $(Join-Path $Root 'README.md')"
        Write-Host "Runbook: $(Join-Path $Root 'docs\runbook.md')"
        Write-Host "Plan: $(Join-Path $Root '.hermes\plans\2026-12-16_073227-mt5-daily-use-hardening.md')"
        exit 0
    }
    'StartApi' { if (Start-Api) { exit 0 } else { exit 3 } }
    'StartWorker' { if (Start-Worker) { exit 0 } else { exit 3 } }
    'StartWeb' { if (Start-Web) { exit 0 } else { exit 3 } }
    'StartAll' { if (Start-Runtime) { exit 0 } else { exit 3 } }
    'StartLiveWorker' { if (Start-LiveWorker) { exit 0 } else { exit 3 } }
    'Status' { exit (Status-All) }
    'Open' { exit (Open-Web) }
    'Register' { if (Register-Task) { exit 0 } else { exit 5 } }
    default { Write-Host "Unknown action: $Action"; exit 2 }
}