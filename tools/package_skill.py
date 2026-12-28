"""将运行必需文件按固定目录打入 ZIP 格式的 .skill 安装包。"""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
NAME = "mingli-divination"
SKILL = ROOT / "skills" / NAME
ARCHIVE = ROOT / "packages" / (NAME + ".skill")

# 明确收录范围，用户的试算文件、环境、训练结果不会因处于同一目录而入包。
FILES = {
    "LICENSE", "SKILL.md", "agents/openai.yaml", "references/inputs.md", "requirements.txt", "scripts/divine.py",
    *("scripts/lib/" + name + ".py" for name in (
        "__init__", "astro_pairs", "bridges", "catalog", "charts", "core", "infer",
        "meihua", "najia", "session", "validate", "voices", "ziwei",
    )),
    *("assets/" + name for name in (
        "actions.psv", "cards.jsonl", "examples.json", "extra_sources.json", "meihua.json",
        "najia.json", "release.json", "sources.json", "symbols.json", "tarot_motifs.psv",
        "yi_judgments.psv", "yi_motifs.psv", "ziwei.json",
    )),
}


def contents():
    files = {}
    for rel in sorted(FILES):
        path = SKILL / rel
        if path.resolve() != path.absolute() or not path.is_file():
            raise ValueError(f"文件不存在或不是普通的包内路径 {rel}")
        files[f"{NAME}/{rel}"] = path.read_text(encoding="utf-8").encode("utf-8")
    if files[f"{NAME}/LICENSE"] != (ROOT / "LICENSE").read_text(encoding="utf-8").encode("utf-8"):
        raise ValueError("Skill 许可证与仓库根目录的许可证不一致")
    return files


def build(files):
    data = BytesIO()
    with ZipFile(data, "w") as z:
        for name, content in files.items():
            member = ZipInfo(name, date_time=(2024, 1, 1, 0, 0, 0))
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            z.writestr(member, content, compress_type=ZIP_DEFLATED, compresslevel=9)
    return data.getvalue()


def verify(data, files):
    with ZipFile(BytesIO(data)) as z:
        if z.testzip() or z.namelist() != list(files):
            raise ValueError("安装包目录或完整性检查失败")
        for name, expected in files.items():
            if z.read(name) != expected:
                raise ValueError(f"安装包内文件与源码不一致 {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只校验已有包与源码一致")
    args = parser.parse_args()
    files = contents()
    data = ARCHIVE.read_bytes() if args.check else build(files)
    verify(data, files)
    if not args.check:
        ARCHIVE.parent.mkdir(exist_ok=True)
        ARCHIVE.write_bytes(data)
    print(f"{ARCHIVE.name}  {len(files)} files  {len(data)} bytes  SHA-256 {sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
