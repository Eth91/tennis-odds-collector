import re

import nba_research_ui as UI
import pickz_beta


def test_live_page_keeps_its_names():
    p, w = UI.page(), UI.sw()
    assert 'register("pickz-sw.js", {scope: "./nba_props.html"})' in p
    assert "betatag" not in p and "pickz-beta" not in p and "pickz-beta" not in w
    assert '"pickz-shell-"' in w and 'new URL("nba_props.html"' in w
    assert "Search <b>Pickz</b></span>" in p and "`Pickz · " in p
    assert not re.findall(r"__[A-Z_]+__", p + w)


def test_beta_is_kept_apart_from_live():
    p, w = UI.page(beta=True), UI.sw(beta=True)
    assert 'register("pickz-beta-sw.js", {scope: "./pickz-beta.html"})' in p
    assert "nba_props.html" not in p and 'Search <b>Pickz</b> <i class="betatag">BETA</i>' in p and "`Pickz Beta · " in p
    assert '"pickz-beta-shell-"' in w and 'new URL("pickz-beta.html"' in w
    assert not "pickz-beta-shell-".startswith("pickz-shell-")       # live's cache cleanup can't delete beta's, or back
    assert UI.build_id(True) != UI.build_id() and f'BUILD = "{UI.build_id(True)}"' in p
    assert not re.findall(r"__[A-Z_]+__", p + w)


def test_writer_touches_only_beta_files(tmp_path):
    (tmp_path / "nba_props.html").write_text("live")
    pickz_beta.write(tmp_path)
    assert (tmp_path / "nba_props.html").read_text() == "live"
    assert sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_file()) == \
        ["beta/index.html", "nba_props.html", "pickz-beta-sw.js", "pickz-beta.html"]
