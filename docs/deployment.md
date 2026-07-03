# Deployment

The final Windows delivery target is Nuitka standalone packaging.

```powershell
python -m nuitka --standalone --windows-console-mode=disable --enable-plugin=pyqt6 main.py
```

For phase 1, install dependencies and run tests before packaging.

