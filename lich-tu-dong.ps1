# Cai / go lich tu dong cua cong cu SEO trong Windows Task Scheduler.
#   powershell -ExecutionPolicy Bypass -File lich-tu-dong.ps1 cai [gio]   (mac dinh 08:30)
#   powershell -ExecutionPolicy Bypass -File lich-tu-dong.ps1 go
# Chay duoi tai khoan Windows hien tai, chi khi da dang nhap (khong can mat khau), chay an (pythonw).
# May tat luc 8:30 -> Windows chay bu khi bat may (StartWhenAvailable).
param([string]$viec = 'cai', [string]$gio = '08:30')
$ErrorActionPreference = 'Stop'
$name = 'SEO Tool - tu dong'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

if ($viec -eq 'go') {
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
        Write-Host 'Da go lich tu dong.'
    } else {
        Write-Host 'Chua co lich tu dong nao.'
    }
    exit 0
}

$pyw = Join-Path $root '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $pyw)) { Write-Host 'Chua cai cong cu - chay CAI-DAT.bat truoc.'; exit 1 }
$action = New-ScheduledTaskAction -Execute $pyw -Argument 'seo.py tu-dong' -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Daily -At $gio
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 6) -MultipleInstances IgnoreNew
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal `
    -Description 'Cong cu theo doi SEO: quet site moi ngay, Search Console/index/toc do moi tuan, bao cao thang. Chi DOC website.' `
    -Force | Out-Null
$info = Get-ScheduledTask -TaskName $name | Get-ScheduledTaskInfo
Write-Host "Da cai lich: moi ngay $gio. Lan chay tiep theo: $($info.NextRunTime)"
