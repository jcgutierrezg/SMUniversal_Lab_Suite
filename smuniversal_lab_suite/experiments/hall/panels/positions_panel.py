"""
Switch-box position (C or D, as the box labels them) and magnetic field
polarity.

Van der Pauw has positions A and B and no field. Hall has C and D and a
field that gets reversed, giving four combinations in total: PosC+,
PosC-, PosD+, PosD-. Those four are exactly what the calculation panel
needs, which is why the Copy button insists on precisely that set.

The two groups sit on separate rows rather than one long one: they are
set together at the bench, but a single row made this the widest thing in
the left column and pushed the whole window past its width budget
(`MAX_WIDTH` in `tests/test_layout.py`, 1600 px).
"""
import tkinter as tk
from tkinter import ttk

from smuniversal_lab_suite.core.gui.tooltips import tip
from smuniversal_lab_suite.core.gui.widgets import contact_check_row


def build_positions_panel(exp, parent):
    """Position radios and B-polarity radios.
    Sets exp.pos_var and exp.field_sign_var."""
    frame = ttk.LabelFrame(exp.col_left, text="Position (switch box) & B polarity",
                           padding=6)
    frame.pack(fill="x", pady=(0, 6))
    tip(exp, frame,
        "Which diagonal carries the current - set on the switch box - "
        "and which way the magnet's field points. The calculation needs "
        "all four combinations; the diagram above follows the choice.")

    pos_row = ttk.Frame(frame)
    pos_row.pack(fill="x")
    ttk.Label(pos_row, text="Switch box:").pack(side="left")
    exp.pos_var = tk.StringVar(value="C")
    for position in ("C", "D"):
        tip(exp, ttk.Radiobutton(pos_row, text=f"Pos {position}",
                                 value=position, variable=exp.pos_var,
                                 command=exp.on_pos_changed),
            f"Switch box position {position}. Set the box to match "
            f"before pressing Run: the run is recorded against this "
            f"position, and nothing can check the box itself."
            ).pack(side="left", padx=4)

    field_row = ttk.Frame(frame)
    field_row.pack(fill="x", pady=(4, 0))
    ttk.Label(field_row, text="B polarity:").pack(side="left")
    exp.field_sign_var = tk.StringVar(value="+")
    for sign in ("+", "-"):
        tip(exp, ttk.Radiobutton(field_row, text=sign, value=sign,
                                 variable=exp.field_sign_var,
                                 command=exp.on_pos_changed),
            "Which way the magnet's field points through the sample, as "
            "it is set on the bench. Each run is recorded with it, and "
            "the calculation pairs the + runs against the - ones."
            ).pack(side="left", padx=4)

    # Here rather than in the setup panel: it is about the contacts the
    # box connects, and the middle column has no height left to give.
    contact_check_row(exp, frame)
