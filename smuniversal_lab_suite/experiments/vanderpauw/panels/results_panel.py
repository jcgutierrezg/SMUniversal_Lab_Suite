"""
Results table - one row per completed run.

Rows carry a ☑/☐ tick in the tree column. Copy takes exactly two ticked
rows, one at position A and one at B, and puts their R(ave) values into
the calculation boxes; anything else is refused. Ticked rows are also
what the plot draws.

R(fit) and R² are the straight line through both polarities' readings.
They sit beside R(ave) rather than replacing it: which of the two feeds
the calculation is still to be decided on the bench, and until then
R(ave) does, as it always has.
"""
from tkinter import ttk

from smuniversal_lab_suite.core.gui.tooltips import results_help, tip

COLUMNS = ("sample", "position", "Rpos", "Rneg", "Rave", "Rfit", "r2")
HEADINGS = ["Sample", "Position", "R(pos) [Ω]", "R(neg) [Ω]", "R(ave) [Ω]",
            "R(fit) [Ω]", "R²"]
WIDTHS = [110, 60, 95, 95, 95, 95, 70]


def build_results_panel(exp, parent):
    """Build the results Treeview and its buttons. Sets exp.tree."""
    frame = ttk.LabelFrame(exp.col_right, text="Results", padding=6)
    frame.pack(fill="both", expand=True)

    exp.tree = ttk.Treeview(frame, columns=COLUMNS, show="tree headings", height=8)
    exp.tree.heading("#0", text="")
    exp.tree.column("#0", width=32, anchor="center", stretch=False)

    for key, title, width in zip(COLUMNS, HEADINGS, WIDTHS):
        exp.tree.heading(key, text=title)
        exp.tree.column(key, width=width, anchor="center")
    exp.tree.pack(fill="both", expand=True)
    exp.tree.bind("<Button-1>", exp.toggle_row)
    tip(exp, exp.tree,
        "One row per completed run, still in memory and not yet on "
        "disk. Click the box at the left to tick a row: ticked rows are "
        "what the buttons below and the plot act on. R(ave) is the mean "
        "of the two polarities; R(fit) is the slope of the line through "
        "all their readings.",
        name="Results table")

    # Left to right in the order they get used: pull the good runs into
    # the calculation, save what's worth keeping, discard what isn't.
    buttons = ttk.Frame(frame)
    buttons.pack(fill="x", pady=(6, 0))
    tip(exp, ttk.Button(buttons, text="Copy ticked → Calc",
                        command=exp.copy_over),
        "Put the two ticked runs' R(ave) into the calculation boxes - "
        "one at position A, one at position B - and calculate. Exactly "
        "two rows, one per position, or it refuses: the sheet "
        "resistance needs both A and B."
        ).pack(side="left", padx=(0, 6))
    tip(exp, ttk.Button(buttons, text="Save snapshot → CSV",
                        command=exp.save_runs),
        "Write every run in the table to one CSV per sample, with the "
        "calculation in its header. Nothing reaches disk until you "
        "press this."
        ).pack(side="left", padx=(0, 6))
    tip(exp, ttk.Button(buttons, text="Delete ticked",
                        command=exp.delete_ticked),
        "Discard the ticked runs and their readings. This is why "
        "nothing saves automatically: a run spoiled by a poor contact "
        "never reaches the disk at all."
        ).pack(side="left", padx=(0, 6))
    ttk.Button(buttons, text="Clear all",
               command=exp.clear_output).pack(side="left")
    results_help(exp, frame, buttons, None)
