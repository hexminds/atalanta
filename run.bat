@echo off
rem One-click launcher: build the kernel and boot it in a Bochs GUI window.
rem Equivalent to: python tools\build_os.py --run-gui
cd /d "%~dp0"
python tools\build_os.py --run-gui
if errorlevel 1 (
    echo.
    echo [run] build_os.py exited with an error (see output above).
    pause
)
