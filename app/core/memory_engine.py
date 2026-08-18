import string
import difflib
from typing import List, Dict, Any
from app.db.vector_store import VectorStoreDAO

class MemoryEngine:
    """
    Core engine responsible for retrieving candidate memories, 
    ranking them by relevance distance, and formatting them into system context prompts.
    """

    @staticmethod
    def retrieve_and_rank(query: str, user_id: str, top_k: int = 3, min_score: float = 0.75) -> List[Dict[str, Any]]:
        """
        Retrieves raw vector matches from ChromaDB, filters out exact and semantic duplicates,
        and returns candidate memories ordered by relevance.
        """
        raw_results = VectorStoreDAO.search_memories(
            query=query,
            user_id=user_id,
            top_k=top_k
        )

        ranked_memories: List[Dict[str, Any]] = []

        if not raw_results or not raw_results.get("documents") or not raw_results["documents"][0]:
            return ranked_memories

        documents = raw_results["documents"][0]
        metadatas = raw_results["metadatas"][0] if raw_results.get("metadatas") else []
        distances = raw_results["distances"][0] if raw_results.get("distances") else []
        ids = raw_results["ids"][0] if raw_results.get("ids") else []

        seen_normalized_texts = set()

        for idx in range(len(documents)):
            distance = distances[idx] if idx < len(distances) else 1.0
            relevance_score = max(0.0, min(1.0, 1.0 - distance))

            if relevance_score < min_score:
                continue

            memory_text = documents[idx].strip()

            # --- 1. EXACT DUPLICATE & SPACING FIX ---
            # Lowercase, strip punctuation, and obliterate all extra internal spaces
            normalized_text = " ".join(memory_text.lower().translate(str.maketrans('', '', string.punctuation)).split())

            if normalized_text in seen_normalized_texts:
                continue
            
            # --- 2. SEMANTIC DUPLICATE FIX (Ghost Duplicates) ---
            # Compare the new text against memories we have already approved
            is_semantic_dupe = False
            for existing_memory in ranked_memories:
                similarity = difflib.SequenceMatcher(None, normalized_text, existing_memory['normalized_text']).ratio()
                if similarity > 0.85:  # If the strings are 85% similar, drop it
                    is_semantic_dupe = True
                    break
            
            if is_semantic_dupe:
                continue

            seen_normalized_texts.add(normalized_text)

            ranked_memories.append({
                "id": ids[idx],
                "text": memory_text,  # Keep the original casing/punctuation for the prompt
                "normalized_text": normalized_text, # Temp storage for semantic comparison
                "metadata": metadatas[idx] if idx < len(metadatas) else {},
                "relevance_score": round(relevance_score, 4)
            })

        # Clean up the temporary 'normalized_text' before returning the API response
        for item in ranked_memories:
            del item['normalized_text']

        # Rank memories by relevance score descending
        ranked_memories.sort(key=lambda x: x["relevance_score"], reverse=True)
        return ranked_memories

    @staticmethod
    def format_context_prompt(ranked_memories: List[Dict[str, Any]], max_chars: int = 2000) -> str:
        """
        Formats ranked memories into a clean string, handles memory contradictions via timestamps,
        and enforces a token safety cutoff.
        """
        if not ranked_memories:
            return "No relevant past user memories found."

        formatted_facts = []
        for item in ranked_memories:
            # Extract timestamp if it exists, otherwise default
            timestamp = item.get("metadata", {}).get("timestamp", "Unknown Date")
            formatted_facts.append(f"- [{timestamp}] {item['text']} (Confidence: {item['relevance_score']})")

        # --- 3. MEMORY CONTRADICTION FIX ---
        context_block = (
            "### RETRIEVED USER MEMORIES & CONTEXT:\n"
            "Use the following verified facts about the user to personalize your response.\n"
            "IMPORTANT: If any facts contradict each other, ALWAYS prioritize the memory with the most recent date.\n\n"
            + "\n".join(formatted_facts)
            + "\n"
        )
        
        # --- 4. TOKEN SAFETY CUTOFF ---
        if len(context_block) > max_chars:
            context_block = context_block[:max_chars] + "\n...[Context Truncated for Token Safety]...\n"
            
        return context_block