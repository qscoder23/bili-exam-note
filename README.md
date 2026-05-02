# 🎓 bili-exam-note

> **B站课程合集 → Obsidian 考研知识库，一键生成**

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/tests-88%20passed-brightgreen.svg)](./tests/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)
[![Status](https://img.shields.io/badge/M5-complete-success.svg)](./README.md)

---

## ✨ 它能做什么

把B站上一整套考研课程（比如王道408计算机 92 集）**一键**转换成完整的 Obsidian 复习知识库：

- 📹 **自动提取** — 字幕获取 + ASR 语音识别双重保障
- 🧠 **AI 精炼** — LLM 将视频内容转化为结构化考研笔记
- 📝 **十大板块** — 本节定位、知识脉络、核心概念、高频考点、易混点、思维导图、背诵版、闪卡、时间线、关联笔记
- 🗺️ **课程聚合** — 自动生成课程总览、知识图谱、高频考点汇总、闪卡合集、概念卡片
- ⚡ **并发批处理** — 92 集课程全自动处理，支持断点续传
- 💰 **成本可控** — Token 用量追踪 + API 费用估算

```bash
# 一条命令，整个课程 → Obsidian 笔记库
bili-note commands batch wangdao-408.yaml --concurrency 5 --resume
```

---

## 🚀 快速开始

### 环境要求

| 依赖 | 用途 | 必需 |
|------|------|------|
| Python >= 3.11 | 运行环境 | ✅ |
| uv | 包管理器 | ✅ |
| yt-dlp | 音频下载 / 字幕兜底 | ✅ |
| ffmpeg | 音频转码 (ASR 需要) | ✅ |
| LLM API | AI 笔记生成 | ✅ |

### 安装

```bash
# 克隆项目
git clone https://github.com/yourname/bili-exam-note.git
cd bili-exam-note

# 安装依赖
uv sync

# 配置 LLM（编辑 .env 文件）
cat > .env << 'EOF'
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_API_KEY=sk-your-key-here
LLM_MODEL=deepseek-chat
LLM_PRICE_PER_1K_TOKENS=0.002

BATCH_CONCURRENCY=5
BATCH_RATE_LIMIT=10.0
BATCH_MAX_RETRIES=3
EOF
```

### 三步走

```bash
# ① 解析课程链接 → 生成 manifest 清单
bili-note commands inspect "https://www.bilibili.com/video/BV1ps4y1d73V" \
  --output wangdao-408.yaml

# ② 预览 vault 结构（不调用 LLM）
bili-note commands run wangdao-408.yaml --vault ./my-vault --dry-run

# ③ 批量生成笔记！（会自动生成课程聚合页）
bili-note commands batch wangdao-408.yaml \
  --vault ./my-vault \
  --concurrency 5 \
  --resume
```

---

## 🏗️ 项目架构

```
app/
├── bilibili/        🔗 B站集成 (URL解析、元信息、字幕、WBI签名)
├── collection/      📦 合集处理 (链接识别、manifest提取、章节推断)
├── transcript/      📝 文本处理 (字幕清洗、去重、智能分块)
├── llm/             🤖 LLM 引擎 (OpenAI兼容客户端、提示词、分块总结)
├── asr/             🎙️ 语音识别 (faster-whisper / OpenAI / 火山引擎)
├── obsidian/        📂 Obsidian输出 (vault结构、模板渲染、双链)
├── jobs/            ⚙️ 批处理引擎 (JobRunner、状态机、并发控制)
│   ├── runner.py        批量编排器（支持断点续传）
│   ├── processor.py     单视频管线包装器
│   ├── progress.py      状态机 + 数据库持久化
│   ├── aggregator.py    课程级内容聚合（5种类型）
│   ├── concurrency.py   双层并发控制（Semaphore + 令牌桶）
│   ├── quality.py       输出质量校验
│   ├── display.py       Rich 实时进度展示
│   ├── report.py        处理报告生成
│   └── models.py        批处理数据模型
├── db/              🗄️ SQLite持久化 (WAL模式、自动迁移)
└── cli/             💻 CLI入口 (Typer + Rich)
```

---

## 📋 CLI 命令

### `inspect` — 解析课程链接

```bash
bili-note commands inspect <B站链接> --output manifest.yaml
```

解析B站课程合集，提取全部视频信息（标题、分P、时长、章节），生成 YAML manifest。

### `run` — 创建 Vault 结构

```bash
bili-note commands run manifest.yaml --vault <路径> [--dry-run] [--skip-existing]
```

根据 manifest 创建 Obsidian vault 目录结构，生成课程总览、知识图谱等 6 个概览页面框架。

### `transcript` — 获取字幕

```bash
bili-note commands transcript <B站链接> [--output transcript.md]
```

获取单个视频的字幕/ASR 转录文本，输出带时间戳的 Markdown。

### `video` — 单视频笔记生成

```bash
bili-note commands video <B站链接> \
  --subject 408 --course 计算机组成原理 \
  --vault ./my-vault [--dry-run]
```

处理单个视频：字幕 → 清洗 → 分块 → LLM → 10段结构化笔记。

### `batch` ⭐ — 批量处理

```bash
bili-note commands batch manifest.yaml \
  [--concurrency 5] [--resume] [--limit 10] \
  [--retry-failed] [--skip-existing] [--dry-run]
```

| 选项 | 说明 |
|------|------|
| `--concurrency, -c N` | 并发视频数（默认3） |
| `--resume` | 从中断处恢复 |
| `--limit, -n N` | 只处理前 N 个视频 |
| `--retry-failed` | 仅重试失败视频 |
| `--skip-existing` | 跳过已有输出文件 |
| `--dry-run` | 估算token用量，不调用LLM |
| `--verbose, -v` | 详细日志输出 |

---

## 🎯 输出结构

```
my-vault/                          # Obsidian Vault 根目录
├── 00_课程总览.md                  # 基本信息 + 知识脉络 + 学习建议
├── 01_知识图谱.md                  # Mermaid 全课程思维导图
├── 02_高频考点汇总.md              # 按章节的考点表格 (★ 评级)
├── 03_复习路线.md                  # 推荐学习顺序 + 重点章节
├── 04_错题与易混点.md              # 易混概念对比
├── 05_闪卡汇总.md                  # 全课程 Anki 闪卡
├── 章节/
│   ├── 01_第1章/
│   │   ├── 01_1.0_课程导论.md
│   │   └── 02_1.2.1_计算机硬件组成.md
│   └── 02_第2章/
│       └── ...
├── 概念/
│   ├── 冯诺依曼结构.md
│   └── 流水线技术.md
└── 转写/
    └── raw_transcripts/
```

### 单篇笔记结构

```markdown
---
type: video-note
course: 计算机组成原理
tags: [考研, 408, 计算机组成原理]
---

# 1.2.1 计算机硬件的基本组成

## 1. 本节定位          ← 一句话概括
## 2. 知识脉络          ← 知识点大纲
## 3. 核心概念           ← [[双链]] 概念索引
## 4. 高频考点           ← ★★★★★ 星级表格
## 5. 易混点            ← 概念对比辨析
## 6. 思维导图           ← Mermaid mindmap
## 7. 背诵版            ← 300-500字精炼
## 8. 闪卡              ← Q&A 格式
## 9. 时间线            ← 视频时间轴
## 10. 关联笔记         ← [[相关概念链接]]
```

---

## 🧩 核心设计

### 双层并发控制

```
┌─ asyncio.Semaphore(3) ── 最多3个视频并行
│      └─ asyncio.TaskGroup ── 单个视频内分块并行
│           └─ aiolimiter(10/s) ── 全局 API 频率限制
```

### 状态机 + 断点续传

```
PENDING → FETCHING → TRANSCRIBING → CLEANING → CHUNKING
                                                    ↓
COMPLETE ← WRITING ← GENERATING ← SUMMARIZING ←─────┘
   ↑
FAILED ──→ (resume: retry ≤ max_retries? else SKIP)
```

每一步都持久化到 SQLite，Ctrl+C 后 `--resume` 无缝继续。

### 课程级聚合 (Map-Reduce)

```
92篇视频笔记 → 按章节分组 → 章节级LLM总结 → 课程级LLM聚合
                                   ↓
              自动降级：总内容 ≥ 12000字 → 分层聚合
```

---

## ⚙️ 配置

所有设置通过 `.env` 文件或环境变量配置：

```bash
# ── LLM ──
LLM_BASE_URL=https://api.deepseek.com/v1    # API 地址
LLM_API_KEY=sk-your-key-here                 # API 密钥
LLM_MODEL=deepseek-chat                      # 模型名称
LLM_PRICE_PER_1K_TOKENS=0.002                # 每千token价格（用于费用估算）
LLM_TIMEOUT_SECONDS=120                      # 请求超时
LLM_MAX_RETRIES=3                            # 最大重试次数

# ── 批处理 ──
BATCH_CONCURRENCY=3                          # 默认并发数
BATCH_RATE_LIMIT=10.0                        # 每秒最大 API 请求数
BATCH_MAX_RETRIES=3                          # 单个视频最大重试次数

# ── B站 ──
BILIBILI_COOKIE=                             # B站 Cookie（需要登录时）
BILIBILI_REQUEST_INTERVAL_SECONDS=1.5        # 请求间隔

# ── ASR ──
ASR_ENABLED=true                             # 启用语音识别
ASR_PROVIDER=local                           # local / openai / volc
ASR_MODEL=small                              # faster-whisper 模型大小
```

---

## 🧪 测试

```bash
uv run pytest tests/ -v
# 88 passed, 1 skipped (pre-existing .env override)
```

---

## 🗺️ 里程碑

| # | 里程碑 | 状态 |
|---|--------|------|
| M1 | 🏗️ 项目骨架、URL解析、Manifest I/O | ✅ |
| M2 | 📂 Obsidian Vault 输出、7种模板、`run` 命令 | ✅ |
| M3 | 📝 字幕获取、ASR服务、文本处理、SQLite缓存 | ✅ |
| M4 | 🤖 LLM客户端、提示词引擎、单视频笔记生成 | ✅ |
| **M5** | **⚡ 合集批处理、课程聚合、并发优化、质量校验** | ✅ |

### M5 亮点

- 🚀 3-5x 加速：双层并发 (视频级 + 分块级)
- 🔄 断点续传：SQLite 状态机，任意中断可恢复
- 📊 Token 追踪：每次 API 调用计入，报告显示总费用
- 🗺️ 课程聚合：5 种课程级内容自动生成
- 🛡️ 质量校验：标题匹配 + 内容完整性检查 + 科目注入防幻觉
- 🎨 Rich 进度条：多任务实时显示每视频处理阶段

---

## 🙏 致谢

- [yt-dlp](https://github.com/yt-dlp/yt-dlp) — 视频平台下载利器
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) — 离线语音识别
- [Typer](https://typer.tiangolo.com/) + [Rich](https://github.com/Textualize/rich) — 优雅的 CLI 框架
- [Pydantic](https://docs.pydantic.dev/) — 数据验证基石
- [Obsidian](https://obsidian.md/) — 知识管理终极工具

---

<p align="center">
  <sub>Made with Qiansan for 考研人 | 祝上岸 🎉</sub>
</p>
