import io
import json
import sys

from cli import main


def run(args, capsys, stdin_text=None, monkeypatch=None):
    if stdin_text is not None and monkeypatch is not None:
        monkeypatch.setattr(sys, "stdin", io.StringIO(stdin_text))
    code = main(args)
    out = capsys.readouterr()
    return code, out.out, out.err


BAD = "def f(ids):\n    for i in ids:\n        User.objects.get(id=i)\n"
WARN = "def f(authors):\n    for a in authors:\n        a.books.all()\n"
CLEAN = "def f(ids):\n    return User.objects.filter(id__in=ids)\n"


def test_blocker_exits_one(capsys, tmp_path):
    p = tmp_path / "m.py"
    p.write_text(BAD)
    code, out, err = run([str(p), "--no-color"], capsys)
    assert code == 1
    assert "NP001" in out


def test_clean_exits_zero(capsys, tmp_path):
    p = tmp_path / "m.py"
    p.write_text(CLEAN)
    code, out, err = run([str(p), "--no-color"], capsys)
    assert code == 0
    assert "no N+1" in out


def test_warning_only_needs_strict_to_fail(capsys, tmp_path):
    p = tmp_path / "m.py"
    p.write_text(WARN)
    code_default, _, _ = run([str(p), "--no-color"], capsys)
    code_strict, _, _ = run([str(p), "--no-color", "--strict"], capsys)
    assert code_default == 0
    assert code_strict == 1


def test_json_output(capsys, tmp_path):
    p = tmp_path / "m.py"
    p.write_text(BAD)
    code, out, err = run([str(p), "--json"], capsys)
    data = json.loads(out)
    assert data["counts"]["blocker"] >= 1
    assert data["findings"][0]["code"] == "NP001"


def test_missing_path_is_usage_error(capsys):
    code, out, err = run(["/no/such/path.py"], capsys)
    assert code == 2
    assert "not found" in err


def test_directory_with_no_py_is_usage_error(capsys, tmp_path):
    (tmp_path / "readme.txt").write_text("hi")
    code, out, err = run([str(tmp_path)], capsys)
    assert code == 2


def test_stdin(capsys, monkeypatch):
    code, out, err = run(["-"], capsys, stdin_text=BAD, monkeypatch=monkeypatch)
    assert code == 1


def test_empty_stdin_is_usage_error(capsys, monkeypatch):
    code, out, err = run(["-"], capsys, stdin_text="   ", monkeypatch=monkeypatch)
    assert code == 2
