import time
import os
import ctypes
import psutil
import requests
from dotenv import load_dotenv

try:
    from win10toast import ToastNotifier
    toaster = ToastNotifier()
except ImportError:
    toaster = None

try:
    import tkinter as tk
    from threading import Thread
except ImportError:
    tk = None

# Custom Premium Notification that can be dismissed instantly
class PremiumNotification:
    def __init__(self, title, message, color="#f38ba8", duration=None):
        self.title = title
        self.message = message
        self.color = color
        self.duration = duration
        self.root = None
        self.active = True
        self.thread = Thread(target=self._run)
        self.thread.daemon = True
        self.thread.start()

    def _run(self):
        if not tk: return
        try:
            self.root = tk.Tk()
            self.root.overrideredirect(True)
            self.root.attributes("-topmost", True)
            self.root.attributes("-alpha", 0.0)
            
            # Dimensions and positioning
            w, h = 320, 90
            padding = 20
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            self.root.geometry(f"{w}x{h}+{sw-w-padding}+{sh-h-padding-50}")
            self.root.configure(bg="#1e1e2e")

            # Main container with border color based on type
            container = tk.Frame(self.root, bg="#1e1e2e", highlightthickness=2, highlightbackground=self.color)
            container.pack(fill="both", expand=True)

            # Title
            tk.Label(container, text=self.title, fg=self.color, bg="#1e1e2e", 
                     font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=15, pady=(12, 0))
            
            # Message
            tk.Label(container, text=self.message, fg="#cdd6f4", bg="#1e1e2e", 
                     font=("Segoe UI", 10), wraplength=280, justify="left").pack(anchor="w", padx=15, pady=(2, 10))

            # Fade in
            for i in range(0, 11):
                if not self.active: break
                self.root.attributes("-alpha", i/10)
                self.root.update()
                time.sleep(0.01)

            if self.duration:
                self.root.after(int(self.duration * 1000), self.dismiss)

            if self.active:
                self.root.mainloop()
        except Exception:
            pass

    def dismiss(self):
        self.active = False
        if self.root:
            try:
                # Fade out
                for i in range(10, -1, -1):
                    self.root.attributes("-alpha", i/10)
                    self.root.update()
                    time.sleep(0.01)
                self.root.after(0, self.root.destroy)
            except Exception:
                pass
            self.root = None

load_dotenv()

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:5000/api")
AUTH_TOKEN = os.getenv("AUTH_TOKEN")

# Windows API setup
user32 = ctypes.windll.user32

def get_active_window_info():
    """Gets the active window title and process name on Windows."""
    try:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None, None
        
        # Get Window Title
        length = user32.GetWindowTextLengthW(hwnd)
        buff = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buff, length + 1)
        title = buff.value
        
        # Get Process ID
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        
        if pid.value > 0:
            process = psutil.Process(pid.value)
            app_name = process.name()
            return app_name, title
    except Exception as e:
        # Ignore errors if we can't access a specific process (e.g. admin processes)
        pass
        
    return "Unknown", "Unknown"

def is_distracting(app_name, title):
    """Local check to see if an app is distracting."""
    if not app_name: return False
    app = app_name.lower()
    t = (title or "").lower()
    distractions = ['youtube', 'netflix', 'instagram', 'whatsapp', 'telegram', 'discord', 'spotify', 'steam', 'twitter', 'facebook']
    return any(d in app or d in t for d in distractions)

def main():
    if not AUTH_TOKEN or AUTH_TOKEN == "your_jwt_token_here":
        print("ERROR: AUTH_TOKEN is not set in .env. Please add it.")
        print("You can get your token by logging into the mobile app, or grabbing it from the backend integration test logs.")
        return

    print("[START] DayRift Desktop Tracker is running...")
    print(f"Backend URL: {BACKEND_URL}")
    print("Press Ctrl+C to stop.")

    sync_interval = 5   # Faster sync for better real-time mobile feedback
    poll_interval = 2   # Check active window every 2 seconds
    
    logs_buffer = {}
    last_sync_time = time.time()
    active_notification = None
    currently_distracted = False
    force_sync = False
    is_connected = True 
    is_connected = True # Connection state

    # Initial Connection Notification
    if tk:
        PremiumNotification("DayRift Tracker", "Desktop tracker is now connected.", color="#a6e3a1", duration=4)

    while True:
        try:
            app_name, title = get_active_window_info()
            
            # Check for distraction state change
            is_now_distracted = is_distracting(app_name, title)
            
            if currently_distracted and not is_now_distracted:
                # User stopped being distracted! Clear notification instantly.
                print("[INFO] Distraction ended. Clearing notification.")
                if active_notification:
                    active_notification.dismiss()
                    active_notification = None
                currently_distracted = False
                force_sync = True # Tell backend immediately
            elif is_now_distracted and not currently_distracted:
                # INSTANT LOCAL ALERT
                print(f"[ALERT] LOCAL ALERT: {app_name} detected!")
                if not active_notification:
                    if tk:
                        active_notification = PremiumNotification("DayRift Alert", f"Distraction detected: {app_name}!", color="#f38ba8")
                    elif toaster:
                        toaster.show_toast("DayRift Alert", f"Distraction detected: {app_name}!", duration=5, threaded=True)
                currently_distracted = True
                force_sync = True # Tell backend immediately

            if app_name and app_name != "Unknown":
                # Create a unique key for the app + window title combination
                key = f"{app_name}|{title}"
                if key not in logs_buffer:
                    logs_buffer[key] = {
                        "app": app_name,
                        "title": title,
                        "durationSec": 0
                    }
                logs_buffer[key]["durationSec"] += poll_interval

            time.sleep(poll_interval)
            
            # Sync to backend
            if force_sync or (time.time() - last_sync_time >= sync_interval):
                force_sync = False
                if logs_buffer or is_now_distracted != currently_distracted:
                    payload = {
                        "isDesktopClient": True,
                        "logs": list(logs_buffer.values())
                    }
                    headers = {
                        "Authorization": f"Bearer {AUTH_TOKEN}",
                        "Content-Type": "application/json"
                    }
                    
                    try:
                        print(f"Syncing {len(logs_buffer)} active windows to backend...")
                        response = requests.post(
                            f"{BACKEND_URL}/focus/desktop-usage", 
                            json=payload, 
                            headers=headers,
                            timeout=10
                        )
                        if response.status_code in [200, 201]:
                            data = response.json()
                            if data.get("alert"):
                                # Only show alert if we are STILL distracted and don't have one active
                                if is_now_distracted and not active_notification:
                                    print(f"[ALERT] SERVER ALERT: {data.get('alertMessage')}")
                                    if tk:
                                        active_notification = PremiumNotification("DayRift Alert", data.get("alertMessage"))
                                    elif toaster:
                                        toaster.show_toast("DayRift Alert", data.get("alertMessage"), duration=5, threaded=True)
                                elif not is_now_distracted:
                                    print(f"ℹ️  Server alert suppressed (distraction already ended).")
                            
                            if not is_connected:
                                print("[OK] Reconnected to backend.")
                                if tk:
                                    PremiumNotification("DayRift Tracker", "Back online. Syncing data...", color="#a6e3a1", duration=3)
                                is_connected = True
                                
                            print("[OK] Sync successful.")
                            logs_buffer.clear()
                            last_sync_time = time.time()
                        else:
                            print(f"[WARN] Sync failed ({response.status_code}): {response.text}")
                            if is_connected:
                                if tk:
                                    PremiumNotification("DayRift Tracker", "Connection lost. Tracker will retry...", color="#f9e2af", duration=5)
                                is_connected = False
                            last_sync_time = time.time() + 10
                    except requests.RequestException as e:
                        print(f"[ERROR] Connection error: {e}")
                        if is_connected:
                            if tk:
                                PremiumNotification("DayRift Tracker", "Tracker disconnected. Check your network.", color="#f9e2af", duration=5)
                            is_connected = False
                        last_sync_time = time.time() + 10
                else:
                    last_sync_time = time.time()
                    
        except KeyboardInterrupt:
            if active_notification:
                active_notification.dismiss()
            
            # Notify backend that we are stopping for instant UI feedback
            try:
                print("[INFO] Notifying backend of shutdown...")
                requests.post(
                    f"{BACKEND_URL}/focus/stop-tracker",
                    headers={"Authorization": f"Bearer {AUTH_TOKEN}"},
                    timeout=5
                )
            except Exception:
                pass
                
            print("\nTracker stopped.")
            break
        except Exception as e:
            print(f"Error in tracking loop: {e}")
            time.sleep(5)

if __name__ == "__main__":
    main()
