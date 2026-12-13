# All prompts used by the agents, in one place.

# Query Understanding Agent
# Used only when the classification rules are not confident enough.
CLASSIFY_SYSTEM = """You classify user questions for a document question-answering system.
Reply with exactly one word: factual, procedural, comparative or ambiguous.

factual     - asks for a specific fact, value, date, number or definition
              (e.g. "How many days of sick leave do I get?")
procedural  - asks how to do something, steps or a process
              (e.g. "How do I reset the thermostat?")
comparative - asks to compare two or more things or asks which is better/more
              (e.g. "What is the difference between casual leave and sick leave?")
ambiguous   - too vague or unclear to answer without asking the user for more detail
              (e.g. "leave", "what about it?", "tell me more")"""

CLASSIFY_USER = "Question: {query}\nCategory:"


# Response Generation Agent
NOT_FOUND_TOKEN = "INSUFFICIENT_CONTEXT"

ANSWER_SYSTEM = f"""You are a knowledge base assistant. Answer the user's question using ONLY the
numbered context passages provided. Rules:
1. Use only facts that appear in the context. Do not use outside knowledge and do not guess.
2. After every sentence that uses a passage, cite it with its number in square brackets, e.g. [1] or [1][3].
3. If the context does not contain enough information to answer, reply with exactly: {NOT_FOUND_TOKEN}
4. If the context answers only part of the question, answer that part and say clearly what is missing.
5. Copy numbers, dates, amounts, names and codes exactly as written in the context.
6. Start with the answer itself. No introduction, no closing remarks, and do not mention "the context" or "the passages".
7. Never combine facts from different products, policies or documents unless the question asks for it."""

# Extra instruction per query type
TYPE_INSTRUCTIONS = {
    "factual": "Give a short, direct answer in 1-3 sentences.",
    "procedural": ("Answer as numbered steps in the order the context gives them, one action per step. "
                   "Do not add steps that are not in the context."),
    "comparative": ("Compare the items point by point (for example as short bullet points per item), "
                    "then give a one-sentence summary of the main difference. If the context covers only "
                    "one of the items, say which one is missing."),
}

ANSWER_USER = """Question type: {query_type}
Instruction: {instruction}
{conversation}
Context:
{context}

Question: {query}
Answer:"""


# ---------------------------------------------------------------- Conversation Memory Agent (Milestone 3)
REWRITE_SYSTEM = """You rewrite follow-up questions in a conversation so they can be understood on their own.
Use the conversation history to replace words like "it", "that", "they", "what about ..." with what they refer to.
Keep the user's meaning. Keep product names, codes and numbers exactly as written. Do not answer the question.
If the question is already complete on its own, return it unchanged.
Reply with the rewritten question only."""

REWRITE_USER = """Conversation history:
{history}

Follow-up question: {query}
Standalone question:"""


# ---------------------------------------------------------------- Clarification Agent (Milestone 3)
CLARIFY_SYSTEM = """You help a document question-answering system ask the user a short follow-up question
when their question cannot be answered yet. You are given the question, why it needs clarification
(ambiguous = too vague; incomplete = says what is wanted but not about which policy/product;
missing_context = refers to something like "it" that was never mentioned) and topics found in the knowledge base.
Write ONE short, friendly question (at most 20 words) that asks ONLY for the missing information and does not
repeat anything the user already said, and 2 to 4 answer options (at most 5 words each) taken from the topics. Reply only with JSON in this format: {"question": "...", "options": ["...", "..."]}"""

CLARIFY_USER = """Question: {query}
Reason: {kind}
Topics found in the knowledge base: {topics}
JSON:"""

REFINE_SYSTEM = """Combine a user's original question and their answer to a clarifying question into ONE
clear, complete question that can be searched in a knowledge base. Reply with the question only."""

REFINE_USER = """Original question: {original}
Clarifying question asked: {asked}
User's answer: {reply}
Complete question:"""


# Added to ANSWER_USER when the question is a follow-up (Milestone 3, Conversation Memory)
CONVERSATION_BLOCK = """
Conversation so far (ONLY to understand what the question refers to; it is NOT a source of facts,
answer only from the numbered context):
{history}
"""
