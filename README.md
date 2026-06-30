# 🚀 Redrob AI Track 1: Intelligent Candidate Discovery & Ranking

## 📌 The Problem
Modern hiring platforms struggle to rank candidates effectively. Relying solely on keyword matching creates a high-noise environment, while heavy LLM-based parsing for every candidate is computationally expensive and slow at scale. 

## 💡 Our Approach: The Deterministic Expert System
Our team built a highly optimized, rule-based expert system in Python. Instead of passing 100,000 candidates through an LLM, we designed a multi-layered scoring algorithm that evaluates candidates across six weighted dimensions. This ensures our ranking is **fast, transparent, and highly accurate**.

### ⚙️ Scoring Architecture & Weights
We normalized all scores to a 0-1 scale before applying the following weights:
1. **Technical Skills (40%)**: Uses a synonym-mapping engine to match required vs. preferred skills, factoring in proficiency levels and assessment scores.
2. **Experience & Trajectory (25%)**: Evaluates years of experience (targeting the 5-9 year sweet spot) and parses career history to reward product-company experience and AI/ML domain relevance.
3. **Behavioral Signals (12%)**: Leverages Redrob's 23 behavioral signals. Heavily weights Recruiter Response Rate, recent platform activity, and notice period availability to ensure ranked candidates are *actually* hirable.
4. **Profile Fit (15%)**: Analyzes current job titles, headlines, and summaries for strong production-level ML signals while penalizing non-technical domains.
5. **Education (5%)**: Evaluates institution tier and degree relevance (e.g., Computer Science, Mathematics).
6. **Location (3%)**: Preferences target cities or willingness to relocate.

### 🛠️ Tech Stack
* **Language:** Python 3.x
* **Libraries:** `json`, `csv`, `datetime`, `math` (Zero external dependencies for maximum portability and speed).

### 🚀 How to Run
1. Ensure `candidates.jsonl` is in the root directory.
2. Run the pipeline:
   ```bash
   python scorer.py candidates.jsonl submission.csv

### 1. Validate the output
python validate_submission.py submission.csv

### 2. The `submission_metadata.yaml` File
Create a new file named `submission_metadata.yaml` in your folder and paste this in. Be sure to fill in your actual team details in the bracketed spots:

```yaml
team_name: "Tempest"
track: "Track 1 - Data & AI Challenge"
team_members:
  - name: "Deepthish D"
    role: "Lead AI Architect"          # Designed the main scoring engine

  - name: "Indraprakash L"
    role: "Data Scientist"              # Optimized the feature weights and logic

  - name: "Gokul N"
    role: "Data Pipeline Engineer"     # Handled the massive JSONL dataset parsing

  - name: "Mohana Prasath M"
    role: "QA & Submission Specialist"  # Validated the outputs and formatted files
tech_stack:
  - "Python"
  
methodology_summary: "A high-speed, deterministic expert system that ranks candidates using a weighted scoring algorithm across skills, experience trajectory, and behavioral engagement signals."
execution_time_seconds: ~5