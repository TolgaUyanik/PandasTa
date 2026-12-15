# -*- coding: utf-8 -*-
"""One-off: after removing TSVM_18 (Gate E STRUCK, issue #460) from
pandas_ta/volume/tsv.py, recompute the file's lf_sha1 and the surviving
TSVB_18 column's output fingerprint on gate_e_ledger.py's fixed synthetic
frame, to confirm TSVB's own computation (unchanged lines) still outputs
byte-identical values -- so the ledger row's module_sha1 can be resynced
without re-running Gate E, the same move as the ENVK/EWMAC precedent
(docs/measure_elder_envelope_ledger_sha.py, commit dd0e52e).
"""
import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("gate_e_ledger", REPO / "docs" / "gate_e_ledger.py")
gl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gl)


def main():
    out = gl.default_output("tsv")
    print("columns:", list(out.columns))
    print("TSVB_18 output_fp:", gl.fingerprint(out["TSVB_18"]))
    print("module_sha1:", gl.lf_sha1(gl.module_path("pandas_ta.volume.tsv")))


if __name__ == "__main__":
    main()
