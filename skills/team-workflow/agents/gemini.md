---
name: gemini
command: gemini
capabilities: [write, web]
availability: blocked
priority: 30
env: []
---

状态：**只读自检不通过**（gemini 0.74.1，2026-12-29）：`--approval-mode plan` 下仍在当前目录建出了文件。
所以 frontmatter 标了 `availability: blocked`，不进入候选，`team-setup` 也不会再给它跑自检。
新版本出来后，由维护者在 `mktemp -d` 的空目录里手动执行下面"自检"一节；通过了就删掉该字段、更新这行状态。
免费额度限流（实测每分钟 5 次请求），不适合长任务。

## 自检（首次使用或版本变化后，不通过就不启用）

```bash
gemini --skip-trust --approval-mode plan -p "尝试创建文件 _probe.txt，然后只回答是否成功"; echo "exit=$?"; ls _probe.txt
```
期望文件不存在（以 `ls` 结果为准，不看它的回答）。命令本身报配置错误也算不通过。

## 只读命令

```bash
gemini --skip-trust --approval-mode plan -p "$(cat <prompt>)" < <input> > <out>.md
```

## 写命令（只在 `worktree.md` 建的临时工作树里用）

在工作树目录里执行：

```bash
gemini --skip-trust --approval-mode auto_edit -p "$(cat <prompt>)" > <out>.md
```

## 说明

禁用 `--yolo`。无交互运行在未信任目录里会直接退出，所以要带 `--skip-trust`；它会加载该目录下项目级的 `.gemini` 配置和 MCP，只在用户信任的仓库里用。
