param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000,
    [string]$Model = "qwen-plus",
    [string]$ApiKey = "",
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Get-PlainTextFromSecureString {
    param([Security.SecureString]$SecureString)

    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecureString)
    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}

function Get-FirstNonEmpty {
    param(
        [string]$Primary,
        [string]$Fallback
    )

    if ($Primary) {
        return $Primary
    }
    return $Fallback
}

function Normalize-TextValue {
    param([string]$Value)

    if (-not $Value) {
        return ""
    }

    $cleaned = $Value.Trim()
    if ($cleaned.Length -ge 2) {
        $first = $cleaned.Substring(0, 1)
        $last = $cleaned.Substring($cleaned.Length - 1, 1)
        if (($first -eq '"' -and $last -eq '"') -or ($first -eq "'" -and $last -eq "'")) {
            $cleaned = $cleaned.Substring(1, $cleaned.Length - 2).Trim()
        }
    }
    return $cleaned
}

function Test-LikelyDashScopeApiKey {
    param([string]$Value)

    $Value = Normalize-TextValue -Value $Value

    if (-not $Value) {
        return $false
    }

    if ($Value -match "\s") {
        return $false
    }

    try {
        [void][System.Text.Encoding]::ASCII.GetBytes($Value)
    }
    catch {
        return $false
    }

    return $Value.StartsWith("sk-")
}

function Resolve-DashScopeApiKey {
    param([string]$ProvidedApiKey)

    $candidate = Normalize-TextValue -Value $ProvidedApiKey
    if (Test-LikelyDashScopeApiKey -Value $candidate) {
        return $candidate
    }

    if ($candidate) {
        throw "The provided -ApiKey value is invalid. It must start with 'sk-' and contain only ASCII characters."
    }

    $attempts = 0
    while ($attempts -lt 3) {
        $secureKey = Read-Host "Enter DashScope API key" -AsSecureString
        $plainKey = Normalize-TextValue -Value (Get-PlainTextFromSecureString -SecureString $secureKey)
        if (Test-LikelyDashScopeApiKey -Value $plainKey) {
            return $plainKey
        }

        $attempts += 1
        if ($plainKey) {
            Write-Host "The entered API key looks invalid. Please paste the real DashScope key starting with 'sk-'." -ForegroundColor Yellow
        } else {
            Write-Host "No API key was entered." -ForegroundColor Yellow
        }
    }

    throw "DashScope API key is required. Re-run the script and paste the real key, or pass -ApiKey `"sk-...`"."
}

function Resolve-IpAddressForBinding {
    param([string]$Address)

    if ($Address -eq "localhost") {
        return [System.Net.IPAddress]::Loopback
    }
    if ($Address -eq "0.0.0.0") {
        return [System.Net.IPAddress]::Any
    }
    return [System.Net.IPAddress]::Parse($Address)
}

function Get-AvailablePort {
    param(
        [string]$Address,
        [int]$RequestedPort,
        [int]$MaxAttempts = 20
    )

    $ipAddress = Resolve-IpAddressForBinding -Address $Address
    for ($candidate = $RequestedPort; $candidate -lt ($RequestedPort + $MaxAttempts); $candidate++) {
        $listener = $null
        try {
            $listener = [System.Net.Sockets.TcpListener]::new($ipAddress, $candidate)
            $listener.Start()
            $listener.Stop()
            return $candidate
        }
        catch {
            if ($listener) {
                try {
                    $listener.Stop()
                }
                catch {
                }
            }
        }
    }

    throw "No available port found in range $RequestedPort-$($RequestedPort + $MaxAttempts - 1)."
}

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python was not found in PATH."
}

if (-not $env:DASHSCOPE_BASE_URL -and -not $env:OPENAI_BASE_URL) {
    $env:DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
}

if (-not $env:DASHSCOPE_MODEL -and -not $env:OPENAI_MODEL) {
    $env:DASHSCOPE_MODEL = $Model
}

if ($env:DASHSCOPE_API_KEY -and -not (Test-LikelyDashScopeApiKey -Value $env:DASHSCOPE_API_KEY)) {
    Write-Host "Existing DASHSCOPE_API_KEY looks invalid. Please re-enter it."
    $env:DASHSCOPE_API_KEY = ""
}

if ($env:OPENAI_API_KEY -and -not (Test-LikelyDashScopeApiKey -Value $env:OPENAI_API_KEY)) {
    Write-Host "Existing OPENAI_API_KEY looks invalid. Clearing it to avoid overriding DashScope settings."
    $env:OPENAI_API_KEY = ""
}

if (-not $env:DASHSCOPE_API_KEY -and -not $env:OPENAI_API_KEY) {
    $env:DASHSCOPE_API_KEY = Resolve-DashScopeApiKey -ProvidedApiKey $ApiKey
}

$SelectedPort = Get-AvailablePort -Address $BindHost -RequestedPort $Port

Write-Host "Starting Aviation Engine Agent Web UI"
Write-Host ("Base URL : " + (Get-FirstNonEmpty -Primary $env:DASHSCOPE_BASE_URL -Fallback $env:OPENAI_BASE_URL))
Write-Host ("Model    : " + (Get-FirstNonEmpty -Primary $env:DASHSCOPE_MODEL -Fallback $env:OPENAI_MODEL))
if ($SelectedPort -ne $Port) {
    Write-Host "Port $Port is busy, switched to $SelectedPort."
}
Write-Host "Host/Port: $BindHost`:$SelectedPort"
Write-Host "Open     : http://$BindHost`:$SelectedPort"

if ($CheckOnly) {
    Write-Host "CheckOnly enabled. Exiting without starting the server."
    exit 0
}

& python "main.py" "web" "--host" $BindHost "--port" "$SelectedPort"
