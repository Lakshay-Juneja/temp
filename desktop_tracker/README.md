# DayRift Desktop Tracker (Windows)

This is the background Python agent that completes the DayRift cross-device experience. It detects your active applications on Windows, calculates the duration you spend on them, and securely syncs them to your backend for app classification and Focus Score calculation.

## Requirements
- Windows OS
- Python 3.8+

## Setup

1. **Install Dependencies**
   Open your terminal in this directory (`desktop_tracker`) and run:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configuration**
   Copy the `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
   Open the `.env` file and set your `AUTH_TOKEN`.
   - `BACKEND_URL`: Usually `http://localhost:5000/api` for local development.
   - `AUTH_TOKEN`: Your JWT Token. You can grab this by logging into the React Native app and looking at the network requests/console, or by running the backend `node test_integration.js` script.

3. **Run the Tracker**
   ```bash
   python tracker.py
   ```

## How It Works
- **Tracking:** The tracker checks your active window every 2 seconds.
- **Aggregation:** It batches your activity (app name and window title).
- **Syncing:** Every 30 seconds, it securely POSTs the payload to your backend.
- **Classification:** The backend analyzes the names (e.g. "code.exe" = Productive, "YouTube" = Distracting) and updates your daily MongoDB stats!
