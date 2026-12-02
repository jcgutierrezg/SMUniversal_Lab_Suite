"""Where a window saves before anyone presses Save path...

`~/Documents`, not the home folder itself: a newcomer who saves without
choosing a folder should find the file among their documents, not loose
in `C:\\Users\\<name>` beside `AppData`. Where the home folder has no
Documents, the home folder.

conftest points `~` at a temporary folder for every test, so these
build that folder's contents rather than touch the real profile.
"""
import os

import pytest

from smuniversal_lab_suite.core import base_app

# One test builds a window, so the file gets a process of its own.
pytestmark = [pytest.mark.gui]


def _home():
    return os.path.expanduser("~")


def test_documents_when_the_home_folder_has_one(check):
    documents = os.path.join(_home(), "Documents")
    os.makedirs(documents)
    check("~/Documents", base_app.default_save_folder() == documents,
          base_app.default_save_folder())


def test_the_home_folder_when_it_has_none(check):
    check("no Documents yet",
          not os.path.isdir(os.path.join(_home(), "Documents")))
    check("~", base_app.default_save_folder() == _home(),
          base_app.default_save_folder())


def test_a_window_starts_in_the_default_folder(check):
    import tkinter as tk

    from smuniversal_lab_suite.core.identity import SampleRegistry
    from smuniversal_lab_suite.core.ownership import InstrumentOwnership
    from smuniversal_lab_suite.experiments.iv_sweep.experiment import (
        IVSweepExperiment,
    )

    documents = os.path.join(_home(), "Documents")
    os.makedirs(documents)
    root = tk.Tk()
    root.withdraw()
    app = base_app.LabApp(root, IVSweepExperiment,
                          ownership=InstrumentOwnership(),
                          samples=SampleRegistry())
    try:
        check("storage path", app.storage_path == documents,
              app.storage_path)
        check("and the box shows it",
              app.path_display_var.get() == documents)
    finally:
        app.on_close()
