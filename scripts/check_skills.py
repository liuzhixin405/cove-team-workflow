"""静态检查技能文件：frontmatter、卡片结构、文件引用、插件清单、关键规则句、行尾和 bash 代码块语法。

只供维护者在提交前运行，宿主不会加载它。只用 Python 标准库：
    python scripts/check_skills.py

全部通过时打印 "OK" 并以 0 退出；否则逐条打印问题并以 1 退出。
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
SCRIPTS_DIR = REPO_ROOT / "scripts"
WORKFLOW_DIR = SKILLS_DIR / "team-workflow"
ROLES_DIR = WORKFLOW_DIR / "roles"
AGENTS_DIR = WORKFLOW_DIR / "agents"

# Agent Skills 规范对 name、description 的限制：
# https://github.com/agentskills/agentskills/blob/main/docs/specification.mdx
SKILL_NAME_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SKILL_NAME_MAX_LENGTH = 64
SKILL_DESCRIPTION_MAX_LENGTH = 1024

ROLE_REQUIRED_KEYS = ("name", "title", "needs", "independent_of")
ROLE_REQUIRED_BULLETS = ("- 做什么：", "- 不许：", "- 交回：")

AGENT_REQUIRED_KEYS = ("name", "capabilities", "priority")
# 外部智能体卡必须有的小节；builtin 是宿主自带的，不需要这些
EXTERNAL_AGENT_REQUIRED_KEYS = ("command", "env")
EXTERNAL_AGENT_REQUIRED_SECTIONS = ("## 自检", "## 只读命令", "## 写命令", "## 说明")
KNOWN_CAPABILITIES = {"write", "web"}
# availability 是可选字段；目前只有一个取值：自检确认不通过、不进入候选
KNOWN_AVAILABILITY = {"blocked"}
STATUS_LINE = re.compile(r"^状态：(.*)$", re.MULTILINE)

# 技能里的 bash 代码块。宿主可能把它们原样存成脚本运行，所以要能通过 `bash -n`。
BASH_CODE_BLOCK = re.compile(r"^```bash\n(.*?)^```", re.MULTILINE | re.DOTALL)
# 代码块里的 `<prompt>`、`<各卡的 command>` 这类占位符，替换成普通单词再做语法检查。
# 占位符以字母或汉字开头，前面不是另一个 `<`：这样 `</dev/null 2>`、`<<EOF >`、`<(cmd) >` 这些
# 真实的重定向、heredoc 和进程替换不会被误当成占位符替换掉，其中的语法错误仍能查出来。
BASH_PLACEHOLDER = re.compile(r"(?<!<)<(?=[^\W\d_])[^<>\n&]+>")

# 文中用反引号提到、但不属于本技能的文件（项目或用户目录里的文件）
FILES_OUTSIDE_SKILL = {"AGENTS.md", "CLAUDE.md", "config.md", "claude.md", "trusted.md"}
BACKTICK_MARKDOWN_PATH = re.compile(r"`([^`\s<>]+\.md)`")
BACKTICK_RELATIVE_DIR = re.compile(r"`(\.\./[^`\s<>]+/)`")

# 改写时不能丢的关键规则句（按文件）。改了措辞就同步改这里，这正是提醒。
REQUIRED_PHRASES = {
    WORKFLOW_DIR / "SKILL.md": (
        "停在用户要求的阶段",
        "未获授权不改文件",
        "流水线只覆盖用户当次授权的阶段",
        "停下等用户确认",
        "要审查时先读 `review.md`",
        "外部智能体默认不启用",
        "得到明确同意才执行",
        "哈希对不上就重新问",
        "`availability: blocked`",
        "没运行的不能说通过",
        "未经明确要求不提交、不推送、不建 PR",
    ),
    WORKFLOW_DIR / "review.md": (
        "上一轮的\"通过\"不再算数",
        "最多 3 轮",
        "不再重提",
    ),
    WORKFLOW_DIR / "worktree.md": (
        "跳过疑似密钥文件",
        "先查上次的残留",
        "补丁为空",
        "不用 `--reject`、不强行覆盖",
        "工作树不是沙箱",
    ),
    AGENTS_DIR / "copilot.md": (
        "不在用户仓库里执行",
        "不能单独留下",
    ),
    # 两张审查卡共用的档位定义要保持一致；suggestion、note 的解释各按角色写，不在这里锁
    ROLES_DIR / "code-reviewer.md": (
        "`blocking`（从代码和已知事实就能确定的缺陷）",
        "`needs-evidence`（是否成立取决于还没核实的事实，",
        "写明能定论的最小检查）",
    ),
    ROLES_DIR / "security-reviewer.md": (
        "`blocking`（从代码和已知事实就能确定的缺陷）",
        "`needs-evidence`（是否成立取决于还没核实的事实，",
        "写明能定论的最小检查）",
    ),
}


def parse_frontmatter(text: str) -> dict[str, object] | None:
    """解析本仓库用到的 frontmatter 子集：`key: value`，值可以是带引号的字符串或 `[a, b]` 列表。

    不是通用 YAML 解析器；遇到不认识的行返回 None，由调用方报错。
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    try:
        closing_index = lines.index("---", 1)
    except ValueError:
        return None

    fields: dict[str, object] = {}
    for line in lines[1:closing_index]:
        if line.lstrip().startswith("#"):
            continue  # 整行注释，例如模板里留着备用的 `# availability: blocked`
        match = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if not match:
            return None
        key, raw_value = match.group(1), match.group(2).strip()
        # 引号里的 # 是内容的一部分；只有不带引号的值才剥掉行尾注释
        if not raw_value.startswith(("\"", "'")):
            raw_value = re.sub(r"\s+#.*$", "", raw_value)

        if raw_value.startswith("[") and raw_value.endswith("]"):
            inner = raw_value[1:-1].strip()
            fields[key] = [unquote(item.strip()) for item in inner.split(",")] if inner else []
        else:
            fields[key] = unquote(raw_value)
    return fields


def unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def read_list(card: Path, fields: dict[str, object], key: str, problems: list[str]) -> list[str]:
    """取一个应当是 `[a, b]` 列表的字段；写成别的形式时报告问题，避免内容被悄悄跳过。"""
    value = fields.get(key, [])
    if isinstance(value, list):
        return value
    problems.append(f"{relative(card)}: {key} 应写成 [..] 列表")
    return []


def relative(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def check_skill_entry_files(problems: list[str]) -> None:
    for skill_dir in sorted(path for path in SKILLS_DIR.iterdir() if path.is_dir()):
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.is_file():
            problems.append(f"{relative(skill_dir)}: 缺少 SKILL.md")
            continue
        fields = parse_frontmatter(skill_file.read_text(encoding="utf-8"))
        if fields is None:
            problems.append(f"{relative(skill_file)}: frontmatter 缺失或格式不认识")
            continue

        name = fields.get("name")
        if name != skill_dir.name:
            problems.append(f"{relative(skill_file)}: name 是 {name!r}，应与目录名 {skill_dir.name!r} 一致")
        if not isinstance(name, str) or len(name) > SKILL_NAME_MAX_LENGTH or not SKILL_NAME_PATTERN.match(name):
            problems.append(f"{relative(skill_file)}: name 须为 1-{SKILL_NAME_MAX_LENGTH} 个小写字母、数字或单个连字符")

        description = fields.get("description")
        if not isinstance(description, str) or not description.strip():
            problems.append(f"{relative(skill_file)}: description 为空")
        elif len(description) > SKILL_DESCRIPTION_MAX_LENGTH:
            problems.append(
                f"{relative(skill_file)}: description 有 {len(description)} 个字符，上限 {SKILL_DESCRIPTION_MAX_LENGTH}"
            )


def check_role_cards(problems: list[str]) -> None:
    role_names: set[str] = set()
    independence_references: list[tuple[Path, str]] = []

    for card in sorted(ROLES_DIR.glob("*.md")):
        text = card.read_text(encoding="utf-8")
        fields = parse_frontmatter(text)
        if fields is None:
            problems.append(f"{relative(card)}: frontmatter 缺失或格式不认识")
            continue
        for key in ROLE_REQUIRED_KEYS:
            if key not in fields:
                problems.append(f"{relative(card)}: frontmatter 缺少 {key}")
        if fields.get("name") != card.stem:
            problems.append(f"{relative(card)}: name 是 {fields.get('name')!r}，应与文件名 {card.stem!r} 一致")
        role_names.add(card.stem)

        for bullet in ROLE_REQUIRED_BULLETS:
            if bullet not in text:
                problems.append(f"{relative(card)}: 缺少 {bullet!r} 一条")

        for capability in read_list(card, fields, "needs", problems):
            if capability not in KNOWN_CAPABILITIES:
                problems.append(f"{relative(card)}: needs 里的 {capability!r} 不是已知能力 {sorted(KNOWN_CAPABILITIES)}")
        for role in read_list(card, fields, "independent_of", problems):
            independence_references.append((card, role))

    for card, role in independence_references:
        if role not in role_names:
            problems.append(f"{relative(card)}: independent_of 里的 {role!r} 没有对应的角色卡")


def check_agent_cards(problems: list[str]) -> None:
    for card in sorted(AGENTS_DIR.glob("*.md")):
        if card.name == "_template.md":
            continue  # 模板里全是占位符
        text = card.read_text(encoding="utf-8")
        fields = parse_frontmatter(text)
        if fields is None:
            problems.append(f"{relative(card)}: frontmatter 缺失或格式不认识")
            continue
        for key in AGENT_REQUIRED_KEYS:
            if key not in fields:
                problems.append(f"{relative(card)}: frontmatter 缺少 {key}")
        if fields.get("name") != card.stem:
            problems.append(f"{relative(card)}: name 是 {fields.get('name')!r}，应与文件名 {card.stem!r} 一致")
        if not str(fields.get("priority", "")).isdigit():
            problems.append(f"{relative(card)}: priority 应为非负整数")

        capabilities = read_list(card, fields, "capabilities", problems)
        for capability in capabilities:
            if capability not in KNOWN_CAPABILITIES:
                problems.append(f"{relative(card)}: capabilities 里的 {capability!r} 不是已知能力")

        # 正文状态写了自检不通过，就必须有机器可读的 availability: blocked，挑选时才会被排除
        availability = fields.get("availability")
        if availability is not None and availability not in KNOWN_AVAILABILITY:
            problems.append(f"{relative(card)}: availability 只能是 {sorted(KNOWN_AVAILABILITY)}，现在是 {availability!r}")
        status = STATUS_LINE.search(text)
        status_says_failed = status is not None and "不通过" in status.group(1)
        if status_says_failed and availability != "blocked":
            problems.append(f"{relative(card)}: 状态写了自检不通过，frontmatter 应加 availability: blocked")

        if card.stem == "builtin":
            continue
        for key in EXTERNAL_AGENT_REQUIRED_KEYS:
            if key not in fields:
                problems.append(f"{relative(card)}: frontmatter 缺少 {key}")
        for section in EXTERNAL_AGENT_REQUIRED_SECTIONS:
            if not re.search(rf"^{re.escape(section)}", text, flags=re.MULTILINE):
                problems.append(f"{relative(card)}: 缺少小节 {section!r}")
        # 写命令一节写"无"时，不应声称有写能力
        write_section = re.search(r"^## 写命令.*?(?=^## |\Z)", text, flags=re.MULTILINE | re.DOTALL)
        has_write_command = write_section is not None and "```" in write_section.group(0)
        claims_write = "write" in capabilities
        if claims_write != has_write_command:
            problems.append(f"{relative(card)}: capabilities 是否含 write，与「写命令」一节是否给出命令不一致")


def resolve_skill_reference(reference: str) -> bool:
    """技能内引用按 team-workflow 技能目录解析；只写文件名的，也在 roles/、agents/ 里找。"""
    candidates = [WORKFLOW_DIR / reference]
    if "/" not in reference:
        candidates += [ROLES_DIR / reference, AGENTS_DIR / reference]
    return any(exists_with_exact_case(candidate) for candidate in candidates)


def exists_with_exact_case(path: Path) -> bool:
    """文件存在且各级名字大小写一致。Windows 不区分大小写，只用 is_file() 会漏掉换到 Linux 才出现的错误。"""
    if not path.is_file():
        return False
    current = REPO_ROOT
    for part in path.relative_to(REPO_ROOT).parts:
        if part == "..":
            current = current.parent
            continue
        if part not in (entry.name for entry in current.iterdir()):
            return False
        current = current / part
    return True


def check_references(problems: list[str]) -> None:
    for markdown_file in sorted(SKILLS_DIR.rglob("*.md")):
        text = markdown_file.read_text(encoding="utf-8")
        for reference in sorted(set(BACKTICK_MARKDOWN_PATH.findall(text))):
            if "*" in reference or reference in FILES_OUTSIDE_SKILL:
                continue  # 通配写法和项目、用户目录里的文件
            if reference.startswith("../"):
                found = exists_with_exact_case(markdown_file.parent / reference)
            elif reference.startswith(("~", ".", "/")):
                continue  # 用户目录、项目目录或绝对路径
            else:
                found = resolve_skill_reference(reference)
            if not found:
                problems.append(f"{relative(markdown_file)}: 引用的 `{reference}` 不存在")
        for directory in sorted(set(BACKTICK_RELATIVE_DIR.findall(text))):
            if not (markdown_file.parent / directory).is_dir():
                problems.append(f"{relative(markdown_file)}: 引用的目录 `{directory}` 不存在")


def check_plugin_manifests(problems: list[str]) -> None:
    plugin_file = REPO_ROOT / ".claude-plugin" / "plugin.json"
    marketplace_file = REPO_ROOT / ".claude-plugin" / "marketplace.json"
    try:
        plugin = json.loads(plugin_file.read_text(encoding="utf-8"))
        marketplace = json.loads(marketplace_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        problems.append(f"插件清单读取失败：{error}")
        return

    if not re.fullmatch(r"\d+\.\d+\.\d+", str(plugin.get("version", ""))):
        problems.append(f"{relative(plugin_file)}: version 应为 X.Y.Z")
    listed_names = [entry.get("name") for entry in marketplace.get("plugins", [])]
    if plugin.get("name") not in listed_names:
        problems.append(f"{relative(marketplace_file)}: plugins 里没有 {plugin.get('name')!r}")


def check_required_phrases(problems: list[str]) -> None:
    for file_path, phrases in REQUIRED_PHRASES.items():
        if not file_path.is_file():
            problems.append(f"{relative(file_path)}: 文件不存在，无法检查关键规则句")
            continue
        text = file_path.read_text(encoding="utf-8")
        for phrase in phrases:
            if phrase not in text:
                problems.append(f"{relative(file_path)}: 缺少关键规则句 {phrase!r}")


def check_line_endings(problems: list[str]) -> None:
    """技能文件和脚本必须是 LF。按字节读，因为 read_text 会把 CRLF 悄悄转成 LF。"""
    files = sorted(SKILLS_DIR.rglob("*.md")) + sorted(SCRIPTS_DIR.glob("*.py"))
    for file_path in files:
        if b"\r" in file_path.read_bytes():
            problems.append(
                f"{relative(file_path)}: 含 CR 行尾，应为 LF（.gitattributes 已规定；已有克隆可重新检出该文件）"
            )


def check_bash_blocks(problems: list[str]) -> None:
    """对技能里每个 ```bash 代码块运行 `bash -n`，只查语法，不执行。"""
    bash = shutil.which("bash")
    if bash is None:
        problems.append("找不到 bash，无法检查 bash 代码块；Windows 上请在 Git Bash 里运行本脚本")
        return
    # Windows 的 PATH 里可能先找到 WSL 启动器（System32\bash.exe），没装发行版时任何脚本都会失败。
    # 先用空脚本试一次，失败就报 bash 不可用，而不是把每个代码块都误报成语法错误。
    probe = subprocess.run([bash, "-n"], input=b"", capture_output=True)
    if probe.returncode != 0:
        problems.append(f"{bash} 无法运行 `bash -n`，无法检查 bash 代码块；Windows 上请在 Git Bash 里运行本脚本")
        return

    for markdown_file in sorted(SKILLS_DIR.rglob("*.md")):
        text = markdown_file.read_text(encoding="utf-8")
        for block in BASH_CODE_BLOCK.finditer(text):
            line_number = text.count("\n", 0, block.start()) + 1
            script = BASH_PLACEHOLDER.sub("PLACEHOLDER", block.group(1))
            # 以字节传入：文本模式在 Windows 上会把 \n 写成 \r\n，正好制造出要查的错误
            result = subprocess.run([bash, "-n"], input=script.encode("utf-8"), capture_output=True)
            if result.returncode != 0:
                error = result.stderr.decode("utf-8", errors="replace").strip()
                problems.append(f"{relative(markdown_file)}:{line_number}: bash 代码块语法错误：{error}")


def main() -> int:
    problems: list[str] = []
    check_skill_entry_files(problems)
    check_role_cards(problems)
    check_agent_cards(problems)
    check_references(problems)
    check_plugin_manifests(problems)
    check_required_phrases(problems)
    check_line_endings(problems)
    check_bash_blocks(problems)

    if problems:
        for problem in problems:
            print(problem)
        print(f"发现 {len(problems)} 个问题")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
