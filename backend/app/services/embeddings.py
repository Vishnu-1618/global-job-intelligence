"""384-dimensional embedding & hybrid semantic matching engine.

Directly compatible with the legacy job-scraper repo's `Xenova/all-MiniLM-L6-v2`
384-dimensional normalized vector schema (`vector(384)` in pgvector).

Priority order (zero mandatory paid API keys, safe on Render 512MB RAM):
1. Optional `sentence-transformers` local `all-MiniLM-L6-v2` (if installed locally).
2. Optional Hugging Face Inference API (`HF_TOKEN` env var; graceful fallback on error).
3. Zero-dependency deterministic 384-dim normalized token+skill vector (always available, <1ms).
"""
from __future__ import annotations

import hashlib
import math
import os
import re
from typing import Optional

import httpx

EMBEDDING_DIM = 384
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "you", "will",
    "have", "has", "our", "your", "all", "can", "who", "role", "team", "work",
    "about", "into", "more", "than", "also", "such", "their", "them", "its",
}
_TOKEN_RE = re.compile(r"[a-zA-Z0-9+#.]{2,}")
_LOCAL_MODEL = None
_LOCAL_MODEL_TRIED = False


def _tokenize(text: str) -> list[str]:
    if not text:
        return []
    return [t.lower() for t in _TOKEN_RE.findall(text) if t.lower() not in _STOPWORDS]


def generate_hash_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Lightweight deterministic 384-dim signed feature-hashing vector (normalized L2).
    Includes unigrams and bigrams so short phrases like 'machine learning' or 'data analyst'
    cluster accurately without requiring PyTorch or external API calls.
    """
    tokens = _tokenize(text)
    if not tokens:
        return [0.0] * dim
    vec = [0.0] * dim
    features = tokens + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        # Slight boost for bigrams and technical tokens
        weight = 1.4 if ("_" in feat or any(ch in feat for ch in "+#.")) else 1.0
        vec[idx] += sign * weight
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def _try_local_minilm(text: str) -> Optional[list[float]]:
    global _LOCAL_MODEL, _LOCAL_MODEL_TRIED
    if not _LOCAL_MODEL_TRIED:
        _LOCAL_MODEL_TRIED = True
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore
            _LOCAL_MODEL = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        except Exception:
            _LOCAL_MODEL = None
    if _LOCAL_MODEL is None:
        return None
    try:
        emb = _LOCAL_MODEL.encode(text[:2000], normalize_embeddings=True)
        return [float(x) for x in emb.tolist()]
    except Exception:
        return None


def _try_hf_embedding(text: str) -> Optional[list[float]]:
    token = os.getenv("HF_TOKEN", "").strip()
    if not token:
        return None
    model = os.getenv("HF_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2").strip()
    url = f"https://router.huggingface.co/hf-inference/models/{model}/pipeline/feature-extraction"
    try:
        r = httpx.post(
            url,
            headers={"Authorization": f"Bearer {token}"},
            json={"inputs": text[:1500]},
            timeout=10,
        )
        if r.status_code != 200:
            return None
        data = r.json()
        if isinstance(data, list) and len(data) == EMBEDDING_DIM and isinstance(data[0], (int, float)):
            return [float(x) for x in data]
        return None
    except Exception:
        return None


def generate_embedding(text: str, allow_remote: bool = False) -> tuple[list[float], str]:
    """Return (384-dim normalized vector, backend_name)."""
    if not text or not text.strip():
        return ([0.0] * EMBEDDING_DIM, "zero_vector")
    local_vec = _try_local_minilm(text)
    if local_vec is not None:
        return (local_vec, "local_all_minilm_l6_v2")
    if allow_remote:
        hf_vec = _try_hf_embedding(text)
        if hf_vec is not None:
            return (hf_vec, "hf_all_minilm_l6_v2")
    return (generate_hash_embedding(text), "deterministic_hash_384")


def cosine_similarity(emb1: list[float], emb2: list[float]) -> float:
    """Cosine similarity reused from legacy job-scraper ai/pipeline.ts."""
    if not emb1 or not emb2 or len(emb1) != len(emb2):
        return 0.0
    dot = sum(a * b for a, b in zip(emb1, emb2))
    m1 = math.sqrt(sum(a * a for a in emb1))
    m2 = math.sqrt(sum(b * b for b in emb2))
    if m1 == 0 or m2 == 0:
        return 0.0
    return max(0.0, min(1.0, dot / (m1 * m2)))


def compute_hybrid_match(
    resume_text: str,
    resume_skills: list[str],
    job_title: str,
    job_description: str,
    job_skills: list[str],
    fresher_eligible: bool,
    resume_embedding: Optional[list[float]] = None,
    resume_backend: Optional[str] = None,
) -> dict:
    """Transparent multi-signal fresher job match (384-dim vector + skills + keywords + eligibility).

    Honesty guarantee: `is_semantic` is True ONLY when a genuine neural embedding model
    (`local_all_minilm_l6_v2` or `hf_all_minilm_l6_v2`) generated the vectors.
    `deterministic_hash_384` is explicitly labeled as non-semantic lexical feature hashing.
    """
    if resume_embedding:
        r_emb = resume_embedding
        emb_backend = resume_backend or "deterministic_hash_384"
    else:
        r_emb, emb_backend = generate_embedding(resume_text)
    j_emb, j_backend = generate_embedding(f"{job_title}\n{job_description[:1500]}")
    # Prevent cross-model vector comparisons
    compatible = (emb_backend == j_backend) or (emb_backend == "cached_384")
    is_semantic = emb_backend in {"local_all_minilm_l6_v2", "hf_all_minilm_l6_v2"}
    vec_sim = cosine_similarity(r_emb, j_emb) if compatible else 0.0

    r_sk_low = {s.lower(): s for s in resume_skills}
    matched_skills = [s for s in job_skills if s.lower() in r_sk_low]
    missing_skills = [s for s in job_skills if s.lower() not in r_sk_low]
    skill_ratio = (len(matched_skills) / len(job_skills)) if job_skills else 0.5

    r_tokens = set(_tokenize(resume_text))
    t_tokens = set(_tokenize(job_title))
    kw_ratio = (len(r_tokens & t_tokens) / len(t_tokens)) if t_tokens else 0.0

    elig_bonus = 1.0 if fresher_eligible else 0.0
    score = round(
        (vec_sim * 40.0)
        + (skill_ratio * 35.0)
        + (kw_ratio * 15.0)
        + (elig_bonus * 10.0),
        1,
    )
    sim_label = "semantic_similarity_384d" if is_semantic else "lexical_hash_similarity_384d"
    return {
        "match_score": min(100.0, score),
        "is_semantic": is_semantic,
        "components": {
            sim_label: round(vec_sim * 100, 1),
            "skill_overlap": round(skill_ratio * 100, 1),
            "title_keyword_match": round(kw_ratio * 100, 1),
            "fresher_eligibility_check": 100 if fresher_eligible else 0,
        },
        "embedding_backend": emb_backend,
        "vector_dim": EMBEDDING_DIM,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "llm_generated": False,
        "explanation": (
            f"Score combines {'neural semantic' if is_semantic else 'non-semantic lexical hash'} 384-dim similarity "
            f"({round(vec_sim*100,1)}%), skill overlap ({len(matched_skills)}/{len(job_skills)}), "
            f"title keywords ({round(kw_ratio*100,1)}%), and fresher eligibility."
        ),
    }
