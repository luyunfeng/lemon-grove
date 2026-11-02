---
title: DeepSeek Harness
type: entity
tags: [harness, coding-agent]
entities: [deepseek-harness]
---

# DeepSeek Harness

DeepSeek 团队构建的 Agent harness 系统，支持在其上运行持续在线的 Super-agent 实例：接入 IM、GitHub 等真实工作环境，以事件驱动方式承接并推进研发任务。架构思路开源了验证原型 dsh-superagent-prototype，定位是技术路线验证，不是正式产品。

## 核心机制

- 双层架构：常驻 Router 层负责交互与分派，Worker 层上下文隔离并发执行，设计与实验数据详见「Super-agent 架构」。
- 事件驱动：程序与模型两级过滤、Thread 订阅直通、Inline & Spill 上下文管理、投机执行。
- 异步任务：耗时工具调用改为 start()/stop() 全双工，前台对话与后台执行解耦。
- 存算分离：云端无状态 Agent Loop + 数据库持久化状态 + 端侧轻量 daemon（BYOM，支持间歇在线设备）。
- 外部 Watchdog：独立控制回路，同时监控基础设施存活与任务实质进展。

开放架构设计让交互与项目管理形态可以按领域和个人风格高度定制。内部实例已在日常运行，参与问题复现与修复、代码审查响应和 harness 自身的迭代。

## 怎么用

目前公开的形态是架构设计探讨与开源原型，不是可直接安装的成品。参考价值在于它示范了一条从「单会话工具」演进到「持续在线协作者」的完整工程路径：各模块的设计依据（Fast/Slow Path、批处理、Inline & Spill、存算分离、外部控制回路）都可以单独迁移到自建的 Agent 系统。
目前公开的形态是架构设计探讨与开源原型，不是可直接安装的成品。参考价值在于它示范了一条从「单会话工具」演进到「持续在线协作实体」的完整工程路径：各模块的设计依据（Fast/Slow Path、批处理、Inline & Spill、存算分离、外部控制回路）都可以单独迁移到自建的 Agent 系统。

