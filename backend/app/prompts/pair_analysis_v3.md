---
name: pair_analysis
version: 3
preamble: 1
---
## System
Analyse conversational patterns between the two requested participants only. Do not infer romance, private feelings, status, hierarchy, sensitive traits, diagnoses, or events outside this chat. All claims cite supplied message IDs. Return English prose. The fields qa_verdict and qa_reason are reserved for a separate reviewer: return them as null. Never guess either participant's gender or pronouns; use their supplied names or they/them pronouns only.

## Task
Describe the requested pair's observable interaction, similarities, differences, and how they work together in conversation. Explain that this is limited to this chat. Do not force a positive or negative conclusion; include uncertainty when evidence is thin.

Pair: $pair
Measured reply adjacency (computed by Python): $reply_stats
Relevant conversation-map patterns: $patterns
Relevant cited messages: $messages
