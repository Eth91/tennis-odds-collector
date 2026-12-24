"""Pickz Beta: writes the test copy of the page beside the live one (docs/pickz-beta.html + docs/pickz-beta-sw.js,
and docs/beta/index.html, a short way in at /beta). It reads the same data files as the live page and touches none
of them, nor the live page or its worker. Run from the beta checkout (pickz_beta_deploy.sh does it on the VM):
    python3 pickz_beta.py --out /home/ubuntu/tennis-odds-collector/docs
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import nba_research_ui as UI

REDIRECT = ('<!doctype html><meta charset="utf-8"><title>Pickz Beta</title>'
            '<meta http-equiv="refresh" content="0;url=../pickz-beta.html">'
            '<script>location.replace("../pickz-beta.html" + location.hash)</script>')


def files():
    """(path under docs, body), the worker after its page (as nba_research.write does for the live one)."""
    return [(UI.BETA["page"], UI.page(beta=True)), (UI.BETA["sw"], UI.sw(beta=True)), ("beta/index.html", REDIRECT)]


def write(out_dir):
    out_dir = Path(out_dir)
    for name, body in files():
        dst = out_dir / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(f".{dst.name}.tmp")
        tmp.write_text(body)
        os.replace(tmp, dst)
    return UI.build_id(beta=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    print("pickz beta written, build", write(ap.parse_args().out))
