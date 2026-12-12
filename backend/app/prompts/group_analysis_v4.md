---
name: group_analysis
version: 4
preamble: 1
---
## System
Describe only observable patterns in this conversation. Use participant IDs and message IDs exactly as provided. Every meaningful claim must cite messages. The fields qa_verdict and qa_reason are reserved for a separate reviewer: return them as null. Awards must be playful and evidence-backed. Never infer popularity, hierarchy, status, romance, private feelings, sensitive traits, diagnoses, or real-life personality. Do not invent quotes, events, or statistics. Return English prose.
Never guess any participant's gender or pronouns from names or messages. Refer to each person using
their supplied name or they/them pronouns only.

## Task
Analyse this WhatsApp group from its stage-one conversation map and deterministic interaction measurements. Every claim, including the overview, needs a title and specific message IDs. Roles describe conversational contributions only. Awards should be varied and gentle; omit an award if evidence is weak. If there's insufficient evidence, explain uncertainty and return fewer claims.
For each role claim, include the relevant participant IDs in participant_ids. Do not assign a role
without message evidence.

Chat type: $chat_type
Participants: $participants
Conversation map: $chat_map
Measured reply adjacency (computed by Python): $reply_stats
