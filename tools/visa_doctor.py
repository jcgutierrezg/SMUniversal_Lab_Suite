"""
VISA backend diagnostic - run this when an instrument is plugged in,
powered on, and not in the address dropdown.

    uv run tools/visa_doctor.py

It answers one question the dropdown cannot: *which layer is failing?*
An empty list has at least four causes that look identical from the GUI,
and they have different fixes:

  1. No VISA implementation is installed at all.
  2. A vendor implementation is installed but does not know about this
     instrument. Keysight's USB modular boxes (the U2722A included) are
     a classic case - the vendor library is present and healthy and
     simply does not enumerate them.
  3. pyvisa-py is present but has no USB layer under it. Without pyusb
     and a libusb binary it will happily enumerate GPIB and sockets and
     find zero USB devices, reporting no error while doing so. This is
     the quietest failure of the four.
  4. The instrument is enumerating as something other than ::INSTR -
     ::RAW, usually - so pyvisa's default `?*::INSTR` filter hides it.

The script prints what every backend sees under every pattern, checks
the USB layer directly, and optionally sends *IDN? to whatever it finds.

Nothing here is imported by the app. It is a bench tool.
"""
import os
import sys
import warnings

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from smuniversal_lab_suite.core.transports.base import TransportDesynchronised

PATTERNS = ("?*::INSTR", "?*")
BACKENDS = ("", "@py")

#: Every library named below is a default dependency of the suite, so a
#: missing one is an incomplete install, and this is the whole fix. A
#: `uv add` here would edit the suite's own pyproject.toml.
REPAIR = "run 'uv sync' in the suite's folder"


def quiet_pyvisa_py():
    """Hide pyvisa-py's network-discovery warnings.

    On every scan it warns that `pip install psutil` or `zeroconf` would
    widen its search for LAN instruments. No instrument here is found
    that way, and the hint invites a `pip install` into an environment
    that uv manages - the one fix that makes things worse.
    """
    warnings.filterwarnings("ignore", category=UserWarning,
                            module=r"pyvisa_py\.")


def is_vendor(visalib):
    """Whether pyvisa's default backend is a vendor library (NI-VISA,
    Keysight IO Libraries) rather than its fallback to pyvisa-py."""
    return not type(visalib).__module__.startswith("pyvisa_py")


def heading(text):
    print(f"\n{text}\n{'-' * len(text)}")


def check_imports():
    heading("Layers")
    try:
        import pyvisa
        print(f"  pyvisa           {pyvisa.__version__}")
    except ImportError:
        print(f"  pyvisa           MISSING  ->  {REPAIR}")
        return None

    try:
        import pyvisa_py
        print(f"  pyvisa-py        {getattr(pyvisa_py, '__version__', 'present')}")
    except ImportError:
        print(f"  pyvisa-py        MISSING  ->  {REPAIR}")

    # The quiet one. pyvisa-py without pyusb does not error, it just
    # never reports a USB instrument.
    try:
        import usb.core
        print("  pyusb            present")
        try:
            # `find()` resolves the libusb backend before it looks at
            # any device, so this raises NoBackendError when the binary
            # is missing - which is the condition being reported. There
            # used to be a `backend_found = ... or True` above it,
            # assigned and never read; `or True` made it unconditional
            # and nothing consulted it either way.
            devices = list(usb.core.find(find_all=True))
            print(f"  libusb           working - {len(devices)} USB device(s) visible")
        except Exception as exc:
            print(f"  libusb           NOT WORKING - {exc}")
            print(f"                   ->  {REPAIR}")
    except ImportError:
        print(f"  pyusb            MISSING  ->  {REPAIR}")
        print("                   without it, '@py' finds NO USB instruments")
        print("                   and reports no error while doing so")
    return pyvisa


def scan(pyvisa):
    """What each backend lists, and whether a vendor VISA is installed:
    `(everything, vendor)`, `vendor` None when it could not be told."""
    heading("What each backend sees")
    everything = {}
    vendor = None
    for spec in BACKENDS:
        label = spec or "default (vendor, if installed)"
        rm = None
        try:
            rm = pyvisa.ResourceManager(spec) if spec \
                else pyvisa.ResourceManager()
        except Exception as exc:
            print(f"\n  {label}")
            print(f"    unavailable: {exc}")
            continue

        print(f"\n  {label}")
        try:
            print(f"    implementation: {rm.visalib}")
            if not spec:
                vendor = is_vendor(rm.visalib)
        except Exception:
            pass
        for pattern in PATTERNS:
            try:
                found = list(rm.list_resources(pattern))
            except Exception as exc:
                print(f"    {pattern:<12} error: {exc}")
                continue
            print(f"    {pattern:<12} {found if found else 'nothing'}")
            for name in found:
                everything.setdefault(name, []).append(spec or "default")
        try:
            rm.close()
        except Exception:
            pass
    return everything, vendor


def interpret(everything, vendor=None):
    heading("Reading")
    if vendor is False:
        print("  No vendor VISA is installed (NI-VISA or Keysight IO")
        print("  Libraries Suite), so 'default' above is pyvisa-py again.")
        print("  GPIB instruments need one, through the VISA connection;")
        print("  USB and serial ones do not. On a laptop without NI's")
        print("  software, use the NI GPIB-HS connection for GPIB instead.")
        print()
    if not everything:
        print("  Nothing found by any backend.")
        print("  - Is the instrument powered and the cable in a port that")
        print("    carries data rather than only power?")
        print("  - If it is USB and the layers above show pyusb missing,")
        print("    fix that first: that alone hides every USB instrument.")
        return

    for name, backends in sorted(everything.items()):
        who = ", ".join(backends)
        print(f"  {name}")
        print(f"      seen by: {who}")
        if len(backends) == 1:
            print(f"      -> only one backend can see this. The app merges "
                  f"both, so it will appear in the dropdown, and connect "
                  f"will fall through to '{backends[0]}' automatically.")
        if "::RAW" in name.upper():
            print("      -> enumerates as ::RAW, so pyvisa's default "
                  "'?*::INSTR' filter would have hidden it entirely.")


def identify(pyvisa, everything):
    if not everything:
        return
    heading("*IDN? on each")
    print("  (a resource that lists but will not answer is a different "
          "problem from one that never listed)\n")
    for name, backends in sorted(everything.items()):
        spec = backends[0]
        rm = None
        try:
            rm = pyvisa.ResourceManager(spec) if spec \
                else pyvisa.ResourceManager()
            res = rm.open_resource(name)
            res.timeout = 3000
            try:
                reply = res.query("*IDN?").strip()
                print(f"  {name}\n      {reply}")
            finally:
                res.close()
        except TransportDesynchronised:
            raise
        except Exception as exc:
            print(f"  {name}\n      no reply: {exc}")
        finally:
            if rm is not None:
                try:
                    rm.close()
                except Exception:
                    pass


def main():
    quiet_pyvisa_py()
    print("VISA backend diagnostic")
    pyvisa = check_imports()
    if pyvisa is None:
        return 1
    everything, vendor = scan(pyvisa)
    interpret(everything, vendor)
    if "--idn" in sys.argv:
        identify(pyvisa, everything)
    else:
        print("\n  (re-run with --idn to send *IDN? to everything found)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
