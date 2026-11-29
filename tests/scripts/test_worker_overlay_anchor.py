"""
Guard: the Worker overlay build must not depend on the upstream favicon literal.

History: scripts/build-misub-worker.sh used to anchor on
  '  <link rel="icon" type="image/png" href="/logo.png" />'
Upstream dcd8bd4 changed that href to /src/assets/logo.png, so run #88 died with
"patch anchor not found: index.html" before vite ever ran.
"""
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts/build-misub-worker.sh"


def extract_py(script_text: str) -> str:
    m = re.search(r"python3 - <<'PY'\n(.*?)\nPY\n", script_text, re.S)
    assert m, "embedded python block not found"
    return m.group(1)


def run_patch(tmpdir: Path, index_html: str) -> Path:
    """Apply only patch_index_html() against a synthetic index.html."""
    py = extract_py(SCRIPT.read_text())
    start = py.index("def patch_index_html")
    body = py[start:]
    # stop before the actual invocation so we control the target path
    body = body.split("\npatch_index_html()")[0]
    target = tmpdir / "index.html"
    target.write_text(index_html)
    code = "from pathlib import Path\n" + body + f"\npatch_index_html({str(target)!r})\n"
    subprocess.run(["python3", "-c", code], check=True, cwd=tmpdir)
    return target


def test_matches_current_upstream_favicon(tmp_path):
    """The current upstream markup (/src/assets/logo.png) must patch cleanly."""
    src = (REPO / "index.html").read_text()
    out = run_patch(tmp_path, src)
    text = out.read_text()
    assert '<base href="%BASE_URL%" />' in text
    assert 'href="%BASE_URL%logo.png"' in text
    assert "/src/assets/logo.png" not in text


def test_matches_legacy_favicon(tmp_path):
    """The pre-dcd8bd4 markup (/logo.png) must still patch cleanly."""
    src = (REPO / "index.html").read_text().replace(
        "/src/assets/logo.png", "/logo.png"
    )
    out = run_patch(tmp_path, src)
    text = out.read_text()
    assert '<base href="%BASE_URL%" />' in text
    assert 'href="%BASE_URL%logo.png"' in text


def test_refuses_double_injection(tmp_path):
    """Re-running the overlay must not silently inject a second <base>."""
    src = (REPO / "index.html").read_text().replace(
        "  <meta charset=\"UTF-8\" />",
        '  <meta charset="UTF-8" />\n  <base href="%BASE_URL%" />',
    )
    try:
        run_patch(tmp_path, src)
    except subprocess.CalledProcessError:
        pass
    else:
        raise AssertionError("expected refusal on pre-existing <base> tag")
    assert (tmp_path / "index.html").read_text().count("<base ") == 1


def test_missing_icon_tag_is_loud(tmp_path):
    """A genuinely broken template must fail loudly, not pass silently."""
    src = '<!doctype html>\n<html><head><meta charset="UTF-8" /></head></html>\n'
    try:
        run_patch(tmp_path, src)
    except subprocess.CalledProcessError:
        pass
    else:
        raise AssertionError("expected failure when no <link rel=icon> exists")


if __name__ == "__main__":
    import tempfile

    cases = [
        ("current upstream favicon", test_matches_current_upstream_favicon),
        ("legacy favicon", test_matches_legacy_favicon),
        ("double injection refused", test_refuses_double_injection),
        ("missing icon tag loud", test_missing_icon_tag_is_loud),
    ]
    failed = 0
    for name, fn in cases:
        with tempfile.TemporaryDirectory() as d:
            try:
                fn(Path(d))
                print(f"PASS  {name}")
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print(f"FAIL  {name}: {exc!r}")
    print(f"\n{len(cases) - failed}/{len(cases)} passed")
    raise SystemExit(1 if failed else 0)
