# Milestone 3 Evaluation Results

## 1. Clarification detection

**24 of 24 (100.0%)** queries handled correctly (asked with the right kind of question, answered together, or answered directly).

## 2. Clarification resolution

**13 of 13 (100.0%)** refined queries found the expected document after the user's reply.

| Query | Expected | Detected | | Follow-up question | After reply |
|---|---|---|---|---|---|
| leave | ambiguous | ambiguous | ✔ | Could you tell me which type of leave you’re interested in? | What are the policies and procedures for sick leave? → leave_policy.docx ✔ |
| warranty | ambiguous | ambiguous | ✔ | Which warranty information are you looking for? | What is the warranty period for the T2 Pro? → warranty_and_returns.txt ✔ |
| policy | ambiguous | ambiguous | ✔ | Which policy are you interested in? | What is the password policy? → remote_work_it_faq.txt ✔ |
| help | ambiguous | ambiguous | ✔ | What do you need help with? | How do I contact AeroHome support? → troubleshooting_guide.docx ✔ |
| How do I apply? | incomplete | incomplete | ✔ | What would you like to apply for? | How do I apply for earned leave? → leave_policy.docx ✔ |
| What is the price? | incomplete | incomplete | ✔ | Which product are you asking about the price for? | What is the price of the AirPure P5? → product_specifications.csv ✔ |
| What is the notice period? | incomplete | incomplete | ✔ | Which policy's notice period are you asking about? | What is the notice period during probation? → employee_handbook.pdf ✔ |
| How do I reset it? | missing_context | missing_context | ✔ | Which device or feature are you trying to reset? | How do I reset the thermostat? → thermostat_t2_user_manual.pdf ✔ |
| How do I install it? | missing_context | missing_context | ✔ | Which product or item are you asking about installing? | How do I install the smart thermostat? → thermostat_t2_user_manual.pdf ✔ |
| What is its warranty? | missing_context | missing_context | ✔ | Which product are you asking about? | What is the warranty for the T2 Pro? → warranty_and_returns.txt ✔ |
| Can I carry them forward? | missing_context | missing_context | ✔ | What are you referring to when you ask about carrying them forward? | Can unused sick leave days be carried forward? → leave_policy.docx ✔ |
| What is the helpdesk phone number? | multiple_interpretations | multiple_interpretations | ✔ | I found matching information in more than one place. Which one do you mean? | What is the helpdesk phone number (It Helpdesk)? → remote_work_it_faq.txt ✔ |
| How many days of sick leave do I get and how do I apply for leave? | multi_part_together | multi_part_together | ✔ |  |  |
| How do I factory reset the thermostat? And how long does the reset take? | multi_part_together | multi_part_together | ✔ |  |  |
| What is the price of the AirPure P5 and how many days of casual leave do I get? | multi_part | multi_part | ✔ | Your question has 2 parts that need different sources: (1) What is the price of the AirPur | What is the price of the AirPure P5? | How many days of casual leave do I get? → 2 answers |
| When is the Diwali holiday? How do I claim warranty for a faulty device? | multi_part | multi_part | ✔ | Your question has 2 parts that need different sources: (1) When is the Diwali holiday? (2) | How do I claim warranty for a faulty device? → warranty_and_returns.txt ✔ |
| How many days of casual leave do I get? | None | None | ✔ |  |  |
| How do I factory reset the thermostat? | None | None | ✔ |  |  |
| What is the difference between casual leave and sick leave? | None | None | ✔ |  |  |
| What is the toll free support number? | None | None | ✔ |  |  |
| When is the Diwali holiday this year? | None | None | ✔ |  |  |
| What should I do if my laptop is stolen? | None | None | ✔ |  |  |
| How long do refunds take? | None | None | ✔ |  |  |
| Which purifier covers a bigger room, AirPure P3 or AirPure P5? | None | None | ✔ |  |  |

## 3. Multi-turn conversations

Follow-ups resolved with: LLM rewriting.

**12 of 13 turns (92.3%)** found the expected document (or asked for clarification where expected).

### Follow-up questions (HR)

| Message | Understood as | Follow-up | Status | Top document | Expected | |
|---|---|---|---|---|---|---|
| How many days of sick leave do I get? | How many days of sick leave do I get? | False | answered | leave_policy.docx | leave_policy.docx | ✔ |
| what about casual leave? | How many days of casual leave do I get? | True | answered | leave_policy.docx | leave_policy.docx | ✔ |
| can I carry it forward to next year? | Can I carry casual leave forward to next year? | True | answered | leave_policy.docx | leave_policy.docx | ✔ |

### Topic continuation (smart home)

| Message | Understood as | Follow-up | Status | Top document | Expected | |
|---|---|---|---|---|---|---|
| How do I install the smart thermostat? | How do I install the smart thermostat? | False | answered | thermostat_t2_user_manual.pdf | thermostat_t2_user_manual.pdf | ✔ |
| and how do I connect it to Wi-Fi? | How do I connect the smart thermostat to Wi‑Fi? | True | answered | thermostat_t2_user_manual.pdf | thermostat_t2_user_manual.pdf | ✔ |
| what does error E3 mean for it? | What does error E3 mean for the Thermostat T2? | True | not_found | troubleshooting_guide.docx | troubleshooting_guide.docx | ✔ |

### Clarification reply inside a conversation

| Message | Understood as | Follow-up | Status | Top document | Expected | |
|---|---|---|---|---|---|---|
| What is the price of the AirPure P5? | What is the price of the AirPure P5? | False | answered | product_specifications.csv | product_specifications.csv | ✔ |
| warranty | warranty | False | needs_clarification | None | clarification | ✔ |
| AirPure P5 warranty | What is the warranty information for the AirPure P5? | False | answered | product_specifications.csv | warranty_and_returns.txt | ✘ |

### Context switching between domains

| Message | Understood as | Follow-up | Status | Top document | Expected | |
|---|---|---|---|---|---|---|
| How many days of earned leave do I get? | How many days of earned leave do I get? | False | answered | leave_policy.docx | leave_policy.docx | ✔ |
| How do I factory reset the thermostat? | How do I factory reset the thermostat? | False | answered | thermostat_t2_user_manual.pdf | thermostat_t2_user_manual.pdf | ✔ |
| and how long does it take? | How long does the factory reset of the thermostat take? | True | answered | thermostat_t2_user_manual.pdf | thermostat_t2_user_manual.pdf | ✔ |
| When is the Diwali holiday? | When is the Diwali holiday? | False | answered | holiday_calendar_2026.csv | holiday_calendar_2026.csv | ✔ |

## 4. Voice and transparency

Voice input/output is tested manually in the browser: check `docs/voice_test_checklist.md`. Transparency data (citation mapping, scores, rejected chunks) is checked by `tests/test_conversation.py`.
