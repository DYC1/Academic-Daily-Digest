from flask import Flask, request
import sqlite3
import os
import re
import requests
import fitz  # PyMuPDF
import threading
from datetime import datetime
from openai import OpenAI
import xml.etree.ElementTree as ET
from markitdown import MarkItDown

app = Flask(__name__)

# ==========================================
# 1. CORE CONFIGURATION (Must be customized)
# ==========================================
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "your_api_key_here")
SECRET_TOKEN = os.environ.get("SECRET_TOKEN", "your_secret_token")  # Must match the token in generate_daily.py

# Absolute path configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.environ.get("DB_NAME", os.path.join(BASE_DIR, ".data", "rss_papers.db"))
OUTPUT_DIR = os.environ.get("OUTPUT_DIR", os.path.join(BASE_DIR, "docs", "deep_dives"))

client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")

# ==========================================
# 2. Agent 1: Ghost Search (Bypass Paywall)
# ==========================================
def llm_ghost_search(target_title):
    """Level 1 Agent: Retrieve ArXiv metadata and let LLM perform semantic identity verification"""
    clean_title = re.sub(r'[^a-zA-Z0-9\s]', ' ', target_title)
    words = [word for word in clean_title.split() if len(word) > 3]
    if not words: return None
        
    core_words = words[:4]
    query_str = "+AND+".join([f"all:{word}" for word in core_words])
    api_url = f"http://export.arxiv.org/api/query?search_query={query_str}&max_results=3"
    
    candidates = []
    try:
        response = requests.get(api_url, timeout=10)
        if response.status_code == 200:
            root = ET.fromstring(response.text)
            ns = {'arxiv': 'http://www.w3.org/2005/Atom'}
            for entry in root.findall('arxiv:entry', ns):
                a_title = entry.find('arxiv:title', ns).text.replace('\n', ' ').strip()
                a_summary = entry.find('arxiv:summary', ns).text.replace('\n', ' ').strip()
                a_id_url = entry.find('arxiv:id', ns).text
                a_id = a_id_url.split('/abs/')[-1].split('v')[0]
                candidates.append({"id": a_id, "title": a_title, "summary": a_summary})
    except Exception as e:
        print(f"[Ghost Search] ArXiv API Failed: {e}")
        return None

    if not candidates: return None

    prompt = (
        "You are an extremely precise academic librarian. The academic community often modifies paper titles when submitting preprints to formal journals.\n"
        f"The current target paper title is: [{target_title}]\n\n"
        "Here are 3 candidate preprints retrieved from ArXiv:\n"
    )
    for idx, cand in enumerate(candidates):
        prompt += f"--- Candidate {idx+1} ---\nID: {cand['id']}\nTitle: {cand['title']}\nAbstract: {cand['summary'][:800]}...\n\n"
        
    prompt += (
        "Please judge based on semantics, research direction, and physical concepts: which candidate is the early preprint version of the target paper?\n"
        "If you find an exact match, please reply ONLY with its ID (e.g., 2305.12345).\n"
        "If these 3 are clearly different papers in core algorithms and physical objects, please reply with uppercase: NONE."
    )

    try:
        print("[Agent 1] Analyzing semantic equivalence of candidates...")
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1
        )
        decision = response.choices[0].message.content.strip()
        
        match = re.search(r'(\d{4}\.\d{4,5})', decision)
        if match:
            final_id = match.group(1)
            print(f"[Agent 1] SUCCESS! LLM securely identified preprint ID: {final_id}")
            return final_id
        return None
    except Exception as e:
        print(f"[Agent 1] LLM Evaluation Failed: {e}")
        return None

# ==========================================
# 3. PDF Parsing and Downloading Engine
# ==========================================
def extract_pdf_text_with_agent(url, title):
    """Pipeline: Direct Link -> Agent 1 Evaluation -> Precision Download"""
    arxiv_id = None
    match = re.search(r'arxiv\.org/abs/(\d+\.\d+)', url)
    
    if match:
        arxiv_id = match.group(1)
        print(f"[PDF Engine] Direct ArXiv link detected: {arxiv_id}")
    else:
        print(f"[PDF Engine] Paywall detected. Waking up Agent 1 to hunt preprint...")
        arxiv_id = llm_ghost_search(title)
        
    if not arxiv_id: return None
        
    pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    try:
        response = requests.get(pdf_url, timeout=30)
        if response.status_code == 200:
            pdf_path = f"/tmp/sciml_{arxiv_id}.pdf"
            with open(pdf_path, 'wb') as f: f.write(response.content)
                
            print(f"[PDF Engine] Converting {arxiv_id} to Markdown via MarkItDown...")
            md = MarkItDown()
            result = md.convert(pdf_path)
            text = result.text_content
            os.remove(pdf_path)
            # Truncate first 60k chars to prevent OOM
            return text[:60000]
    except Exception as e:
        print(f"[PDF Engine] Failed to download/process targeted PDF: {e}")
    return None

# ==========================================
# 4. Agent 2: Full Text Deep Reasoning
# ==========================================
def generate_deep_dive(title, url):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    full_text = extract_pdf_text_with_agent(url, title)
    
    if full_text:
        source_context = f"Here is the [Full PDF Extracted Text] of the paper (paywall bypassed, preprint located, about tens of thousands of words), please carefully read its derivation process:\n\n{full_text}"
        mode_label = "PDF Full Text Analysis Mode"
    else:
        source_context = f"This is a top-tier paper not on ArXiv and no preprint was found. Please conduct reverse engineering derivation based ONLY on the title [{title}] and your frontier knowledge of this subject."
        mode_label = "Blind Derivation Mode (Paywall Blocked)"

    prompt = (
        "You are a top computational mathematician and SciML algorithm architect.\n"
        "The user requests a [Extreme Mathematical Derivation and Disassembly] of the paper.\n"
        "Please use LaTeX formulas directly to delve into its underlying mathematical logic, rejecting any empty prose.\n\n"
        "### Required Output Structure:\n"
        "1. **Core Formula Reconstruction**: Extract and restore the key PDEs, boundary conditions, or weak solution variational forms defined by the authors from the text.\n"
        "2. **Discretization and Algorithmic Details**: If it is traditional computational math, write out its full discrete scheme or finite element trial space; if it is SciML, write out its exact Loss Function combination or special network architecture design.\n"
        "3. **Theoretical Boundaries and Pain Point Analysis**: What convergence or high-frequency capture problem does the author claim to solve? Do you think there are loopholes in their derivation or limits in engineering implementation?\n"
        "4. **Replication Guide**: If I were to use Python/JAX combined with FEM/PINNs to reproduce this paper, what would be the most difficult part of the code to write?\n"
    )
    
    try:
        print(f"[AI Engine] Triggering DeepSeek-Reasoner ({mode_label})...")
        response = client.chat.completions.create(
            model="deepseek-reasoner",
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": f"Paper Title: {title}\nOriginal Link: {url}\n\n{source_context}"}
            ]
        )
        content = response.choices[0].message.content.strip()
        
        safe_title = re.sub(r'[^\w\u4e00-\u9fa5-]', '_', title)[:50]
        filename = os.path.join(OUTPUT_DIR, f"{safe_title}.md")
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write("---\n")
            f.write(f"title: 🔍 {safe_title}\n")
            f.write(f"tags:\n  - DeepDive\n")
            f.write("---\n\n")
            f.write(f"# 🔍 Deep Mathematical Derivation: {title}\n\n")
            f.write(f"> **Original Link**: [{url}]({url})\n")
            f.write(f"> **Engine Status**: `{mode_label}` (Powered by DeepSeek-Reasoner)\n\n")
            f.write("---\n\n")
            f.write(content)
            
        print(f"[Success] Deep Dive generated at {filename}")
    except Exception as e:
        print(f"Error generating deep dive: {e}")

# ==========================================
# 5. Flask Routes and Security
# ==========================================
@app.route('/dive')
def dive():
    # Security Check: Block crawlers and malicious requests
    token = request.args.get('token')
    if token != SECRET_TOKEN:
        return "Access Denied: 🛡️ Security Token Invalid.", 403
        
    url = request.args.get('url')
    if not url:
        return "Error: No URL provided.", 400
        
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT title FROM seen_papers WHERE link = ?", (url,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return "Error: Paper not found in local database.", 404
        
    title = row[0]
    
    # Start background thread for downloading and derivation
    threading.Thread(target=generate_deep_dive, args=(title, url)).start()
    
    return f"""
    <html>
    <head><meta charset="utf-8"><title>Executing Deep Dive...</title></head>
    <body style="background:#0f172a; color:#10b981; font-family:monospace; text-align:center; padding-top:15%;">
        <h1 style="color:#fff;">🚀 Full Compute Power: Force Parsing PDF...</h1>
        <div style="background:#1e293b; padding:20px; border-radius:10px; display:inline-block; text-align:left; max-width:800px;">
            <p>> <b>Target</b>: {title}</p>
            <p>> <b>Action</b>: Bypass Paywall & Hunt PDF...</p>
            <p>> <b>Action</b>: Extract Mathematical Formulations...</p>
            <p>> <b>Action</b>: Injecting into DeepSeek-Reasoner...</p>
        </div>
        <p style="color:#94a3b8; margin-top:30px;">The Editor-in-Chief is reading the full text and writing LaTeX derivations. Please return to the main site in <b>1 - 2 minutes</b> and refresh the <code>deep_dives</code> directory!</p>
        <script>setTimeout(function(){{ window.history.back(); }}, 6000);</script>
    </body>
    </html>
    """

if __name__ == '__main__':
    # Bind 0.0.0.0 to allow NPM reverse proxy access
    app.run(host='0.0.0.0', port=5079)