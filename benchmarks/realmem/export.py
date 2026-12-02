"""QA-compatible export. Retrieval quality and routing accuracy are not fabricated."""

from .protocol import canonical


def generation_results(report, episode):
    output = {}
    for result in report["results"]:
        if result["kind"] != "query":
            continue
        question = result["question"]
        if question in output:
            raise ValueError(
                "Upstream QA scorer keys by question text; duplicate questions need explicit alignment"
            )
        memory = result["supplied_memory"]
        facts = list(memory["shared"].items()) + [
            (key, fact)
            for project in memory["projects"].values()
            for key, fact in project["facts"].items()
        ]
        items = [
            {
                "res_type": "memory",
                "content": f"{key}: {fact['value']}",
                "source_refs": fact["source_refs"],
                "chunk_id": episode.source_sessions[fact["source_refs"][0]],
                "rank": rank,
            }
            for rank, (key, fact) in enumerate(facts, 1)
        ]
        output[question] = dict(
            id=result["query_id"],
            question=question,
            generated_answer=result["generated_answer"],
            ranked_items=items,
            evidence_used=canonical(memory),
            retrieval_ranking="unranked_state_snapshot_not_retrieval_top_k",
        )
    return output
