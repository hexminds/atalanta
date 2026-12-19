@echo off
rem One-click launcher: build the kernel and boot it in a Bochs GUI window.
rem Keeps the FAT32 root disk across launches (--persist); delete
rem dist\atalanta-persist-root.img to return to a pristine root disk.
rem Equivalent to: python tools\build_os.py --run-gui --persist
cd /d "%~dp0"
python tools\build_os.py --run-gui --persist
if errorlevel 1 (
    echo.
    echo [run] build_os.py exited with an error (see output above).
    pause
)
