# Milestone 4 Optimisation Results

60 labelled questions over three domains, searched without a domain filter. Hit rate counts answerable questions whose expected passage is kept; unavailable questions should keep nothing.

## 1. Baseline and final configuration

| Setting | Chunks | Hit rate | Top-1 | MRR | Unavailable refused | Kept per question | Search ms |
|---|---|---|---|---|---|---|---|
| Milestone 3 baseline | 103 | 91.7% | 79.2% | 0.854 | 75.0% | 2.31 | 287.1 |
| Final | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.27 | 287.1 |

Baseline: {'size': 800, 'overlap': 120, 'min_score': 0.45, 'lexical': 0.0, 'cutoff': 9.0}. Final: {'size': 800, 'overlap': 120, 'min_score': 0.45, 'lexical': 0.1, 'cutoff': 0.3}.

## 2. Chunk size and overlap

| Setting | Chunks | Hit rate | Top-1 | MRR | Unavailable refused | Kept per question | Search ms |
|---|---|---|---|---|---|---|---|
| size 400, overlap 60 | 124 | 93.8% | 85.4% | 0.896 | 75.0% | 2.5 | 280.4 |
| size 400, overlap 120 | 125 | 95.8% | 85.4% | 0.906 | 75.0% | 2.58 | 285.3 |
| size 400, overlap 200 | 128 | 97.9% | 87.5% | 0.924 | 75.0% | 2.6 | 285.2 |
| size 600, overlap 60 | 107 | 91.7% | 85.4% | 0.885 | 75.0% | 2.29 | 293.6 |
| size 600, overlap 120 | 107 | 91.7% | 85.4% | 0.885 | 75.0% | 2.21 | 287.5 |
| size 600, overlap 200 | 107 | 91.7% | 85.4% | 0.885 | 75.0% | 2.21 | 292.6 |
| size 800, overlap 60 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.27 | 306.9 |
| size 800, overlap 120 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.27 | 287.1 |
| size 800, overlap 200 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.27 | 292.8 |
| size 1200, overlap 60 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.27 | 307.2 |
| size 1200, overlap 120 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.27 | 321.1 |
| size 1200, overlap 200 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.27 | 338.8 |

Best combination in this sweep: size 400, overlap 200.

## 3a. Similarity threshold

| Setting | Chunks | Hit rate | Top-1 | MRR | Unavailable refused | Kept per question | Search ms |
|---|---|---|---|---|---|---|---|
| min_score = 0.35 | 103 | 97.9% | 89.6% | 0.938 | 8.3% | 3.56 | 287.1 |
| min_score = 0.4 | 103 | 95.8% | 87.5% | 0.917 | 50.0% | 2.81 | 287.1 |
| min_score = 0.45 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.27 | 287.1 |
| min_score = 0.5 | 103 | 87.5% | 83.3% | 0.854 | 83.3% | 1.62 | 287.1 |
| min_score = 0.55 | 103 | 66.7% | 64.6% | 0.656 | 91.7% | 1.0 | 287.1 |

## 3b. Lexical re-ranking weight

| Setting | Chunks | Hit rate | Top-1 | MRR | Unavailable refused | Kept per question | Search ms |
|---|---|---|---|---|---|---|---|
| lexical = 0.0 | 103 | 91.7% | 79.2% | 0.854 | 75.0% | 2.27 | 287.1 |
| lexical = 0.05 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.27 | 287.1 |
| lexical = 0.1 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.27 | 287.1 |
| lexical = 0.2 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.27 | 287.1 |

## 3c. Relative cutoff (0 to 9; 9 = off)

| Setting | Chunks | Hit rate | Top-1 | MRR | Unavailable refused | Kept per question | Search ms |
|---|---|---|---|---|---|---|---|
| cutoff = 9.0 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.31 | 287.1 |
| cutoff = 0.4 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.31 | 287.1 |
| cutoff = 0.3 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.27 | 287.1 |
| cutoff = 0.2 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 2.15 | 287.1 |
| cutoff = 0.15 | 103 | 91.7% | 85.4% | 0.885 | 75.0% | 1.96 | 287.1 |

## 4. Confidence calibration

| Best score | Questions | Expected passage kept |
|---|---|---|
| below 0.45 | 3 | 100.0% |
| 0.45 to 0.55 | 11 | 100.0% |
| 0.55 to 0.65 | 17 | 100.0% |
| 0.65 and above | 17 | 100.0% |

Confidence levels: High at 0.65 and above, Medium at 0.55 and above, Low below.

## 5. Answer prompt: before and after

| Prompt | Correct and grounded | Average words | Average latency (ms) |
|---|---|---|---|
| Milestone 3 prompt | 83.3% | 38.3 | 1184.2 |
| Final prompt | 88.9% | 40.2 | 1998.7 |

