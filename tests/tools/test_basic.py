from pathlib import Path
import pytest


@pytest.mark.parametrize("content,file_base", [
    ("hello world", "example/example.txt"),
    ("hello world; ls -la", "example.txt"),
    ("", "example.txt"),
    ("\"'\n\"", "./example.txt"),
])
def test_register_and_use_read_write_file(tmp_path: Path, content: str, file_base: str):
    # Import registers tools into REGISTRY
    from minisweagent.tools import REGISTRY
    import minisweagent.tools.basic  # noqa: F401

    assert "read_file" in REGISTRY
    assert "write_file" in REGISTRY

    write = REGISTRY["write_file"]
    read = REGISTRY["read_file"]

    target = tmp_path / file_base

    # Write
    res_w = write({"path": str(target), "content": content})
    assert res_w["returncode"] == 0
    assert res_w["output"] == content
    assert target.exists()
    assert target.read_text(encoding="utf-8") == content

    # Read
    res_r = read({"path": str(target)})
    assert res_r["returncode"] == 0
    assert res_r["output"] == content


def test_read_nonexistent(tmp_path: Path):
    from minisweagent.tools import REGISTRY
    import minisweagent.tools.basic  # noqa: F401

    read = REGISTRY["read_file"]
    res = read({"path": str(tmp_path / "nope.txt")})
    assert res["returncode"] == 2
    assert "not found" in res["output"].lower()


def test_write_nonexistent(tmp_path: Path):
    from minisweagent.tools import REGISTRY
    import minisweagent.tools.basic  # noqa: F401

    write = REGISTRY["write_file"]
    content = "Test"
    res = write({"path": str(tmp_path / "nope.txt"), "content": content})
    assert res["returncode"] == 0
    assert res["output"] == content


def test_read_write_directory(tmp_path: Path):
    from minisweagent.tools import REGISTRY
    import minisweagent.tools.basic  # noqa: F401

    write = REGISTRY["write_file"]
    read = REGISTRY["read_file"]

    target = tmp_path / "example"
    target.mkdir()

    content = "Test"

    # Write
    res_w = write({"path": str(target), "content": content})
    assert res_w["returncode"] == 21
    assert "is a directory" in res_w["output"].lower()

    # Read
    res_r = read({"path": str(target)})
    assert res_r["returncode"] == 21
    assert "is a directory" in res_r["output"].lower()


def test_read_write_without_permission(tmp_path: Path):
    from minisweagent.tools import REGISTRY
    import minisweagent.tools.basic  # noqa: F401

    write = REGISTRY["write_file"]
    read = REGISTRY["read_file"]

    target = tmp_path / "example"
    target.touch(mode=0)  # No permissions

    content = "Test"

    # Write
    res_w = write({"path": str(target), "content": content})
    assert res_w["returncode"] == 13
    assert "permission denied" in res_w["output"].lower()

    # Read
    res_r = read({"path": str(target)})
    assert res_r["returncode"] == 13
    assert "permission denied" in res_r["output"].lower()


@pytest.mark.parametrize("ranges", [
    ["5"],
    ["5-6"],
    ["5", "5-6", "4-6", "6-6"],
])
def test_read_with_ranges(tmp_path: Path, ranges: list[str]):
    # Import registers tools into REGISTRY
    from minisweagent.tools import REGISTRY
    import minisweagent.tools.basic  # noqa: F401

    write = REGISTRY["write_file"]
    read = REGISTRY["read_file"]

    target = tmp_path / "example.txt"

    lines = ['line 1', 'line 2', 'line 3', 'line 4', 'line 5', 'line 6']
    content = '\n'.join(lines)
    expected = '\n'.join([
        line for range in minisweagent.tools.basic.ReadFile.parse_ranges(ranges)
        for line in ([lines[range - 1]] if isinstance(range, int) else lines[range[0] - 1:range[1]])
    ])

    res_w = write({"path": str(target), "content": content})
    assert res_w["returncode"] == 0

    # Read
    res_r = read({"path": str(target), "ranges": ranges})
    assert res_r["returncode"] == 0
    assert res_r["output"] == expected


@pytest.mark.parametrize("ranges", [
    ["-1"],
    ["7"],
    ["0-0"],
    ["6-5"],
    ["NaN"],
    ["NaN-NaN"],
    ["-1-0"],
    ["5", "6-7"],
    ["12-13"],
])
def test_read_with_invalid_ranges(tmp_path: Path, ranges: list[str]):
    # Import registers tools into REGISTRY
    from minisweagent.tools import REGISTRY
    import minisweagent.tools.basic  # noqa: F401

    write = REGISTRY["write_file"]
    read = REGISTRY["read_file"]

    target = tmp_path / "example.txt"

    lines = ['line 1', 'line 2', 'line 3', 'line 4', 'line 5', 'line 6']
    content = '\n'.join(lines)

    res_w = write({"path": str(target), "content": content})
    assert res_w["returncode"] == 0

    # Read
    res_r = read({"path": str(target), "ranges": ranges})
    assert res_r["returncode"] == 1
    assert "invalid 'ranges'" in res_r["output"].lower()
