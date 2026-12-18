# 다듬새 · Dadeumsae

A small Python module for reviewing Korean answers in memory. It corrects selected spelling and spacing errors, adjusts Korean particles after a replacement, and translates known foreign words when the Korean ending makes the intended reading clear. It uses the standard library, makes no model calls and saves no drafts.

## Installation

Install the tagged source with Python 3.9 or later.

```sh
python -m pip install https://github.com/renovys/dadeumsae/archive/refs/tags/v0.1.0.zip
```

To install from a checkout, run `python -m pip install .`. You can also copy [dadeumsae.py](dadeumsae.py) into your application. The module runs on Python 3.8 or later and has no runtime dependencies.

## Plain text

```python
from dadeumsae import proofread

assert proofread("승인이 必要합니다.") == "승인이 필요합니다."
assert proofread("일정을 変更할수밖에 없읍니다.") == "일정을 변경할 수밖에 없습니다."
assert proofread("일정을 変更할수있읍니다.") == "일정을 변경할 수 있습니다."
assert proofread("처리할수도있겠네요.") == "처리할 수도 있겠네요."
assert proofread("그럴거에요.") == "그럴 거예요."
assert proofread("세금은 included되요.") == "세금은 포함돼요."
assert proofread("people을 확인하세요.", keep={"people"}) == "people을 확인하세요."
```

Use `keep` for case-sensitive names or foreign terms that should survive dictionary replacement. Unknown words and ambiguous endings usually pass through. A word list cannot distinguish every product name from ordinary prose.

## Text arriving in chunks

Use a fresh editor for each answer. A partial word can stay buffered until the next chunk. Call `flush(check=True)` once after a successful end.

```python
from dadeumsae import Prose

editor = Prose()
answer = "".join(editor.feed(chunk) for chunk in ["처리할", "수도있", "겠네요"])
assert answer + editor.flush(check=True) == "처리할 수도 있겠네요"
```

## JSON and streaming responses

Use one reviewer per response. Pass the original request and select `"chat"` for Chat Completions, `"messages"` for Messages or `"responses"` for Responses. For a successful, uncompressed JSON response, pass the original bytes to `reviewer.completed(body)` and recompute the HTTP content length if the bytes change.

```python
from http.client import HTTPException
from dadeumsae import review_for

def review_body(request, body):
    reviewer = review_for("chat", request)
    return body if reviewer is None else reviewer.completed(body)

def review_stream(request, chunks):
    reviewer = review_for("chat", request)
    if reviewer is None:
        yield from chunks
        return
    try:
        for chunk in chunks:
            if data := reviewer.feed(chunk):
                yield data
    except (OSError, HTTPException):
        if data := reviewer.interrupted():
            yield data
        raise
    if data := reviewer.feed(b"", eof=True):
        yield data
```

Supply UTF-8 server-sent events with one `data:` line per event. Flush only at normal EOF. On read failure, drain complete events with `interrupted()` and propagate the error. The reviewer can move text between consecutive deltas and reserialize changed frames. Token usage still describes the original generation.

`review_for` checks the latest user turn for Hangul or an explicit Korean selection. It skips common translation and copy requests, structured output, multiple choices, token probabilities, other requested languages and explicit opt-outs. It samples recent user, assistant and tool text to protect source terms. Pass `keep` to protect additional terms.

The reviewer edits visible answer text. It leaves reasoning and tool arguments alone. Protection for code, quotes, identifiers and URLs is heuristic. Bypass review for verbatim copies, translations, code generation, mixed-language tasks, signed output or applications that require the original offsets. See [tests and limits](RESULTS.md).

## Scope

Dadeumsae started from the standalone Korean proofreader in PreonStar Korean Filter. The distribution and import name are now `dadeumsae`. The four entry points are `proofread`, `Prose`, `ProseReview` and `review_for`. It does not detect repetition, stop generation or require a specific inference server.

## Tests and license

Run `python3 -B -m unittest test_dadeumsae` or `make test`. No model, API credentials or network connection are needed. Distributed under the [MIT license](LICENSE).
