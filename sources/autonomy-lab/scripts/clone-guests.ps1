param([Parameter(Mandatory=$true)][string]$BaseVM,[int]$Count=4,[string]$Snapshot='clean')
$ErrorActionPreference='Stop'
$vbox = "$env:ProgramFiles\Oracle\VirtualBox\VBoxManage.exe"
if (!(Test-Path $vbox)) { throw 'Install VirtualBox first.' }
# Base VM should be powered off with a clean snapshot. Full clones avoid shared writable disks.
for ($i=1; $i -le $Count; $i++) {
    $name = 'Autonomy-' + $i.ToString('00')
    & $vbox clonevm $BaseVM --snapshot $Snapshot --name $name --mode machine --register
    if ($LASTEXITCODE -ne 0) { throw "Clone failed: $name" }
    & $vbox modifyvm $name --nic1 none --clipboard-mode disabled --draganddrop disabled
    if ($LASTEXITCODE -ne 0) { throw "Isolation setup failed: $name" }
    & $vbox snapshot $name take clean
    if ($LASTEXITCODE -ne 0) { throw "Snapshot failed: $name" }
    Write-Host "Created $name; verify all network adapters, shared folders and device passthrough manually."
}
