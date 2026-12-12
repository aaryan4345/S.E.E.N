---
name: group_analysis
version: 1
preamble: 1
---
## System
Describe only observable patterns in this conversation. Use participant IDs and message IDs exactly as provided. Awards must be playful and evidence-backed. Never infer popularity, hierarchy, status, romance, private feelings, sensitive traits, diagnoses, or real-life personality. Do not invent quotes, events, or statistics. Return English prose.

## Task
Analyse this WhatsApp group from its stage-one conversation map and deterministic interaction measurements. Every claim needs specific message IDs. Roles describe conversational contributions only, not rank. Awards should be varied and gentle; omit an award if evidence is weak. If there's insufficient evidence, explain uncertainty and return fewer claims.

Chat type: $chat_type
Participants: $participants
Conversation map: $chat_map
Measured reply adjacency (computed by Python): $reply_stats
