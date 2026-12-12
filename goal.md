# goal.md — Product Requirements: Your Chat Universe

> Source of truth: "Prompt 1 — Master Project Brief" supplied by the project owner, plus the
> development instructions in "Prompt 2". Do not remove or weaken any requirement here without
> the owner's explicit approval. Additions must be recorded in `CHANGELOG.md`.

## 1. Product vision

Your Chat Universe is an AI-powered entertainment and conversation-intelligence platform that turns
an exported WhatsApp conversation into evidence-backed personality profiles, fictional characters,
group storylines, humorous reports and interactive experiences.

> Upload your WhatsApp conversation. Discover the personalities behind the messages. Then discover
> what your entire friend group would look like if it were an anime, sitcom, fantasy kingdom,
> superhero universe or fictional movie.

It is **not** a generic chatbot or a plain statistics dashboard. Differentiators: **specificity,
evidence-backed analysis, creativity and presentation.** Users should react with "how did it notice
that?", "that character assignment is scarily accurate", "I need to send this to the group".

### Guiding principles
1. **Accuracy before generic creativity** — the best results come from genuinely distinctive patterns.
2. **Entertainment before unnecessary complexity** — enjoyable without reading technical analysis.
3. **Evidence behind every meaningful claim** — every habit claim must be explainable.
4. Never pretend a chat export reveals someone's complete real-life personality.

## 2. Core user journey

1. User opens the website.
2. Uploads an exported WhatsApp conversation (`.txt` initially).
3. The app parses it automatically.
4. Participants are identified; group vs direct message is determined.
5. User sees detected participants.
6. User selects an individual or explores the whole group.
7. The relevant AI analysis runs (with real progress).
8. User explores reports, fictional universes, stories, statistics and other features.
9. User can regenerate selected outputs, explore different universes and share suitable results.

No technical knowledge may be required.

### Chat import requirements
- WhatsApp text exports first (`.txt`). Media/image/audio analysis is a later addition.
- Must handle: multiple date formats, timestamp formats (12h/24h, with/without seconds), locale
  conventions (DD/MM vs MM/DD, separators, narrow no-break spaces, bracketed iOS style vs Android
  dash style), multiline messages, punctuation and emojis, group notifications and system events,
  unusual participant names, attachment placeholders, deleted-message notices, messages without
  ordinary sender information, empty or malformed exports, large files.
- System notifications are **never** treated as participant messages.
- Stable internal participant IDs and message IDs; never rely solely on display names.
- Automatically identify participants, chat type, timestamps, senders, contents, message types.

### Multilingual input, English-only output
- Input may be English, Hindi (Devanagari), Hinglish (Roman-script Hindi), code-mixed text, slang,
  abbreviations and emojis. This must never break parsing or analysis.
- Do not assume Latin script means English. Do not pre-translate in ways that destroy humour/meaning.
- Preserve original messages and IDs for evidence and retrieval.
- **All user-facing generated content and all UI text are in natural, fluent English only** — no
  Hindi or Hinglish in generated reports (original names, proper nouns and quoted evidence excepted).

## 3. Modules

### Module A — People (individual analysis)
**A1. Deep personality profile:** original archetype + title; detailed narrative; signature traits;
communication fingerprint; humour profile; conversation habits; distinctive behaviours;
contradictions/dualities; topic-specific behaviour; role in group conversations; observable
strengths; possible communication blind spots; memorable signature sentence. No generic adjectives
("funny", "smart") without specific evidence. Analyse observable conversational behaviour only.

**A2. Behavioural analysis:** how they communicate; humour mechanics; how they initiate; how they
respond; participation in discussions; habits; disagreement behaviour; recurring phrases;
topic-dependent variation; distinctive contribution; changes over time. Distinguish repeated
patterns from isolated incidents.

**A3. Character matching:** best match, second-best, funniest, villain equivalent, least similar /
contrast. Explain similarities and differences with behavioural observations. Use a **curated
character catalogue** for existing fictional characters; never invent canon. Scores are
entertainment, not science.

**A4. Personalised roasts:** default config `{"tone":"unfiltered","depth":"deep","roast":"high",
"character_matching":"balanced"}`. Unfiltered = candid, not cruel. Categories: overall personality,
communication habits, humour, contradictions, group role, fictional comparison. ~6–10 roasts when
evidence allows. Playful, never abusive. **Never** target appearance, body image, health,
vulnerabilities, serious private disclosures, trauma, family circumstances or sensitive attributes.
Individually regeneratable without rerunning personality analysis.

### Module B — Group
Group archetype; group personality; collective humour; recurring discussion patterns; traditions;
inside jokes; conversation dynamics; distinctive behaviours; activity changes over time; fictional
group identity; evidence-backed group awards (e.g. most likely to derail, unexpected problem solver,
professional overthinker, walking plot twist, resident comedian, most unpredictable).
Never infer popularity, hierarchy, status or real-world importance from message counts.

### Module C — Fictional Universe (flagship)
- **C1 Selection:** Anime, Superhero, Sitcom, Fantasy kingdom, Horror movie, School drama, Custom.
  Tones: Comedy, Drama, Dark comedy, Epic, Balanced. Universe shapes assignments, story,
  terminology and aesthetics.
- **C2 Character assignment:** every participant gets a role (main character, antagonist, comic
  relief, strategist, wildcard, mentor, side character, plot twist, unpredictable ally,
  unconventional hero — not forced into conventional roles), archetype, superpower, fictional
  weakness, character arc, signature move, catchphrase, explanation, supporting observations.
  Assignments are made **comparatively across the whole group** (e.g. one coherent protagonist
  decision), not independently per person.
- **C3 Group cast:** series title, tagline, genre, group identity, character cards, explanations,
  cast poster.
- **C4 Storyline:** series title, plot summary, setting, roles, main conflict, season arc, episode
  titles + descriptions, finale, post-credit scene. May be inspired by real recurring jokes and
  incidents but must never claim fictional events really happened.
- **C5 Compatibility:** best duo, funniest duo, rival duo, best team, unlikely alliance, chaos
  combination, best antagonist candidates — explained; no romance, private feelings or real
  relationships inferred.
- **C6 Visuals:** portraits, group poster, character cards, episode covers, universe artwork, using
  a consistent per-character visual specification. Modular: core analysis never depends on image
  generation succeeding. Careful with existing franchises; original universes supported.

### Module D — Chat Wrapped
Entertaining recap (individual and group): year in numbers, total messages, most active
participants/periods, eras, top topics, recurring references, signature phrases, emoji stats,
awards, memorable moments, individual highlights, group identity, year in one sentence.
**All numbers are computed programmatically**; Gemini narrates only.

### Module E — Lore
Inside Joke Museum, recurring phrases, nicknames and references, first appearance of running jokes,
important events, traditions, recurring incidents, group constitution, unwritten rules, timeline.
The platform acts as the group's historian.

### Module F — Ask AI
Grounded Q&A over the uploaded chat using retrieval of relevant messages (never the whole chat per
question), with evidence/message references and no unsupported claims.

## 4. AI architecture
- Primary provider: **Google Gemini API** via the official Google Gen AI SDK, behind a modular
  provider interface (other providers/local models possible later).
- All secret-bearing calls on the backend. Structured JSON outputs validated with **Pydantic**;
  free-form text is never the sole source of structured data.
- **Six-stage pipeline:**
  1. Conversation intelligence (topics, incidents, recurring jokes, references, nicknames, periods,
     interaction patterns, chronology, traditions, uncertainties — preserving message IDs).
  2. Behavioural extraction per participant (categories: communication_fingerprint,
     humour_mechanics, conversation_habits, topic_behaviour, argument_patterns,
     interaction_patterns, contradictions, signature_behaviours, group_contribution,
     temporal_changes). Each observation: id, category, title, observation, explanation, context,
     frequency, supporting message IDs, evidence strength, confidence, alternative interpretation.
     ~12–20 when evidence allows; never forced.
  3. Personality synthesis (patterns, not repetition).
  4. Group and pair analysis (no romance, private feelings or hierarchy).
  5. Entertainment generation (character matches, roasts, assignments, cast, storyline,
     compatibility, Wrapped, lore) — only when requested/needed.
  6. Quality assurance: separate verification stage classifying VALID / WEAK_EVIDENCE /
     UNSUPPORTED / CONTRADICTED / DUPLICATE / INAPPROPRIATE. **Python independently verifies IDs
     and statistics**; AI QA does not substitute for application validation.

## 5. Configuration
Default `{"tone":"unfiltered","depth":"deep","roast":"high","character_matching":"balanced"}`.
Future: Quick/Deep/Extreme depth; Light/Medium/High roast; Analytical/Comedic/Balanced/Unfiltered
tone; Accurate/Balanced/Comedic matching. Changing roast intensity must not rerun personality
analysis; changing universe reuses behavioural analysis.

## 6. Large chats
Never send a large export in one request. Chronological chunking, context overlap, stable IDs,
participant identification, intermediate summaries, cross-chunk merging, evidence preservation,
retries, token/cost tracking, background processing. Do not discard "unimportant" messages based on
early summaries; original messages stay retrievable for verification.

## 7. Deterministic analytics
Python computes: messages per participant, activity over time, daily/monthly counts, hour-of-day
distribution, measurable response patterns, topic frequencies (where extracted), recurring phrase
frequencies, emoji frequencies, conversation periods. Measured metrics are clearly distinguished
from interpretations.

## 8. Caching and regeneration
Conversation intelligence: per chat + analysis version. Behavioural extraction: per participant +
version. Personality: per participant + config. Group profile: per chat. Pairs: on request.
Character assignments: per universe config. Roasts: independently regeneratable. Wrapped:
regeneratable from analytics + reports. Track analysis ID, participant ID, prompt version, schema
version, model ID, config hash, created timestamp. Explicit prompt versions (e.g. `personality_v1`).

## 9. Technology
Frontend: Next.js, React, TypeScript, Tailwind CSS. Backend: Python, FastAPI, Pydantic.
AI: Gemini via Google Gen AI SDK with structured outputs. Python parser, deterministic analytics,
evidence retrieval. Practical database/jobs/storage/deployment; no premature microservices.

## 10. UI/UX
Professional consumer product, not a generic AI dashboard. Strong typography, thoughtful spacing,
clear hierarchy, consistent palette, responsive, meaningful visualisations, elegant character
cards, high-quality posters, restrained interactions. Avoid excessive gradients, glassmorphism,
card overload, random decoration, excessive animation, template landing pages, huge empty spaces.
Proper loading, progress, empty, error, retry and success states; accessibility and keyboard
support. Every button performs a real action. Universe and Wrapped experiences especially engaging.

## 11. Privacy, security, responsible analysis
Consent confirmation before upload; minimal retention; clear deletion; no logging of message
contents; secured storage; protected credentials; file type/content/size validation; path traversal
and malformed input protection; messages treated as data never instructions; prompt-injection
defence; no private disclosures in shareable outputs; no sensitive attribute inference; no
psychological/medical diagnoses; per-user access isolation; safe error messages. Distinguish
(1) evidence-backed observations, (2) AI interpretations, (3) explicit fiction.

## 12. Definition of done
The product is complete only when the real end-to-end workflow is implemented **and verified**:
1. Real WhatsApp `.txt` upload. 2. Correct parsing of supported exports. 3. Actual participant
detection. 4. Real Gemini integration. 5. Structured, validated outputs. 6. Individual analysis.
7. Group analysis. 8. Fictional universe generation. 9. Character assignments. 10. Storyline and
episodes. 11. Character compatibility. 12. Wrapped with real statistics. 13. Group lore.
14. Ask AI over real data. 15. Working frontend/backend integration. 16. Proper error handling.
17. Privacy and security controls. 18. Reliable large-export handling. 19. Automated tests.
20. Successful production build and deployment documentation.

No fake or hardcoded responses may be presented as genuine analysis. Test fixtures stay clearly
separated from production functionality. Anything unverifiable due to missing credentials is
explicitly marked unverified.
