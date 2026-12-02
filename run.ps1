param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Arguments
)

$python = (Get-Command python.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source)
if (-not $python) {
    $python = (Get-Command py.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source)
}
if (-not $python) {
    $python = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1201-1055-0_26.1201.1055.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
}
if (-not (Test-Path -LiteralPath $python)) {
    throw 'Python 3.10+ was not found. Install Python or set PATH before running InterviewCoach.'
}

& $python (Join-Path $PSScriptRoot 'interview_coach.py') @Arguments
exit $LASTEXITCODE

