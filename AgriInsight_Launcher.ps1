Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Port = 8508
$Url = "http://localhost:$Port"
$script:ServerProcess = $null

function Get-AgriPython {
    $venvPy = Join-Path $ProjectDir ".venv\Scripts\python.exe"
    if (Test-Path $venvPy) { return $venvPy }
    $py312 = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
    if (Test-Path $py312) { return $py312 }
    return "python"
}

function Test-AgriPort {
    param([int]$CheckPort = $Port)
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$CheckPort/_stcore/health" -UseBasicParsing -TimeoutSec 1 -ErrorAction Stop
        return ($r.StatusCode -eq 200)
    } catch {
        return $false
    }
}

$Form = New-Object System.Windows.Forms.Form
$Form.Text = "AgriInsight Analytics Launcher"
$Form.Size = New-Object System.Drawing.Size(470, 405)
$Form.StartPosition = "CenterScreen"
$Form.FormBorderStyle = "FixedDialog"
$Form.MaximizeBox = $false
$Form.BackColor = [System.Drawing.Color]::FromArgb(248, 250, 247)
$Form.ForeColor = [System.Drawing.Color]::FromArgb(30, 41, 59)

$IconPath = Join-Path $ProjectDir "assets\logo.ico"
if (Test-Path $IconPath) {
    $Form.Icon = New-Object System.Drawing.Icon($IconPath)
}

# Header Panel
$Header = New-Object System.Windows.Forms.Panel
$Header.Size = New-Object System.Drawing.Size(470, 86)
$Header.Location = New-Object System.Drawing.Point(0, 0)
$Header.BackColor = [System.Drawing.Color]::FromArgb(27, 67, 50)

$TitleLabel = New-Object System.Windows.Forms.Label
$TitleLabel.Text = "AgriInsight Analytics"
$TitleLabel.Font = New-Object System.Drawing.Font("Segoe UI", 16, [System.Drawing.FontStyle]::Bold)
$TitleLabel.ForeColor = [System.Drawing.Color]::White
$TitleLabel.AutoSize = $true
$TitleLabel.Location = New-Object System.Drawing.Point(22, 16)
$Header.Controls.Add($TitleLabel)

$SubLabel = New-Object System.Windows.Forms.Label
$SubLabel.Text = "Python + SQLite + Streamlit + Plotly Agricultural Analytics"
$SubLabel.Font = New-Object System.Drawing.Font("Segoe UI", 9)
$SubLabel.ForeColor = [System.Drawing.Color]::FromArgb(216, 243, 220)
$SubLabel.AutoSize = $true
$SubLabel.Location = New-Object System.Drawing.Point(24, 50)
$Header.Controls.Add($SubLabel)
$Form.Controls.Add($Header)

# Status Label
$StatusLabel = New-Object System.Windows.Forms.Label
$StatusLabel.Font = New-Object System.Drawing.Font("Segoe UI", 10, [System.Drawing.FontStyle]::Bold)
$StatusLabel.Location = New-Object System.Drawing.Point(24, 104)
$StatusLabel.Size = New-Object System.Drawing.Size(410, 24)
$Form.Controls.Add($StatusLabel)

# Primary RUN Button
$RunBtn = New-Object System.Windows.Forms.Button
$RunBtn.Text = [char]0x25B6 + "  RUN AGRIINSIGHT ANALYTICS"
$RunBtn.Font = New-Object System.Drawing.Font("Segoe UI", 12, [System.Drawing.FontStyle]::Bold)
$RunBtn.Size = New-Object System.Drawing.Size(406, 52)
$RunBtn.Location = New-Object System.Drawing.Point(24, 138)
$RunBtn.BackColor = [System.Drawing.Color]::FromArgb(45, 106, 79)
$RunBtn.ForeColor = [System.Drawing.Color]::White
$RunBtn.FlatStyle = "Flat"
$RunBtn.FlatAppearance.BorderSize = 0
$RunBtn.Cursor = [System.Windows.Forms.Cursors]::Hand
$Form.Controls.Add($RunBtn)

# Open Browser Button
$OpenBtn = New-Object System.Windows.Forms.Button
$OpenBtn.Text = "Open in Browser"
$OpenBtn.Font = New-Object System.Drawing.Font("Segoe UI", 10, [System.Drawing.FontStyle]::Bold)
$OpenBtn.Size = New-Object System.Drawing.Size(196, 40)
$OpenBtn.Location = New-Object System.Drawing.Point(24, 202)
$OpenBtn.BackColor = [System.Drawing.Color]::FromArgb(29, 78, 216)
$OpenBtn.ForeColor = [System.Drawing.Color]::White
$OpenBtn.FlatStyle = "Flat"
$OpenBtn.FlatAppearance.BorderSize = 0
$OpenBtn.Cursor = [System.Windows.Forms.Cursors]::Hand
$Form.Controls.Add($OpenBtn)

# Stop Server Button
$StopBtn = New-Object System.Windows.Forms.Button
$StopBtn.Text = "Stop Server"
$StopBtn.Font = New-Object System.Drawing.Font("Segoe UI", 10, [System.Drawing.FontStyle]::Bold)
$StopBtn.Size = New-Object System.Drawing.Size(196, 40)
$StopBtn.Location = New-Object System.Drawing.Point(234, 202)
$StopBtn.BackColor = [System.Drawing.Color]::FromArgb(100, 116, 139)
$StopBtn.ForeColor = [System.Drawing.Color]::White
$StopBtn.FlatStyle = "Flat"
$StopBtn.FlatAppearance.BorderSize = 0
$StopBtn.Cursor = [System.Windows.Forms.Cursors]::Hand
$Form.Controls.Add($StopBtn)

# Demo Info Box
$InfoBox = New-Object System.Windows.Forms.Label
$InfoBox.Text = "Admin:   admin / Admin@123`r`nAnalyst: analyst / Analyst@123`r`nViewer:  viewer / Viewer@123`r`nURL:     $Url"
$InfoBox.Font = New-Object System.Drawing.Font("Consolas", 9.5)
$InfoBox.BackColor = [System.Drawing.Color]::FromArgb(237, 245, 239)
$InfoBox.ForeColor = [System.Drawing.Color]::FromArgb(27, 67, 50)
$InfoBox.Padding = New-Object System.Windows.Forms.Padding(12)
$InfoBox.Size = New-Object System.Drawing.Size(406, 86)
$InfoBox.Location = New-Object System.Drawing.Point(24, 258)
$Form.Controls.Add($InfoBox)

function Update-UIStatus {
    if (Test-AgriPort) {
        $StatusLabel.Text = "Status: RUNNING at $Url"
        $StatusLabel.ForeColor = [System.Drawing.Color]::FromArgb(21, 128, 61)
        $StopBtn.BackColor = [System.Drawing.Color]::FromArgb(185, 28, 28)
    } else {
        $StatusLabel.Text = "Status: STOPPED (Click RUN to launch)"
        $StatusLabel.ForeColor = [System.Drawing.Color]::FromArgb(180, 83, 9)
        $StopBtn.BackColor = [System.Drawing.Color]::FromArgb(100, 116, 139)
    }
}

$RunBtn.Add_Click({
    $py = Get-AgriPython
    if (-not (Test-AgriPort)) {
        $StatusLabel.Text = "Status: Initializing DB & starting Streamlit..."
        $Form.Refresh()
        Push-Location $ProjectDir
        try {
            & $py -c "from src.database.seed import ensure_seeded_database; ensure_seeded_database()"
        } finally {
            Pop-Location
        }
        $runArgs = @("-m", "streamlit", "run", "app.py", "--server.port", "$Port", "--server.headless", "true", "--server.fileWatcherType", "none")
        $script:ServerProcess = Start-Process -FilePath $py -ArgumentList $runArgs -WorkingDirectory $ProjectDir -WindowStyle Hidden -PassThru
        for ($i = 0; $i -lt 35; $i++) {
            Start-Sleep -Milliseconds 350
            if (Test-AgriPort) { break }
        }
    }
    if (Test-AgriPort) {
        Start-Process $Url
    } else {
        [System.Windows.Forms.MessageBox]::Show("Could not start Streamlit on $Url. Run RUN_AGRIINSIGHT.bat to inspect console logs.", "Launch Notice")
    }
    Update-UIStatus
})

$OpenBtn.Add_Click({
    if (Test-AgriPort) {
        Start-Process $Url
    } else {
        [System.Windows.Forms.MessageBox]::Show("Server is not running yet. Click RUN AGRIINSIGHT ANALYTICS first.", "Server Stopped")
    }
})

$StopBtn.Add_Click({
    try {
        $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        foreach ($c in $conns) {
            Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
        }
        if ($script:ServerProcess -and -not $script:ServerProcess.HasExited) {
            Stop-Process -Id $script:ServerProcess.Id -Force -ErrorAction SilentlyContinue
        }
    } catch {}
    Start-Sleep -Milliseconds 300
    Update-UIStatus
})

$Timer = New-Object System.Windows.Forms.Timer
$Timer.Interval = 2000
$Timer.Add_Tick({ Update-UIStatus })
$Timer.Start()

Update-UIStatus
[void]$Form.ShowDialog()
$Timer.Stop()
