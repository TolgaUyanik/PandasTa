# -*- coding: utf-8 -*-
"""One-off: after removing ENVPOS_22_100 (Gate E STRUCK, issue #456) from
pandas_ta/overlap/elder_envelope.py, recompute the file's lf_sha1 and the
surviving ENVK_22_100 column's output fingerprint on gate_e_ledger.py's fixed
synthetic frame, to confirm ENVK's own computation (unchanged code, same
dev/rolling-quantile lines) still outputs byte-identical values -- so the
ledger row's module_sha1 can be resynced without re-running Gate E, the same
move as the EWMAC precedent (docs/measure_tmp_sha.py, commit 54f1520).
"""
import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("gate_e_ledger", REPO / "docs" / "gate_e_ledger.py")
gl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gl)


def main():
    out = gl.default_output("elder_envelope")
    print("columns:", list(out.columns))
    print("ENVK_22_100 output_fp:", gl.fingerprint(out["ENVK_22_100"]))
    print("module_sha1:", gl.lf_sha1(gl.module_path("pandas_ta.overlap.elder_envelope")))


if __name__ == "__main__":
    main()
