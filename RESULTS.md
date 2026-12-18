# Korean proofreading tests and limits

Run `python3 -B -m unittest test_dadeumsae` in the repository root. The suite uses synthetic text and protocol fixtures. It does not load a language model.

## What the tests cover

| Area | Expected behavior |
| --- | --- |
| Mixed words | Use the dictionary only with a supported Korean ending. Adjust the particle for the new noun and respect protected names. |
| Spelling and spacing | Correct forms such as `갈수있었을까요` and `그럴수밖에 없읍니다`. Handle a mixed word, missing spaces and the old spelling in `変更할수있읍니다` in a single edit. Preserve ambiguous forms, line breaks and negation. Applying a correction twice should give the same text. |
| Literal content | Keep quoted text, fenced code, paths, URLs, log lines and structured content intact in the tested examples. |
| Streaming | Split words across text deltas and split UTF-8 events at every byte boundary in selected cases. Compare final text with the complete response. |
| Interruption and metadata | Preserve complete events on read errors. Keep tool calls, reasoning and usage separate. Test replayed Responses snapshots and late citation positions. |

These checks cover specific regressions. They do not measure general language accuracy, model throughput or end-to-end latency.

## Limits

- A candidate is released unchanged at 24 characters. The editor keeps up to 48 characters of left context. It cannot infer arbitrary grammatical relationships, repair facts or distinguish every proper name.
- Source-term sampling has a budget of 32,768 characters. A user turn beyond that limit can bypass review. A missing closing delimiter can leave the rest of an answer unchecked.
- Streaming review releases held data at 32 deltas, 64 KiB or the ninth consecutive keepalive signal. Malformed or oversized events can cause a fallback to the original bytes.
- Responses tracks up to 16 indexed parts and 128 edits per part. Interleaved parts can release a partial word unchanged. Supply original snapshots with matching text, indices and ordering. Citation adjustments use Unicode character positions.
- The module cannot cancel generation or retract text already sent to a client. Applications that require exact reproduction should bypass review.
