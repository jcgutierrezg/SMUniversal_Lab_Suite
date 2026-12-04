"""The line between the fleets, and what may cross it.

WHY THIS EXISTS
---------------
`BaseSMU`, `BaseLoad`, `BaseSupply` and `BaseMeter` are siblings on
`BaseInstrument`.
The whole point of that split is a rule that cannot be expressed as a
class relationship:

    Nothing in experiments/ or core/gui/ may know which kind of
    instrument it is talking to.

They ask about declared *capabilities* - `supports_nplc()`,
`supports_ovp()`, `supports_sweep()` - never about a class. There is not
one `isinstance` check against a driver type anywhere in the package,
and that was true before the split; what was missing was anything
holding it true. A method added to `BaseSMU` and called from an
experiment would work perfectly on every SMU and raise
`AttributeError` on the first load, at the bench, mid-run.

So this scans the code rather than trusting the convention, and the
scan is the test. `SMU_ONLY_CALLS` below is the ledger of what is
allowed across the line and why - the same mechanism as `LEDGER` in
`test_driver_contract.py`, for the same reason: the cost of reaching
past the shared surface is paid by writing down why, at the moment of
doing it, rather than by someone debugging a load six months later.
"""
import ast
import collections
import pathlib

from smuniversal_lab_suite.core import provenance
from smuniversal_lab_suite.drivers.base_instrument import BaseInstrument
from smuniversal_lab_suite.drivers.base_load import BaseLoad
from smuniversal_lab_suite.drivers.base_meter import BaseMeter
from smuniversal_lab_suite.drivers.base_smu import BaseSMU
from smuniversal_lab_suite.drivers.base_supply import BaseSupply
from smuniversal_lab_suite.drivers.registry import (
    FLEETS,
    KNOWN_DRIVERS,
    KNOWN_LOADS,
    KNOWN_METERS,
    KNOWN_SMUS,
    KNOWN_SUPPLIES,
    fleet_of,
)

PKG = pathlib.Path(__file__).resolve().parent.parent / "smuniversal_lab_suite"

#: Where a driver instance is in scope under a name this scan can follow.
SCANNED = ("experiments", "core/gui")

#: The local names an experiment or panel binds a driver to. Both
#: spellings are in use and neither is wrong; what matters is that the
#: scan follows whatever is actually written.
DRIVER_NAMES = {"smu", "driver"}

# ---------------------------------------------------------------
# THE LEDGER - what may be called on an SMU but not on any instrument
# ---------------------------------------------------------------
#
# Every entry is a promise that the call site is guarded, or a debt that
# is recorded rather than hidden. Adding one is a decision; the reason
# beside it is the decision.

SMU_ONLY_CALLS = {
    # Both compliance setters. A load has no compliance: its OCP and OPP
    # are *trips* that shut the input down, not ceilings it regulates
    # at, and wiring a setter to one would be fault 11 written on
    # purpose - a command accepted and ignored, with the previous
    # setting left in force.
    #
    # GUARDED, and in exactly one place: `widgets.apply_compliance()`
    # checks `supports_compliance()` before either call and returns a
    # written reason when there is none, which the experiment records.
    # Four experiments used to carry their own if/else around these two
    # lines; the scan finding them at a single call site is the evidence
    # that they no longer do.
    "set_current_limit": "guarded by supports_compliance() in apply_compliance()",
    "set_voltage_limit": "guarded by supports_compliance() in apply_compliance()",

    # The four-axis RangePlan. A load has no source range and no
    # independent measurement range, so the plan cannot be carried out
    # as written - it is absorbed by the driver rather than branched on
    # here, which is the U2722A precedent: one instrument's ordering
    # constraint met inside the driver rather than by changing five
    # experiments.
    #
    # On the 72-13200 that absorption turned out to be able to do more
    # than report. Its manual marks both `UPPer` headers query-only and
    # they are writable, so the driver sets the per-quantity ceilings
    # from the plan and reads them back. Worth recording because the
    # first version of this entry said the opposite, on the manual's
    # authority.
    "apply_ranges": "absorbed by the driver, which ranges and confirms",

}


def _driver_attribute_uses():
    """Every attribute reached through a driver-bound name, and where.

    A deliberately shallow scan: attributes of a bare local called `smu`
    or `driver`. It does not follow `self.app.instruments[...]` or a
    driver passed under another name, so it under-reports rather than
    over-reports - and under-reporting is the right direction for a
    check whose failure mode is a false accusation against a working
    call site. What it catches is the ordinary case, which is every
    call site in the package today.
    """
    uses = collections.defaultdict(set)
    for rel in SCANNED:
        for path in (PKG / rel).rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if (isinstance(node, ast.Attribute)
                        and isinstance(node.value, ast.Name)
                        and node.value.id in DRIVER_NAMES):
                    uses[node.attr].add(
                        str(path.relative_to(PKG)).replace("\\", "/"))
    return uses


def test_experiments_and_gui_only_reach_the_shared_surface(check):
    """The rule itself.

    A call that is neither on `BaseInstrument` nor in the ledger is the
    failure this file exists for: it works on every SMU and breaks on
    the first load.
    """
    uses = _driver_attribute_uses()
    check("the scan found call sites at all", len(uses) > 20,
          f"only {len(uses)} attributes seen - has the scan stopped "
          f"following how a driver is named?")

    for name in sorted(uses):
        if hasattr(BaseInstrument, name):
            continue
        where = ", ".join(sorted(uses[name]))
        check(f"{name}() is on BaseInstrument or in the ledger",
              name in SMU_ONLY_CALLS,
              f"called on a driver in {where}, but it exists only on "
              f"BaseSMU. Either move it to BaseInstrument, guard the "
              f"call site with a capability check, or add it to "
              f"SMU_ONLY_CALLS with the reason.")


def test_the_ledger_has_no_stale_entries(check):
    """An entry for a call nobody makes any more.

    A ledger that only ever grows stops being a record of decisions and
    becomes a list of exemptions nobody can audit. Same guard as
    `test_the_exemptions_are_still_the_only_ones` in
    `test_sentinel_handling.py`.
    """
    uses = _driver_attribute_uses()
    for name in sorted(SMU_ONLY_CALLS):
        check(f"{name} is still called somewhere", name in uses,
              "no call site left - delete the ledger entry")
        check(f"{name} is still SMU-only", not hasattr(BaseInstrument, name),
              "it is on BaseInstrument now - delete the ledger entry")


def test_the_compliance_setters_have_exactly_one_call_site(check):
    """The ledger says both are guarded. This is that claim, checked.

    `widgets.apply_compliance()` is where `supports_compliance()` is
    consulted, so a second call site anywhere else is an unguarded one
    by construction - it would work on every SMU and raise on the
    first load, which is the failure this whole file exists to prevent.

    Written as "one file" rather than "one line" deliberately: the
    helper legitimately calls each setter once, on opposite sides of an
    if/else.
    """
    uses = _driver_attribute_uses()
    for name in ("set_current_limit", "set_voltage_limit"):
        where = uses.get(name, set())
        check(f"{name} is called from one place", where == {"core/gui/widgets.py"},
              f"called from {sorted(where) or 'nowhere'}; it must go "
              f"through widgets.apply_compliance(), which is where "
              f"supports_compliance() is checked")


def test_every_registered_driver_is_a_base_instrument(check):
    for cls in KNOWN_DRIVERS:
        check(f"{cls.__name__} is a BaseInstrument",
              issubclass(cls, BaseInstrument))


def test_the_union_is_the_fleets(check):
    """`KNOWN_DRIVERS` is derived, not another hand-kept list.

    A driver registered in a fleet and left out of identification would
    be invisible to `*IDN?` resolution while passing every contract
    suite - present and unreachable.
    """
    fleets = {"smu": KNOWN_SMUS, "load": KNOWN_LOADS,
              "supply": KNOWN_SUPPLIES, "meter": KNOWN_METERS}
    check("FLEETS names exactly these lists",
          {name: list(members) for name, members in FLEETS.items()}
          == {name: list(members) for name, members in fleets.items()},
          sorted(FLEETS))
    names = sorted(fleets)
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            both = set(fleets[first]) & set(fleets[second])
            check(f"no driver is in both {first} and {second}", not both,
                  sorted(c.__name__ for c in both))
    check("the union is exactly the fleets",
          set(KNOWN_DRIVERS)
          == {cls for members in fleets.values() for cls in members})
    check("and holds each driver once",
          len(KNOWN_DRIVERS) == len(set(KNOWN_DRIVERS)))

    bases = {"smu": BaseSMU, "load": BaseLoad, "supply": BaseSupply,
             "meter": BaseMeter}
    for name, members in fleets.items():
        for cls in members:
            check(f"{cls.__name__} is on the {name} contract",
                  issubclass(cls, bases[name]))
            check(f"{cls.__name__} is filed under {name}",
                  fleet_of(cls) == name, f"{fleet_of(cls)}")
            others = [b.__name__ for n, b in bases.items()
                      if n != name and issubclass(cls, b)]
            check(f"{cls.__name__} is on no other fleet's contract",
                  not others,
                  f"also a {others} - it would inherit a contract half of "
                  f"whose questions do not apply to it")
    check("an unregistered class belongs to no fleet",
          fleet_of(BaseInstrument) is None)


def test_the_staleness_fingerprint_covers_every_base(check):
    """Each fleet's bases are in its own list, and only its own.

    The split moved the software sweep, the sentinel handling and the
    readback grading out of `base_smu.py`. A shared-paths list still
    naming only that file would go on answering - it would simply stop
    covering the engine that steps every software sweep, so a change
    there would mark nothing stale and every note would keep reading
    `commissioned`. That is fault 31: a stamp that has stopped moving
    is indistinguishable from one with nothing to report.

    Per fleet, and that half was live for exactly one checkup. A load
    inherits nothing from `base_smu.py`, so fingerprinting it against
    the union was wrong in both directions at once - a change to the
    load contract marked nothing stale, and an edit to an SMU's
    compliance handling marked the load stale for a file it does not
    have.
    """
    by_fleet = provenance.SHARED_CODE_PATHS_BY_FLEET

    def source_of(base):
        return f"drivers/{pathlib.Path(base.__module__.replace('.', '/')).name}.py"

    shared = source_of(BaseInstrument)
    expected = {"smu": {shared, source_of(BaseSMU)},
                "load": {shared, source_of(BaseLoad)},
                "supply": {shared, source_of(BaseSupply)},
                "meter": {shared, source_of(BaseMeter)}}
    for fleet, wanted in expected.items():
        got = set(by_fleet.get(fleet, ()))
        check(f"{fleet}: exactly its own bases", got == wanted,
              f"has {sorted(got)}, wants {sorted(wanted)}")

    check("every fleet in the registry has a path list, and no other",
          set(by_fleet) == set(FLEETS), sorted(by_fleet))
    check("the union is derived, not hand-kept",
          set(provenance.SHARED_CODE_PATHS)
          == {p for paths in by_fleet.values() for p in paths})
    for rel in sorted(provenance.SHARED_CODE_PATHS):
        check(f"{rel} exists", (PKG / rel).is_file(),
              "a path that is not there contributes nothing to the "
              "digest and says so nowhere")

    # And the paths a driver is actually fingerprinted against.
    bases = {"smu": BaseSMU, "load": BaseLoad, "supply": BaseSupply,
             "meter": BaseMeter}
    for fleet, members in FLEETS.items():
        cls = members[0]
        paths = provenance.code_paths_for(f"drivers/{cls.__name__}.py",
                                          fleet=fleet)
        for other_fleet, base in bases.items():
            if other_fleet == fleet:
                continue
            other = source_of(base)
            check(f"{cls.__name__} is not fingerprinted against {other}",
                  other not in paths, sorted(paths))


def test_every_limit_gate_says_which_axis_it_is_driving(check):
    """`check_source_point()` must be told which quantity is commanded.

    The gate takes a swept level for one argument and a compliance for
    the other, and only the first has a meaningful sign. Without
    `sourcing`, `SMULimits` checks no polarity at all - which is the
    safe default for a low-level call and a silently missing guard at a
    call site that meant to have one.

    So the requirement is enforced here rather than by a default that
    guesses. Both directions of getting it wrong have now happened:
    checking the compliance refused a legal 0.7 V sweep at the bench
    because the current range was 30 A, and omitting the argument turns
    the one-quadrant guard off without anything saying so.
    """
    calls = 0
    for rel in SCANNED:
        for path in (PKG / rel).rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Attribute)
                        and node.func.attr == "check_source_point"):
                    continue
                calls += 1
                where = (f"{str(path.relative_to(PKG)).replace(chr(92), '/')}"
                         f":{node.lineno}")
                check(f"{where} names the commanded axis",
                      any(kw.arg == "sourcing" for kw in node.keywords),
                      "pass sourcing='current' or sourcing='voltage' - "
                      "without it the one-quadrant polarity check does "
                      "not run and a load will accept a sweep into a "
                      "region it cannot enter")
    check("the scan found the call sites", calls >= 8,
          f"only {calls} found - has the gate been renamed?")
