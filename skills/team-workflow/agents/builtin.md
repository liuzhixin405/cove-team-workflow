---
name: builtin
capabilities: [write, web]
priority: 100
---

宿主自带的子智能体，不需要启用。优先级最低：有合格的已启用外部智能体时先用它们。

按角色需要的权限派发；宿主的子智能体分类型时，选权限匹配的那种：

| 角色 | 权限 |
|---|---|
| researcher、debugger、architect、planner、analyst、discussant、自定义只读角色 | 只读 |
| test-reviewer、code-reviewer、security-reviewer、verifier | 只读，且不联网 |
| test-engineer | 可写、可运行测试 |
| writer、被改派的 developer | 可写 |

- 子智能体看不到本对话，提示里要带全上下文，diff 或要看的文件也写进提示；不让它们再委派、向用户提问。
- 派只读角色而宿主不能严格限制子智能体权限时（常见情况，见下面的宿主说明），在提示里写明只读（审查类角色另写明不联网）。派发前后各记录一次
  `git status --porcelain`、`git diff HEAD | git hash-object --stdin` 和每个未跟踪文件的 `git hash-object`，
  有变化就告诉用户，不自动还原。被忽略的文件和仓库外的写入查不到。
- 宿主没有子智能体时，由你按角色卡依次完成，并在汇报里写明是同一个智能体自查、没有独立审查。
- 想让审查和开发用不同模型，且宿主支持给子智能体单独指定模型时，
  在 `~/.team-workflow/config.md` 写明哪个角色用哪个。
- 和开发同一个模型时，在汇报里写明。外部智能体和宿主是同一个产品时，按同一来源对待。

## 宿主说明

子智能体的类型名不等于权限保证。以下取自官方文档（Claude Code、Codex、Kiro 均于 2027-01-02 查阅），宿主升级后以最新文档为准：

- Claude Code（<https://code.claude.com/docs/en/sub-agents>）：用 `Agent` 工具派发（2.1.63 前叫 `Task`）。
  内置的 Explore、Plan 不带 Edit、Write，但仍有 Bash 和 MCP，可以通过 Bash 改文件，不是严格只读。
  子智能体默认还能再派子智能体，所以提示里"不再委派"要写明。
- Codex（<https://developers.openai.com/codex/subagents>）：当前版本默认开启子智能体（`[agents] enabled`）。
  内置的 `explorer` 侧重读代码，但没有单独的只读沙箱；子智能体继承父会话的沙箱和审批设置，自定义 agent 也改不了。
- Kiro（<https://kiro.dev/docs/custom-agents/subagents/>）：主智能体会自动或按要求派子智能体。
  默认子智能体和主智能体的内置工具一样，有 read、write、shell、web 和已配置的 MCP；内置的 context gathering
  也用默认配置，都不是只读。派给自定义 agent 时只有它配置里列出的工具可用，而且在 CLI V3 和 IDE 里，
  父会话的权限策略同样作用于它的每次调用，以更严的为准。但 MCP 服务器和工作区文件访问是共享的，
  文档没说子智能体能不能再派子智能体，所以提示里同样写明"不再委派"。

这三家都属于"不能严格限制"，派只读角色时，派发前后照上面比对 git 状态。
