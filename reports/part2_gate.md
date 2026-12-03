# Part 2, Step 2: easy-case gate

Can Jev tell the same person from a different one on the three easy clips? Each pair is two cut-outs side by side (left: before, right: after), and Jev is asked: "The left picture and the right picture each show one person. Is it the same person in both pictures?"

- **same:** the last 5 views before the person disappeared against the first 5 after they came back (0.25 s apart)
- **different:** the other person at the same "before" moments against the same "after" views
- Views whose cut-out also holds more than 25% of someone else are skipped, so each picture shows one person, as the prompt says (in e2 the two walk side by side from 2.5 to 4.6 s).
- Pairs from one reappearance are correlated: this is 3 events, not 130 independent tests.

## Result: **FAIL**

Pass rule (fixed in the plan before any result was seen):

- FAIL same pairs right at 0.5: 54% (need at least 90%)
- ok   different pairs right at 0.5: 100% (need at least 90%)
- ok   different pairs at 0.7 or above: 0 (at most 2)
- FAIL e1_behind_stack: same 45%, different 100% (each at least 80%)
- ok   e2_crossing: same 100%, different 100% (each at least 80%)
- FAIL e3_leave_return: same 5%, different 100% (each at least 80%)

## Per clip

| Clip | Kind | Pairs | Right at 0.5 | Median P(same) | Lowest | Highest |
|---|---|---|---|---|---|---|
| e1_behind_stack | same | 20 | 9/20 | 0.41 | 0.08 | 0.81 |
| e1_behind_stack | different | 20 | 20/20 | 0.05 | 0.04 | 0.07 |
| e2_crossing | same | 25 | 25/25 | 0.88 | 0.84 | 0.90 |
| e2_crossing | different | 25 | 25/25 | 0.08 | 0.04 | 0.13 |
| e3_leave_return | same | 20 | 1/20 | 0.34 | 0.11 | 0.58 |
| e3_leave_return | different | 20 | 20/20 | 0.05 | 0.03 | 0.09 |

## Wrong at 0.5 (30)

| Clip | Kind | Who | Before (s) | After (s) | P(same) | Picture |
|---|---|---|---|---|---|---|
| e1_behind_stack | same | A then A | 1.54 | 4.62 | 0.38 | [picture](failures/part2_gate/e1_behind_stack__same__37-111.jpg) |
| e1_behind_stack | same | A then A | 1.79 | 4.62 | 0.14 | [picture](failures/part2_gate/e1_behind_stack__same__43-111.jpg) |
| e1_behind_stack | same | A then A | 2.04 | 4.62 | 0.23 | [picture](failures/part2_gate/e1_behind_stack__same__49-111.jpg) |
| e1_behind_stack | same | A then A | 2.04 | 5.12 | 0.42 | [picture](failures/part2_gate/e1_behind_stack__same__49-123.jpg) |
| e1_behind_stack | same | A then A | 2.04 | 5.38 | 0.41 | [picture](failures/part2_gate/e1_behind_stack__same__49-129.jpg) |
| e1_behind_stack | same | A then A | 2.29 | 4.62 | 0.17 | [picture](failures/part2_gate/e1_behind_stack__same__55-111.jpg) |
| e1_behind_stack | same | A then A | 2.29 | 4.88 | 0.40 | [picture](failures/part2_gate/e1_behind_stack__same__55-117.jpg) |
| e1_behind_stack | same | A then A | 2.54 | 4.62 | 0.19 | [picture](failures/part2_gate/e1_behind_stack__same__61-111.jpg) |
| e1_behind_stack | same | A then A | 2.54 | 4.88 | 0.14 | [picture](failures/part2_gate/e1_behind_stack__same__61-117.jpg) |
| e1_behind_stack | same | A then A | 2.54 | 5.12 | 0.09 | [picture](failures/part2_gate/e1_behind_stack__same__61-123.jpg) |
| e1_behind_stack | same | A then A | 2.54 | 5.38 | 0.08 | [picture](failures/part2_gate/e1_behind_stack__same__61-129.jpg) |
| e3_leave_return | same | A then A | 1.71 | 5.75 | 0.36 | [picture](failures/part2_gate/e3_leave_return__same__41-138.jpg) |
| e3_leave_return | same | A then A | 1.71 | 6.00 | 0.38 | [picture](failures/part2_gate/e3_leave_return__same__41-144.jpg) |
| e3_leave_return | same | A then A | 1.71 | 6.25 | 0.44 | [picture](failures/part2_gate/e3_leave_return__same__41-150.jpg) |
| e3_leave_return | same | A then A | 1.71 | 6.50 | 0.46 | [picture](failures/part2_gate/e3_leave_return__same__41-156.jpg) |
| e3_leave_return | same | A then A | 1.71 | 6.75 | 0.37 | [picture](failures/part2_gate/e3_leave_return__same__41-162.jpg) |
| e3_leave_return | same | A then A | 1.96 | 6.00 | 0.41 | [picture](failures/part2_gate/e3_leave_return__same__47-144.jpg) |
| e3_leave_return | same | A then A | 1.96 | 6.25 | 0.44 | [picture](failures/part2_gate/e3_leave_return__same__47-150.jpg) |
| e3_leave_return | same | A then A | 1.96 | 6.50 | 0.45 | [picture](failures/part2_gate/e3_leave_return__same__47-156.jpg) |
| e3_leave_return | same | A then A | 1.96 | 6.75 | 0.30 | [picture](failures/part2_gate/e3_leave_return__same__47-162.jpg) |
| e3_leave_return | same | A then A | 2.21 | 5.75 | 0.33 | [picture](failures/part2_gate/e3_leave_return__same__53-138.jpg) |
| e3_leave_return | same | A then A | 2.21 | 6.00 | 0.23 | [picture](failures/part2_gate/e3_leave_return__same__53-144.jpg) |
| e3_leave_return | same | A then A | 2.21 | 6.25 | 0.17 | [picture](failures/part2_gate/e3_leave_return__same__53-150.jpg) |
| e3_leave_return | same | A then A | 2.21 | 6.50 | 0.30 | [picture](failures/part2_gate/e3_leave_return__same__53-156.jpg) |
| e3_leave_return | same | A then A | 2.21 | 6.75 | 0.14 | [picture](failures/part2_gate/e3_leave_return__same__53-162.jpg) |
| e3_leave_return | same | A then A | 2.46 | 5.75 | 0.46 | [picture](failures/part2_gate/e3_leave_return__same__59-138.jpg) |
| e3_leave_return | same | A then A | 2.46 | 6.00 | 0.25 | [picture](failures/part2_gate/e3_leave_return__same__59-144.jpg) |
| e3_leave_return | same | A then A | 2.46 | 6.25 | 0.17 | [picture](failures/part2_gate/e3_leave_return__same__59-150.jpg) |
| e3_leave_return | same | A then A | 2.46 | 6.50 | 0.11 | [picture](failures/part2_gate/e3_leave_return__same__59-156.jpg) |
| e3_leave_return | same | A then A | 2.46 | 6.75 | 0.14 | [picture](failures/part2_gate/e3_leave_return__same__59-162.jpg) |

Jev calls this run: 102 new (0 failed), cost $0.0058. Every answer is cached; re-running rebuilds this report with no calls.
All answers: `reports/part2_gate.csv`.
