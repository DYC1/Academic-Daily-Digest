import os
import time
import shutil
import sqlite3
import difflib
import feedparser
import requests
from datetime import datetime, timedelta
from openai import OpenAI

# ==========================================
# 1. CONFIGURATION AND ENVIRONMENT VARIABLES
# ==========================================

DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "your_api_key_here")

# File paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DATA_DIR = os.environ.get("BASE_DATA_DIR", os.path.join(BASE_DIR, ".data"))
DOMAINS_DIR = os.path.join(BASE_DATA_DIR, "domains")
DB_NAME = os.path.join(BASE_DATA_DIR, "rss_papers.db")
FEEDS_FILE = os.path.join(BASE_DATA_DIR, "feeds.txt")

OUTPUT_DIR = os.environ.get("OUTPUT_DIR", os.path.join(BASE_DIR, "docs/daily"))
SECRET_TOKEN = os.environ.get("SECRET_TOKEN", "your_secret_token_here")

# Thresholds and limits
FUZZY_MATCH_THRESHOLD = 0.95
TIME_WINDOW_DAYS = 540 # ~18 months sliding window

# Initialize OpenAI SDK for DeepSeek
client = OpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url="https://api.deepseek.com"
)

# ==========================================
# 2. DEFAULT CONTENT FOR INITIALIZATION
# ==========================================

DEFAULT_SCIML_CONFIG = {
    "keywords": [
        "pinn", "pinns", "moe", "mixture of experts",
        "operator learning", "neural operator", "deepxde", "jax",
        "physics-informed", "data-driven solver"
    ],
    "review_prompt": (
        "You are a senior reviewer in the field of Computational Mathematics and Scientific Machine Learning (SciML), with critical thinking skills."
        "Your research perspective spans both traditional numerical analysis and frontier data-driven algorithms.\n\n"
        "Please generate a Markdown formatted depth summary. Requirements:\n"
        "1. **Reject Mediocrity**: Point out trivial network architecture patching.\n"
        "2. **Mathematical Essence**: Peel away the 'AI for Science' packaging to hit the core mapping space or residual form changes.\n\n"
        "### Output Structure:\n"
        "#### 1. Mathematical and Algorithmic Essence\n> One sentence breakdown: What is the core mathematical logic modification?\n\n"
        "#### 2. Technical Details Examination\n* **Key Innovations**: Basis functions / Space norms / Physical constraints.\n* **Pain Points Solved**: Which SciML difficulty was overcome?\n\n"
        "#### 3. Reviewer's Verdict\n* **Recommendation Level**: 🔴 Ignore / 🟡 Skim / 🟢 Read Carefully\n* **Critical Comments**: Substantial evaluation without mercy."
    ),
    "briefing_prompt": (
        "You are an academic editor in the field of SciML. Below is a collection of core AI papers solving PDEs captured today."
        "Please write a [Daily SciML Global Briefing] in concise English within 300 words."
        "Requirements: Deeply reflect on the potential connections between these papers, summarizing macro trends in network architecture evolution, physical constraint mechanisms, etc."
    ),
    "whitelist": []
}

DEFAULT_TRAD_CONFIG = {
    "keywords": [
        "finite element", "fem", "spectral method", "galerkin",
        "runge-kutta", "error estimate", "multigrid", "preconditioner",
        "domain decomposition", "adaptive mesh", "navier-stokes",
        "convergence analysis", "numerical stability"
    ],
    "review_prompt": (
        "You are a senior reviewer for top journals in traditional computational mathematics and numerical analysis, valuing theoretical rigor highly."
        "You are proficient in finite element methods, spectral methods, domain decomposition, and error analysis and stability proofs for PDEs.\n\n"
        "Please generate a Markdown formatted depth summary. Requirements:\n"
        "1. **Focus on Hardcore**: Pay attention to new discrete schemes, improved convergence orders, or theoretical proofs.\n"
        "2. **Reject Empty Talk**: Strictly point out if there is a lack of rigorous error bound proofs or only simple numerical examples.\n\n"
        "### Output Structure:\n"
        "#### 1. Discrete Scheme and Numerical Essence\n> One sentence breakdown: What is the core numerical scheme improvement or theoretical derivation point?\n\n"
        "#### 2. Theory and Analysis Examination\n* **Key Theoretical Breakthroughs**: Such as a priori / a posteriori error estimates, stability conditions, etc.\n* **Applicable PDEs**: Which specific class of PDEs is this for?\n\n"
        "#### 3. Reviewer's Verdict\n* **Recommendation Level**: 🔴 Ignore / 🟡 Skim / 🟢 Read Carefully\n* **Professional Comments**: Evaluate the innovation of the numerical scheme and the solidity of the theoretical derivation."
    ),
    "briefing_prompt": (
        "You are an academic editor in the field of traditional numerical analysis. Below is a collection of core papers in traditional computational mathematics captured today."
        "Please write a [Daily Traditional Scientific Computing Global Briefing] in concise English within 300 words."
        "Requirements: Deeply reflect on the underlying evolutionary trends presented by these papers in solving discrete scheme stability and convergence analysis."
    ),
    "whitelist": [
        "SINUM", "SISC", "Math_Comp", "Numerische_Mathematik", "SIMA", "IP"
    ]
}

# ==========================================
# 3. DOMAIN MANAGEMENT
# ==========================================

class Domain:
    def __init__(self, name, path):
        self.name = name
        self.path = path
        self.keywords = []
        self.source_whitelist = set()
        self.prompt_review = ""
        self.prompt_briefing = ""
        self.papers = []

    def load(self):
        # Load Keywords
        kw_file = os.path.join(self.path, "keywords.txt")
        if os.path.exists(kw_file):
            with open(kw_file, 'r', encoding='utf-8') as f:
                self.keywords = [line.strip().lower() for line in f if line.strip() and not line.startswith("#")]
        
        # Load Whitelist
        wl_file = os.path.join(self.path, "source_whitelist.txt")
        if os.path.exists(wl_file):
            with open(wl_file, 'r', encoding='utf-8') as f:
                self.source_whitelist = {line.strip() for line in f if line.strip() and not line.startswith("#")}

        # Load Prompts
        rev_file = os.path.join(self.path, "prompt_review.txt")
        if os.path.exists(rev_file):
            with open(rev_file, 'r', encoding='utf-8') as f:
                self.prompt_review = f.read().strip()
                
        brief_file = os.path.join(self.path, "prompt_briefing.txt")
        if os.path.exists(brief_file):
            with open(brief_file, 'r', encoding='utf-8') as f:
                self.prompt_briefing = f.read().strip()

    def matches(self, text, source_name, cursor=None):
        # Check whitelist first
        if source_name in self.source_whitelist:
            return True, ["source_whitelist"]
            
        # Check keywords
        text_lower = text.lower()
        matched = []
        for kw in self.keywords:
            if kw in text_lower:
                matched.append(kw)
        
        return (len(matched) > 0), matched

def initialize_domains():
    """Create default domains if directory is empty"""
    os.makedirs(DOMAINS_DIR, exist_ok=True)
    
    # Check if we should initialize defaults
    if not os.listdir(DOMAINS_DIR):
        print("Initializing default domains (SciML, Traditional)...")
        create_domain("SciML", DEFAULT_SCIML_CONFIG)
        create_domain("Traditional", DEFAULT_TRAD_CONFIG)

def create_domain(name, config):
    domain_path = os.path.join(DOMAINS_DIR, name)
    os.makedirs(domain_path, exist_ok=True)
    
    with open(os.path.join(domain_path, "keywords.txt"), 'w', encoding='utf-8') as f:
        f.write("\n".join(config["keywords"]))
        
    with open(os.path.join(domain_path, "source_whitelist.txt"), 'w', encoding='utf-8') as f:
        f.write("\n".join(config["whitelist"]))
        
    with open(os.path.join(domain_path, "prompt_review.txt"), 'w', encoding='utf-8') as f:
        f.write(config["review_prompt"])
        
    with open(os.path.join(domain_path, "prompt_briefing.txt"), 'w', encoding='utf-8') as f:
        f.write(config["briefing_prompt"])

def load_all_domains():
    initialize_domains()
    domains = []
    items = sorted(os.listdir(DOMAINS_DIR)) # Sort for consistent order
    for item in items:
        path = os.path.join(DOMAINS_DIR, item)
        if os.path.isdir(path):
            d = Domain(item, path)
            d.load()
            domains.append(d)
            print(f"Loaded Domain: {d.name} ({len(d.keywords)} keywords, {len(d.source_whitelist)} sources)")
    return domains

# ==========================================
# 4. UTILS AND DB
# ==========================================

def load_feeds():
    if not os.path.exists(FEEDS_FILE):
        defaults = [
            "SINUM,https://epubs.siam.org/action/showFeed?jc=sjnaam&type=etoc&feed=rss",
            "SISC,https://epubs.siam.org/action/showFeed?jc=sjoce3&type=etoc&feed=rss",
            "CMAME,https://rss.sciencedirect.com/publication/science/00457825",
            "ArXiv_math_NA,https://rss.arxiv.org/rss/math.NA"
        ]
        os.makedirs(os.path.dirname(FEEDS_FILE), exist_ok=True)
        with open(FEEDS_FILE, 'w', encoding='utf-8') as f:
            f.write("\n".join(defaults))
            
    feeds = {}
    with open(FEEDS_FILE, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                parts = line.split(',', 1)
                if len(parts) == 2:
                    feeds[parts[0].strip()] = parts[1].strip()
    return feeds

def init_db():
    os.makedirs(os.path.dirname(DB_NAME), exist_ok=True)
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS seen_papers (
            link TEXT PRIMARY KEY,
            title TEXT,
            added_date TEXT
        )
    ''')
    conn.commit()
    return conn, cursor

def is_seen(cursor, link, title):
    cursor.execute("SELECT 1 FROM seen_papers WHERE link = ?", (link,))
    if cursor.fetchone() is not None:
        return True
        
    cutoff_date = (datetime.now() - timedelta(days=TIME_WINDOW_DAYS)).strftime('%Y-%m-%d')
    cursor.execute("SELECT title FROM seen_papers WHERE added_date >= ?", (cutoff_date,))
    existing_titles = cursor.fetchall()
    
    new_title_lower = title.lower()
    for (old_title,) in existing_titles:
        if not old_title:
            continue
        ratio = difflib.SequenceMatcher(None, new_title_lower, old_title.lower()).ratio()
        if ratio >= FUZZY_MATCH_THRESHOLD:
            return True
            
    return False

def mark_as_seen(conn, cursor, link, title):
    today_str = datetime.now().strftime('%Y-%m-%d')
    cursor.execute(
        "INSERT OR REPLACE INTO seen_papers (link, title, added_date) VALUES (?, ?, ?)", 
        (link, title, today_str)
    )
    conn.commit()

def get_ai_response(system_prompt, user_content, model_name="deepseek-chat", temp=0.3):
    try:
        api_args = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ]
        }
        if model_name != "deepseek-reasoner":
            api_args["temperature"] = temp
            
        response = client.chat.completions.create(**api_args)
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"DeepSeek API Error: {str(e)}"

# ==========================================
# 5. MARKDOWN GENERATOR
# ==========================================

def write_to_markdown(papers, briefing, category_name):
    # Sanitize category name for filename
    safe_category = "".join([c for c in category_name if c.isalnum() or c in (' ', '-', '_')]).strip().replace(' ', '_')
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    today_str = datetime.now().strftime('%Y-%m-%d')
    
    base_filename = f"{today_str}-{safe_category}"
    filename = os.path.join(OUTPUT_DIR, f"{base_filename}.md")
    
    counter = 1
    page_title = f"{today_str} {category_name} Daily Digest"
    
    while os.path.exists(filename):
        filename = os.path.join(OUTPUT_DIR, f"{base_filename}_supp_{counter}.md")
        page_title = f"{today_str} {category_name} Daily Digest (Supp {counter})"
        counter += 1
    
    all_daily_keywords = set()
    for paper in papers:
        for kw in paper['keywords']:
            if kw != "source_whitelist":
                all_daily_keywords.add(kw)
    
    all_daily_keywords.add(category_name)
            
    with open(filename, 'w', encoding='utf-8') as f:
        f.write("---\n")
        f.write(f"title: {page_title}\n")
        f.write(f"date: {today_str}\n")
        
        if all_daily_keywords:
            f.write("tags:\n")
            for kw in sorted(list(all_daily_keywords)):
                f.write(f"  - {kw}\n")
                
        f.write("hide:\n  - toc\n")
        f.write("---\n\n")
        
        f.write(f"# 📅 {page_title}\n\n")
        f.write("!!! abstract \"Trend Briefing\"\n")
        indented_briefing = "\n".join([f"    {line}" for line in briefing.split('\n')])
        f.write(f"{indented_briefing}\n\n")
        
        f.write("## 📝 Core Paper Review\n\n")
        for idx, paper in enumerate(papers, 1):
            f.write(f"### {idx}. {paper['title']}\n\n")
            
            if paper['keywords'] and "source_whitelist" not in paper['keywords']:
                kws_formatted = ", ".join([f"`{kw}`" for kw in paper['keywords']])
            else:
                kws_formatted = "`Whitelisted Source`"
                
            f.write(f"**📡 Source**: `{paper['source']}` | **🔑 Keywords**: {kws_formatted}\n\n")
            f.write(f"**🔗 [Original Link]({paper['link']})**\n\n")
            f.write(f"{paper['review']}\n\n")
            
            import urllib.parse
            safe_url = urllib.parse.quote(paper['link'])
            webhook_url = f"/dive?url={safe_url}&token={SECRET_TOKEN}" 
            
            f.write(f"[🔗 Read Full]({paper['link']}){{ .md-button }}  ")
            f.write(f"[🚀 Deep Dive]({webhook_url}){{ .md-button .md-button--primary }}\n\n")
            f.write("---\n\n")
            
    print(f"\n[Success] Generated {category_name} report at: {filename}")

def archive_past_reports():
    print(f"\n>> Checking for past reports to archive...")
    if not os.path.exists(OUTPUT_DIR):
        return

    today = datetime.now().date()
    files_moved = 0
    
    for filename in os.listdir(OUTPUT_DIR):
        file_path = os.path.join(OUTPUT_DIR, filename)
        if not os.path.isfile(file_path):
            continue
        try:
            date_part = filename[:10]
            file_date = datetime.strptime(date_part, "%Y-%m-%d").date()
        except ValueError:
            continue
            
        if file_date < today:
            month_str = file_date.strftime("%Y-%m")
            week_num = (file_date.day - 1) // 7 + 1
            week_str = f"Week{week_num}"
            
            target_dir = os.path.join(OUTPUT_DIR, month_str, week_str)
            os.makedirs(target_dir, exist_ok=True)
            try:
                shutil.move(file_path, os.path.join(target_dir, filename))
                print(f"Archived: {filename} -> {month_str}/{week_str}/")
                files_moved += 1
            except Exception as e:
                print(f"Error archiving {filename}: {e}")
            
    if files_moved == 0:
        print("No past reports found to archive.")

# ==========================================
# 6. MAIN WORKFLOW
# ==========================================

def main():
    print(f"=== Starting Multi-Domain Intelligence Pipeline ({datetime.now().strftime('%Y-%m-%d')}) ===")
    
    conn, cursor = init_db()
    domains = load_all_domains()
    feeds = load_feeds()
    
    if not domains:
        print("No domains configured. Please check .data/domains/")
        return

    for source_name, url in feeds.items():
        print(f"\n>> Scanning {source_name}...")
        try:
            feed = feedparser.parse(url)
        except Exception as e:
            print(f"Failed to fetch {source_name}: {e}")
            continue
            
        for entry in feed.entries[:15]:
            link = entry.get('link', '').split('?')[0] 
            title = entry.get('title', '')
            
            # Check global seen status to avoid duplicate API calls
            if not link or not title or is_seen(cursor, link, title):
                continue
                
            abstract = entry.get('summary', '') or entry.get('description', '')
            content_to_check = title + " " + abstract
            
            # Check matches across all domains
            matched_domains = []
            
            for domain in domains:
                is_match, matched_kws = domain.matches(content_to_check, source_name)
                if is_match:
                    matched_domains.append((domain, matched_kws))
            
            # If matched by at least one domain
            if matched_domains:
                print(f"[HIT] [{source_name}] {title[:60]}...")
                mark_as_seen(conn, cursor, link, title)
                
                # Use a shared review if appropriate, or domain specific?
                # For now, let's generate one review per domain to allow tailored perspectives.
                
                for domain, keywords in matched_domains:
                    print(f"  -> Adding to domain: {domain.name}")
                    
                    # Generate review with domain-specific persona
                    review = get_ai_response(
                        domain.prompt_review, 
                        f"Title: {title}\nAbstract: {abstract}", 
                        model_name="deepseek-chat"
                    )
                    
                    domain.papers.append({
                        "title": title, 
                        "link": link, 
                        "abstract": abstract,
                        "review": review, 
                        "source": source_name, 
                        "keywords": keywords
                    })
                    
                # Sleep slightly to avoid rate limit
                time.sleep(2) 

    print("\n" + "="*50)
    
    # Generate Reports for each domain
    for domain in domains:
        if domain.papers:
            print(f"🌍 GENERATING {domain.name.upper()} BRIEFING (Powered by deepseek-reasoner)...")
            payload = "".join([f"Paper {idx}:\nTitle: {p['title']}\nAbstract: {p['abstract']}\n\n" for idx, p in enumerate(domain.papers, 1)])
            
            briefing = get_ai_response(
                domain.prompt_briefing, 
                payload, 
                model_name="deepseek-reasoner"
            )
            
            write_to_markdown(domain.papers, briefing, domain.name)
        else:
            print(f"No papers captured for domain: {domain.name}")

    conn.close()
    archive_past_reports()
    print("\nPipeline execution completed successfully.")

if __name__ == "__main__":
    main()
