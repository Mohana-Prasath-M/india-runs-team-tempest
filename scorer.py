"""
India Runs - Track 1: Intelligent Candidate Discovery & Ranking
Senior AI Engineer JD → Candidate Ranking System
"""

import json
import math
import csv
from datetime import datetime, date
from pathlib import Path

# ─────────────────────────────────────────────
# JD PROFILE  (extracted from job_description.docx)
# ─────────────────────────────────────────────

JD = {
    "title": "Senior AI Engineer",
    "exp_min": 5,
    "exp_max": 9,

    # Must-have skills (high weight)
    "required_skills": [
        "embeddings", "sentence transformers", "vector search", "faiss", "pinecone",
        "weaviate", "qdrant", "milvus", "opensearch", "elasticsearch",
        "information retrieval", "retrieval", "ranking", "recommendation systems",
        "nlp", "python", "machine learning", "mlops", "feature engineering",
        "hugging face transformers", "bm25", "hybrid search", "langchain",
        "fine-tuning llms", "peft", "lora", "scikit-learn",
        "mlflow", "weights & biases", "deep learning",
    ],

    # Nice-to-have skills (lower weight)
    "preferred_skills": [
        "pytorch", "tensorflow", "xgboost", "lightgbm", "a/b testing",
        "kafka", "spark", "airflow", "docker", "kubernetes",
        "reinforcement learning", "object detection", "image classification",
        "speech recognition", "gan", "cnn", "yolo", "openCV",
    ],

    # Negative signals — titles/keywords that indicate poor fit
    "negative_titles": [
        "marketing manager", "accountant", "hr manager", "civil engineer",
        "mechanical engineer", "graphic designer", "customer support",
        "content writer", "sales executive", "operations manager",
        "project manager", "business analyst",
    ],

    # Positive company types (product companies > services)
    "positive_industries": [
        "food delivery", "fintech", "e-commerce", "transportation",
        "ai/ml", "software", "saas",
    ],
    "negative_companies": [
        "tcs", "infosys", "wipro", "accenture", "cognizant",
        "capgemini", "hcl", "tech mahindra", "mindtree",
    ],

    # Location fit (Pune/Noida/Hyderabad/Mumbai/Delhi NCR preferred)
    "preferred_locations": ["pune", "noida", "hyderabad", "mumbai", "delhi", "bangalore", "bengaluru"],

    # Notice period: prefer <= 30 days, penalize > 90
    "notice_max_preferred": 30,
    "notice_hard_limit": 180,
}


# ─────────────────────────────────────────────
# SKILL SYNONYM MAP
# ─────────────────────────────────────────────
SKILL_SYNONYMS = {
    "sentence transformers": ["sentence-transformers", "sentence_transformers", "embeddings"],
    "hugging face transformers": ["hugging face", "huggingface", "hf transformers"],
    "fine-tuning llms": ["fine tuning", "finetuning", "llm fine-tuning", "lora", "qlora", "peft"],
    "information retrieval": ["ir", "retrieval", "search"],
    "recommendation systems": ["recsys", "recommender"],
    "machine learning": ["ml", "applied ml"],
    "mlops": ["ml ops", "ml operations"],
    "weights & biases": ["wandb", "w&b"],
    "scikit-learn": ["sklearn", "scikit learn"],
    "opensearch": ["open search"],
    "elasticsearch": ["elastic search", "elastic"],
    "vector search": ["vector db", "vector database", "ann search"],
    "bm25": ["bm 25", "okapi bm25"],
}


def normalize_skill(skill: str) -> str:
    s = skill.lower().strip()
    for canonical, synonyms in SKILL_SYNONYMS.items():
        if s == canonical or s in synonyms:
            return canonical
    return s


def skill_matches(candidate_skill: str, jd_skills: list) -> bool:
    cn = normalize_skill(candidate_skill)
    for js in jd_skills:
        jn = normalize_skill(js)
        if cn == jn:
            return True
        if cn in jn or jn in cn:
            return True
    return False


# ─────────────────────────────────────────────
# SCORING COMPONENTS
# ─────────────────────────────────────────────

def score_skills(candidate: dict) -> tuple[float, int]:
    """Returns (skill_score 0-1, count of required skill hits)"""
    skills = candidate.get("skills", [])
    
    # Build candidate skill set with proficiency weights
    proficiency_weights = {"beginner": 0.4, "intermediate": 0.7, "advanced": 0.9, "expert": 1.0}
    
    required_hits = 0
    required_score = 0.0
    preferred_score = 0.0
    
    for skill in skills:
        name = skill["name"]
        prof = proficiency_weights.get(skill.get("proficiency", "beginner"), 0.4)
        endorsements_bonus = min(skill.get("endorsements", 0) / 60.0, 0.2)
        duration_bonus = min(skill.get("duration_months", 0) / 60.0, 0.15)
        skill_weight = prof + endorsements_bonus + duration_bonus

        if skill_matches(name, JD["required_skills"]):
            required_score += skill_weight
            required_hits += 1
        elif skill_matches(name, JD["preferred_skills"]):
            preferred_score += skill_weight * 0.4

    # Normalize: max possible required = 15 good skill hits * ~1.35 = ~20
    req_norm = min(required_score / 12.0, 1.0)
    pref_norm = min(preferred_score / 6.0, 1.0)

    # Required skills dominate
    total = req_norm * 0.80 + pref_norm * 0.20

    # Bonus: assessment scores for AI skills
    assessments = candidate.get("redrob_signals", {}).get("skill_assessment_scores", {})
    assess_bonus = 0.0
    for skill_name, score in assessments.items():
        if skill_matches(skill_name, JD["required_skills"]):
            assess_bonus += (score / 100.0) * 0.05
    total = min(total + assess_bonus, 1.0)

    return total, required_hits


def score_experience(candidate: dict) -> float:
    """Score based on years of experience and career trajectory"""
    yoe = candidate.get("profile", {}).get("years_of_experience", 0)

    # Ideal range: 5-9 years
    if 5 <= yoe <= 9:
        exp_score = 1.0
    elif yoe < 5:
        exp_score = yoe / 5.0 * 0.8  # ramp up
    elif yoe <= 12:
        exp_score = 0.9  # slightly over — still good
    else:
        exp_score = 0.7  # too senior / may want big-co stability

    # Career trajectory: check if current/recent roles are in AI/ML
    career = candidate.get("career_history", [])
    ai_ml_roles = 0
    product_company_roles = 0
    services_only = True

    for job in career:
        title_lower = job.get("title", "").lower()
        company_lower = job.get("company", "").lower()
        industry_lower = job.get("industry", "").lower()
        desc_lower = job.get("description", "").lower()

        ai_keywords = ["ml", "machine learning", "ai", "nlp", "data science",
                       "recommendation", "search", "ranking", "engineer", "developer"]
        if any(kw in title_lower for kw in ai_keywords):
            ai_ml_roles += 1

        if any(ind in industry_lower for ind in JD["positive_industries"]):
            product_company_roles += 1

        if not any(c in company_lower for c in JD["negative_companies"]):
            services_only = False

        # Check description for ML production signals
        prod_signals = ["production", "deployed", "a/b test", "shipped", "model", "embedding"]
        if any(s in desc_lower for s in prod_signals):
            ai_ml_roles += 0.5

    # Penalize if only services companies in full career
    if services_only and len(career) > 1:
        exp_score *= 0.6

    # Boost for AI/ML roles
    ai_bonus = min(ai_ml_roles / max(len(career), 1) * 0.3, 0.3)
    product_bonus = min(product_company_roles / max(len(career), 1) * 0.2, 0.2)

    return min(exp_score + ai_bonus + product_bonus, 1.0)


def score_education(candidate: dict) -> float:
    """Score based on institution tier and relevant field"""
    edu = candidate.get("education", [])
    if not edu:
        return 0.3

    tier_scores = {"tier_1": 1.0, "tier_2": 0.75, "tier_3": 0.55, "tier_4": 0.35, "unknown": 0.3}
    relevant_fields = [
        "computer science", "machine learning", "artificial intelligence",
        "data science", "information technology", "mathematics", "statistics",
        "computer engineering", "electronics", "information retrieval"
    ]

    best_score = 0.0
    for e in edu:
        tier = e.get("tier", "unknown")
        field = e.get("field_of_study", "").lower()
        degree = e.get("degree", "").lower()

        base = tier_scores.get(tier, 0.3)

        # Field relevance
        field_bonus = 0.0
        if any(f in field for f in relevant_fields):
            field_bonus = 0.2

        # Higher degree bonus
        deg_bonus = 0.0
        if "m." in degree or "master" in degree or "m.tech" in degree or "m.sc" in degree:
            deg_bonus = 0.05
        elif "ph.d" in degree or "phd" in degree:
            deg_bonus = 0.08

        score = min(base + field_bonus + deg_bonus, 1.0)
        best_score = max(best_score, score)

    return best_score


def score_profile_fit(candidate: dict) -> float:
    """Score based on current title, industry, and profile signals"""
    profile = candidate.get("profile", {})
    current_title = profile.get("current_title", "").lower()
    current_industry = profile.get("current_industry", "").lower()
    headline = profile.get("headline", "").lower()
    summary = profile.get("summary", "").lower()
    current_company = profile.get("current_company", "").lower()

    score = 0.5  # baseline

    # Strong negative: wrong title domain
    if any(neg in current_title for neg in JD["negative_titles"]):
        score -= 0.35

    # Strong positive: AI/ML/engineering titles
    positive_title_kws = ["ml", "machine learning", "ai", "nlp", "data", "engineer",
                          "search", "ranking", "recommendation", "scientist"]
    if any(kw in current_title for kw in positive_title_kws):
        score += 0.3

    # Industry fit
    if any(ind in current_industry for ind in JD["positive_industries"]):
        score += 0.15

    # Services company penalty (not disqualifier if product experience exists)
    if any(c in current_company for c in JD["negative_companies"]):
        score -= 0.1

    # Summary signals: production deployment, shipped systems
    prod_kws = ["production", "deployed", "shipped", "retrieval", "ranking",
                "embedding", "vector", "recommendation", "search", "llm",
                "fine-tuning", "rag", "nlp", "a/b test"]
    prod_hits = sum(1 for kw in prod_kws if kw in summary)
    score += min(prod_hits * 0.04, 0.2)

    # Headline signals
    if any(kw in headline for kw in ["search", "ranking", "nlp", "ml", "retrieval",
                                      "recommendation", "embedding"]):
        score += 0.1

    return max(0.0, min(score, 1.0))


def score_behavioral(candidate: dict) -> float:
    """Score based on redrob behavioral signals — availability & engagement"""
    sig = candidate.get("redrob_signals", {})
    today = date(2026, 6, 17)  # challenge reference date

    score = 0.0

    # 1. Recency of last activity (days since last active)
    last_active_str = sig.get("last_active_date", "2020-01-01")
    try:
        last_active = datetime.strptime(last_active_str, "%Y-%m-%d").date()
        days_since = (today - last_active).days
        if days_since <= 30:
            activity_score = 1.0
        elif days_since <= 90:
            activity_score = 0.8
        elif days_since <= 180:
            activity_score = 0.5
        else:
            activity_score = 0.2
    except:
        activity_score = 0.3
    score += activity_score * 0.20

    # 2. Recruiter response rate (critical!)
    rrr = sig.get("recruiter_response_rate", 0)
    score += rrr * 0.20

    # 3. Open to work flag
    if sig.get("open_to_work_flag", False):
        score += 0.10

    # 4. Profile completeness
    completeness = sig.get("profile_completeness_score", 0) / 100.0
    score += completeness * 0.10

    # 5. Notice period fit (prefer <=30 days)
    notice = sig.get("notice_period_days", 90)
    if notice <= 30:
        notice_score = 1.0
    elif notice <= 60:
        notice_score = 0.8
    elif notice <= 90:
        notice_score = 0.6
    else:
        notice_score = 0.3
    score += notice_score * 0.10

    # 6. Interview completion rate
    icr = sig.get("interview_completion_rate", 0)
    score += icr * 0.08

    # 7. GitHub activity (important for AI engineer)
    github = sig.get("github_activity_score", -1)
    if github >= 0:
        score += (github / 100.0) * 0.10
    else:
        score += 0.02  # slight penalty for no github linked

    # 8. Profile views & saves (market signal)
    views = min(sig.get("profile_views_received_30d", 0) / 200.0, 1.0)
    saves = min(sig.get("saved_by_recruiters_30d", 0) / 20.0, 1.0)
    score += (views * 0.5 + saves * 0.5) * 0.06

    # 9. Avg response time (lower is better)
    resp_time = sig.get("avg_response_time_hours", 999)
    if resp_time <= 24:
        rt_score = 1.0
    elif resp_time <= 72:
        rt_score = 0.7
    elif resp_time <= 168:
        rt_score = 0.4
    else:
        rt_score = 0.1
    score += rt_score * 0.04

    # 10. Verification signals
    verified = 0
    if sig.get("verified_email"):
        verified += 0.5
    if sig.get("verified_phone"):
        verified += 0.5
    score += verified * 0.02

    return min(score, 1.0)


def score_location(candidate: dict) -> float:
    """Check location fit for Pune/Noida/Hyderabad etc."""
    profile = candidate.get("profile", {})
    location = profile.get("location", "").lower()
    country = profile.get("country", "").lower()
    relocate = candidate.get("redrob_signals", {}).get("willing_to_relocate", False)

    if country not in ("india",):
        if relocate:
            return 0.5
        return 0.3

    if any(loc in location for loc in JD["preferred_locations"]):
        return 1.0

    if relocate:
        return 0.8

    return 0.6


# ─────────────────────────────────────────────
# FINAL SCORE AGGREGATION
# ─────────────────────────────────────────────

WEIGHTS = {
    "skills":      0.40,   # Most important — this is a technical role
    "experience":  0.25,   # Career trajectory + years
    "profile_fit": 0.15,   # Title, industry, summary signals
    "behavioral":  0.12,   # Availability + engagement signals
    "education":   0.05,   # Tier + field
    "location":    0.03,   # Location preference
}

assert abs(sum(WEIGHTS.values()) - 1.0) < 0.001, "Weights must sum to 1"


def score_candidate(candidate: dict) -> dict:
    skill_score, skill_hits = score_skills(candidate)
    exp_score = score_experience(candidate)
    edu_score = score_education(candidate)
    profile_score = score_profile_fit(candidate)
    behavioral_score = score_behavioral(candidate)
    location_score = score_location(candidate)

    # Weighted final score
    final = (
        skill_score    * WEIGHTS["skills"] +
        exp_score      * WEIGHTS["experience"] +
        profile_score  * WEIGHTS["profile_fit"] +
        behavioral_score * WEIGHTS["behavioral"] +
        edu_score      * WEIGHTS["education"] +
        location_score * WEIGHTS["location"]
    )

    # Hard disqualifiers: completely wrong domain
    profile = candidate.get("profile", {})
    current_title = profile.get("current_title", "").lower()
    career = candidate.get("career_history", [])
    
    # If title is non-technical AND skill hits are very low — heavily penalize
    non_tech_titles = ["marketing manager", "accountant", "hr manager",
                       "civil engineer", "mechanical engineer", "graphic designer",
                       "customer support", "content writer", "sales executive"]
    if any(t in current_title for t in non_tech_titles) and skill_hits < 2:
        final *= 0.4

    # Soft boost: if they have a stellar behavioral profile + skills, push up slightly
    sig = candidate.get("redrob_signals", {})
    if sig.get("recruiter_response_rate", 0) > 0.7 and skill_score > 0.5:
        final = min(final * 1.05, 1.0)

    # Build reasoning string
    reasoning = (
        f"{profile.get('current_title', 'Unknown')} with "
        f"{profile.get('years_of_experience', 0):.1f} yrs; "
        f"{skill_hits} AI core skills matched; "
        f"response rate {sig.get('recruiter_response_rate', 0):.2f}; "
        f"last active {sig.get('last_active_date', 'unknown')}"
    )

    return {
        "candidate_id": candidate["candidate_id"],
        "final_score": round(final, 4),
        "reasoning": reasoning,
        # Component breakdown (for debugging)
        "_skills": round(skill_score, 4),
        "_experience": round(exp_score, 4),
        "_education": round(edu_score, 4),
        "_profile_fit": round(profile_score, 4),
        "_behavioral": round(behavioral_score, 4),
        "_location": round(location_score, 4),
        "_skill_hits": skill_hits,
    }


# ─────────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────────

def run_pipeline(input_path: str, output_path: str):
    print(f"Loading candidates from {input_path}...")
    candidates = []

    with open(input_path, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    candidates.append(json.loads(line))
                except json.JSONDecodeError:
                    pass

    print(f"Loaded {len(candidates)} candidates. Scoring...")

    results = []
    for c in candidates:
        scored = score_candidate(c)
        results.append(scored)

    # Sort by final score descending
    results.sort(key=lambda x: x["final_score"], reverse=True)

    # Write CSV output - FIXED TO ONLY OUTPUT TOP 100
    with open(output_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["candidate_id", "rank", "score", "reasoning"])
        for rank, r in enumerate(results[:100], 1):
            writer.writerow([
                r["candidate_id"],
                rank,
                r["final_score"],
                r["reasoning"]
            ])

    print(f"\nDone! Saved Top 100 ranked candidates → {output_path}")
    print("\nTop 10 candidates:")
    print(f"{'Rank':<6} {'Candidate ID':<16} {'Score':<8} {'Title/Details'}")
    print("-" * 80)
    for r in results[:10]:
        print(f"{results.index(r)+1:<6} {r['candidate_id']:<16} {r['final_score']:<8} {r['reasoning'][:60]}")

    return results


if __name__ == "__main__":
    import sys
    input_file = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads/_candidates.jsonl"
    output_file = sys.argv[2] if len(sys.argv) > 2 else "/home/claude/india_runs/output/submission.csv"
    run_pipeline(input_file, output_file)