"""
Commission an instrument before trusting it.

    uv run tools/smu_checkup.py --demo
    uv run tools/smu_checkup.py --list
    uv run tools/smu_checkup.py --address USB0::0x0957::0x4118::MY62030002::INSTR
    uv run tools/smu_checkup.py --address 192.168.1.106 --transport minismu
    uv run tools/smu_checkup.py --address GPIB0::26::INSTR --transport gpib-hs --tiers 1 --trace

Connects, auto-detects the driver exactly as the app does, walks the
contract of the driver's fleet - SMU, electronic load, power supply or
meter, each with its own checkup - and writes a Markdown report plus a
JSON sidecar next to it.

*** FOR AN SMU OR A SUPPLY, NOTHING SHOULD BE CONNECTED TO THE OUTPUT. ***

The checks expect open-circuit behaviour, because an open circuit is a
DUT whose answers are known in advance: 0.1 V should draw no current,
and a sourced current should ride into the voltage limit. With a sample
attached those checks report warnings that are not faults. A load is
the exception: it sinks, so its live checks need a source across its
input, and the tool asks for one instead.

Options:
    --address ADDR     what to connect to
    --transport NAME   visa, visapy, gpib-hs, serial, minismu, demo
    --tiers 1,2        run only some tiers; default is all three
    --skip-burst       leave out the unpaced burst check that ends tier 2
    --out DIR          where to write the report (default: ./checkups)
    --list             list addresses each transport can see, and exit
    --demo             run against the simulated instrument, no hardware
    --quiet            only print the summary
    --nplc N           integration time for the tier 3 measurements
    --trace            record every command and reply in the report
    --driver NAME      choose the driver by display name, for an
                       instrument that does not answer *IDN?
    --sample-connected something is attached: skip the open-circuit
                       checks rather than warn about them
"""
import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import smuniversal_lab_suite
from smuniversal_lab_suite.core.checkup import build_report, checkup_for
from smuniversal_lab_suite.core.checkup.report import write_pacing
from smuniversal_lab_suite.core.provenance import code_paths_for, describe
from smuniversal_lab_suite.core.transports.minismu_transport import (
    MiniSMUTransport,
)
from smuniversal_lab_suite.core.transports.ni_gpib_usb_hs_transport import (
    NIUSBGPIBTransport,
)
from smuniversal_lab_suite.core.transports.null_transport import NullTransport
from smuniversal_lab_suite.core.transports.serial_transport import (
    SerialTransport,
)
from smuniversal_lab_suite.core.transports.visa_transport import (
    VisaPyTransport,
    VisaTransport,
)
from smuniversal_lab_suite.drivers.registry import (
    UnknownInstrumentError,
    all_driver_names,
    driver_by_display_name,
    identify,
)

TRANSPORTS = {
    "visa": VisaTransport,
    "visapy": VisaPyTransport,
    "gpib-hs": NIUSBGPIBTransport,
    "serial": SerialTransport,
    "minismu": MiniSMUTransport,
    "demo": NullTransport,
}

# A VISA resource string always starts with an interface type and a
# board number. A "COM3" or "/dev/ttyACM0" never does - and picking the
# wrong transport for one of those is the most likely way to get an
# error about a backend that was never the problem.
VISA_RESOURCE = re.compile(r"^(USB|GPIB|TCPIP|ASRL|PXI|VXI|FIREWIRE)\d*::",
                           re.IGNORECASE)

# Which transports can plausibly own a plain port name. Listed in the
# refusal message below, because the tool cannot tell them apart from
# the address alone and guessing means writing bytes at an instrument
# on the strength of a hunch.
PORT_TRANSPORTS = ("minismu", "serial")


def inferred_transport(address):
    """Return only the transport the checkup may choose implicitly.

    VISA resource spelling means VISA, including GPIB. The direct USB-HS
    stack is intentionally absent: it must always be named explicitly.
    """
    text = str(address).strip()
    return "visa" if VISA_RESOURCE.match(text) else None


class _RecordingClient:
    """Records calls made on a method-call transport's client object.

    `install_trace` wraps `write` and `query`, which is everything for a
    text instrument. The miniSMU is not a text instrument: its transport
    carries method calls on `transport.client`, and `query` answers only
    `*IDN?`. So `--trace` on that instrument produced a report with a
    single line in it - the identity - and nothing else.

    That is the one driver in the registry whose exact exchanges cannot
    be audited from a bench report. Every other one can be checked
    against the strings it actually sent, which is how a driver sending
    another instrument's dialect gets caught; this one had to be taken
    on trust.

    A proxy rather than monkey-patching the client's own attributes,
    because the client is a third-party object and may not tolerate
    having bound methods reassigned. Non-callable attributes pass
    straight through.
    """

    def __init__(self, inner, sink):
        # Bypass __setattr__ so these two do not recurse through the
        # proxy on their way in.
        object.__setattr__(self, "_inner", inner)
        object.__setattr__(self, "_sink", sink)

    def __getattr__(self, name):
        attr = getattr(self._inner, name)
        if not callable(attr):
            return attr
        sink = self._sink

        def call(*args, **kwargs):
            rendered = _render_call(name, args, kwargs)
            started = time.perf_counter()
            try:
                result = attr(*args, **kwargs)
            except Exception as exc:
                sink.append(TraceEntry(time.perf_counter() - started, rendered,
                             f"!! {type(exc).__name__}: {exc}", started))
                raise
            sink.append(TraceEntry(time.perf_counter() - started, rendered,
                         "" if result is None else str(result)[:120], started))
            return result

        return call

    def __setattr__(self, name, value):
        setattr(self._inner, name, value)


def _render_call(name, args, kwargs):
    """`set_current_limit(0.0001, channel=1)` - what a trace line says.

    Formatted like the call the driver made rather than like a SCPI
    string, because that is what it was. Pretending otherwise would
    invent a wire format this instrument does not have.
    """
    parts = [repr(a) for a in args]
    parts += [f"{k}={v!r}" for k, v in sorted(kwargs.items())]
    return f"client.{name}({', '.join(parts)})"


class TraceEntry(tuple):
    """One exchange: `(elapsed, sent, reply)`, and when it began.

    Still a three-tuple, so everything that unpacks a trace keeps
    working. `at` is the `time.perf_counter()` reading when the call
    started; `trace_times()` turns those into seconds from the first.

    Added on 2026-10-14. Two Keithley 487 checkups lost a reading at a
    step where the command stream was identical, command for command,
    to a run that did not - and the bus timings matched to 3 ms. What
    differed, if anything, was the time *between* commands, which a
    trace of durations alone cannot show.
    """

    def __new__(cls, elapsed, sent, reply, at):
        entry = super().__new__(cls, (elapsed, sent, reply))
        entry.at = at
        return entry


def trace_times(trace):
    """Seconds from the first entry to the start of each, or None for an
    entry recorded without one."""
    origin = next((e.at for e in trace if getattr(e, "at", None)
                   is not None), None)
    return [None if origin is None or getattr(e, "at", None) is None
            else e.at - origin for e in trace]


def install_trace(transport, sink):
    """Wrap write/query so every exchange is recorded.

    A result row says which *check* failed. When the failure is a
    timeout that says nothing about which command caused it - the
    2401's current-source reading times out somewhere between six
    commands, and the report cannot tell you which. This can.

    Wraps the public methods rather than the private _write/_read so
    the transport's own locking is left alone.

    Must be installed AFTER `connect()`: a method-call transport builds
    its client there, and wrapping beforehand would record a client that
    is then replaced.
    """
    original_write = transport.write
    original_query = transport.query
    original_read = transport.read

    def write(text):
        started = time.perf_counter()
        try:
            result = original_write(text)
        except Exception as exc:
            sink.append(TraceEntry(time.perf_counter() - started, text, f"!! {exc}", started))
            raise
        sink.append(TraceEntry(time.perf_counter() - started, text, "", started))
        return result

    def query(text, timeout_s=3.0):
        started = time.perf_counter()
        try:
            reply = original_query(text, timeout_s=timeout_s)
        except Exception as exc:
            # Records and re-raises. The trace is the only place that
            # names WHICH command went unanswered, so it must not stop
            # recording at the exact moment the link fails.
            sink.append(TraceEntry(time.perf_counter() - started, f"{text}  [?]",
                         f"!! {type(exc).__name__}: {exc}", started))
            raise
        sink.append(TraceEntry(time.perf_counter() - started, f"{text}  [?]",
                     str(reply).strip()[:120], started))
        return reply

    def read(timeout_s=3.0):
        # A reply with no command in front of it: the 487 measures
        # because it was addressed to talk. Shown as a bare talk so the
        # trace still says which reading went unanswered.
        started = time.perf_counter()
        try:
            reply = original_read(timeout_s=timeout_s)
        except Exception as exc:
            sink.append(TraceEntry(time.perf_counter() - started, "<talk>  [?]",
                         f"!! {type(exc).__name__}: {exc}", started))
            raise
        sink.append(TraceEntry(time.perf_counter() - started, "<talk>  [?]",
                     str(reply).strip()[:120], started))
        return reply

    transport.write = write
    transport.query = query
    transport.read = read

    # Method-call transports carry their traffic here instead. Guarded
    # rather than assumed: every other transport in the registry has no
    # `client`, and this must not become a reason a trace fails to
    # install on the instruments where it already worked.
    client = getattr(transport, "client", None)
    if client is not None and not isinstance(client, _RecordingClient):
        try:
            transport.client = _RecordingClient(client, sink)
        except Exception:
            # A transport that refuses the assignment keeps its text
            # trace. Losing the client trace is a gap in a report;
            # raising here would lose the whole run.
            pass


BANNER = """
+--------------------------------------------------------------+
|  Disconnect everything from the output terminals before this  |
|  runs. It sources small voltages and currents, and it checks  |
|  them against open-circuit expectations.                      |
+--------------------------------------------------------------+
"""


def list_addresses():
    """What each transport can see, with the flag needed to use it.

    Printing the flag matters: a plain port name shows up under both
    'serial' and 'minismu', and the address alone does not say which
    instrument is on it.
    """
    for name, cls in TRANSPORTS.items():
        if name == "demo":
            continue
        try:
            found = cls.list_available()
        except Exception as exc:
            print(f"  --transport {name:<9} unavailable: {exc}")
            continue
        print(f"  --transport {name:<9} "
              f"{', '.join(found) if found else 'nothing found'}")
        summary = getattr(cls, "scan_summary", None)
        if summary is not None:
            for line in summary():
                print(f"  {'':<22} {line}")
    print("\n  A COM port appears under both 'serial' and 'minismu' - the "
          "address\n  cannot say which instrument is on it. The Undalogic "
          "miniSMU needs\n  'minismu'; everything else on a port needs "
          "'serial'.")


def _driver_source(driver_cls):
    """The driver's own file, relative to the package root.

    Package-relative, as `core.provenance` holds every code path: an
    installed copy has no repository, and the docs build compares this
    against the note's `driver` field, which is package-relative too.

    Taken from the class rather than from a name-mangling rule, because
    the two have already disagreed once: `KeysightU2722A` lives in
    `keysight_u2722a.py`, but `UndalogicMiniSMU` lives in
    `undalogic_minismu.py`, not `undalogic_mini_smu.py`. A fingerprint
    computed over the wrong file would be perfectly stable and
    perfectly meaningless.
    """
    module = sys.modules.get(driver_cls.__module__)
    path = getattr(module, "__file__", None)
    if not path:
        return None
    root = os.path.dirname(os.path.abspath(smuniversal_lab_suite.__file__))
    return os.path.relpath(os.path.abspath(path), root).replace(os.sep, "/")


LOAD_BANNER = """
+--------------------------------------------------------------+
|  This is an electronic LOAD. It sinks; it cannot source.      |
|                                                               |
|  Its live checks need something pushing into it - a bench     |
|  supply at a few volts, current-limited. With nothing         |
|  attached every reading is zero whether the driver works or   |
|  not, so those checks are skipped rather than passed.         |
+--------------------------------------------------------------+
"""


def _confirm_nothing_attached():
    """The open-circuit confirmation, for a source-measure unit."""
    print(BANNER)
    answer = input("Nothing connected to the output? [y/N] ").strip().lower()
    if answer != "y":
        print("Stopping. Re-run with --tiers 1,2 to skip the sourcing "
              "checks.")
        return False
    return True


def _confirm_source_attached(args):
    """The opposite question, for an electronic load.

    A load sinks; it cannot make anything happen on its own. With
    nothing across its terminals every live reading is zero whether its
    driver works or not, so tier 3 would skip everything - which is
    honest, and also a wasted trip to the bench.

    `--sample-connected` answers it from the command line, which is how
    a scripted run says "yes, there is a supply on it".
    """
    if getattr(args, "sample_connected", False):
        return True
    print(LOAD_BANNER)
    answer = input("Is a source connected to the input? [y/N] ").strip().lower()
    if answer == "y":
        return True
    print("Continuing anyway - tier 3 will look at the terminals and skip "
          "its live checks if it finds nothing. Re-run with a supply "
          "attached, or --tiers 1,2, to avoid the empty section.")
    return True


def _fleet(driver):
    """'smu', 'load', 'supply' or 'meter' - which contract this driver
    is on.

    Asked here and nowhere else in this file: the tool needs it to
    choose a checkup, to pick the base classes a fingerprint covers and
    to phrase one line of output, and that is the whole of what it needs
    to know about the fleet.

    By contract class rather than by registry lookup, for the same
    reason `checkup_for()` is: a driver chosen by hand may not be
    registered, and it still has a base class.
    """
    from smuniversal_lab_suite.drivers.base_meter import BaseMeter
    from smuniversal_lab_suite.drivers.base_smu import BaseSMU
    from smuniversal_lab_suite.drivers.base_supply import BaseSupply

    if isinstance(driver, BaseSMU):
        return "smu"
    if isinstance(driver, BaseSupply):
        return "supply"
    if isinstance(driver, BaseMeter):
        return "meter"
    return "load"


def release_instrument(driver):
    """Leave the instrument as a disconnect from the app would.

    The app calls a driver's optional `release_front_panel()` when it
    disconnects; the checkup did not, so a checkup left the Z+ in remote
    and the B2987A's ammeter input switched on (2026-11-18). Cleanup only:
    the report is already written, and a failure here must not replace
    whatever ended the session.
    """
    release = getattr(driver, "release_front_panel", None)
    if release is None:
        return
    try:
        release()
    except Exception:
        pass


def main():
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--address", default="")
    # No default. A default of "visa" meant that pointing this at a
    # COM port reported "No VISA backend could open 'COM3'" - which
    # blames the backend for a transport choice the tool made silently.
    parser.add_argument("--transport", default=None, choices=TRANSPORTS)
    parser.add_argument("--tiers", default="1,2,3")
    parser.add_argument(
        "--skip-burst", action="store_true",
        help="do not send the unpaced configuration bursts at the end. On "
             "an instrument that drops commands they end the session, and "
             "the GSM-20H10 once needed a power cycle afterwards - so a "
             "repeat run may want them off. The report says they were "
             "skipped")
    parser.add_argument("--out", default="checkups")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--nplc", type=float, default=None,
                        help="integration time for the Tier 3 measurements. "
                             "Defaults to the fast end of the model's range. "
                             "Run twice at different values and the "
                             "difference in 'time per reading' is what an "
                             "aperture actually costs on that instrument.")
    parser.add_argument("--trace", action="store_true",
                        help="log every command and reply with its elapsed "
                             "time, and include the trace in the report. Use "
                             "when a check hangs or times out and the result "
                             "alone does not say which command did it.")
    parser.add_argument(
        "--driver", default=None, metavar="NAME",
        help="use this driver rather than identifying the instrument by "
             "*IDN?. For instruments that do not answer *IDN? at all - the "
             "Keithley 487 and 236 - and give the display name, e.g. "
             "--driver \"Keithley 487\". The driver then confirms the "
             "model itself.")
    parser.add_argument("--sample-connected", action="store_true",
                        help="something IS attached; skip the open-circuit "
                             "checks rather than warning about them")
    args = parser.parse_args()

    if args.list:
        print("Addresses visible to each transport:\n")
        list_addresses()
        return 0

    if args.transport is None and args.address and not args.demo:
        inferred = inferred_transport(args.address)
        if inferred is not None:
            args.transport = inferred
            print(f"Address looks like a VISA resource; using "
                  f"--transport {inferred}.")
        else:
            options = " or ".join(f"--transport {t}"
                                  for t in PORT_TRANSPORTS)
            parser.error(
                f"{args.address!r} is not a VISA resource string, so the "
                f"transport has to be stated: {options}.\n"
                f"  The Undalogic miniSMU needs 'minismu' - it is driven "
                f"through its own Python library, not VISA.\n"
                f"  Run --list to see which transport finds which address.")

    if args.demo:
        args.transport = "demo"
        args.address = args.address or "demo"
        # The simulated instrument models a resistor across its
        # terminals, so it is never an open circuit. Saying so keeps a
        # demo run a clean pass, which is what makes it usable as a
        # self-test of this tool.
        args.sample_connected = True

    open_circuit = not args.sample_connected

    if not args.address:
        parser.error("--address is required (or use --demo, or --list)")

    tiers = tuple(int(t) for t in args.tiers.split(",") if t.strip())

    # The "disconnect everything" prompt used to live here, before the
    # instrument had been identified - and it is the wrong question to
    # ask an electronic load, which needs a source attached for any of
    # its live checks to mean anything. Asking it blind would have told
    # a load operator to guarantee the exact condition that makes the
    # checkup worthless.
    #
    # So it moved below `identify()`. You cannot ask a sensible question
    # about what is connected until you know what it is connected to.

    log = (lambda text: None) if args.quiet else print

    transport = TRANSPORTS[args.transport]()
    log(f"Connecting to {args.address} over {args.transport}...")
    try:
        transport.connect(args.address)
    except Exception as exc:
        print(f"Could not connect: {exc}")
        return 1

    trace = []
    if args.trace:
        install_trace(transport, trace)

    driver = None
    try:
        try:
            if args.driver:
                # Chosen by hand, as at the app's Connect. Nothing is sent
                # until the driver is built, and the first thing sent is
                # the driver's own identity question - not *IDN?, which
                # an instrument of this kind would flag as an illegal
                # command and never answer.
                chosen = driver_by_display_name(args.driver)
                if chosen is None:
                    print(f"No driver is called {args.driver!r}. Known: "
                          f"{', '.join(all_driver_names())}")
                    return 1
                driver = chosen(transport)
                idn = driver.identify()
            else:
                driver, idn = identify(transport)
        except TypeError as exc:
            # A driver refusing the transport it was handed. The
            # miniSMU does this, because it answers *IDN? over plain
            # serial and would otherwise be detected on a transport it
            # cannot drive.
            print(f"Connected and identified, but: {exc}")
            return 1
        except UnknownInstrumentError as exc:
            # Worth its own message: the instrument is alive and
            # answering, so this is a MODEL_IDS problem rather than a
            # connection one, and the reply is the thing needed to fix
            # it - a new unit, or new firmware, answering in a form no
            # driver's MODEL_IDS has seen.
            print(f"Connected and it replied, but no driver claims it:\n"
                  f"  {exc}\n"
                  f"Add that string's model field to the right driver's "
                  f"MODEL_IDS.")
            return 1
        driver_cls = type(driver)
        log(f"Detected: {driver_cls.DISPLAY_NAME}")
        log(f"Identity: {idn}")

        # Dispatched by fleet rather than assumed. An electronic load put
        # through the SMU checkup would run to completion and report a
        # clean sheet having proved nothing - every open-circuit reading
        # is zero whether its driver works or not. `checkup_for()` picks
        # the one whose premise matches the instrument.
        #
        # Each takes different arguments, because they grade different
        # things: `open_circuit` is the condition that makes an SMU's
        # readings gradeable and the condition that makes a load's
        # meaningless, and `nplc` is a setting no load here has.
        trace_log = trace if args.trace else None
        fleet = _fleet(driver)
        if fleet == "load":
            if 3 in tiers and not _confirm_source_attached(args):
                return 1
            log("This is an electronic load - running the load checkup. "
                "Its live checks need a source attached; with nothing "
                "across the terminals they are skipped, not passed.")
            checkup = checkup_for(driver, log=log, command_log=trace_log)
        elif fleet == "supply":
            # A supply sources, so the SMU's premise holds again: an
            # open circuit is a known DUT, and the same confirmation
            # applies. It takes no `nplc` because no supply here has an
            # integration time to set.
            if (3 in tiers and open_circuit
                    and not _confirm_nothing_attached()):
                return 1
            log("This is a power supply - running the supply checkup. It "
                "energises at 1 V with a 50 mA current setting.")
            checkup = checkup_for(driver, log=log,
                                  open_circuit=open_circuit,
                                  command_log=trace_log)
        elif fleet == "meter":
            # Nothing is energised, so there is nothing to confirm before
            # tier 3: it reads the open input. With something across the
            # terminals the reading is recorded, not graded.
            log("This is a meter - running the meter checkup. It "
                "sets nothing and switches nothing on; the live check "
                "reads whatever is across the input.")
            checkup = checkup_for(driver, log=log,
                                  open_circuit=open_circuit,
                                  command_log=trace_log)
        else:
            if (args.transport != "demo" and 3 in tiers and open_circuit
                    and not _confirm_nothing_attached()):
                return 1
            checkup = checkup_for(driver, log=log,
                                  open_circuit=open_circuit,
                                  nplc=args.nplc,
                                  # Only populated with --trace. Without
                                  # it an error is reported exactly as
                                  # before; with it, the error names the
                                  # commands it could have come from.
                                  command_log=trace_log)
        checkup.run(tiers=tiers, burst=not args.skip_burst)
        results = checkup.results
        sensing_note = checkup._sensing_note
    finally:
        release_instrument(driver)
        try:
            transport.close()
        except Exception:
            pass

    # Taken after the session, not before: a report describes the code
    # that ran, and nothing here edits the tree mid-run.
    provenance = describe(idn=idn,
                          code_paths=code_paths_for(
                              _driver_source(driver_cls),
                              fleet=_fleet(driver)))
    report = build_report(driver, results, args.address, sensing_note,
                          open_circuit=open_circuit, provenance=provenance,
                          stopped_early=checkup._stopped_early)
    os.makedirs(args.out, exist_ok=True)
    stem = (f"checkup_{driver_cls.__name__}_"
            f"{time.strftime('%Y%m%d_%H%M%S')}")
    md_path = os.path.join(args.out, stem + ".md")
    json_path = os.path.join(args.out, stem + ".json")

    if trace:
        # When each began, from the first, as well as how long it took:
        # the gap between two commands is the time between their starts
        # less the first one's duration.
        report += ("\n## Command trace\n\nStart (s from the first), "
                   "duration, command.\n\n```\n")
        for (elapsed, sent, reply), at in zip(trace, trace_times(trace)):
            start = "" if at is None else f"{at:9.3f} s"
            report += f"{start:>11} {elapsed * 1000:8.1f} ms  {sent}\n"
            if reply:
                report += f"{'':23}  -> {reply}\n"
        report += "```\n"

    with open(md_path, "w", encoding="utf-8") as handle:
        handle.write(report)
    with open(json_path, "w", encoding="utf-8") as handle:
        json.dump({"driver": driver_cls.__name__,
                   "display_name": driver_cls.DISPLAY_NAME,
                   "identity": idn,
                   "address": args.address,
                   "transport": args.transport,
                   # The pause held after each write, and the driver's
                   # own declaration beside it. It changes the traffic
                   # without changing a single command, so two runs
                   # that differ only here read identically otherwise -
                   # the GSM-20H10's before and after 2026-09-16 did.
                   "write_delay_s": write_pacing(driver)["in_force_s"],
                   "declared_write_delay_s":
                       write_pacing(driver)["declared_s"],
                   # Whether the open-circuit checks were meaningful.
                   # It was only in the Markdown prose before, which
                   # meant the JSON could not be read on its own - and
                   # the JSON is the half people send to someone else.
                   "open_circuit": open_circuit,
                   "tiers": list(tiers),
                   "requested_nplc": args.nplc,
                   # The levels this run actually sourced, and why. They
                   # are no longer the same on every instrument - they
                   # are reconciled against each driver's declared
                   # envelope and then raised to whatever floor the
                   # instrument reports on the range the plan landed on
                   # - so a reading in `results` cannot be compared
                   # against another instrument's without them. In the
                   # Markdown as a tier 1 row; here too, because the
                   # JSON is the half people send to someone else.
                   "probe_levels": checkup.probe.as_dict(),
                   # Whether the run ended early on a link that had gone
                   # out of step. The Markdown carries a banner saying
                   # so; without this the JSON cannot, and a run that
                   # stopped before anything could fail reads exactly
                   # like a clean one - three of the four GSM-20H10 runs
                   # of 2026-09-14 were sent on as "all passed".
                   "stopped_early": checkup._stopped_early,
                   "trace": [{"at_s": at, "elapsed_s": e, "sent": c,
                              "reply": r}
                             for (e, c, r), at in zip(trace,
                                                      trace_times(trace))],
                   "when": time.strftime("%Y-%m-%dT%H:%M:%S"),
                   # Which code and which firmware this describes. Both
                   # were missing until 2026-08-20, and working out
                   # what had changed between two reports cost five
                   # rounds of hypotheses that a commit sha would have
                   # settled in one line.
                   **provenance,
                   "results": [r.as_dict() for r in results]},
                  handle, indent=2)

    counts = checkup.counts()
    print(f"\n{counts['pass']} passed, {counts['warn']} warned, "
          f"{counts['fail']} failed, {counts['skip']} skipped")
    print(f"Report:  {md_path}")
    print(f"JSON:    {json_path}")
    if counts["fail"]:
        print("\nFailures:")
        for result in results:
            if result.severity == "fail":
                print(f"  - {result.name}: {result.detail}")
    if checkup._stopped_early:
        print("\nINCOMPLETE: the link went out of step and the run stopped "
              "there. Reconnect and run it again.")
    return 1 if counts["fail"] or checkup._stopped_early else 0


if __name__ == "__main__":
    sys.exit(main())
