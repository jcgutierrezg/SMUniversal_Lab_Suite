"""`tools/visa_doctor.py` says what a newcomer needs, and nothing that
would send them the wrong way.

Two things it used to get wrong for somebody who is not a developer:
pyvisa-py's warnings told them to `pip install psutil` and `zeroconf`
into an environment uv manages, and a PC with no vendor VISA showed
"Visa Library at py" under "default (vendor, if installed)" without
saying that GPIB therefore cannot work.
"""
import importlib.util
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _doctor():
    spec = importlib.util.spec_from_file_location(
        "visa_doctor", ROOT / "tools" / "visa_doctor.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_missing_vendor_visa_is_named(check, capsys):
    doctor = _doctor()
    doctor.interpret({}, vendor=False)
    said = capsys.readouterr().out
    check("names the missing vendor library", "No vendor VISA" in said, said)
    check("and what it costs", "GPIB" in said, said)

    doctor.interpret({}, vendor=True)
    check("silent when one is installed",
          "No vendor VISA" not in capsys.readouterr().out)
    doctor.interpret({}, vendor=None)
    check("and when it could not be told",
          "No vendor VISA" not in capsys.readouterr().out)


def test_the_fallback_backend_is_not_mistaken_for_a_vendor(check):
    doctor = _doctor()

    class PyVisaPy:
        pass

    PyVisaPy.__module__ = "pyvisa_py.highlevel"

    class NiVisa:
        pass

    NiVisa.__module__ = "pyvisa.ctwrapper.highlevel"
    check("pyvisa-py is not a vendor", doctor.is_vendor(PyVisaPy()) is False)
    check("the ctypes wrapper is", doctor.is_vendor(NiVisa()) is True)


def test_pyvisa_py_install_hints_are_hidden(check):
    doctor = _doctor()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        doctor.quiet_pyvisa_py()
        warnings.warn_explicit(
            "TCPIP:instr resource discovery is limited to the default "
            "interface.Install psutil: pip install psutil",
            UserWarning, "tcpip.py", 443, module="pyvisa_py.tcpip")
        warnings.warn_explicit("something else", UserWarning, "x.py", 1,
                               module="elsewhere")
    messages = [str(w.message) for w in caught]
    check("pyvisa-py's hint is gone",
          not any("psutil" in m for m in messages), f"{messages}")
    check("other warnings still show", "something else" in messages,
          f"{messages}")
