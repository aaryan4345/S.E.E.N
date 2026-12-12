# Synthetic WhatsApp export fixtures

All files here are **synthetic test data** written for the parser test suite. Every name and
message is fictional. Some files contain invisible characters on purpose (U+202F narrow no-break
space before am/pm, U+200E left-to-right marks in iOS exports). Never add real chat exports here;
put those in `private_samples/` (gitignored).
- `ios_polls_captions_pins.txt` — iOS poll options with per-line LRM, captioned media, pinned/joined-via-link notifications out of time order (structure taken from a real export; content fictional).
