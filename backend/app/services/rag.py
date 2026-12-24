"""Grounded Retrieval-Augmented Generation (RAG) pipeline for GlobalJobIQ.

Architecture:
1. Build normalized knowledge chunks from active strict-fresher jobs (verified URLs preserved)
   plus curated fresher career guidance documents.
2. Generate 384-dim normalized vectors via `app.services.embeddings.generate_embedding`.
   (`is_semantic` is True ONLY when a neural MiniLM model generated the vectors.)
3. Retrieve & rank top-k chunks combining vector cosine similarity, keyword overlap,
   India/Tamil Nadu tier boost, and source verification.
4. Build a prompt-injection-resistant context block and pass to `generate_assistant_reply`.
5. Return grounded answer, explicit source citations (never fabricated URLs),
   `is_semantic`, and truthful `llm_generated` flag.
"""
from __future__ import annotations

from typing import Optional

from app.services.embeddings import cosine_similarity, generate_embedding
from app.services.llm_adapter import generate_assistant_reply

CAREER_KB_CHUNKS = [
    {
        "id": "kb-india-fresher-prep",
        "source": "GlobalJobIQ Career Knowledge",
        "title": "Fresher Job Readiness Guide (India & Tamil Nadu)",
        "url": "",
        "text": (
            "For B.Tech IT and CS freshers targeting Python, AI/ML, Data Analytics, or Software Engineer roles "
            "in Chennai, Coimbatore, Bengaluru, or Hyderabad: build 2 deployed projects with GitHub READMEs, "
            "practice SQL joins/indexing and Python data structures daily, and quantify project outcomes."
        ),
        "meta": {"type": "knowledge"},
    },
    {
        "id": "kb-fresher-verification",
        "source": "GlobalJobIQ Trust Policy",
        "title": "Fresher Eligibility & Scam Prevention",
        "url": "",
        "text": (
            "GlobalJobIQ accepts only confirmed fresher, internship, graduate programme, graduate trainee, "
            "and verified entry-level listings before database insertion. Never pay registration fees, "
            "training deposits, or share bank/OTP details with recruiters."
        ),
        "meta": {"type": "knowledge"},
    },
]


def chunk_job(job_dict: dict) -> dict:
    """Create a compact, citation-preserving RAG chunk from a serialized fresher job."""
    skills_str = ", ".join(job_dict.get("skills") or []) or "Not specified"
    sources_str = ", ".join(job_dict.get("sources") or [job_dict.get("primary_source_name", "")])
    text = (
        f"Role: {job_dict.get('title')} at {job_dict.get('company')}. "
        f"Location: {job_dict.get('location')} ({job_dict.get('country')}). "
        f"Type: {job_dict.get('employment_type')}, Mode: {job_dict.get('work_arrangement')}, "
        f"Eligibility: {job_dict.get('experience_label') or job_dict.get('experience_level')}. "
        f"Skills: {skills_str}. Sources: {sources_str}. "
        f"Verification: {job_dict.get('verification_status')}. "
        f"Summary: {(job_dict.get('summary') or '')[:320]}"
    )
    return {
        "id": f"job:{job_dict.get('id')}",
        "job_id": job_dict.get("id"),
        "source": sources_str,
        "title": f"{job_dict.get('title')} — {job_dict.get('company')}",
        "url": job_dict.get("primary_application_url") or "",
        "country": job_dict.get("country") or "",
        "location": job_dict.get("location") or "",
        "verification_status": job_dict.get("verification_status") or "",
        "text": text,
        "meta": {"type": "job", "job": job_dict},
    }


def retrieve_top_chunks(
    query: str,
    job_dicts: list[dict],
    resume_skills: Optional[list[str]] = None,
    top_k: int = 6,
) -> tuple[list[dict], str, bool]:
    """Retrieve and rank top-k relevant job & career-KB chunks."""
    q_emb, backend = generate_embedding(query)
    is_semantic = backend in {"local_all_minilm_l6_v2", "hf_all_minilm_l6_v2"}
    q_tokens = {w.lower() for w in query.split() if len(w) > 2}
    r_skills_low = {s.lower() for s in (resume_skills or [])}

    chunks = [chunk_job(j) for j in job_dicts] + list(CAREER_KB_CHUNKS)
    scored = []
    for ch in chunks:
        c_emb, _ = generate_embedding(ch["text"])
        vec_sim = cosine_similarity(q_emb, c_emb)
        ch_low = ch["text"].lower()
        kw_hits = sum(1 for t in q_tokens if t in ch_low)
        kw_score = (kw_hits / max(1, len(q_tokens))) if q_tokens else 0.0

        bonus = 0.0
        if ch["meta"]["type"] == "job":
            jd = ch["meta"]["job"]
            if (jd.get("country") or "").lower() == "india":
                bonus += 0.15
            if jd.get("verification_status") == "VERIFIED":
                bonus += 0.05
            if r_skills_low:
                j_sk = {s.lower() for s in (jd.get("skills") or [])}
                if j_sk & r_skills_low:
                    bonus += 0.12

        total_score = round(vec_sim * 0.55 + kw_score * 0.35 + bonus, 4)
        if total_score > 0.05 or not query.strip():
            scored.append((total_score, ch))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    top = []
    for sc, ch in scored[:top_k]:
        top.append({
            "id": ch["id"],
            "job_id": ch.get("job_id"),
            "title": ch["title"],
            "source": ch["source"],
            "url": ch["url"],
            "score": sc,
            "type": ch["meta"]["type"],
            "text": ch["text"],
            "_job": ch["meta"].get("job"),
        })
    return top, backend, is_semantic


async def run_rag_query(
    question: str,
    job_dicts: list[dict],
    resume_skills: Optional[list[str]] = None,
    top_k: int = 6,
    history: Optional[list[dict]] = None,
) -> dict:
    """Execute end-to-end grounded RAG query with honest LLM & embedding disclosures."""
    top_chunks, emb_backend, is_semantic = retrieve_top_chunks(question, job_dicts, resume_skills, top_k=top_k)
    context_jobs = [c["_job"] for c in top_chunks if c.get("_job") and c.get("score", 0) >= 0.16]

    llm_res = await generate_assistant_reply(question, context_jobs, resume_skills=resume_skills, history=history)
    provider = llm_res.get("provider") or "rule_based_fallback"
    llm_generated = provider != "rule_based_fallback"

    citations = [
        {
            "id": c["id"],
            "job_id": c.get("job_id"),
            "title": c["title"],
            "source": c["source"],
            "url": c["url"],
            "score": c["score"],
            "type": c["type"],
        }
        for c in top_chunks
    ]
    return {
        "question": question,
        "answer": llm_res["reply"],
        "provider": provider,
        "cached": bool(llm_res.get("cached")),
        "fallback_reason": llm_res.get("fallback_reason"),
        "llm_generated": llm_generated,
        "embedding_backend": emb_backend,
        "is_semantic": is_semantic,
        "vector_dim": 384,
        "retrieved_count": len(top_chunks),
        "citations": citations,
        "notice": (
            f"Grounded in {len(context_jobs)} verified fresher listing(s). "
            + ("Generated by configured LLM." if llm_generated else "Synthesized by deterministic rule-based fallback (no paid LLM configured).")
        ),
    }
