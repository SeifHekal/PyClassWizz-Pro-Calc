# PyClassWiz Pro

**PyClassWiz Pro** is a scientific, symbolic, engineering, and graphing desktop calculator built with Python and PySide6 (v2.0.0).

## Features

12 integrated calculator modes accessible from the sidebar or keyboard shortcuts:

| Mode | Shortcut | Description |
| --- | --- | --- |
| **Calculate** | `Ctrl+1` | General, scientific, and symbolic calculation (`sympy`) |
| **Complex** | `Ctrl+2` | Complex numbers and phasor arithmetic |
| **CS & Logic** | `Ctrl+3` | Computer science, number bases, and bitwise/logic operations |
| **Circuits** | `Ctrl+4` | Electrical circuit analysis helpers |
| **Matrix** | `Ctrl+5` | Matrix operations |
| **Vector** | `Ctrl+6` | Vector arithmetic |
| **Equations** | `Ctrl+7` | Equation and inequality solver |
| **Statistics** | `Ctrl+8` | Statistical analysis and regression |
| **Table & Sheet** | `Ctrl+9` | Function tables and spreadsheet-style evaluation |
| **Graphing** | `Ctrl+0` | Function plotting (`matplotlib`) |
| **Units & Constants** | `Ctrl+U` | Unit conversions (`pint`) and physical constants |
| **Formulas** | `Ctrl+F` | Engineering and math formula reference |

Additional capabilities:
- **Variables & Memory**: Persistent `A–F`, `X`, `Y`, `M`, and `Ans` variables
- **Themes**: Dark and Light modes styled with `styles.qss`
- **Localization**: English and Arabic (RTL) interface toggle
- **Formatting**: Configurable angle units, number format, imaginary unit, and precision digits

## Project Structure

```text
├── core/          # Math, circuit, CS, units, formulas, formatting & settings engines
├── ui/            # PySide6 main window, themes, icons, widgets & mode views
│   └── modes/     # Individual calculator mode widgets
├── tests/         # Unit, production quality & UI quality tests
├── main.py        # Application entry point
├── styles.qss     # Application stylesheet
├── runner.bat     # Convenience launcher (sets up .venv & runs main.py)
├── build_exe.bat  # Runs tests & builds standalone exe with PyInstaller
└── PyClassWizPro.spec
```

## Requirements

- Python `>= 3.11`
- Dependencies in `requirements.txt`: `PySide6`, `sympy`, `numpy`, `scipy`, `matplotlib`, `pint`

## Running from Source

### Windows (Quick Start)
Run `runner.bat` — it creates `.venv`, installs dependencies, and launches `main.py` automatically.

### Manual Setup
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## Building the Standalone Executable

Run `build_exe.bat` (or run PyInstaller directly):
```bash
pyinstaller --noconfirm --clean PyClassWizPro.spec
```
The compiled binary is written to `dist\PyClassWizPro.exe`.

## Downloads

Pre-built Windows executables are available on the [Releases](https://github.com/SeifHekal/PyClassWizz-Pro-Calc/releases) page.
