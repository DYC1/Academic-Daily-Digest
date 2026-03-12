# ScholarLens AI - Academic Daily Digest

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.8%2B-blue)
![MkDocs](https://img.shields.io/badge/MkDocs-Material-526CFE)

**ScholarLens AI** is a highly customizable automated academic intelligence system powered by Large Language Models (DeepSeek AI).

In an era of information explosion, researchers face a daily barrage of new papers. ScholarLens AI aims to solve this pain point. It is not just a crawler, but an **AI editorial team with critical thinking capabilities**. It automatically tracks the latest literature based on your defined research areas, conducting in-depth reviews to separate the signal from the noise, and generates high-quality daily digests.

Originally focused on **Scientific Machine Learning (SciML)** and **Traditional Numerical Analysis**, it has been upgraded to a **universal version**. You can use it to monitor any frontier direction you care about, such as Computer Science, Physics, Biology, etc.

---

## ✨ Key Features

### 1. 🧠 Multi-Persona AI Review
Unlike simple abstract translation, ScholarLens AI allows you to set unique **"AI Reviewer Personas"** for each monitored domain:
*   **For SciML**: It acts as a critical reviewer, specifically peeling away the "AI for Science" packaging to hit the mathematical essence, rejecting simple patchwork of network architectures.
*   **For Traditional Computing**: It acts as a rigorous numerical analysis expert, focusing on stability proofs of discrete schemes, convergence order analysis, and error constraints.
*   **Custom Domains**: You can make it play the role of a "Quantum Physicist", "LLM Architect", or any other persona.

### 2. 🛡️ Automated Tracking & Filtering
*   Supports **RSS/Atom** feeds (Journals, ArXiv, Blogs, etc.).
*   Dual filtering mechanism:
    *   **Keyword Matching**: Screening based on a defined keyword library.
    *   **Whitelist Bypass**: Papers from core top journals (e.g., SIAM Review) can skip keyword checks and be included directly.
    *   **Deduplication**: Built-in SQLite database prevents duplicate pushes of the same paper across different platforms.

### 3. 📊 Macro Trend Briefing
When generating the daily report, the system calls a reasoning model (DeepSeek-Reasoner/R1) to synthesize all accepted papers of the day and generate a **global trend briefing**. It can keenly capture macro trends like: *"Several papers today focused on the application of Transformers in partial differential equations."*

### 4. 📚 Immersive Reading Experience
*   Static website built on **MkDocs Material**, with a modern and clean interface.
*   Perfect support for **LaTeX math formula** rendering.
*   Supports **tagging system**, **full-text search**, and **historical archiving**.

### 5. 🚀 Deep Dive Service (Beta)
Thinking "Deep Dive" buttons are integrated into the daily report. Upon clicking, the backend service (Flask) will call the LLM in real-time to perform deeper mathematical derivation or code analysis on the paper (configuration required).

---

## 🛠️ Workflow Principle

```mermaid
graph LR
    A[Journal RSS Feeds] --> B(ScholarLens Crawler)
    B --> C{Deduplication & Filtering}
    C -- Hit Domain A --> D[AI Reviewer A]
    C -- Hit Domain B --> E[AI Reviewer B]
    D --> F[Generate Single Review]
    E --> F
    F --> G[AI Editor: Synthesize Global Briefing]
    G --> H[Generate Markdown Digest]
    H --> I[MkDocs Build Static Site]
```

---

## 🚀 Quick Start

### 1. Environment Preparation

Ensure Python 3.8+ is installed. Conda is recommended:

```bash
conda create -n scholarlens python=3.10
conda activate scholarlens
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Copy the example configuration and fill in your API Key:

```bash
cp .env.example .env
```
Edit the `.env` file:
```ini
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxx  # Required
SECRET_TOKEN=my_secret_token_123      # To protect the Deep Dive interface
# BASE_DATA_DIR=./.data               # Optional: Custom data storage path
```

### 3. Initialize & Run

Run the script for the first time, and the system will automatically create the default configuration directory `.data/domains/`:

```bash
python generate_daily.py
```

### 4. Start Preview

Build and start the local server to view the daily digest:

```bash
mkdocs serve
```
Visit `http://127.0.0.1:8000` to see the generated academic daily digest.

---

## ⚙️ Advanced Configuration Guide

### 1. Custom Monitoring Domains (Core)

The power of ScholarLens AI lies in its extensibility. All configurations are located in the `.data/domains/` directory.

To add a new domain (e.g., **"GenAI"**):

1.  Create a new folder `GenAI` under `.data/domains/`.
2.  Create the following text files inside that folder:

| Filename | Purpose | Example Content |
| :--- | :--- | :--- |
| `keywords.txt` | Keyword matching list | `diffusion model`<br>`transformer`<br>`rag` |
| `source_whitelist.txt` | (Optional) Source whitelist | `NeurIPS`<br>`ICLR` |
| `prompt_review.txt` | **Single Paper Review Prompt** | "You are a Generative AI expert, please analyze the innovations..." |
| `prompt_briefing.txt` | **Daily Briefing Prompt** | "As an editor, please summarize the macro trends of today's AI papers..." |

*(Tip: Copying the default generated `SciML` folder and modifying the content is the fastest way)*

### 2. Manage Feeds

Edit the `.data/feeds.txt` file to add or remove RSS feeds. Format: `Source Name,RSS Link`:

```text
ArXiv_CS_AI, http://export.arxiv.org/rss/cs.AI
OpenAI_Blog, https://openai.com/blog/rss.xml
Nature_Machine_Intelligence, https://www.nature.com/natmachintell.rss
```

### 3. Automated Deployment (Cron Example)

You can set up a Crontab to fetch and update automatically at 8 AM daily:

```bash
# Edit crontab
crontab -e

# Add the following line (assuming path is /path/to/project)
0 8 * * * cd /path/to/project && ./run_pipeline.sh >> pipeline.log 2>&1
```

---

## 📂 Project Structure Overview

```
.
├── .data/                     # [Data Center] (gitignore)
│   ├── domains/               # Domain config folders (SciML, Traditional...)
│   │   └── [DomainName]/      # Specific domain config
│   │       ├── keywords.txt
│   │       └── prompt_*.txt
│   ├── feeds.txt              # RSS subscription list
│   └── rss_papers.db          # Historical paper database (SQLite)
├── docs/                      # [Docs Source]
│   ├── daily/                 # Automatically generated Daily Markdown
│   ├── index.md               # Homepage
│   └── ...
├── site/                      # [Static Site] MkDocs build artifacts
├── generate_daily.py          # Core main program
├── server_dive.py             # Deep Dive backend service (Flask)
├── mkdocs.yml                 # Website configuration file
└── requirements.txt           # Python dependencies
```

---

## ❓ FAQ

**Q: Why is the generated daily digest empty?**
A: It might be because no papers were matched today.
1. Check if the RSS links in `.data/feeds.txt` are valid.
2. Check if the keywords in `.data/domains/*/keywords.txt` are too niche.
3. Check the console output for `DeepSeek API Error`.

**Q: How to modify the website title?**
A: Edit the `site_name` and `site_author` fields in the `mkdocs.yml` file.

**Q: The Deep Dive button returns 404 or 500 error?**
A:
1. Ensure you have started the backend service by running `python server_dive.py`.
2. Ensure the `SECRET_TOKEN` in `.env` matches the Token used when generating the link.

---

## ⚠️ Privacy & Security

*   **API Key Security**: Your `DEEPSEEK_API_KEY` is stored in the `.env` file. **Never** submit this file to GitHub or other public repositories.
*   **Token Protection**: The interface provided by `server_dive.py` consumes Tokens, so be sure to set a complex `SECRET_TOKEN` to prevent abuse.

## 🤝 Contribution & License

This project is open-sourced under the **MIT License**. PRs contributing new domain prompt templates or feature improvements are welcome!
