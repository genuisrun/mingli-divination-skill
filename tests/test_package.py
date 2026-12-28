"""从发布包在隔离目录调用真实命令，验证文档、输入、示例和错误路径。"""
import json
from pathlib import Path
import re
from subprocess import run
import sys
from zipfile import ZipFile

import pytest
import yaml

from divine import dispatch, parse_input
from lib.core import DATA, read

ROOT = Path(__file__).resolve().parents[1]
NAME = "mingli-divination"
FOLDER = ROOT / "skills" / NAME
ARCHIVE = ROOT / "packages" / (NAME + ".skill")


@pytest.fixture(scope="module")
def unpacked(tmp_path_factory):
    dest = tmp_path_factory.mktemp("技能 测试")
    with ZipFile(ARCHIVE) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(set(z.namelist()))
        for path in z.namelist():
            parts = path.split("/")
            assert parts[0] == NAME and not any(s in ("", ".", "..") for s in parts)
            assert "\\" not in path and ":" not in path
            assert "__pycache__" not in parts
            original = ROOT / "skills" / path
            assert z.read(path) == original.read_text(encoding="utf-8").encode()
        z.extractall(dest)
    return dest / NAME


def execute(folder, *args, data=b"", minimal=False):
    flags = ["-B", "-E"] + (["-S"] if minimal else [])
    command = [sys.executable, *flags, str(folder / "scripts/divine.py"), *args]
    return run(command, input=data, cwd=folder.parent, capture_output=True, timeout=45)


def test_metadata_and_links(unpacked):
    content = (unpacked / "SKILL.md").read_text(encoding="utf-8")
    header = yaml.safe_load(content.split("---", 2)[1])
    assert header["name"] == unpacked.name and header["description"]
    meta = yaml.safe_load((unpacked / "agents/openai.yaml").read_text(encoding="utf-8"))
    assert "$"+NAME in meta["interface"]["default_prompt"]
    assert 25 <= len(meta["interface"]["short_description"]) <= 64
    for p in [unpacked / "SKILL.md", unpacked / "references/inputs.md"]:
        for ref in re.findall(r"\]\(([^)]+)\)", p.read_text(encoding="utf-8")):
            if not ref.startswith("https://"):
                dest = (p.parent / ref).resolve()
                assert dest.is_relative_to(unpacked.resolve()) and dest.is_file()


def test_package_license_matches_repository(unpacked):
    header = yaml.safe_load((unpacked / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1])
    assert header["license"] == "MIT"
    notice = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert notice.startswith("MIT License\n")
    assert (unpacked / "LICENSE").read_text(encoding="utf-8") == notice


def test_packaged_inventory(unpacked):
    cmd = execute(unpacked, "--list", minimal=True)
    assert cmd.returncode == 0 and cmd.stderr == b""
    data = json.loads(cmd.stdout)
    assert data["卦数"] == 64 and data["牌数"] == 78
    assert set(data["体系与规则编号"]) == set("BZAYNMT")


@pytest.mark.parametrize("example", list(read(DATA / "examples.json")))
def test_archive_runs_outside_checkout(unpacked, example):
    minimal = example not in {"B", "Z", "A", "synastry", "transit", "birth"}
    process = execute(unpacked, "--example", example, "--format", "json", minimal=minimal)
    assert process.returncode == 0, process.stderr.decode()
    original = dispatch(read(DATA / "examples.json")[example])
    assert json.loads(process.stdout) == original
    assert not process.stderr
    assert not list(unpacked.rglob("__pycache__"))


def test_pipe_and_utf8_filename(unpacked, tmp_path):
    case = {"kind":"hex", "topic":"合作", "seq":"778988"}
    raw = json.dumps(case, ensure_ascii=False).encode("utf-8-sig")
    pipe = execute(unpacked, data=raw, minimal=True)
    assert pipe.returncode == 0
    text = pipe.stdout.decode("utf-8")
    assert "归妹" in text and "九四" in text and "地泽临" in text
    assert "三爻动" not in text and "梅花" not in text
    filename = tmp_path / "排盘 测试.json"
    filename.write_bytes(raw)
    saved = execute(unpacked, "--file", str(filename), minimal=True)
    assert saved.returncode == 0 and saved.stdout == pipe.stdout


@pytest.mark.parametrize("data", [
    b"[]", b"null", b"123", b"{", b"\xff", b'{"seq":null,"seq":1}', b'{"x":NaN}',
    b'{"x":Infinity}', b'{"x":1e999}', b" " * 65537, b"[" * 2000 + b"]" * 2000,
])
def test_rejects_invalid_json(data):
    with pytest.raises(ValueError):
        parse_input(data)


@pytest.mark.parametrize("case", [
    {"school":"Y", "inputs":{"seq":"789"}},
    {"school":"T", "inputs":{"count":3, "seed":False}},
    {"school":"B", "inputs":{"iso":"2024-01-01T12:00"}},
    {"school":"T", "review":"", "topic":"合作"},
    {"card":"Y01", "kind":"hex"}, {"school":"Y", "inputs":{}, "kind":"birth"},
    {"card":"Y99"}, {"school":"T", "inputs":{"cards":["不应回显的内容"]}},
])
def test_invalid_case_does_not_echo_request(unpacked, case):
    process = execute(unpacked, "--format", "json", data=json.dumps(case).encode())
    assert process.returncode == 2 and process.stdout == b""
    error = json.loads(process.stderr)["error"]
    assert error and "Traceback" not in error and "不应回显的内容" not in error


def test_missing_dependency_is_actionable(unpacked):
    result = execute(unpacked, "--example", "A", minimal=True)
    message = result.stderr.decode("utf-8")
    assert result.returncode == 2 and "requirements.txt" in message and "Traceback" not in message


def test_documented_inputs():
    for p in (FOLDER / "references/inputs.md", FOLDER / "SKILL.md"):
        examples = re.findall(r"```json\n(.*?)\n```", p.read_text(encoding="utf-8"), re.S)
        assert examples
        for raw in examples:
            assert dispatch(parse_input(raw.encode()))
