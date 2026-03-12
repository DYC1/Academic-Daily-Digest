# ScholarLens AI - Academic Daily Digest

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.8%2B-blue)
![MkDocs](https://img.shields.io/badge/MkDocs-Material-526CFE)

**ScholarLens AI** 是一个高度可定制的、基于大语言模型（DeepSeek AI）的自动化学术情报系统。

在信息爆炸的时代，科研人员每天面临海量新论文的轰炸。ScholarLens AI 旨在解决这一痛点，它不仅仅是一个爬虫，更是一个**拥有批判性思维的 AI 审稿团队**。它能够根据你设定的研究领域，自动追踪最新文献，进行深度审稿、去伪存真，并生成高质量的中文日报。

起初专注于 **科学机器学习 (SciML)** 和 **传统数值分析**，现已升级为**全领域通用版本**，你可以用它来监控计算机科学、物理学、生物学等任何你关心的前沿方向。

---

## ✨ 核心亮点

### 1. 🧠 多重人格 AI 审稿
不同于简单的摘要翻译，ScholarLens AI 允许你为每个监控领域设定独特的 **"AI 审稿人人设"**：
*   **对于 SciML 领域**：它是一位挑剔的审稿人，专门剥离“AI for Science”论文的华丽包装，直击其数学本质，拒绝简单的网络架构拼接。
*   **对于 传统计算 领域**：它是一位严谨的数值分析专家，关注离散格式的稳定性证明、收敛阶分析和误差估计。
*   **自定义领域**：你可以让它扮演“量子物理学家”、“LLM 架构师”或任何角色。

### 2. 🛡️ 全自动情报追踪与过滤
*   支持 **RSS/Atom** 订阅源（期刊、ArXiv、博客等）。
*   双重过滤机制：
    *   **关键词匹配**：基于设定的关键词库进行初筛。
    *   **白名单直通**：来自核心顶级期刊（如 SIAM Review）的论文可跳过关键词检查直接收录。
    *   **去重机制**：内置 SQLite 数据库，防止同一篇论文在不同平台发布时重复推送。

### 3. 📊 宏观趋势导读
每天生成日报时，系统会调用推理模型（DeepSeek-Reasoner/R1），综合当日所有录用论文，生成一份**全局风向导读**。它能敏锐地捕捉到：“*今天有多篇论文同时关注了 Transformer 在偏微分方程中的应用*” 这样的宏观趋势。

### 4. 📚 沉浸式阅读体验
*   基于 **MkDocs Material** 构建的静态网站，界面现代、简洁。
*   完美支持 **LaTeX 数学公式** 渲染。
*   支持 **标签系统**、**全文搜索** 和 **历史归档**。

### 5. 🚀 深度推导服务 (Beta)
日报中集成了“深度推导”按钮。点击后，后台服务（Flask）会实时调用大模型，对该论文进行更深层次的数学推导或代码解析（需配置）。

---

## 🛠️ 工作流原理

```mermaid
graph LR
    A[各大期刊 RSS 源] --> B(ScholarLens 爬虫)
    B --> C{去重与关键词过滤}
    C -- 命中领域 A --> D[AI 审稿人 A]
    C -- 命中领域 B --> E[AI 审稿人 B]
    D --> F[生成单篇深度评论]
    E --> F
    F --> G[AI 主编:合成全局导读]
    G --> H[生成 Markdown 日报]
    H --> I[MkDocs 构建静态网站]
```

---

## 🚀 快速开始

### 1. 环境准备

确保系统已安装 Python 3.8+。推荐使用 Conda：

```bash
conda create -n scholarlens python=3.10
conda activate scholarlens
pip install -r requirements.txt
```

### 2. 配置环境变量

复制示例配置并填入你的 API Key：

```bash
cp .env.example .env
```
编辑 `.env` 文件：
```ini
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxx  # 必填
SECRET_TOKEN=my_secret_token_123      # 用于保护深度推导接口
# BASE_DATA_DIR=./.data               # 可选：自定义数据存储路径
```

### 3. 初始化与运行

首次运行脚本，系统会自动创建默认的配置目录 `.data/domains/`：

```bash
python generate_daily.py
```

### 4. 启动预览

构建并启动本地服务器查看日报：

```bash
mkdocs serve
```
访问 `http://127.0.0.1:8000` 即可看到生成的学术日报。

---

## ⚙️ 高级配置指南

### 1. 自定义监控领域 (核心)

ScholarLens AI 的强大之处在于其可扩展性。所有配置均位于 `.data/domains/` 目录下。

要添加一个新领域（例如 **"GenAI"**）：

1.  在 `.data/domains/` 下创建一个新文件夹 `GenAI`。
2.  在该文件夹内创建以下文本文件：

| 文件名 | 用途 | 示例内容 |
| :--- | :--- | :--- |
| `keywords.txt` | 关键词匹配列表 | `diffusion model`<br>`transformer`<br>`rag` |
| `source_whitelist.txt` | (可选) 来源白名单 | `NeurIPS`<br>`ICLR` |
| `prompt_review.txt` | **单篇审稿提示词** | "你是一位生成式AI专家，请分析这篇论文的各种创新..." |
| `prompt_briefing.txt` | **每日导读提示词** | "作为主编，请总结今天这些AI论文的宏观趋势..." |

*(提示：直接复制默认生成的 `SciML` 文件夹并修改内容是最快的方法)*

### 2. 管理订阅源

编辑 `.data/feeds.txt` 文件来添加或删除 RSS 源。格式为 `来源名称,RSS链接`：

```text
ArXiv_CS_AI, http://export.arxiv.org/rss/cs.AI
OpenAI_Blog, https://openai.com/blog/rss.xml
Nature_Machine_Intelligence, https://www.nature.com/natmachintell.rss
```

### 3. 自动化部署 (Cron 示例)

你可以设置 Crontab 每天早上 8 点自动抓取并更新：

```bash
# 编辑 crontab
crontab -e

# 添加如下行 (假设路径为 /path/to/project)
0 8 * * * cd /path/to/project && ./run_pipeline.sh >> pipeline.log 2>&1
```

---

## 📂 项目结构概览

```
.
├── .data/                     # [数据中心] (gitignore)
│   ├── domains/               # 领域配置文件夹 (SciML, Traditional...)
│   │   └── [DomainName]/      # 具体领域配置
│   │       ├── keywords.txt
│   │       └── prompt_*.txt
│   ├── feeds.txt              # RSS 订阅列表
│   └── rss_papers.db          # 历史论文数据库 (SQLite)
├── docs/                      # [文档源]
│   ├── daily/                 # 自动生成的日报 Markdown
│   ├── index.md               # 首页
│   └── ...
├── site/                      # [静态站] MkDocs 构建产物
├── generate_daily.py          # 核心主程序
├── server_dive.py             # 深度推导后端服务 (Flask)
├── mkdocs.yml                 # 网站配置文件
└── requirements.txt           # Python 依赖
```

---

## ❓ 常见问题 (FAQ)

**Q: 为什么生成的日报是空的？**
A: 可能是当天没有命中的论文。
1. 检查 `.data/feeds.txt` 中的 RSS 链接是否有效。
2. 检查 `.data/domains/*/keywords.txt` 中的关键词是否过于冷门。
3. 检查控制台输出，是否有 `DeepSeek API Error`。

**Q: 如何修改网站标题？**
A: 编辑 `mkdocs.yml` 文件中的 `site_name` 和 `site_author` 字段。

**Q: 深度推导按钮报错 404 或 500？**
A:
1. 确保你已运行 `python server_dive.py` 启动了后端服务。
2. 确保 `.env` 中的 `SECRET_TOKEN` 与代码中生成链接时使用的 Token 一致。

---

## ⚠️ 隐私与安全

*   **API Key 安全**：你的 `DEEPSEEK_API_KEY` 存储在 `.env` 文件中。**绝对不要**将此文件提交到 GitHub 或其他公共仓库。
*   **Token 保护**：`server_dive.py` 提供的接口具有消耗 Token 的能力，请务必设置复杂的 `SECRET_TOKEN` 防止被滥用。

## 🤝 贡献与协议

本项目采用 **MIT License** 开源。欢迎提交 PR 贡献新的领域提示词模板或功能改进！
