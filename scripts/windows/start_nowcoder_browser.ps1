#Requires -Version 5.1
# Starts the dedicated Chrome (own profile, CDP debug port) and the InterviewCoach Browser Runtime.
# Usage:
#   .\scripts\windows\start_nowcoder_browser.ps1           # start everything
#   .\scripts\windows\start_nowcoder_browser.ps1 -Status   # probe endpoints
#   .\scripts\windows\start_nowcoder_browser.ps1 -Stop     # stop what this script started
param(
    [string]$ChromePath,
    [int]$ChromePort = 0,
    [int]$ProxyPort = 0,
    [switch]$Stop,
    [switch]$Status
)

$ErrorActionPreference = 'Stop'

function Fail([string]$Message) {
    Write-Host "ERROR: $Message" -ForegroundColor Red
    exit 1
}

function Probe-Http([string]$Url, [int]$TimeoutSec = 3) {
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec $TimeoutSec
        return $response.Content
    } catch {
        return $null
    }
}

function Test-PortOpen([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $result = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
        if (-not $result.AsyncWaitHandle.WaitOne(1000, $false)) { return $false }
        $client.EndConnect($result)
        return $true
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

if ($ChromePort -le 0) {
    if ($env:INTERVIEW_CHROME_PORTS) {
        $ChromePort = [int](($env:INTERVIEW_CHROME_PORTS -split ',')[0].Trim())
    } else {
        $ChromePort = 9222
    }
}
if ($ProxyPort -le 0) {
    if ($env:INTERVIEW_BROWSER_PROXY_PORT) {
        $ProxyPort = [int]$env:INTERVIEW_BROWSER_PROXY_PORT
    } else {
        $ProxyPort = 3457
    }
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$runtimeScript = Join-Path $repoRoot 'src\interview_coach\browser\runtime.mjs'
$profileDir = Join-Path $repoRoot 'data\browser-profile'
$pidFile = Join-Path $profileDir 'pids.json'
$chromeProbeUrl = "http://127.0.0.1:$ChromePort/json/version"
$runtimeProbeUrl = "http://127.0.0.1:$ProxyPort/health"

if ($Status) {
    $chromeInfo = Probe-Http $chromeProbeUrl
    $runtimeInfo = Probe-Http $runtimeProbeUrl
    $report = [ordered]@{
        chromePort  = $ChromePort
        proxyPort   = $ProxyPort
        chrome      = $(if ($chromeInfo) { $chromeInfo | ConvertFrom-Json } else { $null })
        runtime     = $(if ($runtimeInfo) { $runtimeInfo | ConvertFrom-Json } else { $null })
    }
    $report | ConvertTo-Json -Depth 5
    exit 0
}

if ($Stop) {
    if (-not (Test-Path $pidFile)) {
        Write-Output "No pid file at $pidFile; nothing to stop."
        exit 0
    }
    $record = Get-Content $pidFile -Raw | ConvertFrom-Json
    foreach ($procId in @($record.chromePid, $record.runtimePid)) {
        if ($procId) {
            try {
                Stop-Process -Id $procId -Force -ErrorAction Stop
                Write-Output "Stopped PID $procId"
            } catch {
                Write-Output "PID $procId already exited"
            }
        }
    }
    Remove-Item $pidFile -Force
    Write-Output "Stopped the InterviewCoach browser session."
    exit 0
}

# --- start mode ---

$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) {
    Fail "Node.js 22+ not found on PATH. Install Node.js 22 or newer (runtime.mjs needs the global WebSocket API)."
}
$nodeVersionText = (& node --version).Trim().TrimStart('v')
$nodeMajor = 0
if ($nodeVersionText -match '^(\d+)') { $nodeMajor = [int]$Matches[1] }
if ($nodeMajor -lt 22) {
    Fail "Node.js 22+ required (found $nodeVersionText). runtime.mjs needs the global WebSocket API."
}

if (-not $ChromePath) { $ChromePath = $env:INTERVIEW_CHROME_PATH }
if ($ChromePath -and -not (Test-Path -LiteralPath $ChromePath)) {
    Fail "Chrome not found at '$ChromePath'. Fix -ChromePath / INTERVIEW_CHROME_PATH instead of silently falling back."
}
if (-not $ChromePath) {
    $appPathsKey = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe'
    $key = Get-Item $appPathsKey -ErrorAction SilentlyContinue
    if ($key) { $ChromePath = $key.GetValue('') }
}
if (-not $ChromePath -or -not (Test-Path -LiteralPath $ChromePath)) {
    $candidates = @(
        (Join-Path $env:ProgramFiles 'Google\Chrome\Application\chrome.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Google\Chrome\Application\chrome.exe'),
        (Join-Path $env:LOCALAPPDATA 'Google\Chrome\Application\chrome.exe')
    )
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate)) {
            $ChromePath = $candidate
            break
        }
    }
}
if (-not $ChromePath -or -not (Test-Path -LiteralPath $ChromePath)) {
    Fail "Chrome not found. Install Google Chrome or set INTERVIEW_CHROME_PATH / pass -ChromePath."
}

$chromePid = $null
$chromeRunning = $false
if (Test-PortOpen $ChromePort) {
    $chromeInfo = Probe-Http $chromeProbeUrl
    if ($chromeInfo -and (($chromeInfo | ConvertFrom-Json).webSocketDebuggerUrl)) {
        Write-Output "Debug Chrome already running on port $ChromePort; reusing it."
        $chromeRunning = $true
    } else {
        Fail "Port $ChromePort is busy with another program. Pass -ChromePort or stop that program."
    }
}

$runtimePid = $null
$runtimeRunning = $false
if (Test-PortOpen $ProxyPort) {
    $runtimeInfo = Probe-Http $runtimeProbeUrl
    $runtimeJson = $null
    if ($runtimeInfo) { $runtimeJson = $runtimeInfo | ConvertFrom-Json }
    if ($runtimeJson -and $runtimeJson.runtime -eq 'interview-coach') {
        Write-Output "Browser Runtime already running on port $ProxyPort."
        $runtimeRunning = $true
    } else {
        Fail "Port $ProxyPort is busy with another program. Pass -ProxyPort or stop that program."
    }
}

if ($chromeRunning -and $runtimeRunning) {
    Write-Output "Everything is already up. Log in with: .\run.ps1 nowcoder login"
    exit 0
}

if (-not $chromeRunning) {
    New-Item -ItemType Directory -Force -Path $profileDir | Out-Null
    $chromeArgs = @(
        "--user-data-dir=`"$profileDir`"",
        "--remote-debugging-port=$ChromePort",
        "--remote-debugging-address=127.0.0.1",
        "--no-first-run",
        "--no-default-browser-check",
        "about:blank"
    )
    $chromeProcess = Start-Process -FilePath $ChromePath -ArgumentList $chromeArgs -PassThru
    $deadline = (Get-Date).AddSeconds(15)
    $chromeReady = $false
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 500
        $chromeInfo = Probe-Http $chromeProbeUrl
        if ($chromeInfo -and (($chromeInfo | ConvertFrom-Json).webSocketDebuggerUrl)) {
            $chromeReady = $true
            break
        }
    }
    if (-not $chromeReady) {
        Fail "Chrome did not expose CDP on port $ChromePort within 15s. Check the profile at $profileDir or try another -ChromePort."
    }
    $chromePid = $chromeProcess.Id
    Write-Output "Dedicated Chrome started (PID $chromePid, profile $profileDir, CDP port $ChromePort)."
}

if (-not $runtimeRunning) {
    $env:INTERVIEW_CHROME_PORTS = "$ChromePort"
    $env:INTERVIEW_BROWSER_PROXY_PORT = "$ProxyPort"
    $runtimeProcess = Start-Process -FilePath $node.Source -ArgumentList "`"$runtimeScript`"" -PassThru -WindowStyle Minimized
    $deadline = (Get-Date).AddSeconds(10)
    $runtimeReady = $false
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 400
        $runtimeInfo = Probe-Http $runtimeProbeUrl
        $runtimeJson = $null
        if ($runtimeInfo) { $runtimeJson = $runtimeInfo | ConvertFrom-Json }
        if ($runtimeJson -and $runtimeJson.runtime -eq 'interview-coach') {
            $runtimeReady = $true
            break
        }
    }
    if (-not $runtimeReady) {
        Fail "Browser Runtime did not answer on port $ProxyPort within 10s. Run node $runtimeScript manually to see its error output."
    }
    $runtimePid = $runtimeProcess.Id
    Write-Output "Browser Runtime started (PID $runtimePid, http://127.0.0.1:$ProxyPort)."
}

New-Item -ItemType Directory -Force -Path $profileDir | Out-Null
[ordered]@{
    chromePid  = $chromePid
    runtimePid = $runtimePid
    chromePort = $ChromePort
    proxyPort  = $ProxyPort
    startedAt  = (Get-Date).ToString('o')
} | ConvertTo-Json | Set-Content -Path $pidFile -Encoding UTF8

Write-Output ""
Write-Output "InterviewCoach browser session is ready:"
Write-Output "  CDP endpoint    : http://127.0.0.1:$ChromePort"
Write-Output "  Runtime endpoint: http://127.0.0.1:$ProxyPort"
Write-Output ""
Write-Output "Next steps:"
Write-Output "  1. Log in manually:  .\run.ps1 nowcoder login"
Write-Output "  2. Check status:     .\run.ps1 nowcoder status"
Write-Output "  3. Stop later with:  .\scripts\windows\start_nowcoder_browser.ps1 -Stop"
Write-Output "     (or close the dedicated Chrome window and press Ctrl+C in the runtime window)"
