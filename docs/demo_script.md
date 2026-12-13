# Final Demonstration

About 12 minutes. Use the deployed application or a local run with the three sample domains loaded (`SEED_SAMPLE_DOCS=true` loads them on first start).

**Preparation.** Run `python demo_traffic.py <base-url>` once before the demonstration so the dashboard has data. Use Chrome or Edge for voice.

| # | Step | What to show |
|---|---|---|
| 1 | **Knowledge bases.** Open the library panel | Three domains, four file types each, chunk counts. Upload a new file to show ingestion (admin token if prompted) |
| 2 | **Factual question.** "How many days of casual leave do I get?" | Answer with citation markers, source cards, confidence indicator |
| 3 | **Transparency.** Open Evidence, click a citation | Retrieved passages, relevance scores, cited and not cited labels, rejected matches, agent timings |
| 4 | **Procedural question.** "How do I factory reset the thermostat?" | Numbered steps in source order |
| 5 | **Comparative question.** "What is the difference between Basic Savings and Premium Savings?" | Both sides retrieved from one document; point-by-point answer |
| 6 | **Clarification.** "How do I block it?" then reply "my lost credit card" | Targeted question with options, refined question shown, answer |
| 7 | **Multi-turn memory.** "What is the annual fee of the Orbit Everyday card?" then "what about the Premier card?" | "Understood as" line showing the rewritten question |
| 8 | **Context switching.** Ask an HR question, a banking question, then a smart home question | Each answer comes from its own domain; no history carried across |
| 9 | **Voice.** Press the microphone, ask "what is the UPI daily limit", send, listen | Live transcript, review step, spoken answer, pause and resume |
| 10 | **Unanswered question.** "What is the fixed deposit interest rate?" | Not found message with closest topics. Ask it once more in a new conversation |
| 11 | **Analytics.** Open Analytics | Summary cards, trend, breakdowns, themes, frequent questions |
| 12 | **Knowledge gap.** Show the fixed deposit gap | Count, sessions, closest document, recommendation |
| 13 | **Close the gap.** Upload a document on fixed deposit rates to `banking_support`, press "Re-check against current documents" | Gap marked "Now covered"; ask the question again and get a sourced answer |
| 14 | **Voice reliability and filters.** Filter by "Voice", then by a knowledge base | Voice panel and question log update |
