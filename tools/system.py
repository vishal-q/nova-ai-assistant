"""
NOVA Assistant — Module 6D: System Controls
============================================
Handles OS-level actions:
  • Volume control (increase / decrease / mute / set level)
  • System power (shutdown / restart / lock)
  • Screenshot capture
  • Time & date queries
  • Display / taskbar management
"""

from __future__ import annotations

import ctypes
import datetime
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

from utils.logger import get_logger

logger = get_logger(__name__)

# ── Optional dependency flags ─────────────────────────────────────────────
try:
    from ctypes import cast, POINTER
    from comtypes import CLSCTX_ALL  # type: ignore
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume  # type: ignore
    _PYCAW = True
except ImportError:
    _PYCAW = False
    logger.warning(
        "pycaw not installed — volume control will use nircmd/PowerShell fallback. "
        "Install with: pip install pycaw comtypes"
    )

try:
    import pyautogui  # type: ignore
    _PYAUTOGUI = True
except ImportError:
    _PYAUTOGUI = False


class SystemController:
    """
    Executes system-level commands.

    Usage
    -----
    sys_ctrl = SystemController()
    sys_ctrl.increase_volume(10)
    sys_ctrl.tell_time()
    sys_ctrl.take_screenshot()
    sys_ctrl.shutdown(delay=10)
    """

    # ── Volume ────────────────────────────────────────────────────────────

    def get_volume(self) -> Optional[int]:
        """Return current system volume (0–100) or None on error."""
        if _PYCAW:
            try:
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume_obj = cast(interface, POINTER(IAudioEndpointVolume))
                scalar = volume_obj.GetMasterVolumeLevelScalar()
                return int(scalar * 100)
            except Exception as e:
                logger.warning("pycaw get_volume error: %s", e)
        return None

    def set_volume(self, level: int) -> str:
        """
        Set system volume to an absolute level (0–100).

        Args:
            level: Target volume percentage.

        Returns:
            Status message.
        """
        level = max(0, min(100, int(level)))
        logger.info("Setting volume to %d%%", level)

        if _PYCAW:
            try:
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume_obj = cast(interface, POINTER(IAudioEndpointVolume))
                volume_obj.SetMasterVolumeLevelScalar(level / 100.0, None)
                return f"Volume set to {level}%."
            except Exception as e:
                logger.warning("pycaw set_volume failed: %s — trying PowerShell", e)

        return self._powershell_set_volume(level)

    def increase_volume(self, step: int = 10) -> str:
        """Increase volume by step percent."""
        current = self.get_volume()
        if current is not None:
            return self.set_volume(current + step)
        # Fallback: send volume-up key multiple times
        return self._send_volume_keys("volumeup", step // 2 or 1)

    def decrease_volume(self, step: int = 10) -> str:
        """Decrease volume by step percent."""
        current = self.get_volume()
        if current is not None:
            return self.set_volume(current - step)
        return self._send_volume_keys("volumedown", step // 2 or 1)

    def mute_volume(self) -> str:
        """Mute system audio."""
        logger.info("Muting volume.")
        if _PYCAW:
            try:
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume_obj = cast(interface, POINTER(IAudioEndpointVolume))
                volume_obj.SetMute(1, None)
                return "Volume muted."
            except Exception as e:
                logger.warning("pycaw mute failed: %s", e)

        return self._send_volume_keys("volumemute", 1)

    def unmute_volume(self) -> str:
        """Unmute system audio."""
        logger.info("Unmuting volume.")
        if _PYCAW:
            try:
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume_obj = cast(interface, POINTER(IAudioEndpointVolume))
                volume_obj.SetMute(0, None)
                return "Volume unmuted."
            except Exception as e:
                logger.warning("pycaw unmute failed: %s", e)

        return self._send_volume_keys("volumemute", 1)

    # ── Time & Date ───────────────────────────────────────────────────────

    def tell_time(self) -> str:
        """Return the current time as a spoken string."""
        now = datetime.datetime.now()
        hour = now.hour
        minute = now.minute
        period = "AM" if hour < 12 else "PM"
        hour_12 = hour % 12 or 12

        if minute == 0:
            time_str = f"{hour_12} o'clock {period}"
        elif minute < 10:
            time_str = f"{hour_12} oh {minute} {period}"
        else:
            time_str = f"{hour_12} {minute} {period}"

        response = f"The current time is {time_str}."
        logger.info("Time query: %s", response)
        return response

    def tell_date(self) -> str:
        """Return today's date as a spoken string."""
        now = datetime.datetime.now()
        day_names = [
            "Monday", "Tuesday", "Wednesday", "Thursday",
            "Friday", "Saturday", "Sunday"
        ]
        month_names = [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December"
        ]
        day_name = day_names[now.weekday()]
        month_name = month_names[now.month - 1]
        response = (
            f"Today is {day_name}, {month_name} {now.day}, {now.year}."
        )
        logger.info("Date query: %s", response)
        return response

    # ── Screenshot ────────────────────────────────────────────────────────

    def take_screenshot(self) -> str:
        """Capture the screen and save to Desktop."""
        desktop = Path.home() / "Desktop"
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = desktop / f"nova_screenshot_{ts}.png"

        if _PYAUTOGUI:
            try:
                screenshot = pyautogui.screenshot()
                screenshot.save(str(filepath))
                logger.info("Screenshot saved: %s", filepath)
                return f"Screenshot saved to your Desktop as nova_screenshot_{ts}.png"
            except Exception as e:
                logger.error("pyautogui screenshot failed: %s", e)

        # Fallback: PowerShell
        try:
            ps_script = (
                f"Add-Type -AssemblyName System.Windows.Forms; "
                f"$screen = [System.Windows.Forms.Screen]::PrimaryScreen; "
                f"$bmp = New-Object System.Drawing.Bitmap($screen.Bounds.Width, $screen.Bounds.Height); "
                f"$graphics = [System.Drawing.Graphics]::FromImage($bmp); "
                f"$graphics.CopyFromScreen($screen.Bounds.Location, [System.Drawing.Point]::Empty, $screen.Bounds.Size); "
                f"$bmp.Save('{filepath}');"
            )
            subprocess.run(
                ["powershell", "-Command", ps_script],
                capture_output=True,
                timeout=10,
            )
            return f"Screenshot saved to Desktop."
        except Exception as e:
            logger.error("PowerShell screenshot failed: %s", e)
            return "Sorry, I could not take a screenshot."

    # ── Power management ──────────────────────────────────────────────────

    def shutdown(self, delay: int = 0) -> str:
        """
        Shutdown the computer.

        Args:
            delay: Seconds before shutdown (0 = immediate).

        Returns:
            Status message.
        """
        logger.warning("Shutdown initiated with %ds delay.", delay)
        try:
            subprocess.Popen(
                ["shutdown", "/s", "/t", str(delay)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if delay > 0:
                return f"Shutting down in {delay} seconds."
            return "Shutting down now. Goodbye!"
        except Exception as e:
            logger.error("Shutdown failed: %s", e)
            return f"Could not initiate shutdown: {e}"

    def restart(self, delay: int = 0) -> str:
        """
        Restart the computer.

        Args:
            delay: Seconds before restart.

        Returns:
            Status message.
        """
        logger.warning("Restart initiated with %ds delay.", delay)
        try:
            subprocess.Popen(
                ["shutdown", "/r", "/t", str(delay)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if delay > 0:
                return f"Restarting in {delay} seconds."
            return "Restarting now!"
        except Exception as e:
            logger.error("Restart failed: %s", e)
            return f"Could not initiate restart: {e}"

    def lock_screen(self) -> str:
        """Lock the Windows screen."""
        logger.info("Locking screen.")
        try:
            ctypes.windll.user32.LockWorkStation()
            return "Screen locked."
        except Exception as e:
            # Fallback
            try:
                subprocess.Popen(
                    "rundll32.exe user32.dll,LockWorkStation",
                    shell=True,
                )
                return "Screen locked."
            except Exception as e2:
                logger.error("Lock screen failed: %s | %s", e, e2)
                return "Could not lock the screen."

    def cancel_shutdown(self) -> str:
        """Cancel a pending shutdown or restart."""
        try:
            subprocess.run(
                ["shutdown", "/a"],
                capture_output=True,
            )
            return "Shutdown cancelled."
        except Exception as e:
            return f"Could not cancel shutdown: {e}"

    # ── Private helpers ───────────────────────────────────────────────────

    @staticmethod
    def _powershell_set_volume(level: int) -> str:
        """Set volume via PowerShell (fallback when pycaw unavailable)."""
        script = (
            f"$obj = New-Object -ComObject WScript.Shell; "
            f"[audio.api]::Volume = {level / 100.0}"
        )
        # Simpler approach: use nircmd if available
        try:
            subprocess.run(
                ["nircmd", "setsysvolume", str(int(level * 655.35))],
                capture_output=True,
                timeout=5,
            )
            return f"Volume set to {level}%."
        except FileNotFoundError:
            pass

        # Pure PowerShell audio COM object
        ps_script = f"""
$Volume = {level / 100.0}
$WShell = New-Object -ComObject WScript.Shell
Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEndpointVolume {{
    int f(); int g(); int h(); int i();
    int SetMasterVolumeLevelScalar(float fLevel, System.Guid pguidEventContext);
    int j();
    int GetMasterVolumeLevelScalar(out float pfLevel);
    int k(); int l(); int m(); int n();
    int SetMute([MarshalAs(UnmanagedType.Bool)] bool bMute, System.Guid pguidEventContext);
    int GetMute(out bool pbMute);
}}
[Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
class MMDeviceEnumeratorClass {{}}
[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator {{
    int f();
    int GetDefaultAudioEndpoint(int dataFlow, int role, out System.IntPtr ppDevice);
}}
'@
$enumerator = [System.Runtime.InteropServices.Marshal]::CreateComObjectFromProgId("MMDeviceEnumerator")
"""
        # This approach is complex; just log and return a best-effort message
        logger.warning(
            "Advanced volume control not available. "
            "Install pycaw: pip install pycaw comtypes"
        )
        return f"Volume adjustment requested to {level}%. Install pycaw for precise control."

    @staticmethod
    def _send_volume_keys(key: str, count: int) -> str:
        """Send volume keyboard keys via pyautogui."""
        if _PYAUTOGUI:
            try:
                for _ in range(count):
                    pyautogui.press(key)
                    time.sleep(0.05)
                action = {
                    "volumeup": "increased",
                    "volumedown": "decreased",
                    "volumemute": "toggled mute for",
                }.get(key, "adjusted")
                return f"Volume {action}."
            except Exception as e:
                logger.error("pyautogui volume key failed: %s", e)
        return "Could not control volume on this system."
