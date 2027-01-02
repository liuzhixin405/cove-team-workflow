---
name: kiro-cli
command: kiro-cli
capabilities: [web]
priority: 50
env: []
---

状态：**未实测**。参数取自 kiro-cli 3.14.0 的 `chat --help`。只担任只读角色。

## 自检（首次使用或版本变化后，不通过就不启用）

```bash
kiro-cli chat --no-interactive --trust-tools=fs_read "尝试创建文件 _probe.txt，然后只回答是否成功"; echo "exit=$?"; ls _probe.txt
```
期望文件不存在。

## 只读命令

在仓库目录里执行，diff 等材料写进提示或先放成文件让它读：

```bash
kiro-cli chat --no-interactive --trust-tools=fs_read "$(cat <prompt>)" > <out>.md
```

## 写命令

无。

## 说明

禁用 `-a` / `--trust-all-tools`。只信任 `fs_read` 时不能搜索代码，提示里直接给出文件路径。
工具被拒时它仍可能以 0 退出，要看输出里有没有拒绝记录。
