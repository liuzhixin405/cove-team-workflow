---
name: copilot
command: copilot
capabilities: [write, web]
priority: 40
env: []
---

状态：只读命令与写命令均已实测（GitHub Copilot CLI 1.0.129，2027-01-01）。

## 自检（首次使用或版本变化后，不通过就不启用）

```bash
copilot -s -p "只列出你可用的工具名，逗号分隔" --available-tools="view,rg,glob" --allow-all-tools --disable-builtin-mcps
```
期望只列出 view、rg、glob（另有 `multi_tool_use.parallel` 包装器）；出现写文件的 `apply_patch` 或 shell 的 `powershell` 就是不通过。

工具名随版本变过：1.0.129 的搜索工具叫 `rg`、写入叫 `apply_patch`，旧版卡上的 `grep`、`create`、`edit` 已不在工具列表里。

## 只读命令

Copilot 没有只读沙箱，只能靠 `--available-tools` 白名单限制工具，所以：
- 只在 `mktemp -d -t team-workflow.XXXXXX` 出来的空目录，或按 `worktree.md` 建的临时工作树里执行，**不在用户仓库里执行**；
  材料写进提示或放进这个目录。用完清理：空目录直接 `rm -rf`，临时工作树照 `worktree.md` 第 4 节。
- `--allow-all-tools` 只负责免去逐个工具的确认，不限制工具；它只能和 `--available-tools` 白名单一起出现，
  不能单独留下。白名单缺失或被删掉时不要执行。

```bash
copilot -s -p "$(cat <prompt>)" --available-tools="view,rg,glob" --allow-all-tools --disable-builtin-mcps > <out>.md
```
实测（1.0.129）：只给这三个工具时，让模型尝试创建 `_probe.txt`，它回答"失败"，目录里没有新文件。
不加 `--available-tools` 时模型能看到 `powershell`、`apply_patch` 等全部工具，说明限制生效。

## 写命令（只在 `worktree.md` 建的临时工作树里用）

```bash
copilot -s -p "$(cat <prompt>)" --available-tools="view,rg,glob,apply_patch" --allow-all-tools --disable-builtin-mcps > <out>.md
```
实测（1.0.129）：在空目录里成功创建 `_probe.txt`，内容正确。

## 说明

禁用 `--allow-all`、`--allow-all-paths`。`--disable-builtin-mcps` 关掉内置 MCP（github-mcp-server、githubiq）。
用户级 MCP 从 `~/.copilot/mcp-config.json` 读，可以用 `--disable-mcp-server` 逐个关；
本机没有这个文件，实测时工具列表里也没有 MCP 工具，有该文件时的行为尚未验证。
