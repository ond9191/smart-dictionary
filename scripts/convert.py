#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ECDict 数据转换脚本

将 ECDict 词典数据（dict.json 或 stardict.csv）转换为分块 JS 文件，
同时生成索引文件、词根文件和近义词文件。

用法:
    python convert.py --input stardict.csv --output docs/chunks/
    python convert.py --input dict.json --output docs/chunks/
    python convert.py --download --output docs/chunks/
    python convert.py  # 自动检测数据源
"""

import argparse
import csv
import json
import os
import subprocess
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

ECDICT_DOWNLOAD_URL = (
    "https://github.com/skywind3000/ECDict/releases/download/1.0.28/ecdict-csv-28.7z"
)
ECDICT_RELEASE_PAGE = "https://github.com/skywind3000/ECDict/releases"

NPM_PACKAGE = "ecdict"
NPM_DICT_JSON = "dict.json"

# stardict.csv 列顺序
CSV_COLUMNS = [
    "word", "phonetic", "definition", "translation", "pos",
    "collins", "oxford", "tag", "bnc", "frq", "exchange",
    "detail", "wordroot",
]

DEFAULT_CHUNK_SIZE = 50000
DEFAULT_OUTPUT_DIR = "docs/chunks"

# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------


def ensure_dir(path: str) -> None:
    """确保目录存在。"""
    os.makedirs(path, exist_ok=True)


def format_size(num_bytes: int) -> str:
    """将字节数格式化为可读字符串。"""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    elif num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.2f} KB"
    else:
        return f"{num_bytes / (1024 * 1024):.2f} MB"


def print_step(msg: str) -> None:
    """打印步骤信息。"""
    print(f"\n{'=' * 60}")
    print(f"  {msg}")
    print(f"{'=' * 60}")


def print_ok(msg: str) -> None:
    print(f"  [OK] {msg}")


def print_warn(msg: str) -> None:
    print(f"  [WARN] {msg}")


def print_info(msg: str) -> None:
    print(f"  [INFO] {msg}")


# ---------------------------------------------------------------------------
# 进度条
# ---------------------------------------------------------------------------

class ProgressBar:
    """简易终端进度条。"""

    def __init__(self, total: int, prefix: str = "", width: int = 40):
        self.total = total
        self.prefix = prefix
        self.width = width
        self.count = 0
        self.start_time = time.time()

    def update(self, n: int = 1) -> None:
        self.count += n
        self._render()

    def _render(self) -> None:
        if self.total <= 0:
            return
        ratio = min(self.count / self.total, 1.0)
        filled = int(self.width * ratio)
        bar = "█" * filled + "░" * (self.width - filled)
        elapsed = time.time() - self.start_time
        speed = self.count / elapsed if elapsed > 0 else 0
        sys.stderr.write(
            f"\r  {self.prefix} |{bar}| {self.count}/{self.total} "
            f"({ratio:.1%}) {speed:.0f} items/s"
        )
        sys.stderr.flush()

    def finish(self) -> None:
        self._render()
        sys.stderr.write("\n")
        elapsed = time.time() - self.start_time
        print_info(f"耗时 {elapsed:.2f}s，共处理 {self.count} 条")


# ---------------------------------------------------------------------------
# 数据源检测与加载
# ---------------------------------------------------------------------------


def find_npm_dict_json() -> str | None:
    """尝试在 node_modules 中查找 ecdict 包的 dict.json。"""
    # 从当前目录向上查找 node_modules
    cwd = os.getcwd()
    for _ in range(5):
        candidate = os.path.join(cwd, "node_modules", NPM_PACKAGE, NPM_DICT_JSON)
        if os.path.isfile(candidate):
            return candidate
        parent = os.path.dirname(cwd)
        if parent == cwd:
            break
        cwd = parent
    return None


def load_from_json(filepath: str) -> list[dict]:
    """从 dict.json 加载数据。"""
    print_step(f"从 JSON 文件加载: {filepath}")
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    print_ok(f"已加载 {len(data)} 条词条")
    return data


def load_from_csv(filepath: str) -> list[dict]:
    """从 stardict.csv 加载数据。"""
    print_step(f"从 CSV 文件加载: {filepath}")
    records = []
    with open(filepath, "r", encoding="utf-8") as f:
        # 跳过可能的 BOM
        content = f.read()
        if content.startswith("\ufeff"):
            content = content[1:]
        reader = csv.DictReader(content.splitlines(), fieldnames=CSV_COLUMNS)
        for row in reader:
            records.append(row)
    print_ok(f"已加载 {len(records)} 条词条")
    return records


def normalize_record(rec: dict) -> dict:
    """
    将原始记录统一为标准格式:
    {"word": ..., "phonetic": ..., "translation": ..., "bnc": ..., "frq": ...,
     "wordroot": ..., "definition": ...}
    """
    # dict.json 格式和 csv 格式的字段名基本一致，但做一次统一映射
    return {
        "word": (rec.get("word") or "").strip(),
        "phonetic": (rec.get("phonetic") or "").strip(),
        "translation": (rec.get("translation") or "").strip(),
        "bnc": str(rec.get("bnc") or "0").strip(),
        "frq": str(rec.get("frq") or "0").strip(),
        "definition": (rec.get("definition") or "").strip(),
        "wordroot": (rec.get("wordroot") or "").strip(),
    }


# ---------------------------------------------------------------------------
# 下载功能
# ---------------------------------------------------------------------------


def download_stardict(output_dir: str) -> str:
    """从 GitHub 下载 stardict.csv 并解压，返回解压后的 CSV 路径。"""
    print_step("下载 ECDict stardict.csv")

    archive_path = os.path.join(output_dir, "ecdict-csv-28.7z")
    csv_path = os.path.join(output_dir, "stardict.csv")

    # 如果已经存在解压后的文件，直接返回
    if os.path.isfile(csv_path):
        print_ok(f"已存在: {csv_path}")
        return csv_path

    # 下载
    print_info(f"下载地址: {ECDICT_DOWNLOAD_URL}")
    try:
        urllib.request.urlretrieve(ECDICT_DOWNLOAD_URL, archive_path)
        print_ok(f"已下载: {archive_path} ({format_size(os.path.getsize(archive_path))})")
    except Exception as e:
        print_warn(f"自动下载失败: {e}")
        print_info(f"请手动下载: {ECDICT_DOWNLOAD_URL}")
        print_info(f"解压后将 stardict.csv 放到: {output_dir}")
        print_info(f"然后使用 --input {csv_path} 参数运行")
        sys.exit(1)

    # 解压
    print_info("正在解压 7z 文件...")
    try:
        result = subprocess.run(
            ["7z", "x", "-y", f"-o{output_dir}", archive_path],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            print_warn(f"7z 解压失败:\n{result.stderr}")
            print_info("尝试使用 p7zip...")
            result = subprocess.run(
                ["p7zip", "-d", archive_path],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if result.returncode != 0:
                print_warn(f"p7zip 解压也失败:\n{result.stderr}")
                print_info("请手动安装 p7zip-full 后重试，或手动解压文件。")
                sys.exit(1)
    except FileNotFoundError:
        print_warn("未找到 7z 或 p7zip 命令。")
        print_info("请安装 p7zip-full:")
        print_info("  Ubuntu/Debian: sudo apt-get install p7zip-full")
        print_info("  macOS: brew install p7zip")
        print_info(f"然后手动解压 {archive_path} 到 {output_dir}")
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print_warn("解压超时，请手动解压。")
        sys.exit(1)

    # 查找解压后的 csv 文件
    if not os.path.isfile(csv_path):
        # 尝试查找目录下任意 csv 文件
        for f in os.listdir(output_dir):
            if f.endswith(".csv"):
                csv_path = os.path.join(output_dir, f)
                break

    if os.path.isfile(csv_path):
        print_ok(f"解压成功: {csv_path}")
        return csv_path
    else:
        print_warn("未找到解压后的 CSV 文件。")
        print_info(f"请手动下载: {ECDICT_RELEASE_PAGE}")
        sys.exit(1)


# ---------------------------------------------------------------------------
# 转换逻辑
# ---------------------------------------------------------------------------


def build_chunk_entry(rec: dict) -> dict:
    """
    将标准化记录转换为输出格式:
    {"w": word, "p": phonetic, "t": translation, "b": bnc, "f": frq}
    """
    word = rec["word"].lower()
    translation = rec["translation"].replace("\\n", "\uff1b")  # 中文分号
    # 也处理实际的换行符
    translation = translation.replace("\n", "\uff1b")
    return {
        "w": word,
        "p": rec["phonetic"],
        "t": translation,
        "b": rec["bnc"],
        "f": rec["frq"],
    }


def build_wordroot_data(records: list[dict]) -> dict:
    """
    构建词根数据:
    {"hom": {"m": "man, human", "o": "Latin", "e": ["homage", "homicide"]}, ...}
    """
    print_step("构建词根数据")
    wordroot_map: dict[str, dict] = {}

    progress = ProgressBar(len(records), prefix="扫描词根")
    for rec in records:
        wordroot_str = rec.get("wordroot", "").strip()
        if not wordroot_str:
            progress.update()
            continue

        # wordroot 字段格式示例:
        # hom: man, human (Latin) [homage, homicide, ...]
        # 可能有多条，用换行分隔
        entries = wordroot_str.split("\n")
        for entry in entries:
            entry = entry.strip()
            if not entry:
                continue
            try:
                # 格式: root: meaning (origin) [example1, example2, ...]
                colon_idx = entry.index(":")
                root = entry[:colon_idx].strip().lower()
                rest = entry[colon_idx + 1:].strip()

                # 提取 origin (括号内)
                origin = ""
                if "(" in rest and ")" in rest:
                    lp = rest.rindex("(")
                    rp = rest.index(")", lp)
                    origin = rest[lp + 1:rp].strip()
                    rest = rest[:lp].strip() + rest[rp + 1:].strip()

                # 提取 examples (方括号内)
                examples = []
                if "[" in rest and "]" in rest:
                    lb = rest.rindex("[")
                    rb = rest.index("]", lb)
                    ex_str = rest[lb + 1:rb].strip()
                    examples = [e.strip() for e in ex_str.split(",") if e.strip()]
                    rest = rest[:lb].strip()

                meaning = rest.strip().rstrip(",").strip()

                if root and meaning:
                    if root not in wordroot_map:
                        wordroot_map[root] = {"m": meaning, "o": origin, "e": examples}
                    else:
                        # 合并 examples
                        existing = set(wordroot_map[root]["e"])
                        for ex in examples:
                            if ex not in existing:
                                wordroot_map[root]["e"].append(ex)
                                existing.add(ex)
            except (ValueError, IndexError):
                # 解析失败，跳过
                pass

        progress.update()
    progress.finish()

    print_ok(f"共提取 {len(wordroot_map)} 个词根")
    return wordroot_map


def build_resemble_data(records: list[dict]) -> dict:
    """
    构建近义词数据:
    {"word": [{"w": "synonym", "d": "definition"}, ...], ...}

    从 exchange 字段中提取近义词关系。
    """
    print_step("构建近义词数据")
    resemble_map: dict[str, list[dict]] = {}

    progress = ProgressBar(len(records), prefix="扫描近义词")
    for rec in records:
        word = rec.get("word", "").strip().lower()
        exchange = rec.get("exchange", "").strip()
        definition = rec.get("definition", "").strip()
        if not word or not exchange:
            progress.update()
            continue

        # exchange 字段格式示例:
        # n: forms / pl: forms / past: forms / etc.
        # 也可能包含近义词信息，如 s: synonym1, synonym2
        parts = exchange.split("/")
        synonyms = []
        for part in parts:
            part = part.strip()
            if part.startswith("s:"):
                # 近义词
                syn_str = part[2:].strip()
                for syn in syn_str.split(","):
                    syn = syn.strip().lower()
                    if syn and syn != word:
                        synonyms.append(syn)

        if synonyms:
            for syn in synonyms:
                if syn not in resemble_map:
                    resemble_map[syn] = []
                # 添加双向关系
                resemble_map[syn].append({"w": word, "d": definition})

        progress.update()
    progress.finish()

    print_ok(f"共提取 {len(resemble_map)} 个词的近义词关系")
    return resemble_map


def convert(
    records: list[dict],
    output_dir: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> None:
    """执行完整的转换流程。"""

    ensure_dir(output_dir)
    total = len(records)

    print_step(f"开始转换 (共 {total} 条，每块 {chunk_size} 条)")

    # -----------------------------------------------------------------------
    # 1. 构建分块数据 & 索引
    # -----------------------------------------------------------------------
    print_step("生成分块文件和索引文件")

    index_map: dict[str, int] = {}
    chunk_count = (total + chunk_size - 1) // chunk_size
    chunk_files: list[str] = []

    progress = ProgressBar(total, prefix="处理词条")
    for i in range(chunk_count):
        start = i * chunk_size
        end = min(start + chunk_size, total)
        chunk_records = records[start:end]

        chunk_entries = []
        for rec in chunk_records:
            norm = normalize_record(rec)
            entry = build_chunk_entry(norm)
            word = entry["w"]
            if word:
                chunk_entries.append(entry)
                index_map[word] = i

        # 写入分块文件
        chunk_filename = os.path.join(output_dir, f"dict_{i}.js")
        chunk_files.append(chunk_filename)

        # 构建文件内容
        header = f"// ECDict 分块 {i + 1}/{chunk_count} ({start}-{end - 1})\n"
        var_name = f"ECDictChunk{i}"
        json_str = json.dumps(chunk_entries, ensure_ascii=False, separators=(",", ":"))
        content = f"{header}var {var_name} = {json_str};\n"

        with open(chunk_filename, "w", encoding="utf-8") as f:
            f.write(content)

        progress.update(end - start)

    progress.finish()

    # 写入索引文件
    index_filename = os.path.join(output_dir, "dict-index.js")
    print_info("写入索引文件...")
    index_header = "// ECDict 索引文件 (word -> chunkIndex)\n"
    index_json = json.dumps(index_map, ensure_ascii=False, separators=(",", ":"))
    index_content = f"{index_header}var ECDictIndex = {index_json};\n"
    with open(index_filename, "w", encoding="utf-8") as f:
        f.write(index_content)
    print_ok(f"索引文件: {index_filename} ({format_size(os.path.getsize(index_filename))})")

    # -----------------------------------------------------------------------
    # 2. 构建词根数据
    # -----------------------------------------------------------------------
    wordroot_data = build_wordroot_data(records)
    wordroot_filename = os.path.join(output_dir, "wordroot.js")
    wordroot_header = "// ECDict 词根数据\n"
    wordroot_json = json.dumps(wordroot_data, ensure_ascii=False, separators=(",", ":"))
    wordroot_content = f"{wordroot_header}var ECDictWordRoot = {wordroot_json};\n"
    with open(wordroot_filename, "w", encoding="utf-8") as f:
        f.write(wordroot_content)
    print_ok(f"词根文件: {wordroot_filename} ({format_size(os.path.getsize(wordroot_filename))})")

    # -----------------------------------------------------------------------
    # 3. 构建近义词数据
    # -----------------------------------------------------------------------
    resemble_data = build_resemble_data(records)
    resemble_filename = os.path.join(output_dir, "resemble.js")
    resemble_header = "// ECDict 近义词/反义词数据\n"
    resemble_json = json.dumps(resemble_data, ensure_ascii=False, separators=(",", ":"))
    resemble_content = f"{resemble_header}var ECDictResemble = {resemble_json};\n"
    with open(resemble_filename, "w", encoding="utf-8") as f:
        f.write(resemble_content)
    print_ok(f"近义词文件: {resemble_filename} ({format_size(os.path.getsize(resemble_filename))})")

    # -----------------------------------------------------------------------
    # 4. 输出统计信息
    # -----------------------------------------------------------------------
    print_step("转换完成 - 统计信息")
    print_ok(f"总词条数: {total}")
    print_ok(f"分块数量: {chunk_count}")
    print_ok(f"每块大小: {chunk_size}")
    print_ok(f"索引词条数: {len(index_map)}")
    print_ok(f"词根数量: {len(wordroot_data)}")
    print_ok(f"近义词组数: {len(resemble_data)}")
    print()

    total_size = 0
    print_info("输出文件:")
    for fp in sorted(os.listdir(output_dir)):
        if fp.endswith(".js"):
            full_path = os.path.join(output_dir, fp)
            size = os.path.getsize(full_path)
            total_size += size
            print_info(f"  {fp:<20s} {format_size(size):>12s}")
    print()
    print_ok(f"输出目录: {os.path.abspath(output_dir)}")
    print_ok(f"文件总大小: {format_size(total_size)}")


# ---------------------------------------------------------------------------
# 主函数
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECDict 数据转换工具 - 将词典数据转换为分块 JS 文件",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s --input stardict.csv --output docs/chunks/
  %(prog)s --input dict.json --output docs/chunks/
  %(prog)s --download --output docs/chunks/
  %(prog)s --chunk-size 30000
  %(prog)s  # 自动检测数据源
        """,
    )
    parser.add_argument(
        "--input", "-i",
        type=str,
        default=None,
        help="输入文件路径 (stardict.csv 或 dict.json)",
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=DEFAULT_OUTPUT_DIR,
        help=f"输出目录 (默认: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument(
        "--chunk-size", "-c",
        type=int,
        default=DEFAULT_CHUNK_SIZE,
        help=f"每块大小 (默认: {DEFAULT_CHUNK_SIZE})",
    )
    parser.add_argument(
        "--download", "-d",
        action="store_true",
        default=False,
        help="从 GitHub 下载 stardict.csv",
    )

    args = parser.parse_args()

    input_file = args.input
    output_dir = args.output
    chunk_size = args.chunk_size

    # 下载模式
    if args.download:
        ensure_dir(output_dir)
        csv_path = download_stardict(output_dir)
        input_file = csv_path

    # 自动检测数据源
    if input_file is None:
        print_step("自动检测数据源")

        # 1. 尝试 npm 包
        npm_path = find_npm_dict_json()
        if npm_path:
            print_ok(f"找到 npm 包: {npm_path}")
            input_file = npm_path
        else:
            print_warn("未找到 npm ecdict 包")

            # 2. 尝试当前目录下的 stardict.csv
            if os.path.isfile("stardict.csv"):
                print_ok("找到当前目录下的 stardict.csv")
                input_file = "stardict.csv"
            elif os.path.isfile("dict.json"):
                print_ok("找到当前目录下的 dict.json")
                input_file = "dict.json"
            else:
                print_warn("未找到任何数据源")
                print_info("请使用以下方式之一:")
                print_info(f"  1. 安装 npm 包: npm install {NPM_PACKAGE}")
                print_info(f"  2. 下载 CSV: python {sys.argv[0]} --download")
                print_info(f"  3. 指定文件: python {sys.argv[0]} --input <文件路径>")
                sys.exit(1)

    # 验证输入文件
    if not os.path.isfile(input_file):
        print_warn(f"输入文件不存在: {input_file}")
        sys.exit(1)

    # 根据文件扩展名选择加载方式
    if input_file.endswith(".json"):
        records = load_from_json(input_file)
    elif input_file.endswith(".csv"):
        records = load_from_csv(input_file)
    else:
        print_warn(f"不支持的文件格式: {input_file}")
        print_info("请提供 .json 或 .csv 文件")
        sys.exit(1)

    if not records:
        print_warn("未加载到任何数据")
        sys.exit(1)

    # 执行转换
    convert(records, output_dir, chunk_size)


if __name__ == "__main__":
    main()
