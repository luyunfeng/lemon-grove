---
title: pstack
type: entity
tags: [agent-framework, agent-skill, workflow, verification, multi-agent]
entities: [pstack, claude-code, superpowers, ecc, mattpocock-skills]
---

# pstack

## 它是什么

Cursor 插件市场里的一套 Agent 工作流插件，MIT 许可，可装到 Cursor 和 Claude Code；部分能力只支持 Cursor。它的主张是「先做深、做到可验证，再谈并行」：把单 Agent 的工作纪律做成可调用的 skill，再靠可信的验证把并行扩到多个 Agent。

规模：60 个 skill（24 条原则各一个，其余 36 个是任务或工具 skill）、22 个 playbook、2 个子 Agent、1 个自动化包。入口是一个 mode skill，按任务选 playbook，再按步骤调其他 skill 和原则。

## 核心机制

### 1. 入口路由：`/poteto-mode` 与 22 个 playbook

用户只写目标和可检查的完成条件；`/poteto-mode` 匹配一个 playbook，把它的步骤复制进 todo 列表，再按步骤触发其他 skill。用户不需要枚举 skill，只在想覆盖默认选择时才点名。

playbook 覆盖：调查、bug fix、性能、hillclimb（围绕一个指标持续改，逐次测量、只保留赢的改动）、运行时取证、trace 取证、feature、重构、原型、视觉对齐、写 skill、eval、babysit（把 PR 推到可合并）、shipping（从下往上合并连续验证过的 PR）、autonomous run、autopilot-full（独立 PR 队列到合并）、autopilot-stack（同上但不合并）、session pickup、pause safely、多阶段计划、worktree 清理、开 PR。

它不提供规划 skill。理由是「最好的 spec 是代码」：开放问题先用原型回答，设计定下来之后再写计划；共享代码先写用户视角的 README 或教程，再反推实现。

### 2. 24 条可点名的原则

24 条原则各是一个 skill，分五组：Core 10、Architecture 6、Verification 5、Delegation 2、Meta 1。`/poteto-mode` 开局先读原则索引；Agent 用到了哪条原则，要在回复里说明这条原则改变了哪个决定。只报原则名、说不出改了什么，等于没有应用。人可以用一句原则名把跑偏的 Agent 拉回来，例如「apply prove it works」或「use subtract before you add」。

代表原则：

| 原则 | 管什么 |
|---|---|
| Laziness Protocol | 倾向删除和最小改动，少加抽象和层 |
| Foundational Thinking | 写逻辑前先定核心类型和数据结构 |
| Attack the Premise | 同一前提的两次修复都失败，先写下并检验这个前提，再写下一次修复 |
| Subtract Before You Add | 先删死重量和冗余校验，再在更简单的基础上加 |
| Prove It Works | 验证真实产物：跑功能、读实际值、看 diff，不认代理信号 |
| Fix Root Causes | 每个症状追到系统第一次出错的地方 |
| Sequence Verifiable Units | 把多步工作拆成每个都有检查的小单元 |
| Test Behavior, Not Implementation | 断言用户能观察到的行为，让测试在行为坏时失败、内部改动时仍通过 |
| Explain the Number | 报数字前先解释谁在限制它、还可能测到了什么 |
| Guard the Context Window | 大块内容交给子 Agent，主线程只留摘要 |
| Never Block on the Human | 可逆动作直接做，不可逆写操作才停下确认 |
| Encode Lessons in Structure | 同一个要求写第二次，就编码成 lint、检查或脚本 |

### 3. 技能套件

按用途分：

- 理解：`/how`（现在怎么运作）、`/why`（为什么长成这样，读提交和讨论记录）、`/teach`（讲成能检查的解释）、`/recall`（重建自己最近的上下文）、`/in-your-own-words`（先复述目标和问题）。
- 设计与并行：`/architect`（跨函数边界前先定类型、签名和模块形状）、`/arena`（同题多候选，跨厂商评委，取长补短）、`/swarm`（按切片或竞速并行，汇总一份报告）、`/interrogate`（多模型对手尝试打破变更，只保留能用真实运行复现的发现）、原型。
- 实现与清理：`/tdd`、`/no-comments`（独立只读评审去注释，注释里声称的约束改写成类型、测试或 lint）、`/unslop`、`/technical-writing`。
- 验证：`/create-verification-skill`、`/maintain-verification-skill`、`/create-formal-verification-skill`、`/maintain-formal-verification-skill`、`/benchmark-checklist`、`/blast-radius`、`/statechart`。机制见 Verification（验证）。
- 维护与学习：`/reflect`（从会话提炼教训，只提议会改变下一次做法的内容，人批准后改 skill）、`/correct`（从历史归并重复错误，按 架构 → 类型/lint/CI → 测试 → 文档 的最高可行层修，并证明新检查能抓住真实旧错）、`/no-prose`（把写给 Agent 的文档里能机器强制的换成代码或检查，剩下的做 3 臂盲测消融）、`/eval` playbook（盲测，避免观察者效应）。
- 无人值守：`/show-me-your-work`（TSV 决策日志，另一个模型家族的评审读日志和 transcript，最后给出 Attention 区）、`/ketchup`、`/ketchup-video`、pause safely、session pickup、autopilot-full、autopilot-stack、shipping。
- 配置与个性化：`/setup-pstack`（检测模型、选 large/medium/small 预算档、按角色写模型配置）、`/automate-me`（从历史挖个人工作风格，生成个人 mode skill）。

### 4. 子 Agent、模型配置与自动化

- `poteto-agent`：playbook 步骤里派出的子 Agent 的包装类型；开工前必须先完整读 `poteto-mode` skill 和原则索引。换成通用子 Agent 跳过这一步，行为会漂移。
- `comment-sicko`：只读的注释评审子 Agent，通常经 `/no-comments` 调用。
- 默认新起子 Agent：修复轮、跟进、重试、下一个队列项都新开一个，把原始简报、后续指令、上一个 Agent 的报告和分支交给它；只有 checkout、未提交改动或还在运行的进程这类状态难搬时才复用。
- 模型按角色配置：`/setup-pstack` 检测可用模型，写一份常驻规则（Cursor 写 `~/.cursor/rules/pstack-models.mdc`，Claude Code 写 `~/.claude/rules/pstack-models.md`）；没有配置的角色用内置默认。默认 code、prose、judgment 用 Opus 5.5 的 xhigh，评审面板和 swarm worker 用 high，没有角色高于 xhigh；面板默认 Fable 5.2 / Opus 5.5 / Gemini 4 Neon；`inherit-parent` 和 `auto` 表示继承父会话模型。预算档位 large/medium/small 统一升降，重跑会保留用户改过的角色。
- 自动化包 benny：Slack issue 报告 → 分诊 → 复现 → 修（带 UI 证据），只支持 Cursor automations，默认休眠。

## 怎么用

- 安装：Cursor 里 `/add-plugin pstack`；Claude Code 里 `/plugin marketplace add cursor/plugins` 和 `/plugin install pstack@cursor-plugins`，命令带 `pstack:` 前缀，Cursor 专属步骤会被跳过。
- 第一次用：`/setup-pstack` 选模型和预算；然后 `/poteto-mode <目标，带完成条件>`。要让 mode 一直在线，把它设为 Custom Mode（Option/Alt+Enter 或 Alt+Enter）；普通 Enter 只对一条消息生效。
- 适合：任务复杂、需要严格验证、要无人值守或并行。小改动不必上。
- 通用化时保留：原则名转向、项目本地验证 skill、形式化验证、`/correct` 阶梯、`/no-prose` 消融、无人值守契约（overnight contract）、决策日志、按角色配模型的办法。需要替换的是 Cursor 的 Custom Mode、Projects、cloud subagents、`/in-cloud`、`/loop`、automations、Origin CLI，以及具体模型 slug 和落盘路径。
- 和其他框架的差别：Superpowers 走强制的七步流程；ECC 走 Command → Agent → Skill → Hook → Instinct 链和持续学习；mattpocock/skills 是小而可组合的工具箱；pstack 以原则名为转向语言，重点放在验证基础设施、仓库级纠错和无人值守。

## 边界与取舍

- 规则面大：60 个 skill、22 个 playbook 全量启用会增加 token 消耗，也会带来触发冲突。它的指南建议先从小范围开始，同一个失败出现两次再加 skill 或检查。
- 和 Cursor 绑定：Custom Mode、Projects、cloud subagents、`/in-cloud`、`/loop`、automations、Origin CLI 在 Claude Code 里没有对应能力；Claude Code 适配会跳过 Cursor 专属步骤。
- 模型角色默认值绑具体厂商型号，模型换代后要重跑 `/setup-pstack`。可迁移的是「角色-模型-预算」配置方式。
- 方法论性质：整套 stack 没有公开的对照评测；`/eval` 和 `/no-prose` 只对单个改动做盲测，不能证明整套方法优于别的工作流。
- 反馈回路依赖真实执行：验证 skill、形式化验证、benchmark 检查都要求真实运行和证据；没有可运行环境时，这套方法的增益会明显下降。
