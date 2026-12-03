#!/usr/bin/env python3
"""
Launcher.

Pick a window by name, or pass one on the command line:

    python main.py                 # shows the picker
    python main.py vdp_hall        # Van der Pauw and Hall in one window
    python main.py iv_sweep        # one experiment
    python main.py plotter a.csv   # the CSV plotter, optionally with files

Once `uv sync` has installed the project into its environment, the same
thing is reachable as `smu-lab-suite` (or `uv run smu-lab-suite` from
the checkout), with the same arguments.

This file is deliberately thin. Everything it used to hold moved to
`core/launcher.py` in Wave 7e, because a console script has to name an
importable function and pointing one at `main.py` would install a
top-level `main` module into the environment - a name every other
package also thinks is theirs. See that module for the reasoning.

Both routes run the same `main()`. Adding an experiment or a window is
an edit to `core/launcher.py`: its entry in `WINDOWS` and its sentence
in `DESCRIPTIONS`.
"""
from smuniversal_lab_suite.core.launcher import (  # noqa: F401
    EXPERIMENTS,
    WINDOWS,
    main,
)

if __name__ == "__main__":
    main()
