"""
Results table - one row per completed run.

Unlike Van der Pauw, which collapses each run to a single averaged
resistance, Hall keeps V+ and V- as separate columns. They are not two
estimates of one quantity: reversing the current is one of the two
reversals the eight-term average needs, so both numbers are carried
forward into the calculation individually.

Copy takes exactly four ticked rows - PosC+, PosC-, PosD+, PosD- - and
refuses any other selection.
"""
from tkinter import ttk

from smuniversal_lab_suite.core.gui.tooltips import results_help, tip

COLUMNS = ("sample", "position", "b_pol", "current", "vplus", "vminus")
HEADINGS = ["Sample", "Position", "B pol", "I (A)", "V+ (V)", "V- (V)"]
WIDTHS = [150, 80, 60, 100, 110, 110]


def build_results_panel(exp, parent):
    """Build the results Treeview and its buttons. Sets exp.tree."""
    frame = ttk.LabelFrame(exp.col_right, text="Results", padding=6)
    frame.pack(fill="both", expand=True)

    # Seven rows, not eight. A Hall calculation needs
    # exactly four ticked rows - the four (position, B sign) pairs - so
    # seven still shows a complete set and most of a second. The row
    # bought about twenty vertical pixels, and in the combined window
    # this column is what sets the whole window's height: Hall's
    # results-plus-calculation column is the tallest thing either tab
    # contains. The table scrolls; the window does not.
    exp.tree = ttk.Treeview(frame, columns=COLUMNS, show="tree headings", height=7)
    exp.tree.heading("#0", text="")
    exp.tree.column("#0", width=32, anchor="center", stretch=False)

    for key, title, width in zip(COLUMNS, HEADINGS, WIDTHS):
        exp.tree.heading(key, text=title)
        exp.tree.column(key, width=width, anchor="center")
    exp.tree.pack(fill="both", expand=True)
    exp.tree.bind("<Button-1>", exp.toggle_row)
    tip(exp, exp.tree,
        "One row per run: one switch-box position at one field "
        "polarity. V+ and V- are the voltages read at +I and -I.",
        name="Results table")

    # Left to right in the order they get used: pull the good runs into
    # the calculation, save what's worth keeping, discard what isn't.
    buttons = ttk.Frame(frame)
    buttons.pack(fill="x", pady=(6, 0))
    ttk.Button(buttons, text="Copy ticked → Calc",
               command=exp.copy_over).pack(side="left", padx=(0, 6))
    # Its own words rather than the shared ones: on this tab it saves
    # the Van der Pauw tab as well.
    tip(exp, ttk.Button(buttons, text="Save snapshot → CSV",
                        command=exp.save_runs),
        "Write every run in this table and the Van der Pauw tab's to CSV, "
        "one file per sample per tab, and refresh each sample's summary. "
        "The sheet resistance every Hall result quotes comes from those "
        "Van der Pauw runs, so they are saved together. Nothing reaches "
        "disk until you press this.").pack(side="left", padx=(0, 6))
    ttk.Button(buttons, text="Delete ticked",
               command=exp.delete_ticked).pack(side="left", padx=(0, 6))
    ttk.Button(buttons, text="Clear all",
               command=exp.clear_output).pack(side="left")
    results_help(exp, frame, buttons,
                 "Put the four ticked runs' voltages into the "
                 "calculation. It takes exactly PosC and PosD at + and - "
                 "field, one run each, and refuses anything else rather "
                 "than half-fill the boxes.")
