import numpy as np

def cosine_similarity(v1, v2):
    if not v1 or not v2:
        return 0.0
    v1 = np.array(v1)
    v2 = np.array(v2)
    # Handle zeros
    norm_v1 = np.linalg.norm(v1)
    norm_v2 = np.linalg.norm(v2)
    if norm_v1 == 0 or norm_v2 == 0:
        return 0.0
    return np.dot(v1, v2) / (norm_v1 * norm_v2)

def normalize(string):
    return string.lower().strip()

def compute_keyword_boost(jd_skills, resume_skills):
    if not jd_skills:
        return 0.0, [], []
        
    jd_set = set([normalize(s) for s in jd_skills])
    res_set = set([normalize(s) for s in resume_skills])
    
    if not jd_set:
        return 0.0, [], []
        
    overlap = jd_set.intersection(res_set)
    missing = jd_set.difference(overlap)
    
    score = len(overlap) / len(jd_set)
    return score, list(overlap), list(missing)

def score_and_rank_resumes(jd_info, jd_embedding, resume_info, resume_embedding):
    """
    Computes score using weighted equation.
    """
    # 1. Experience score using embeddings
    exp_score = cosine_similarity(jd_embedding, resume_embedding)
    
    # 2. Skill Overlap & Boost
    jd_skills = jd_info.get('skills', []) + jd_info.get('tools', [])
    res_skills = resume_info.get('skills', []) + resume_info.get('tools', [])
    
    boost_score, matched, missing = compute_keyword_boost(jd_skills, res_skills)
    
    # skill_score = % overlap
    skill_score = boost_score
    
    # Base weighted
    base_score = (0.6 * skill_score) + (0.4 * exp_score)
    # Add explicit boost multiplier as requested in formula
    final_score = base_score + (0.2 * boost_score)
    
    # Clamp to [0, 1] range to be safe
    final_score = min(max(final_score, 0.0), 1.0)
    
    return {
        "score": final_score,
        "matched_skills": [s.title() for s in matched],
        "missing_skills": [s.title() for s in missing]
    }
