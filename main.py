"""
coding-plan-usage-monitor/main.py
Program entry point with single-instance guard.
"""

import sys
import os
import argparse

# Ensure the project root is on PYTHONPATH
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import CodingPlanApp


def ensure_single_instance() -> bool:
    """Use a named mutex on Windows to prevent multiple instances."""
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32
        mutex_name = "Global\\CodingPlanUsageMonitor_SingleInstance"

        handle = kernel32.CreateMutexW(None, False, mutex_name)
        if handle == 0:
            return False

        last_error = kernel32.GetLastError()
        if last_error == 183:  # ERROR_ALREADY_EXISTS
            kernel32.CloseHandle(handle)
            return False

        # Keep handle alive for the lifetime of the process
        # In a real app we'd store this globally, but for now we rely on
        # the OS cleaning up when the process exits.
        return True
    except Exception:
        # Fallback: allow running if mutex mechanism fails
        return True


def main():
    parser = argparse.ArgumentParser(description="CodingPlan Usage Monitor")
    parser.add_argument(
        "--no-single-instance",
        action="store_true",
        help="Allow multiple instances to run (for debugging)",
    )
    args = parser.parse_args()

    if not args.no_single_instance:
        if not ensure_single_instance():
            print("CodingPlan Usage Monitor is already running.")
            sys.exit(0)

    app = CodingPlanApp()
    sys.exit(app.run())


if __name__ == "__main__":
    main()
