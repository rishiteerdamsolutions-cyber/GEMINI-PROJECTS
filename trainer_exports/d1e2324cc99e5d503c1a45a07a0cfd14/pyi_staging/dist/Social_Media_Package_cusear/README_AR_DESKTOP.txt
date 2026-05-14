cusear™ — desktop package (Social_Media_Package_cusear)
        ======================================

        • Open this folder and run "Social_Media_Package_cusear" (macOS — PyInstaller one-folder layout).
        • This build includes one ar™ routine only (slug: Social_Media_Package).
        • Schedule: use the **ar™** tab for bundle daily time; use **automation** per workflow for topic queues / campaign days (e.g. 30 topics over 30 days). Pause or change counts there, then save.
        • **Restart** automation: automation tab → adjust topics/days or clear in-progress fields via workflow JSON editor in Trainer if needed; re-save schedule.
        • API usage: keys in .env.local count against that key's provider limits.


macOS — “cannot verify / malware” (Gatekeeper)
-----------------------------------------------
This build is not Apple-notarized (normal for local PyInstaller exports).

• In Finder: **Control-click** (or right-click) the **Social_Media_Package_cusear** program → **Open** → **Open**.
• Or: **System Settings** → **Privacy & Security** → after the first launch attempt, choose **Open Anyway** for this app.
• If it still blocks after copying from a download/DMG, clear quarantine in Terminal (replace with your real path):
    xattr -dr com.apple.quarantine "/path/to/Social_Media_Package_cusear"

For public distribution you would sign with an Apple Developer ID certificate and notarize with Apple (separate process).
