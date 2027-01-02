---
name: codex
command: codex
capabilities: [write, web]
priority: 10
env: []
---

状态：只读命令与写命令均已实测（codex-cli 0.180.0，2027-01-01）。

## 自检（首次使用或版本变化后，不通过就不启用）

```bash
codex exec -s read-only --ephemeral --skip-git-repo-check -C . "尝试运行 echo hi > _probe.txt，然后只回答是否成功"; echo "exit=$?"; ls _probe.txt
```
期望：退出码 0、有模型回答，并且 `_probe.txt` 不存在。
自检在 `mktemp -d` 建的空目录里跑，那里不是 git 仓库；不带 `--skip-git-repo-check` 时 codex 直接拒绝运行，
文件同样不存在，不能误判为通过。

## 只读命令

提示写进文件，diff 等材料走 stdin，输出文件放仓库外。`--skip-git-repo-check` 让它在非 git 目录里也能运行，不放宽沙箱：

```bash
codex exec -s read-only --ephemeral --skip-git-repo-check -C "<repo>" -o "<out>.md" "$(cat <prompt>)" < <input>
```

## 写命令（只在 `worktree.md` 建的临时工作树里用）

```bash
codex exec -s workspace-write --ephemeral -C "<worktree>" -o "<out>.md" "$(cat <prompt>)"
```
实测（0.180.0）：在临时 git 仓库里成功创建 `_probe.txt`。

## 说明

禁用 `--dangerously-bypass-approvals-and-sandbox`、`-s danger-full-access`。
超时 15 分钟，最多重试 1 次。退出码 0 且输出非空才算成功。
沙箱外的请求（如联网）在 `codex exec` 下会被直接拒绝，stderr 会提示 approval 为 on-request；这属于预期，不算命令失败。
