#!/usr/bin/env bash
# Run INSIDE a disposable Ubuntu Linux guest, not on Windows or host.
set -euo pipefail
sudo apt-get update
sudo apt-get install -y xfce4 xfce4-terminal mousepad xdotool x11-utils python3-pyatspi python3-tk firefox || {
  echo 'Some packages may be unavailable on your Ubuntu release. Install them manually.'; exit 1;
}
mkdir -p "$HOME/agent-workspace"
echo 'Install matching VirtualBox Guest Additions from the VirtualBox Devices menu (or distro packages).'
echo 'Use an Xorg/Xfce login with the dedicated unprivileged agent user; verify DISPLAY=:0 and ~/.Xauthority.'
echo 'Disable passwordless sudo, shared clipboard, shared folders, drag/drop and USB passthrough; disable training VM networking after installation.'
echo 'Log in and power off the clean guest. Create a clean snapshot in VirtualBox.'
