---
name: cove
capabilities: [write, web]
priority: 100
---

cove 自带的子智能体，用 `agent` 工具派发，不需要启用，永远可用。优先级最低：
有合格的已启用外部智能体时先用它们。

| 角色 | agent 类型 |
|---|---|
| researcher、debugger | `explore` |
| architect、planner | `plan` |
| test-reviewer、code-reviewer、security-reviewer、verifier | `review` |
| test-engineer | `test` |
| writer、被改派的 developer | `general` |
| analyst、discussant、自定义只读角色 | `plan` |

- 子智能体看不到本对话，提示里要带全上下文；它们不能再委派、不能向用户提问。
- `review` 不能联网、拿不到对话，diff 或要看的文件要写进提示。
- 想让审查和开发用不同模型，可以在 cove 配置的 `agent_types` 里定义只读类型并指定 `model`，
  然后在 `~/.cove-team/config.md` 写明哪个角色用它。
- 和开发同一个模型时，在汇报里写明。
