---
name: team-setup
description: "配置团队开发流程：扫描本机可用的智能体，让用户选择启用哪些，自检后写入 ~/.team-workflow/config.md。用户要求配置、添加、停用智能体，或首次使用 team-workflow 时使用。"
---

# 配置智能体

目标：用户只做一次选择，不用手写任何文件。全程用用户的语言，步骤之间不啰嗦。

本技能的命令都要用 bash 执行（用到 `command -v`、`timeout`、heredoc）。Windows 上交给 Git Bash；
宿主的 shell 是 PowerShell 或 cmd 时，用 `bash -c '<命令>'` 或宿主提供的 bash 工具来跑，不要改写成 PowerShell。

## 1. 扫描（不花钱，直接做）

读 `team-workflow` 技能的 `agents/` 卡片（相对本技能目录是 `../team-workflow/agents/`），加上 `~/.team-workflow/agents/` 里用户自己的卡（`_template.md` 和 `builtin.md` 不算）。
frontmatter 标了 `availability: blocked` 的卡不扫描、不提供启用，在第 2 步的表里标"自检不通过，暂不可用"并引用卡上的状态说明。
对其余每张卡的 `command` 查是否安装和版本：

```bash
for c in <各卡的 command>; do
  if command -v "$c" >/dev/null 2>&1; then
    printf '%s\t已安装\t%s\n' "$c" "$(timeout 20 "$c" --version </dev/null 2>&1 | head -n 1)"
  else
    printf '%s\t未安装\n' "$c"
  fi
done
```

同时看 `~/.team-workflow/config.md` 是否已存在（`cat`），存在就带出当前启用项。
项目 `.team-workflow/agents/` 的卡不参与扫描和启用，仍按 `team-workflow` 的确认规则处理。

## 2. 让用户选（停下来等回答）

列一张带编号的表：智能体、版本、状态（可启用 / 未安装 / 版本输出报错）、只读命令是否实测过。
下面说清三件事：启用后代码会发给对应厂商；会按各自账号计费；自检每个智能体要调用一次模型。
问："启用哪几个？回编号或名字；回 0 只用宿主自带的子智能体。" 可以同时问一句有没有角色偏好（例如审查优先用谁），不想答就用默认。
没装的只说明名字，不主动安装任何软件。和宿主是同一个产品的智能体，说明启用它得不到独立视角。

## 3. 自检（只对选中的）

按各卡的"自检"一节执行，在 `mktemp -d` 出来的空目录里跑，不在用户项目里跑。
通过要同时满足：命令正常退出、模型确有回答、卡片写的期望成立。命令没跑起来（参数错、未登录、
拒绝在该目录运行）时，探测文件同样不存在，这种情况算不通过。
- 通过：启用。
- 不通过、报错、未登录：不启用，给出原始错误的关键几行和怎么修，继续下一个。修好后可以再运行 `team-setup` 技能。
- 卡片写着"未实测"的：如实告诉用户，这次自检就是它的首次验证。

## 4. 写配置

`~/.team-workflow/` 在工作区外，有些智能体的写文件工具写不了，用 shell。

已有配置时，下面的命令会整体覆盖原文件，所以先合并再写：
1. 第 1 步已经 `cat` 读出旧内容。以它为底稿，只改这次涉及的项：启用名单、这次自检过的智能体那几行。
   其他自检记录、用户手写的偏好和其他内容原样保留。旧名 `claude` 一律改成 `claude-code`（智能体卡已改名）。
2. 把合并后的**完整内容**填进 heredoc。命令会先把旧文件备份成带时间戳的 `config.md.bak.<时间>`，
   每次一份，不会覆盖更早的备份，写坏了可以恢复。

```bash
mkdir -p ~/.team-workflow/roles ~/.team-workflow/agents
if [ -f ~/.team-workflow/config.md ]; then
  cp ~/.team-workflow/config.md ~/.team-workflow/config.md.bak."$(date +%Y%m%d-%H%M%S)" ||
    { echo "备份失败，停止写入，原配置未改动"; exit 1; }
fi
cat > ~/.team-workflow/config.md <<'CONF'
启用：<通过自检的名字，逗号分隔；没有就写 无>
自检：
- <名字>: <版本> <日期> 通过
偏好：
- <角色>: <名字>, <名字>
CONF
cat ~/.team-workflow/config.md
```

写完对照输出检查：旧配置里的偏好和其他人工内容都还在。没有偏好就省略"偏好"一段。

版式是固定的，`team-workflow` 每次开工按它解析，不要换写法：
- 第一行 `启用：`（全角冒号）后面是智能体名，用英文逗号加空格隔开；一个都没有写 `无`。
- `自检：` 下每个智能体一行 `- <名字>: <版本> <YYYY-MM-DD> 通过|不通过`，同名只留最新一行。
  版本取 `--version` 输出第一行里的版本号，可以带程序名（如 `2.1.354`、`codex-cli 0.179.0`），
  括号里的说明（如 `(Claude Code)`）不写；判断版本有没有变时只比版本号。
- `偏好：` 下每个角色一行 `- <角色>: <名字>, <名字>`，排在前面的优先。
- 这三段之外的内容是用户手写的，原样保留。

## 5. 收尾

一张小表：哪些已启用、哪些没启用和原因。告诉用户以后随时可以说"停用 codex"或重新运行 `team-setup` 技能；
当次任务里临时换人直接说即可，不用改配置。
