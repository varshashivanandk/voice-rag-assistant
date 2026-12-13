# Milestone 4 End-to-End Test Results

Domains: hr_policy, smart_home_support, banking_support. Documents: 4 per domain (PDF, DOCX, TXT, CSV). Answer generation: Groq openai/gpt-oss-120b.

## 1. Retrieval, routing and confidence across three domains

60 labelled questions run through the full pipeline with all three domains loaded and no domain filter.

| Domain | Type | Correct | Top-1 | Routing |
|---|---|---|---|---|
| banking_support | comparative | 4 of 4 | 4/4 | 4/4 |
| banking_support | factual | 7 of 8 | 5/8 | 8/8 |
| banking_support | procedural | 4 of 4 | 3/4 | 4/4 |
| banking_support | unavailable | 4 of 4 | n/a | n/a |
| hr_policy | comparative | 3 of 4 | 3/4 | 4/4 |
| hr_policy | factual | 8 of 8 | 8/8 | 8/8 |
| hr_policy | procedural | 4 of 4 | 4/4 | 4/4 |
| hr_policy | unavailable | 4 of 4 | n/a | n/a |
| smart_home_support | comparative | 4 of 4 | 4/4 | 4/4 |
| smart_home_support | factual | 6 of 8 | 6/8 | 8/8 |
| smart_home_support | procedural | 4 of 4 | 4/4 | 4/4 |
| smart_home_support | unavailable | 3 of 4 | n/a | n/a |

Correct means a relevant chunk was retrieved (answerable questions) or the question was refused as not found (unavailable questions).

| Metric | Value |
|---|---|
| Retrieval accuracy (all questions) | 55 of 60 (91.7%) |
| Top-1 accuracy (answerable) | 41 of 48 (85.4%) |
| Query routing accuracy (answerable) | 48 of 48 (100.0%) |
| Unnecessary clarification requests (answerable) | 0 of 48 (0.0%) |
| False refusals (answerable returned not found) | 4 of 48 |
| Answers citing the expected document | 40 of 44 (90.9%) |
| Confidence of answered questions | High 10, Medium 17, Low 17 |
| Transparency data consistent (sources, chunks, scores, citations) | 44 of 44 (100.0%) |

### Response time

| Scope | Average (ms) | p50 | p95 | Max |
|---|---|---|---|---|
| All questions | 2795.7 | 2164.6 | 6504.1 | 7494.5 |
| banking_support | 3189.8 | 1988.8 | 7494.5 | 7494.5 |
| hr_policy | 3421.7 | 3879.8 | 6093.7 | 6093.7 |
| smart_home_support | 1775.5 | 1540.0 | 5794.8 | 5794.8 |

| Agent | Average time (ms) |
|---|---|
| conversation memory | 0.1 |
| query understanding | 0.4 |
| response generation | 1693.1 |
| retrieval | 1101.7 |

<details><summary>All questions</summary>

| ID | Question | Type | Status | Top score | Result | ms |
|---|---|---|---|---|---|---|
| HR-F1 | How many days of casual leave do employees get per year? | factual | answered | 0.802 | relevant chunk kept | 5821.3 |
| HR-F2 | What are the core collaboration hours? | factual | answered | 0.527 | relevant chunk kept | 3176.9 |
| HR-F3 | What is the notice period for people managers after confirmation? | factual | answered | 0.618 | relevant chunk kept | 3979.7 |
| HR-F4 | How much internet reimbursement do remote employees get? | factual | answered | 0.515 | relevant chunk kept | 3501.8 |
| HR-F5 | When is the Diwali holiday this year? | factual | answered | 0.683 | relevant chunk kept | 3780.0 |
| HR-F6 | um what's the minimum password length | factual | answered | 0.629 | relevant chunk kept | 3637.6 |
| HR-F7 | How long is paternity leave? | factual | answered | 0.722 | relevant chunk kept | 3605.4 |
| HR-F8 | What is the annual learning budget per employee? | factual | answered | 0.703 | relevant chunk kept | 4584.2 |
| HR-P1 | How do I apply for earned leave? | procedural | answered | 0.513 | relevant chunk kept | 4137.3 |
| HR-P2 | What should I do if my laptop is stolen? | procedural | answered | 0.684 | relevant chunk kept | 5239.1 |
| HR-P3 | How can I request to work fully remote? | procedural | answered | 0.689 | relevant chunk kept | 6093.7 |
| HR-P4 | How do I raise a grievance? | procedural | answered | 0.641 | relevant chunk kept | 4067.3 |
| HR-C1 | What is the difference between casual leave and sick leave? | comparative | answered | 0.655 | relevant chunk kept | 4549.2 |
| HR-C2 | Compare the notice period during probation and after confirmation | comparative | answered | 0.724 | relevant chunk kept | 4378.0 |
| HR-C3 | How does the per diem for metro cities compare with non-metro cities? | comparative | not_found | 0.411 | MISSED | 444.8 |
| HR-C4 | Which gives more days, earned leave or sick leave? | comparative | answered | 0.676 | relevant chunk kept | 5967.1 |
| HR-U1 | What is the employee stock option vesting schedule? | factual | not_found | 0.354 | not found (correct) | 361.8 |
| HR-U2 | How much is the gym membership reimbursement? | factual | not_found | 0.386 | not found (correct) | 363.7 |
| HR-U3 | What is the dress code on Fridays? | factual | not_found | 0.341 | not found (correct) | 368.4 |
| HR-U4 | How much is the employee referral bonus? | factual | not_found | 0.361 | not found (correct) | 376.5 |
| SH-F1 | What Wi-Fi frequency does the T2 thermostat support? | factual | answered | 0.608 | relevant chunk kept | 3201.5 |
| SH-F2 | What does error code E3 mean? | factual | not_found | 0.346 | MISSED | 371.5 |
| SH-F3 | How long is the warranty on the T2 Pro? | factual | answered | 0.592 | relevant chunk kept | 1464.3 |
| SH-F4 | What is the price of the AirPure P5? | factual | answered | 0.574 | relevant chunk kept | 1176.3 |
| SH-F5 | what are the default eco temperatures | factual | answered | 0.574 | relevant chunk kept | 1537.0 |
| SH-F6 | How often should I replace the HEPA filter? | factual | not_found | 0.394 | MISSED | 302.8 |
| SH-F7 | What is the toll free support number? | factual | answered | 0.545 | relevant chunk kept | 1522.9 |
| SH-F8 | How long do refunds take? | factual | answered | 0.811 | relevant chunk kept | 2192.7 |
| SH-P1 | How do I factory reset the thermostat? | procedural | answered | 0.766 | relevant chunk kept | 2312.8 |
| SH-P2 | How do I connect the T2 to Wi-Fi? | procedural | answered | 0.647 | relevant chunk kept | 1491.8 |
| SH-P3 | How do I install the smart thermostat? | procedural | answered | 0.584 | relevant chunk kept | 1542.9 |
| SH-P4 | How do I claim warranty for a faulty device? | procedural | answered | 0.659 | relevant chunk kept | 2521.6 |
| SH-C1 | What is the difference between the T2 and the T2 Pro? | comparative | answered | 0.596 | relevant chunk kept | 5794.8 |
| SH-C2 | Which purifier covers a bigger room, AirPure P3 or AirPure P5? | comparative | answered | 0.608 | relevant chunk kept | 1948.5 |
| SH-C3 | Compare the warranty of the T1 Lite and the T2 Pro | comparative | answered | 0.596 | relevant chunk kept | 3079.4 |
| SH-C4 | Is the T2 Pro or the T1 Lite better for Siri users? | comparative | answered | 0.596 | relevant chunk kept | 2136.4 |
| SH-U1 | What is the battery life of the AeroHome smart lock? | factual | not_found | 0.38 | not found (correct) | 334.7 |
| SH-U2 | Does AeroHome sell solar panels? | factual | not_found | 0.4 | not found (correct) | 421.3 |
| SH-U3 | Can I pair the thermostat with a Zigbee hub? | factual | answered | 0.49 | answered (wrong) | 1768.6 |
| SH-U4 | What is the price of the AeroHome video doorbell? | factual | not_found | 0.433 | not found (correct) | 389.1 |
| BK-F1 | What is the minimum balance for Premium Savings? | factual | answered | 0.743 | relevant chunk kept | 1953.6 |
| BK-F2 | What is the annual fee of the Orbit Premier card? | factual | answered | 0.753 | relevant chunk kept | 1764.8 |
| BK-F3 | What is the UPI daily limit? | factual | not_found | 0.46 | MISSED | 1345.0 |
| BK-F4 | What is the interest rate on a home loan? | factual | answered | 0.665 | relevant chunk kept | 1621.5 |
| BK-F5 | What is the processing fee for a personal loan? | factual | answered | 0.548 | relevant chunk kept | 1617.6 |
| BK-F6 | How much is the cheque return charge? | factual | answered | 0.596 | relevant chunk kept | 2007.5 |
| BK-F7 | When does a savings account become dormant? | factual | answered | 0.604 | relevant chunk kept | 1970.1 |
| BK-F8 | When is the credit card statement generated? | factual | answered | 0.46 | relevant chunk kept | 1370.0 |
| BK-P1 | How do I open a savings account? | procedural | answered | 0.5 | relevant chunk kept | 1889.0 |
| BK-P2 | How do I block a lost credit card? | procedural | answered | 0.566 | relevant chunk kept | 6504.1 |
| BK-P3 | How do I apply for a personal loan? | procedural | answered | 0.65 | relevant chunk kept | 3919.1 |
| BK-P4 | How can I raise a dispute for a card transaction? | procedural | answered | 0.56 | relevant chunk kept | 3530.3 |
| BK-C1 | What is the difference between Basic Savings and Premium Savings? | comparative | answered | 0.503 | relevant chunk kept | 6970.5 |
| BK-C2 | Compare the Orbit Everyday card and the Orbit Premier card | comparative | answered | 0.716 | relevant chunk kept | 6261.7 |
| BK-C3 | Which has a lower interest rate, a home loan or a personal loan? | comparative | answered | 0.548 | relevant chunk kept | 7494.5 |
| BK-C4 | How does foreclosure of a personal loan differ from a home loan? | comparative | answered | 0.545 | relevant chunk kept | 3968.5 |
| BK-U1 | What is the fixed deposit interest rate? | factual | not_found | 0.431 | not found (correct) | 1910.9 |
| BK-U2 | Does Orbit Bank offer locker facilities? | factual | not_found | 0.516 | not found (correct) | 3107.4 |
| BK-U3 | Can I open an NRI account? | factual | not_found | 0.39 | not found (correct) | 1452.7 |
| BK-U4 | Does Orbit Bank provide travel insurance? | factual | not_found | 0.66 | not found (correct) | 3137.7 |

</details>

## 2. Response grounding

**17 of 18 (94.4%)** answers had the expected status, contained the key fact and cited the expected document. Unavailable questions must be refused.

| Question | Status | Confidence | Sources | Pass |
|---|---|---|---|---|
| How many days of casual leave do employees get per year? | answered | High | 2 | ✔ |
| How do I apply for earned leave? | answered | Low | 1 | ✔ |
| What should I do if my laptop is stolen? | answered | Medium | 1 | ✔ |
| What is the difference between casual leave and sick leave? | answered | High | 3 | ✔ |
| How do I factory reset the thermostat? | answered | Medium | 1 | ✔ |
| What does error code E3 mean? | not_found | None | 0 | ✘ |
| How do I claim warranty for a faulty device? | answered | Medium | 1 | ✔ |
| Which purifier covers a bigger room, AirPure P3 or AirPure P5? | answered | Medium | 2 | ✔ |
| What is the minimum balance for Premium Savings? | answered | High | 1 | ✔ |
| What is the annual fee of the Orbit Premier card? | answered | High | 1 | ✔ |
| How do I block a lost credit card? | answered | Low | 1 | ✔ |
| What is the interest rate on a home loan? | answered | High | 1 | ✔ |
| How long does it take to get a replacement for a lost credit card? | answered | Low | 1 | ✔ |
| What is the difference between Basic Savings and Premium Savings? | answered | Low | 1 | ✔ |
| What is the dress code on Fridays? | not_found | None | 0 | ✔ |
| Does AeroHome sell solar panels? | not_found | None | 0 | ✔ |
| What is the fixed deposit interest rate? | not_found | None | 0 | ✔ |
| Does Orbit Bank offer locker facilities? | not_found | None | 0 | ✔ |

## 3. Clarification behaviour

**Detection: 13 of 13 (100.0%)**, including questions that must not trigger a clarification. **Resolution: 7 of 7 (100.0%)** refined questions reached the expected document.

| Query | Expected | Detected | | After reply |
|---|---|---|---|---|
| leave | ambiguous | ambiguous | ✔ | leave_policy.docx ✔ |
| fees | ambiguous | ambiguous | ✔ | service_charges.csv ✔ |
| warranty | ambiguous | ambiguous | ✔ | warranty_and_returns.txt ✔ |
| How do I apply? | incomplete | incomplete | ✔ | loans_faq.txt ✔ |
| What is the price? | incomplete | incomplete | ✔ | product_specifications.csv ✔ |
| How do I reset it? | missing_context | missing_context | ✔ | thermostat_t2_user_manual.pdf ✔ |
| How do I block it? | missing_context | missing_context | ✔ | credit_card_terms.docx ✔ |
| How many days of sick leave do I get and how do I apply for leave? | multi_part_together | multi_part_together | ✔ |  |
| What is the annual fee of the Orbit Everyday card? | None | None | ✔ |  |
| How do I open a savings account? | None | None | ✔ |  |
| What is the foreclosure charge for a personal loan? | None | None | ✔ |  |
| How do I factory reset the thermostat? | None | None | ✔ |  |
| How many days of casual leave do I get? | None | None | ✔ |  |

## 4. Multi-turn memory and context switching

### Follow-ups (banking cards)

| Message | Understood as | Follow-up | Top document | Expected | |
|---|---|---|---|---|---|
| What is the annual fee of the Orbit Everyday card? | What is the annual fee of the Orbit Everyday card? | False | credit_card_terms.docx | credit_card_terms.docx | ✔ |
| what about the Premier card? | What is the annual fee of the Premier card? | True | credit_card_terms.docx | credit_card_terms.docx | ✔ |
| how many lounge visits does it include? | How many lounge visits does the Premier card include? | True | credit_card_terms.docx | credit_card_terms.docx | ✔ |

### Follow-ups (loans)

| Message | Understood as | Follow-up | Top document | Expected | |
|---|---|---|---|---|---|
| What is the interest rate on a personal loan? | What is the interest rate on a personal loan? | False | loans_faq.txt | loans_faq.txt | ✔ |
| and what is the processing fee? | What is the processing fee for a personal loan? | True | loans_faq.txt | loans_faq.txt | ✔ |
| can I foreclose it early? | Can I foreclose the personal loan early? | True | loans_faq.txt | loans_faq.txt | ✔ |

### Clarification reply inside a conversation

| Message | Understood as | Follow-up | Top document | Expected | |
|---|---|---|---|---|---|
| How do I block it? | How do I block it? | False | None | None | ✔ |
| my lost credit card | How do I block my lost credit card? | False | credit_card_terms.docx | credit_card_terms.docx | ✔ |

### Context switching across three domains

| Message | Understood as | Follow-up | Top document | Expected | |
|---|---|---|---|---|---|
| How many days of sick leave do I get? | How many days of sick leave do I get? | False | leave_policy.docx | leave_policy.docx | ✔ |
| What is the UPI daily limit? | What is the UPI daily limit? | False | credit_card_terms.docx | savings_account_guide.pdf | ✘ |
| and how much can I withdraw from an ATM? | How much can I withdraw from an ATM? | True | savings_account_guide.pdf | savings_account_guide.pdf | ✔ |
| How do I factory reset the thermostat? | How do I factory reset the thermostat? | False | thermostat_t2_user_manual.pdf | thermostat_t2_user_manual.pdf | ✔ |
| and how long does it take? | How long does the factory reset of the thermostat take? | True | thermostat_t2_user_manual.pdf | thermostat_t2_user_manual.pdf | ✔ |
| When is the Diwali holiday? | When is the Diwali holiday? | False | holiday_calendar_2026.csv | holiday_calendar_2026.csv | ✔ |
| What is the tenure of a home loan? | What is the tenure of a home loan? | False | loans_faq.txt | loans_faq.txt | ✔ |

**Memory consistency: 14 of 15 turns (93.3%)** found the expected document and treated the turn correctly as a follow-up or a new question.
**Context leakage: 0 of 7** new questions received history from an earlier turn.

## 5. Voice transcripts

Typical speech recognition output (lower case, no punctuation, filler words) sent with `input_mode=voice`. Microphone capture, recognition accuracy and playback are browser features and are tested manually (`docs/voice_test_checklist.md`).

**8 of 10 (80.0%)** transcripts reached the expected document.

| Spoken | Understood as | Top document | Expected | |
|---|---|---|---|---|
| um how many days of casual leave do i get | how many days of casual leave do i get | leave_policy.docx | leave_policy.docx | ✔ |
| how do i factory reset the thermostat | how do i factory reset the thermostat | thermostat_t2_user_manual.pdf | thermostat_t2_user_manual.pdf | ✔ |
| what is the upi daily limit | what is the upi daily limit | credit_card_terms.docx | savings_account_guide.pdf | ✘ |
| uh what's the annual fee for the premier card | what's the annual fee for the premier card | credit_card_terms.docx | credit_card_terms.docx | ✔ |
| when is the diwali holiday | when is the diwali holiday | holiday_calendar_2026.csv | holiday_calendar_2026.csv | ✔ |
| what is the warranty on the t2 pro | what is the warranty on the t2 pro | warranty_and_returns.txt | warranty_and_returns.txt | ✔ |
| how long does a personal loan take to get disbursed | how long does a personal loan take to get disbursed | None | loans_faq.txt | ✘ |
| what is the notice period for people managers | what is the notice period for people managers | employee_handbook.pdf | employee_handbook.pdf | ✔ |
| how do i connect the t2 to wifi | how do i connect the t2 to wifi | thermostat_t2_user_manual.pdf | thermostat_t2_user_manual.pdf | ✔ |
| how much is the cheque return charge | how much is the cheque return charge | service_charges.csv | service_charges.csv | ✔ |

## 6. Query analytics and knowledge gap detection

### Recorded activity compared with actual interactions

| Measure | Actual | Recorded | |
|---|---|---|---|
| Interactions recorded | 135 | 135 | ✔ |
| Questions recorded | 136 | 136 | ✔ |
| Answered | 94 | 94 | ✔ |
| Unanswered | 34 | 34 | ✔ |
| Clarification requests | 8 | 8 | ✔ |
| Errors | 0 | 0 | ✔ |
| Voice interactions | 10 | 10 | ✔ |

### Knowledge gaps

Each unavailable question was asked twice, by two different sessions. **12 of 12** known gaps were detected, with **9** false gaps among 21 reported.

| Gap | Count | Kind | Priority | Closest document | Average best score |
|---|---|---|---|---|---|
| Can I open an NRI account? | 4 | missing_coverage | Medium | savings_account_guide.pdf | 0.445 |
| How do I block a lost credit card? | 4 | weak_coverage | Medium | credit_card_terms.docx | 0.558 |
| What is the dress code on Fridays? | 3 | missing_coverage | Medium | employee_handbook.pdf | 0.341 |
| Does AeroHome sell solar panels? | 3 | missing_coverage | Medium | troubleshooting_guide.docx | 0.4 |
| What is the fixed deposit interest rate? | 3 | missing_coverage | Medium | credit_card_terms.docx | 0.431 |
| What is the UPI daily limit? | 3 | missing_coverage | Medium | credit_card_terms.docx | 0.459 |
| Does Orbit Bank offer locker facilities? | 3 | missing_coverage | Medium | savings_account_guide.pdf | 0.516 |
| How do I apply for earned leave? | 3 | weak_coverage | Medium | leave_policy.docx | 0.523 |
| What does error code E3 mean? | 2 | missing_coverage | Low | troubleshooting_guide.docx | 0.346 |
| What is the employee stock option vesting schedule? | 2 | missing_coverage | Low | leave_policy.docx | 0.354 |
| How much is the employee referral bonus? | 2 | missing_coverage | Low | employee_handbook.pdf | 0.361 |
| What is the battery life of the AeroHome smart lock? | 2 | missing_coverage | Low | warranty_and_returns.txt | 0.38 |
| How much is the gym membership reimbursement? | 2 | missing_coverage | Low | employee_handbook.pdf | 0.386 |
| What is the price of the AeroHome video doorbell? | 2 | missing_coverage | Low | warranty_and_returns.txt | 0.433 |
| Can I pair the thermostat with a Zigbee hub? | 2 | weak_coverage | Low | thermostat_t2_user_manual.pdf | 0.49 |
| What is the difference between Basic Savings and Premium Savings? | 2 | weak_coverage | Low | savings_account_guide.pdf | 0.503 |
| What is the annual fee of the Premier card? | 2 | weak_coverage | Low | credit_card_terms.docx | 0.508 |
| What is the processing fee for a personal loan? | 2 | weak_coverage | Low | loans_faq.txt | 0.548 |
| What is the foreclosure charge for a personal loan? | 2 | weak_coverage | Low | loans_faq.txt | 0.564 |
| How long is the warranty on the T2 Pro? | 2 | weak_coverage | Low | warranty_and_returns.txt | 0.583 |
| Does Orbit Bank provide travel insurance? | 2 | missing_coverage | Low | savings_account_guide.pdf | 0.66 |

### Gap re-check after adding content

A document on fixed deposit rates (`fixed_deposit_rates.txt`) was added to the banking domain, then every gap was searched again. Fixed deposit gap now covered: **✔**. Other gaps wrongly reported as covered: **0**.

