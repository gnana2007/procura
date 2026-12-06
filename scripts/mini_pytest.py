"""Tiny pytest stand-in (used only where pytest is absent): python scripts/mini_pytest.py <file>..."""
import importlib.util, sys, traceback
fails = 0
for path in sys.argv[1:]:
    spec = importlib.util.spec_from_file_location("t", path); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    for name in [n for n in dir(mod) if n.startswith("test_")]:
        try: getattr(mod, name)(); print("PASS", name)
        except Exception: fails += 1; print("FAIL", name); traceback.print_exc()
sys.exit(1 if fails else 0)
