# team-workflow：团队开发流程插件

按任务实际情况组合步骤，从角色池取角色，从智能体池里挑人。只用宿主智能体就能跑通；
接入其他智能体只需加一张卡。技能和插件清单只有 Markdown 和 JSON，不含可执行内容；
仓库里的 `scripts/check_skills.py` 只供维护者检查用，插件没有配置任何钩子去运行它。

下文的"宿主"指你正在使用、由它加载本插件的智能体。

## 安装

### Claude Code

在会话里执行：

    /plugin marketplace add git@github.com:liuzhixin405/team-workflow.git
    /plugin install team-workflow@team-workflow

SSH 要求主机已在 `known_hosts` 里且密钥不需要交互输入口令；也可以换成
`https://github.com/liuzhixin405/team-workflow.git`。

### 其他支持 SKILL.md 的智能体

把 `skills/` 下的两个目录（`team-workflow`、`team-setup`）一起复制到该智能体的技能目录。
技能目录在哪以它的官方文档为准；例如 Claude Code 的个人技能目录是 `~/.claude/skills/`。

## 首次配置

运行 `team-setup` 技能（首次使用流程时也会自动走一遍）：扫描本机智能体、让你挑选、自检、写好配置。
用 Claude Code 插件安装时命令是 `/team-workflow:team-setup`。

## 使用

直接描述开发任务，或点名使用 `team-workflow` 技能
（Claude Code 插件安装时是 `/team-workflow:team-workflow <任务>`）。
开工时会列出"步骤 → 角色 → 智能体"，随时可以说"审查换成 claude-code""开发交给 codex"。

## 自定义

| 放哪里 | 作用 |
|---|---|
| `~/.team-workflow/config.md` | 启用哪些外部智能体、自检记录、角色偏好 |
| `~/.team-workflow/trusted.md` | 你同意执行过的项目智能体卡及其哈希，版式见 `team-workflow` 技能第 3 节 |
| `~/.team-workflow/roles/`、`agents/` | 自己的卡，同名覆盖内置 |
| `<项目>/.team-workflow/roles/`、`agents/` | 项目的卡，同名覆盖前两者 |

配置不放在某个智能体自己的目录下，换宿主后仍然可用。

`config.md` 示例（由 `team-setup` 技能写入，版式固定，手改时照这个格式）：

    启用：codex, claude-code
    自检：
    - codex: codex-cli 0.179.0 2026-12-30 通过
    - claude-code: 2.1.354 2026-12-30 通过
    偏好：
    - code-reviewer: codex, claude-code
    - developer: builtin

`builtin` 指宿主自带的子智能体。

## 维护

改了技能文件后，提交前运行（需要 Python 3.9 及以上，只用标准库；还需要 bash，Windows 上在 Git Bash 里运行）：

    python scripts/check_skills.py

它检查以下几项，全部通过时打印 `OK`：
- SKILL.md 的 name 和 description 符合 Agent Skills 规范；
- 角色卡、智能体卡字段齐全，状态写了自检不通过的卡标有 `availability: blocked`；
- 技能文件里用反引号引用的 `.md` 文件和相对目录存在；
- 插件清单一致；
- 关键规则句没有在改写时丢掉；
- 技能文件和脚本是 LF 行尾，技能里的 bash 代码块能通过 `bash -n`（占位符先换成普通单词）。

`.gitattributes` 规定 `.md`、`.py`、`.json` 一律 LF。加这条规则之前在 Windows 上克隆的目录，
如果检查报 CR 行尾，而且工作区没有未提交的改动，在仓库根目录执行一次 `git rm --cached -r -q . && git reset --hard` 重新检出。

改了关键规则句的措辞时，同步改脚本里的 `REQUIRED_PHRASES`。
暂缓的改进见 `docs/deferred.md`。

## 限制

这些规则都是给模型的指令，宿主不会强制执行。尤其是：项目智能体卡里的命令、
外部智能体的只读和写入范围，没有程序层面的保证。宿主设为免审批时，执行命令不会再问你。
