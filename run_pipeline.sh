#!/bin/bash

# ==========================================
# SciML Daily Fetcher Script
# ==========================================

# Navigate to the script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
cd "$SCRIPT_DIR" || exit 1

# Export the DeepSeek API Key (Replace with your actual key or load from .env)
# export DEEPSEEK_API_KEY="your_key_here"

# Execute the python script
python generate_daily.py

# Optional: Log the completion time
echo "Pipeline execution finished at $(date)" >> pipeline.log