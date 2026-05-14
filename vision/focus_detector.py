import platform
import subprocess
import logging

logger = logging.getLogger(__name__)

class FocusDetector:
    def __init__(self):
        self.os_type = platform.system()
        
    def get_focused_element_text(self):
        """
        Returns the text/name of the currently focused UI element on the screen.
        This is 100% invisible to bot detection because it uses OS-level Accessibility APIs
        instead of injecting JavaScript into the browser.
        """
        try:
            if self.os_type == 'Darwin':  # macOS
                return self._get_mac_focus()
            elif self.os_type == 'Windows':
                return self._get_windows_focus()
            else:
                logger.warning(f"OS {self.os_type} not supported for native focus detection.")
                return None
        except Exception as e:
            logger.error(f"Failed to detect focus: {e}")
            return None

    def _get_mac_focus(self):
        """
        Uses native AppleScript via System Events to query the Accessibility Tree.
        Requires zero pip installs and works natively on all Macs.
        """
        script = '''
        tell application "System Events"
            set frontApp to first application process whose frontmost is true
            try
                -- Attempt to find the focused UI element deep in the tree
                set focusedElement to value of attribute "AXFocusedUIElement" of frontApp
                if focusedElement is not missing value then
                    -- Return the name or value of the focused element
                    set elemName to name of focusedElement
                    if elemName is missing value then
                        set elemName to value of focusedElement
                    end if
                    return elemName
                end if
            on error
                return ""
            end try
            return ""
        end tell
        '''
        try:
            result = subprocess.run(['osascript', '-e', script], capture_output=True, text=True, timeout=2)
            return result.stdout.strip()
        except subprocess.TimeoutExpired:
            return ""

    def _get_windows_focus(self):
        """
        Uses the 'uiautomation' library to get the focused element on Windows.
        Must run: pip install uiautomation
        """
        try:
            import uiautomation as auto
            focused = auto.GetFocusedControl()
            if focused:
                return focused.Name
            return ""
        except ImportError:
            logger.warning("uiautomation library not installed. Cannot detect focus on Windows. Run: pip install uiautomation")
            return ""

if __name__ == "__main__":
    # Test script
    detector = FocusDetector()
    print("Currently focused element:", detector.get_focused_element_text())
