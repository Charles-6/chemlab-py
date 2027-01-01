# Shortcut copy

`ChemLab Studio.lnk` is a copy of the current Windows desktop shortcut. Its displayed name is version-free; the shortcut Description property records the release.

The shortcut targets this checkout and the current machine's Python installation. After moving or cloning the repository, regenerate the desktop and repository copies with:

```powershell
powershell -ExecutionPolicy Bypass -File tools\make_shortcut.ps1
```
