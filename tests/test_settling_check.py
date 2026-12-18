"""Which runs carry a settling check, without a window.

`SettlingCheckMixin.settling_columns` decides what goes in a run's four
`settling_*` columns. A check measures one contact pair of one sample,
so stamping it on another sample's run, or on another switch-box
position's, would put a time constant in a file that was never measured
for it - and nothing in the file could say so.

* every run of a tab with the check carries the four columns, empty
  until there is a matching check, so the file's columns do not depend
  on the order things were done in;
* a matching run carries the check's numbers and flags;
* the check's own run carries none;
* the IV sweep's dict parameters and the four-contact dataclasses are
  both read.
"""
import types

from smuniversal_lab_suite.experiments.settling_check import (
    SETTLING_COLUMNS,
    SettlingCheckMixin,
    SettlingRecord,
    SettlingRequest,
)

SAMPLE = types.SimpleNamespace(sample_id="s-1")
OTHER = types.SimpleNamespace(sample_id="s-2")


class _Tab(SettlingCheckMixin):
    pass


def _record(position="A"):
    return SettlingRecord(sample_id="s-1", position=position, label="PosA",
                          tau_s=0.41, delay_s=2.9, target=1e-3,
                          note="noise-limited")


def _four_contact(sample=SAMPLE, position="A"):
    return types.SimpleNamespace(sample=sample, position=position)


def test_no_check_yet_gives_empty_columns():
    columns = _Tab().settling_columns(_four_contact())
    assert list(columns) == list(SETTLING_COLUMNS)
    assert set(columns.values()) == {""}


def test_a_matching_run_carries_the_check():
    tab = _Tab()
    tab.settling_record = _record()
    assert tab.settling_columns(_four_contact()) == {
        "settling_tau_s": 0.41, "settling_delay_s": 2.9,
        "settling_target": 1e-3, "settling_note": "noise-limited"}


def test_another_position_or_sample_does_not():
    tab = _Tab()
    tab.settling_record = _record()
    for parameters in (_four_contact(position="B"),
                       _four_contact(sample=OTHER)):
        assert set(tab.settling_columns(parameters).values()) == {""}


def test_the_iv_sweeps_dict_has_no_position():
    tab = _Tab()
    tab.settling_record = _record(position="")
    assert tab.settling_columns({"sample": SAMPLE})["settling_tau_s"] == 0.41
    assert tab.settling_columns({"sample": OTHER})["settling_tau_s"] == ""


def test_the_check_itself_carries_none():
    tab = _Tab()
    tab.settling_record = _record()
    request = SettlingRequest(sample=SAMPLE, sweep=None, mode="current",
                              level=1e-6, compliance=1.0, position="A",
                              label="PosA")
    assert tab.settling_columns(request) == {}


def test_an_unresolved_tau_is_written_empty():
    record = SettlingRecord(sample_id="s-1", position="", label="run",
                            tau_s=None, delay_s=None, target=1e-3,
                            note="no signal above the noise")
    columns = record.columns()
    assert columns["settling_tau_s"] == "" and columns["settling_delay_s"] == ""
