# Milestone 3: Clarification, Conversation Memory, Voice and Transparency

## Flow

```
Normal question:
  User Query → Conversation Memory Agent (rewrite follow-ups) → Query Understanding Agent
             → Clarification check ──(needs clarification)──→ follow-up question to the user (stop)
                                 └──(clear)──→ Retrieval Agent → Response Generation Agent → Final Response

Reply to a clarification question:
  User reply → Clarification Agent refines it into one or more complete questions
             → each: Query Understanding → Retrieval → Response Generation → Final Response
```

Every turn is saved in the session's memory. The frontend sends a `session_id` with each question, and `"clarification_reply": true` when the user is answering a clarification question.

## 1. Clarification Agent (`agents/clarification_agent.py`)

### Detection
| Kind | How it is detected | Example |
|---|---|---|
| ambiguous | the Query Understanding Agent classified it as `ambiguous` (no content words, 1–2 words, "what about it?" with no history) | "leave", "warranty" |
| incomplete | every content word is generic: it says what is wanted but not about which policy or product | "How do I apply?", "What is the price?" |
| missing context | refers to something when there is no earlier conversation | "How do I install it?" |
| multiple interpretations | checked after retrieval: no knowledge base is selected and the best matches from two knowledge bases have almost the same score (less than 0.08 apart) | "What is the helpdesk phone number?" |
| multi-part | several questions, or two questions joined by "and / also / plus" + a question word (how, what, when, …) | "How many days of sick leave do I get and how do I apply for leave?" |

Comparative questions such as "difference between casual leave and sick leave" are **not** split, because the word after "and" is not a question word.

### Targeted follow-up question
- **Ambiguous, incomplete and missing-context questions:**
  1. Search the knowledge base for the vague words.
  2. Turn the top results into short topic labels, such as "Casual Leave", "Sick Leave" or "T2 (Product Specifications)".
  3. Write the follow-up question and options:
     - With Groq, the LLM writes a question and options from those topics (`prompts.CLARIFY_SYSTEM`, JSON output).
     - Without the LLM, a template question is used, with the topics as options.
- **Multiple interpretations:** the user is asked which of the two matches they mean.
- **Multi-part questions:** up to 3 parts whose best matches are all in the same document are answered together. Otherwise: "Your question has 2 parts: (1) … (2) … Should I answer all of them, or just one?" The options are "Answer all parts" plus each part.

### Refinement after the user's reply
- **Multi-part:**
  - "Answer all parts" / "both" / "all" → every part is answered separately.
  - A part's text, its number ("2") or "first" / "second" / "last" → only that part is answered.
  - Parts that refer back ("What is **its** warranty?") are rewritten using the part before them ("What is the warranty of the T2?").
- **Multiple interpretations:** choosing an option searches that knowledge base.
- **Ambiguous, incomplete and missing context:**
  - With Groq, the LLM combines the original question, the clarifying question and the reply into one complete question (`prompts.REFINE_SYSTEM`).
  - Without the LLM: for missing context, the reply replaces the word such as "it"; for incomplete questions, the reply is added to the original question; otherwise a full question is used as it is, and anything else becomes "What does the knowledge base say about <reply>?".

## 2. Conversation Memory Agent (`agents/memory_agent.py`)

- **History:** keeps the last 10 turns per session (question, rewritten question, answer, status, type, clarification reply, documents, domain and topics). Each browser tab gets its own session id; "New conversation" clears it (`DELETE /api/session/<id>`).
- **Follow-up detection:** there is history, and the question starts like a follow-up ("and …", "what about …", "how about …", "also …") or refers back ("it", "its", "that", "they", "them", "this"; "this year/month/week" does not count).
- **Rewriting:**
  - With Groq, the LLM rewrites the follow-up into a standalone question using the last 3 turns (`prompts.REWRITE_SYSTEM`). Example: "what about casual leave?" after "How many days of sick leave do I get?" becomes "How many days of casual leave do employees get per year?".
  - Without the LLM, the previous topics (or previous question) are attached as context: "… (about: <topics>)?".
- **Relevant history:** only the most recent turn and related earlier turns are used (at most 3 turns, 1200 characters).
- **Pending clarification:** the memory also holds the open clarification question until the user replies.
- **Limitation:** memory is stored in the server's memory, so restarting `python app.py` clears all conversations.

## 3. Voice Input and Text-to-Speech (`frontend/src/hooks/useSpeech.js`)

- **Voice input:** the microphone button starts `SpeechRecognition` (default language `en-IN`, interim results).
  - The words appear in the input box while the user speaks.
  - The transcript stays in the box so the user can check or edit it before sending. An optional setting sends clearly recognised questions automatically.
  - The user can stop or cancel recording. Low-confidence transcripts show a warning with a "Try again" option.
  - Errors (microphone denied, no speech, no microphone, no network) are shown near the input.
- **Text-to-speech:**
  - The answer text is displayed and, at the same time, read aloud with `speechSynthesis`. Citation markers like [1] and markdown symbols are not read.
  - The "Read answers aloud" checkbox turns automatic reading on and off.
  - Reading can be paused, resumed and stopped, and any answer can be read again.
  - The answer being read is highlighted.
  - Reading stops when the user starts speaking.
- **Voice settings:** language, voice and reading speed.
- **Browser support:** voice input works in Chrome and Edge, and needs microphone permission (allowed on `localhost`). Text-to-speech works in most modern browsers. In Firefox voice input is unavailable and typing still works.

## 4. Response Transparency Panel (`frontend/src/components/TransparencyPanel.jsx`)

The Evidence panel shows the newest answer, or the one the user selects (including each part of a multi-part answer). It is a side column on wide screens and a closable drawer on narrower ones. It shows:
- how many passages were found, from how many documents, and how many are cited;
- the confidence level and reason (best match score and number of supporting sources);
- for each retrieved chunk:
  - its citation reference, the same number used in the answer (clicking it in the answer highlights the chunk);
  - the document name, section and page;
  - its relevance score as a bar and a number;
  - whether the answer cites it;
  - the chunk text, which expands on click together with the chunk id;
- for low-confidence and not-found answers, the closest rejected chunks;
- under "How this was retrieved": the best score, minimum score, number filtered out, and the agents that ran with the time each took.

The backend adds `citation` and `cited` to each retrieved chunk (`orchestrator.mark_citations`) and returns a `trace` list of the agents that ran.

## Testing

`pytest` runs 47 tests. 24 of them are the Milestone 3 tests in `tests/test_conversation.py`. They need no API key (the LLM is replaced by a fake function or turned off). They cover:
- multi-part detection, including comparative questions that must not be split;
- detection of ambiguous, incomplete, missing-context and multiple-interpretation questions, with knowledge-base topics as options;
- the full clarification flows: ambiguous → reply → answer; multi-part → "Answer all parts" → 2 answers; multi-part → "2" → one part;
- follow-up detection, LLM rewriting and the rule fallback;
- stored history, selection of relevant turns, switching domains, and memory staying separate from the knowledge base;
- transparency data: citation numbers, cited flags, scores and the agent trace.

## Milestone 3 summary

- **Clarification Agent:** detects ambiguous, incomplete, missing-context, multiple-interpretation and multi-part questions; keeps the original question while waiting; merges it with the reply into a refined query; multi-part questions are answered together when all parts are clearly found in one document, otherwise the user picks.
- **Memory Agent:** stores queries, resolved queries, answers, clarification replies, documents, domain and topics per session; sends only the relevant last ≤3 turns (≤1200 characters) to the LLM; memory is separate from the knowledge base and is never cited.
- **Voice:** transcript shown for review before sending, stop/cancel/try-again, low-confidence warning, error messages, read aloud with pause/resume/stop, language/voice/speed settings. See `voice_test_checklist.md`.
- **Transparency panel:** side column or drawer; documents, chunks, section, page, chunk ID, score bar, cited/not cited; clicking [n] in the answer highlights its chunk; low-confidence and not-found answers show the closest rejected chunks.
- **Testing:** `pytest` (47 tests) and `python evaluate_conversation.py` → `evaluation/milestone3_results.md`.