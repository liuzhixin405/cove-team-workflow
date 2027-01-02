---
name: claude-code
command: claude
capabilities: [write, web]
priority: 20
env: []
---

状态：只读命令已实测（Claude Code 2.1.354，2026-12-28）；写命令未实测。

## 自检（首次使用或版本变化后，不通过就不启用）

```bash
claude -p --tools "Read,Grep,Glob" --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
  --permission-prompts none "只列出你可用的工具名，逗号分隔"
```
期望只有 Glob、Grep、Read。

## 只读命令

它没有 Bash，diff 必须从 stdin 给：

```bash
claude -p --tools "Read,Grep,Glob" --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
  --permission-prompts none --output-format text "$(cat <prompt>)" < <input> > <out>.md
```

## 写命令（只在 `worktree.md` 建的临时工作树里用）

在工作树目录里执行：

```bash
claude -p --tools "Read,Grep,Glob,Edit,Write" --permission-mode acceptEdits \
  --strict-mcp-config --mcp-config '{"mcpServers":{}}' "$(cat <prompt>)" > <out>.md
```

## 说明

禁用 `--dangerously-skip-permissions`、`bypassPermissions`。空的 `--mcp-config` 必须带，
否则用户级 MCP（含写操作）仍可用。

退出码 0 不等于完成：退出码 0、输出非空，并且确实回答了所给任务，才算成功。模型拒答时 CLI 也可能以 0 退出
（第三方适配器 paperclip 的代码注释这样说明，未在官方文档核实，也未实测）；输出为空或只有拒绝说明的，按失败处理。

文件名不要改回 `claude.md`：在不区分大小写的文件系统上，它会被当成 `CLAUDE.md` 项目指令自动加载。
