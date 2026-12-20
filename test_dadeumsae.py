"""Synthetic text, transport and bypass cases for the optional reviewer."""

import json
import unittest
from decimal import Decimal

from dadeumsae import Prose, ProseReview, _output_request, proofread, review_for

SSE_STOP = 'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n'
SSE_DONE = "data: [DONE]\n\n"


def event(text):
    return (
        "data: "
        + json.dumps(
            {"id": "m", "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]},
            ensure_ascii=False,
        )
        + "\n\n"
    )


def visible(raw):
    data = [x[5:].strip() for x in raw.decode().splitlines() if x.startswith("data:")]
    assert data[-1] == "[DONE]"
    return "".join(json.loads(x)["choices"][0]["delta"].get("content", "") for x in data[:-1])


def _frame(obj):
    return ("event: " + obj["type"] + "\ndata: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode()


def _frames(data):
    return [json.loads(s[5:]) for s in data.splitlines() if s.startswith(b"data:")]


# 추가 예문과 겹치지 않는 앞말, 서술어, 문장 경계를 구현 변경 전에 고정한다.
GENERALIZATION = {
    "새 동사": "꺼낼 던질 묶을 칠할 달릴 흔들 기댈 좁힐 비울 넘길".split(),
    "불규칙과 준말": "물을 지을 나을 더울 도울 들을 그을 부를 모를 쓸".split(),
    "높임": "계실 주무실 드실 오실 여쭤볼 보내실 건네실 알아보실 일어나실 걸으실".split(),
}
INFLECTIONS = (
    ("수있나요?", " 수 있나요?"),
    ("수는없겠죠.", " 수는 없겠죠."),
    ("수가없었어요!", " 수가 없었어요!"),
    ("수도 있겠어요.", " 수도 있겠어요."),
    (" 수없습니다.", " 수 없습니다."),
    ("수 밖에는 없어요…", " 수밖에는 없어요…"),
    ("수밖에없읍니까?", " 수밖에 없습니까?"),
    ("거에요.", " 거예요."),
)
PRESERVATION = {
    "명사와 조사": (
        "실수가 있습니다.", "작은 말실수도 있었어요.", "실수는 없다.", "필수가 아닙니다.",
        "갈수 대책", "갈수는 가뭄을 뜻한다.", "분할수와 표본 수", "외출할 수도사",
        "유실수가 자랍니다.", "갈수도 문제예요.", "수도 요금은 올랐다.", "서울 수도권",
    ),
    "인명과 지명": (
        "김철수가 왔다.", "철수는 어디 있나요?", "안철수도 있습니다.", "김철수",
        "서울 거예요.", "김철 거에요.", "독일 수도", "서울 수 있어요?",
        "철수있어요?", "배철수도있나요?", "김철수가없어요.", "김영실 수업",
    ),
    "전문 용어와 동음이의어": (
        "실수있어요.", "말실수가있습니다.", "필수는있습니다.", "대수적 실수와 유리수",
        "철거예요.", "별거예요.", "건물 철거에요.", "별거에요.", "실거래가",
        "수도관을 고친다.", "결합할수록", "측정할 수치",
    ),
    "불완전한 문맥과 부정": (
        "모를수", "모를수도", "흔들수록", "주무실수밖에 있어요.", "불거진 문제",
        "비울수있나요청서", "내일. 수있나요?", "물을\n수없습니다.", "지을\t거에요.",
        "꺼낼 것이 없다.", "꺼낼것입니다.", "꺼낼거래요.",
    ),
    "원문과 식별자": (
        "“비울수없어요.”", "‘팔수있어요’", "`모를거에요`", "    계실수없어요.\n",
        "https://example.test/묶을수있어요", "파일_꺼낼수있어요", "보내실거에요.json",
        '{"text":"던질수도있어요"}', "v2묶을수있어요", "a.b/묶을수있어요", "#들어갈수있어요",
        "문서.꺼낼수있어요",
    ),
}


def contrast_examples():
    """교정, 올바른 표기, 의도적으로 손대지 않을 표기를 분리한다."""
    for group, modifiers in GENERALIZATION.items():
        for modifier in modifiers:
            for wrong, right in INFLECTIONS:
                src, dst = "다시 " + modifier + wrong, "다시 " + modifier + right
                yield group, src, dst
                yield "정상 표기", dst, dst
    for group, examples in PRESERVATION.items():
        for text in examples:
            yield group, text, text


def tag_examples():
    """태그 안과 바로 뒤에 같은 문장을 넣어 과잉 교정과 교정 누락을 함께 찾는다."""
    text, fixed = "넘길수없어요. ", "넘길 수 없어요. "
    for name in ("think", "thinking", "analysis", "reasoning", "code", "pre", "script", "style"):
        end = "</" + name.upper() + "\n\t>"
        for attributes in (
            "", "\n  title='a > b < c' hidden", ' data-msg="</' + name + '> 지금 되요. "',
            ' data-id=' + "a" * 96 + ' title="x/y"', "\tdata-q='나\n\" > 너' ",
        ):
            opening = "<" + name.title() + attributes
            literal = opening + ">" + text + end
            yield literal + text, literal + fixed
            yield opening + "/>" + text, opening + "/>" + fixed
        if name in ("script", "style"):
            inside = 'x = "<' + name + '>"; /* <!-- */ '
        else:
            inside = "<" + name + " title='>'>" + text + end
        literal = "<" + name + ">" + inside + text + end
        yield literal + text, literal + fixed
    for literal in (
        "<!-- <think> " + text + " -->",
        "<think><!-- </think> -->" + text + "</think>",
        "<pre><code data-x='</pre>'>" + text + "</code>" + text + "</pre>",
        '<analysis><script>x = "</analysis>";</script>' + text + "</analysis>",
        "<think><think />" + text + "</think>",
        "<pre data-path=/a/b/>" + text + "</pre>",
        "<code data-path=/a/b/ />",
        "<think>그는'</think>'라고 했다. " + text + "</think>",
        "<think>비교 x < y && y > z." + text + "</think" + " " * 128 + ">",
        "<thinking></thinking-other></think></thinking x>" + text + "</thinking>",
        "<reasoning>\n~~~\n</reasoning>\n~~~\n" + text + "</reasoning>",
        '<think>예시 "</think>" 또는 `</think>`. ' + text + "</think>",
        "~~~\n<code title='>'> " + text + "\n~~~\n",
        "`<think>` ", "‘<think> " + text + "’ ", "> <code> " + text + "\n",
        "<pre>" * 64 + "</pre>" * 63 + text + "</pre>",
    ):
        yield literal + text, literal + fixed
    for prose in (
        "a < b > c ", "n<10, n>2 ", "x<code && y>0 ", "a <pre + 1 > b ",
        "a <think - b > c ", "x<pre / 10 > y ", "a <code % n > 1 ",
        "<thinker> ", "<code-sample> ", "<pre:other> ", "그냥 글입니다. ",
    ):
        yield prose + text, prose + fixed
    for unfinished in (
        "<code ", "<analysis\nlabel='닫히지 않은 > ", '<think title="잘림 </think> ',
        "<think>아직 </think ", "<pre><pre></pre> ", "<!-- ", "<script></scriptX> ",
        "<style>/* 끝 */</style/> ", "<reasoning> 아직 </reasoning data=x> ",
    ):
        yield unfinished + text, unfinished + text


def _request(kind):
    key = "input" if kind == "responses" else "messages"
    return {key: [dict(role="user", content="다음 절차를 알려 주세요.")]}


def _body(kind, text):
    if kind == "chat":
        message = dict(role="assistant", content=text)
        return dict(choices=[dict(index=0, message=message, finish_reason="stop")])
    if kind == "messages":
        return dict(role="assistant", content=[dict(type="text", text=text)], stop_reason="end_turn")
    item = dict(type="message", role="assistant", content=[dict(type="output_text", text=text)])
    return dict(status="completed", output=[item])


def _stream(kind, chunks):
    if kind == "chat":
        return ("".join(map(event, chunks)) + SSE_STOP + SSE_DONE).encode()
    if kind == "messages":
        frames = [dict(type="content_block_delta", index=0, delta=dict(type="text_delta", text=s)) for s in chunks]
        frames.append(dict(type="content_block_stop", index=0))
    else:
        index = dict(output_index=0, content_index=0)
        frames = [dict(type="response.output_text.delta", delta=s, **index) for s in chunks]
        frames.append(dict(type="response.output_text.done", text="".join(chunks), **index))
    return b"".join(map(_frame, frames))


def _visible(kind, wire):
    if kind == "chat":
        return visible(wire)
    *frames, stop = _frames(wire)
    if kind == "messages":
        assert stop["type"] == "content_block_stop"
        return "".join(f["delta"]["text"] for f in frames)
    text = "".join(f["delta"] for f in frames)
    assert stop["text"] == text
    return text


def list_fence_examples():
    """제보된 목록 표식 5종과 표식 없는 문단의 교정 범위를 대조한다."""
    for prefix in ("", "- ", "+ ", "* ", "1. ", "2) "):
        pad = " " * len(prefix)
        for fence in ("~~~", "```"):
            for comment in ("", pad + "# " + fence + "\n"):
                code = prefix + fence + "python\n" + comment + pad + "# 나중에 고칠수있어요.\n"
                code += pad + fence + "\n\n"
                yield code + "다시 맡길수있어요.", code + "다시 맡길 수 있어요."


def list_fence_controls():
    """표식, 구분자, 안쪽 문구와 뒤 문장을 바꾼 별도 정답이다."""
    after, fixed = "이제 던질수있어요.", "이제 던질 수 있어요."
    for prefix in (" + ", "0) ", "  + ", "12)  ", "   123456789.    ", "- 10. ", "1. * 27) "):
        pad = " " * len(prefix)
        for fence, language in (("~~~~", "c++"), ("````", " objective-c {#src}")):
            start = prefix + fence + language + " \t\r\n"
            inside = pad + "이건 넘길수없어요. " + fence + "\r\n"
            for extra in ("", "   "):
                code = start + inside + pad + extra + fence + fence[0] + "\t \r\n"
                yield code + after, code + fixed
    for prefix in (
        "1. ", "12) ", "- ", "* 좋아요~~~ ", "+ ~~취소~~ ", "- ^^~~ ", "설명 - ~~~ ", "지난 12. ~~~ ",
        "3.14 ~~~ ", "12.3) ~~~ ", "1)~~~ ", "-- ~~~ ", "-     ~~~ ", "1234567890. ~~~ ", "１. ~~~ ",
        "가" * 50 + "- " * 24 + "~~~ ", "- \\~~~ ", "- `넘길수없어요.` ", "- ```넘길수없어요.``` ",
        "+ “넘길수없어요.” ", "2. <code>넘길수없어요.</code> ", "> - ~~~ 넘길수없어요.\n",
    ):
        yield prefix + after, prefix + fixed


def dollar_examples():
    """가격과 수식 뒤의 마지막 문장만 교정한다."""
    for prefix in (
        "수수료는 $20입니다. ", "입장권은 US$19.99예요. ", "합계는 $1,250.50입니다. ",
        "월 $20에 시작하면 ", "요금은 $20입니다. $x + y = 5$ ", r"할인가는 \$20입니다. ",
        "$$ x = 나중에 고칠수있어요. $$ ",
        "$$\nx = 나중에 고칠수있어요.\n$$\n", "$$\r\nx = 나중에 고칠수있어요.\r\n$$\r\n",
        "범위는 $20에서 $50입니다. ", "$x = 나중에 고칠수있어요. $ ", "$20 + x = 나중에 고칠수있어요. $ ",
        r"\[x = 나중에 고칠수있어요.\] ", "“가격은 $20입니다. 나중에 고칠수있어요.” ",
        "`가격은 $20입니다. 나중에 고칠수있어요.` ", "",
    ):
        yield prefix + "나중에 고칠수있어요.", prefix + "나중에 고칠 수 있어요."


class LiteralBoundaryTests(unittest.TestCase):
    kinds = ("chat", "messages", "responses")

    def check_text(self, source, target):
        self.assertEqual(proofread(source), target)
        self.assertEqual(proofread(target), target)
        editor = Prose(record=True)
        self.assertEqual("".join(map(editor.feed, source)) + editor.flush(check=True), target)
        for kind in self.kinds:
            raw = json.dumps(_body(kind, source), ensure_ascii=False).encode()
            checked = ProseReview(kind).completed(raw)
            self.assertEqual(json.loads(checked), _body(kind, target))
            wire = _stream(kind, list(source))
            output = ProseReview(kind).feed(wire, eof=True)
            self.assertEqual(_visible(kind, output), target)
            if source == target:
                self.assertEqual((checked, output), (raw, wire))


class LiteralTagQuoteTests(LiteralBoundaryTests):
    after, fixed = " 이제 맡길수있어요.", " 이제 맡길 수 있어요."

    def test_escaped_quote_symbol(self):
        for quote in "\"'":
            for n in (1, 2, 3, 47, 48, 49, 50, 97):
                with self.subTest(quote=quote, slashes=n):
                    literal = "<think>기호 " + "\\" * n + quote + "를 표시합니다. 지금 갈수있어요. </think>"
                    if n % 2 == 0:
                        self.check_text(literal + self.after, literal + self.after)
                        literal += " 지금 갈수있어요. " + quote + "</think>"
                    self.check_text(literal + self.after, literal + self.fixed)

    def test_tag_quote_context(self):
        for literal in (
            r"<pre>문자 \'는 그대로 둡니다. '</pre>' 지금 갈수있어요. </pre>",
            r'<analysis>부호 \"를 적습니다. “</analysis>” 지금 갈수있어요. </analysis>',
            r'<code>따옴표 \"를 씁니다. <!-- </code> --> 지금 갈수있어요. </code>',
            r'<think>기호 \"를 적고 <pre title="</think>">지금 갈수있어요.</pre> 지금 갈수있어요. </think>',
            r'<code>"기호 \"를 표시합니다. </code> 지금 갈수있어요. " </code>',
            r'<code>print(\"를 삭제하면 </code> 지금 갈수있어요. ") </code>',
            r'<think>방문자 \"은 호수입니다. </think> 지금 갈수있어요. " </think>',
            r'<think>기호 \"를테면 </think> 지금 갈수있어요. " </think>',
            r'<think>기호 \"를 </think> 지금 갈수있어요. " </think>',
            r'<think>기호 \"</think> 지금 갈수있어요. " </think>',
            r'<think>기호 \"를 적습니다. "</think>" 지금 갈수있어요. </think>',
            r'<code>기호 \"를 쓰고 \"</code> 지금 갈수있어요. " </code>',
        ):
            with self.subTest(literal=literal):
                self.check_text(literal + self.after, literal + self.fixed)
        for literal in (
            r'<think>기호 \"를 표시합니다. 지금 갈수있어요. </think ',
            r'<think>기호 \"예시 </think> 지금 갈수있어요. \"',
            r"<code>기호 \"를 쓰고 \'</code> 지금 갈수있어요. \' </code>",
            r'<think>기호 \"를 표시합니다. "</think> 지금 갈수있어요.',
        ):
            with self.subTest(literal=literal):
                self.check_text(literal + self.after, literal + self.after)


    def test_incomplete_symbol_quote_examples(self):
        for quote in "\"'":
            mark = "\\" + quote
            for tag in ("think", "analysis", "code", "pre", "thinking", "reasoning"):
                for phrase in ("삭제하면", "고친 뒤"):
                    with self.subTest(quote=quote, tag=tag, phrase=phrase):
                        literal = (
                            f"<{tag}>기호 {mark}를 {phrase} </{tag}> 지금 갈수있어요. "
                            f"{mark} 지금 갈수있어요. </{tag}>"
                        )
                        self.check_text(literal + self.after, literal + self.fixed)

    def test_symbol_example_close_with_particle(self):
        for quote in "\"'":
            mark = "\\" + quote
            for tail in ("라고", "를"):
                with self.subTest(quote=quote, tail=tail):
                    literal = (
                        f"<think>기호 {mark}를 표시합니다. </think>{tail} "
                        f"지금 갈수있어요. {mark} 지금 갈수있어요. </think>"
                    )
                    self.check_text(literal + self.after, literal + self.fixed)

    def test_unclosed_symbol_quote_stays_protected(self):
        for quote in "\"'":
            mark = "\\" + quote
            for literal in (
                f"<think>기호 {mark}를 삭제하면 </think> 지금 갈수있어요. {mark}",
                f"<code>기호 {mark}를 삭제하면 </code> 지금 갈수있어요. {mark} 지금 갈수있어요.",
            ):
                with self.subTest(quote=quote, literal=literal):
                    self.check_text(literal + self.after, literal + self.after)


class PlainURLTests(LiteralBoundaryTests):
    def test_plain_url_boundaries(self):
        for path in ("a(foo", "?q='abc", "foo$20"):
            for sep in (" ", ", ", "。\t", "!\r\n", "\n"):
                prefix = "https://example.test/" + path + sep
                with self.subTest(prefix=prefix):
                    self.check_text(prefix + "다음은 갈수있어요.\n지금 갈수있어요.",
                                    prefix + "다음은 갈 수 있어요.\n지금 갈 수 있어요.")
        for url in (
            "주소는 http://example.test:8000/갈수있어요/a(foo",
            "안내 HTTPS://example.test?q='abc", "https://example.test/a(foo)",
            "https://example.test/?q='abc'", "https://example.test/foo$20$",
            "https://example.test/변경할수있어요?x=必要합니다",
        ):
            with self.subTest(url=url):
                self.check_text(url + " 갈수 대책과 서울 수도권.", url + " 갈수 대책과 서울 수도권.")
                self.check_text(url + " 바로 갈수있어요.", url + " 바로 갈 수 있어요.")

    def test_url_protected_contexts(self):
        url = "https://example.test/"
        inside = " 다음은 갈수있어요. "
        for literal in (
            '"' + url + "?q='abc" + inside + '"', "“" + url + "a(foo" + inside + "”",
            "(" + url + "a(foo)" + inside + ")", "[예시](" + url + 'a(foo) "' + inside + '")',
            "$x = " + url + "a(foo" + inside + "$", "$$" + url + "?q='abc\n" + inside + "$$",
            "`" + url + "foo$20" + inside + "`", "``" + url + "a(foo`" + inside + "``",
            "~~~txt\n" + url + "a(foo" + inside + "\n~~~\n", "INFO " + url + "a(foo" + inside + "\n",
            "<code>" + url + "a(foo" + inside + "</code>", "    " + url + "a(foo" + inside + "\n",
            url + 'a"' + inside + '"', url + "?q='한 줄" + inside + "'",
            url + "a(" + inside + ")", url + "foo$x =" + inside + "$",
            url + "foo$$x =\n" + inside + "$$", url + "a`예시" + inside + "`",
            url + "a<code>" + inside + "</code>", url + "a“한 줄" + inside + "”",
            url + "a(foo " + "`코드" + inside + "`", url + "?q='abc '인용" + inside + "'",
            url + "foo$20 $20 + x =" + inside + "$", "a(foo" + inside + ")",
            "id_foo$20" + inside + "$", "name@example.test/a(foo" + inside + ")",
            "id=" + url + "a(foo" + inside + ")", "x" + url + "?q='abc" + inside + "'",
            "xhttps://" + "a" * 35 + ".test/a(foo" + inside + ")",
            "https:///a(foo" + inside + ")", "https://id@example.test/a(foo" + inside + ")",
            url + "foo$20입니다." + inside + "$", url + "a(foo(두 줄)" + inside + ")",
            url + "foo$20 + x =" + inside + "$",
            url + "foo$20 위치는 foo$X =" + inside + "$", url + "foo$20 항목 1 + 2입니다.",
        ):
            with self.subTest(literal=literal):
                self.check_text(literal + " 지금 갈수있어요.", literal + " 지금 갈 수 있어요.")

    def test_close_after_url_and_spaces(self):
        for path, close in (("?q='abc", "'"), ("a(foo", ")"), ("foo$20", "$")):
            for mark in ("", ".", "?", "！"):
                literal = "https://example.test/" + path + " 지금 갈수있어요" + mark + close
                with self.subTest(literal=literal):
                    self.check_text(literal + " 다시 갈수있어요.", literal + " 다시 갈 수 있어요.")

    def test_late_url_quote(self):
        url = "https://example.test/?q='abc 지금 "
        after, fixed = " 이제 갈수있어요.", " 이제 갈 수 있어요."
        self.check_text(url + "갈수있어요.'" + after, url + "갈수있어요.'" + fixed)
        for end in ("진짜요'", "다시 한 번요!'", "맞나요?'\t", "확실해요'\n"):
            with self.subTest(end=end):
                self.check_text(url + "갈수있어요. " + end + after, url + "갈 수 있어요. " + end + fixed)
        editor = Prose()
        self.assertEqual(editor.feed(url + "갈수있어요. "), url + "갈 수 있어요. ")
        self.assertEqual(editor.feed("진짜요'"), "진짜요'")
        self.assertEqual(editor.feed(after) + editor.flush(check=True), fixed)

    def test_new_quote_after_url_sentence(self):
        before = "https://example.test/?q='abc 지금 갈수있어요. "
        corrected = before.replace("갈수있어요", "갈 수 있어요")
        for literal in (
            "'갈수있어요.'", "그는'지금 갈수있어요.'", "예:'지금 갈수있어요.'", "예:' 갈수있어요. '",
            "don't, it's fine. '갈수있어요.'", "O'Brien은 '갈수있어요.'",
            "$x = 갈수있어요.$", "`갈수있어요.'`", "(지금 갈수있어요.')",
            "<code>'갈수있어요.'</code>", "“'지금 갈수있어요.'”", "진짜요' '또 갈수있어요.'",
        ):
            with self.subTest(literal=literal):
                self.check_text(before + literal + " 이제 갈수있어요.", corrected + literal + " 이제 갈 수 있어요.")
        for start in ("'아직 ", "그는'아직 ", "예:'아직 ", "지난 줄\n한글' "):
            with self.subTest(start=start):
                self.check_text(before + start + "갈수있어요.", corrected + start + "갈수있어요.")

    def test_late_url_quote_limit(self):
        before = "https://example.test/?q='abc 지금 갈수있어요. "
        corrected = before.replace("갈수있어요", "갈 수 있어요")
        for distance in (47, 48, 49):
            end = "가" * (distance - 1) + "'"
            after = " 이제 갈수있어요."
            expected = " 이제 갈 수 있어요." if distance <= 48 else after
            with self.subTest(distance=distance):
                self.check_text(before + end + after, corrected + end + expected)
        editor = Prose()
        self.assertEqual(editor.feed(before), corrected)
        long_text = "가" * 65536
        self.assertEqual(editor.feed(long_text), long_text)
        self.assertFalse(editor.pending or editor.web_url)
        self.assertLessEqual(len(editor.left), 48)

    def test_spaced_quote_after_url_sentence(self):
        before = "https://example.test/?q='abc 지금 갈수있어요. "
        corrected = "https://example.test/?q='abc 지금 갈 수 있어요. "
        for literal in (
            "그는' 지금 갈수있어요.'", "예문' 나중에 고칠수있어요. '",
            "그가' 지금 갈수있어요.'", "그가' 지금 갈수있어요'라고 했어요.",
            "그녀는'\t지금 갈수있어요. 또 넘길수없어요.'라고 했어요.",
            "설명' 지금 갈수있어요.' '또 갈수있어요.'", "예시' 지금 갈수있어요.''또 갈수있어요.'",
            "제목' 지금 갈수있어요.' `갈수있어요.` $x = 갈수있어요.$ <code>갈수있어요.</code>",
            "그는'이제 갈수있어요.'", "그는'라고도 갈수있어요.'", "예문'... 지금 갈수있어요.'",
        ):
            with self.subTest(literal=literal):
                self.check_text(before + literal + " 이제 갈수있어요.", corrected + literal + " 이제 갈 수 있어요.")
        for start in ("제목' ", "그는'\t", "예문'  "):
            self.check_text(before + start + "갈수있어요.", corrected + start + "갈수있어요.")
        for start in ("앞 문장. ", "https://example.test/abc 앞 문장. ", "id=https://example.test/?q='abc' 앞 문장. "):
            text = start + "진짜요' 지금 갈수있어요.' "
            self.check_text(text + "이제 갈수있어요.", text + "이제 갈 수 있어요.")

    def test_late_url_quote_suffix(self):
        before = "https://example.test/?q='abc 지금 갈수있어요. "
        corrected = "https://example.test/?q='abc 지금 갈 수 있어요. "
        for end in (
            "진짜요'.", "알겠죠'!", "됩니다'，", "그래요'…", "맞습니까'？",
            "진짜요'라고 말했어요.", "끝!'이라고 했어요.", "좋아요'라며", "맞아요'라는 말",
            "그 말'이라며", "그 말'이라는 말", "표현'은", "문구'는", "문장'을", "예시'를",
            "맞아요'라고, '갈수있어요.'", "맞아요' '갈수있어요.' '넘길수없어요.'",
            "맞아요''갈수있어요.'", "맞아요' 그가'지금 갈수있어요.'", "맞아요'“갈수있어요.”",
            "맞아요'`갈수있어요.`", "맞아요'$x = 갈수있어요.$", "맞아요'<code>갈수있어요.</code>",
            "맞아요'라고 `갈수있어요.` $x = 갈수있어요.$ <code>갈수있어요.</code>",
        ):
            with self.subTest(end=end):
                self.check_text(before + end + " 이제 갈수있어요.", corrected + end + " 이제 갈 수 있어요.")
        for literal in ("그래요'이제 갈수있어요.'", "맞아요'라고만약 갈수있어요.'", "맞아요'라 갈수있어요.'"):
            self.check_text(before + literal + " 이제 갈수있어요.", corrected + literal + " 이제 갈 수 있어요.")
        editor = Prose()
        self.assertEqual(editor.feed(before), corrected)
        for ch in "맞아요'이라고 ":
            self.assertEqual(editor.feed(ch), ch)
        self.assertEqual(editor.feed("이제 갈수있어요. "), "이제 갈 수 있어요. ")

    def test_late_url_quote_window(self):
        before = "https://example.test/?q='abc 지금 갈수있어요. "
        corrected = "https://example.test/?q='abc 지금 갈 수 있어요. "
        after, fixed = " 이제 갈수있어요.", " 이제 갈 수 있어요."
        for distance in (47, 48, 49):
            for start in ("", "맞아요' "):
                pad = start.ljust(distance - 3, " ")
                literal = pad + "그는' 지금 갈수있어요.'"
                self.check_text(before + literal + after, corrected + literal + fixed)
                for suffix in (".", "라고 말했어요."):
                    end = pad + "예요'" + suffix
                    with self.subTest(distance=distance, end=end):
                        self.check_text(before + end + after, corrected + end + (fixed if distance <= 48 else after))
        editor = Prose()
        self.assertEqual(editor.feed(before), corrected)
        self.assertEqual(editor.feed("맞아요' " * 10), "맞아요' " * 10)
        self.assertFalse(editor.pending or editor.web_url)

    def test_late_url_quote_interruption(self):
        before = "https://example.test/?q='abc 지금 갈 수 있어요. "
        for middle in (["그는'", " 지금 갈수있어요.", "' "], ["맞아요'", "이", "라", "고 "]):
            chunks = [before, *middle, "이제 갈수", "있어요. "]
            for kind in self.kinds:
                with self.subTest(middle=middle, kind=kind):
                    wire = _stream(kind, chunks).replace(b"\n", b"\r\n")
                    sep = b"\r\n\r\n"
                    frames = [frame + sep for frame in wire.split(sep)[:-1]]
                    review = ProseReview(kind)
                    for frame in frames[:1 + len(middle)]:
                        self.assertEqual(review.feed(frame), frame)
                    pending = frames[1 + len(middle)]
                    self.assertEqual(review.feed(pending + frames[2 + len(middle)][:-1]), b"")
                    self.assertEqual(review.interrupted(), pending)
                    self.assertEqual(review.interrupted(), b"")
                    review = ProseReview(kind)
                    output = b"".join(review.feed(bytes([b])) for b in wire) + review.feed(b"", eof=True)
                    self.assertEqual(_visible(kind, output), before + "".join(middle) + "이제 갈 수 있어요. ")

    def test_url_chunk_bounds(self):
        for path in ("a(foo", "?q='abc", "foo$20"):
            editor = Prose(record=True)
            for part in ("https:/", "/example.test/", "a" * 65536, path, "2" * 65536, " "):
                self.assertEqual(editor.feed(part), part)
                self.assertFalse(editor.pending or editor.edits)
                self.assertLessEqual(len(editor.left), 48)
            self.assertEqual(editor.feed("다시 갈수있어요. "), "다시 갈 수 있어요. ")


class DollarTests(LiteralBoundaryTests):
    def test_prices_and_formulas(self):
        for source, target in dollar_examples():
            with self.subTest(text=source):
                self.check_text(source, target)

    def test_escaped_and_nested_delimiters(self):
        for prefix in (
            r"$\frac{20}{x} = 던질수있어요. $", r"$20\text{ 던질수있어요. }$",
            r"$20.50 + y = \$5 던질수있어요. $", r"$20x = 던질수있어요. $",
            r"$20에 + x = 던질수있어요. $", r"$x = \\$",
            r"$$ \$\$ 던질수있어요. $x$ $ 던질수있어요. $$",
            "$$ a $ \r\n$ 던질수있어요. $$", r"$$x = \\$$", "$$$$",
            "$x = 던질수있어요.\n", "$x = 던질수있어요.\\\r\n",
            "“가격 $20입니다. $$ ”\n던질수있어요. $$ 던질수있어요. ”",
            "“식은 $20 + x = ”$ 던질수있어요. ”", "‘가격은 $20’",
            "“$$x = ” $$”$x$", "“청구액 $12 - 할인가”",
            "“월 $20USD”", "“가격 $20 + 세금”", "“$20/월”", "“$20x = ”$ 던질수있어요. ”",
            r"비용 $20입니다. \[x = 던질수있어요.\]", r"비용 $20입니다. \$5에",
            "「비용 US$1.50예요. 」", "<think>$$ 던질수있어요.</think>",
            "`$$ 던질수있어요.`", "~~~\n$$ 던질수있어요.\n~~~\n",
            "계약금은 $2,350에 나머지는 US$1,300.99예요.", "월 $7.5에", "요금 $0입니다.",
        ):
            with self.subTest(prefix=prefix):
                self.check_text(prefix + " 다시 맡길수있어요.", prefix + " 다시 맡길 수 있어요.")
        for n in range(1, 7):
            slash = "\\" * n
            for delimiter in ("$", "$$"):
                prefix = delimiter + "x = " + slash + delimiter
                if n % 2:
                    prefix += " 던질수있어요. " + delimiter
                with self.subTest(prefix=prefix):
                    self.check_text(prefix + " 다시 맡길수있어요.", prefix + " 다시 맡길 수 있어요.")
            source = slash + "$x = 다시 맡길수있어요."
            self.check_text(source, slash + "$x = 다시 맡길 수 있어요." if n % 2 else source)

    def test_unfinished_and_ambiguous(self):
        for prefix in (
            "$", "$20", "$20 + x =", "$20\\times x", "$1,25입니다.", "$3.1415입니다.", "$20은",
            "$x = \\$", r"$$ \$$", "$$ x = $", "$$ x =\r\n$ \n", "$$\n    $20입니다.\n",
            "구분자 ID$20입니다.", "파일_$20입니다.", "https://example.org/$20입니다.",
            "열린 “$20입니다.", "열린 `$20입니다.", "열린 <think>$20입니다.",
            "열린 $$\n“$와 \\$ 기호”, ",
        ):
            source = prefix + " 다시 맡길수있어요."
            with self.subTest(text=source):
                self.check_text(source, source)

    def test_dollar_chunk_and_memory_bounds(self):
        for boundary in (8191, 8192, 8193):
            for left, right in (
                ("할인가 US$", "19.99예요."), ("가격 $1,250.", "50입니다."), ("할인가 \\", "$20입니다."),
                ("$", "$ 다음에 던질수있어요. $$"), ("$$ 다음에 던질수있어요. $", "$"),
                ("$$ \\", "$$ 다시 던질수있어요. $$"), ("$$ $", "\r\n$ 다시 던질수있어요. $$"),
            ):
                prefix = "가" * (boundary - len(left) - 1) + " " + left + right
                with self.subTest(boundary=boundary, left=left):
                    self.assertEqual(proofread(prefix + " 다시 맡길수있어요."), prefix + " 다시 맡길 수 있어요.")
        editor = Prose(record=True)
        for piece in ("$$", "가" * 65536, "\n$", " " * 65536, "$ 던질수있어요. $$\n",
                      "$" + "2" * 65536, "입니다. 던질수있어요.\n", "$20에", " " * 65536):
            self.assertEqual(editor.feed(piece), piece)
            self.assertFalse(editor.pending or editor.edits)
            self.assertLessEqual(len(editor.left), 48)
        self.assertEqual(editor.feed("다시 맡길수있어요. "), "다시 맡길 수 있어요. ")

    def test_dollar_signals_and_interruption(self):
        chunks = ["🔎 é 월 $", "20에 $", "$x = \\", "$$ 던질수있어요.\r\n$", "$ 다시 맡길수", "있어요. "]
        target = "".join(chunks[:-2]) + "$ 다시 맡길 수 있어요. "
        sep = b"\r\n\r\n"
        for kind in self.kinds:
            frames = _stream(kind, chunks).split(b"\n\n")
            marker = b": ping $$\n\n"
            wire = marker.join(f + b"\n\n" for f in frames[:5]) + b"\n\n".join(frames[5:])
            wire = wire.replace(b"\n", b"\r\n")
            review = ProseReview(kind)
            output = b"".join(review.feed(bytes([b])) for b in wire) + review.feed(b"", eof=True)
            self.assertEqual(_visible(kind, output), target)
            self.assertEqual(output.count(b": ping $$" + sep), 4)
            for cut in range(len(wire) + 1):
                review = ProseReview(kind)
                self.assertEqual(review.feed(wire[:cut]) + review.feed(wire[cut:], eof=True), output, (kind, cut))
                review = ProseReview(kind)
                count = wire[:cut].count(sep)
                # 마지막 서술어와 구두점이 오기 전까지는 보류한 조각도 원문으로 돌려준다.
                expected = wire if count < len(chunks) + 4 else output
                self.assertEqual(review.feed(wire[:cut]) + review.interrupted(),
                                 sep.join(expected.split(sep)[:count] + [b""]), (kind, cut))

    def test_dollar_nontext_events(self):
        hidden = "$$ 고칠수있어요. $$"
        signals = {
            "chat": _frame(dict(type="chunk", choices=[dict(index=0, delta=dict(reasoning_content=hidden))])),
            "messages": _frame(dict(type="content_block_delta", index=1,
                                    delta=dict(type="input_json_delta", partial_json=hidden))),
            "responses": _frame(dict(type="response.function_call_arguments.delta", output_index=1, delta=hidden)),
        }
        chunks = ["비용은 $", "20입니다. $", "$ x = 고칠수있어요. $", "$ 다시 맡길수", "있어요. "]
        for kind, signal in signals.items():
            frames = _stream(kind, chunks).split(b"\n\n")
            head = signal.join(frame + b"\n\n" for frame in frames[:4]) + signal
            review = ProseReview(kind)
            output = review.feed(head) + review.feed(b"\n\n".join(frames[4:]), eof=True)
            self.assertEqual(output.count(signal), 4)
            self.assertEqual(_visible(kind, output.replace(signal, b"")), "".join(chunks[:3]) + "$ 다시 맡길 수 있어요. ")
            self.assertFalse(review.disabled or review.fallbacks)
        tool = dict(type="chunk", choices=[dict(index=0, delta=dict(tool_calls=[dict(arguments=hidden)]))])
        wire = _frame(tool) + _stream("chat", chunks)
        self.assertEqual(ProseReview("chat").feed(wire, eof=True), wire)

    def test_dollar_interleaved_parts(self):
        def delta(i, text):
            return _frame(dict(type="response.output_text.delta", output_index=i, content_index=0, delta=text))

        # 16번째 본문의 구분자 사이에 첫 번째 본문과 추적 한도 밖의 17번째 본문을 끼운다.
        first = b"".join(delta(i, "글") for i in range(15)) + delta(15, "$")
        middle = delta(16, "$$ 맡길수있어요. $$") + delta(15, "$ 맡길수있어요. $")
        price = delta(0, " 월 $20에 다시 맡길수있어요. ")
        end = delta(15, "$ 다시 맡길수있어요. ")
        review = ProseReview("responses")
        self.assertEqual(review.feed(first + middle), first + middle)
        a, b = _frames(review.feed(price + end, eof=True))
        self.assertEqual((a["delta"], b["delta"]), (" 월 $20에 다시 맡길 수 있어요. ", "$ 다시 맡길 수 있어요. "))
        self.assertEqual(len(review.parts), 16)


class ListFenceTests(unittest.TestCase):
    kinds = ("chat", "messages", "responses")

    def test_fence_outputs(self):
        for examples in (list_fence_examples, list_fence_controls):
            for source, target in examples():
                with self.subTest(text=source):
                    self.assertEqual(proofread(source), target)
                    editor = Prose()
                    self.assertEqual("".join(map(editor.feed, source)) + editor.flush(check=True), target)
                    for kind in self.kinds:
                        raw = json.dumps(_body(kind, source), ensure_ascii=False).encode()
                        self.assertEqual(json.loads(ProseReview(kind).completed(raw)), _body(kind, target))
                        wire = _stream(kind, list(source))
                        self.assertEqual(_visible(kind, ProseReview(kind).feed(wire, eof=True)), target)

    def test_false_closers(self):
        for fence, other in (("~~~~", "````"), ("````", "~~~~")):
            opening = "- " + fence + "txt\n"
            for line in (
                "  " + other, "  " + fence[:-1], "  " + fence + " \t주석", "  # " + fence,
                "  - " + fence, " " + fence, "      " + fence, "  > " + fence, "  \\" + fence,
            ):
                code = opening + line + "\n  나중에 고칠수있어요.\n"
                with self.subTest(line=line):
                    self.assertEqual(proofread(code), code)
                    code += "     " + fence + "\t \r\n"
                    self.assertEqual(proofread(code + "다시 맡길수있어요."), code + "다시 맡길 수 있어요.")

    def test_nested_protection(self):
        for opening, closing in (("“", "”"), ("<think>", "</think>")):
            for fence in ("~~~", "```"):
                code = "2) " + fence + "py\n   # " + fence + "\n   " + closing + "\n   " + fence + "\n"
                text = opening + "\n" + code + "나중에 고칠수있어요. " + closing
                self.assertEqual(proofread(text + " 다시 맡길수있어요."), text + " 다시 맡길 수 있어요.")
        for fence in ("~~~", "```"):
            text = "<think>" + fence + "py\n# " + fence + "\n</think> 고칠수있어요.\n" + fence + "\n</think>"
            self.assertEqual(proofread(text + " 다시 맡길수있어요."), text + " 다시 맡길 수 있어요.")
            text = "- " + fence + "표시" + fence
            self.assertEqual(proofread(text + " 다시 맡길수있어요."), text + " 다시 맡길 수 있어요.")

    def test_partial_events(self):
        chunks = ["- ~~", "~sql\r\n  # ~~~\r\n  나중에 고칠수있어요.\r\n  ~", "~~ \t\r\n다시 맡길수", "있어요. "]
        target = "".join(chunks[:2]) + "~~ \t\r\n다시 맡길 수 있어요. "
        for kind in self.kinds:
            wire = _stream(kind, chunks)
            review = ProseReview(kind)
            out = b"".join(review.feed(bytes([b])) for b in wire) + review.feed(b"", eof=True)
            self.assertEqual(_visible(kind, out), target)
            # 중간에 읽기를 멈추면 보류한 글자를 포함해 완성된 이벤트만 원문으로 회수한다.
            frames = wire.split(b"\n\n")
            for count in range(1, len(chunks)):
                prefix = b"\n\n".join(frames[:count] + [b""])
                review = ProseReview(kind)
                sent = review.feed(prefix + frames[count][:-1]) + review.interrupted()
                self.assertEqual(sent, prefix)
                self.assertEqual(review.interrupted(), b"")

    def test_long_lines_and_boundaries(self):
        prefix = " " + "- " * 23
        code = "예시\n" + prefix + "~~~\n고칠수있어요.\n" + " " * 50 + "~~~\n"
        self.assertEqual(proofread(code + "다시 맡길수있어요."), code + "다시 맡길 수 있어요.")
        for cut in (8191, 8192, 8193):
            code = "가" * (cut - 5) + "\n12. ~~~~python\n    # ~~~~\n    나중에 고칠수있어요.\n    ~~~~\n"
            self.assertEqual(proofread(code + "다시 맡길수있어요."), code + "다시 맡길 수 있어요.")
        editor = Prose(record=True)
        for piece in ("- " + "~" * 8193, "a" * 65536, "\n  " + "~" * 8192, "\n  고칠수있어요.\n  ",
                      "~" * 8194, " " * 65536, "\n"):
            self.assertEqual(editor.feed(piece), piece)
            self.assertFalse(editor.pending or editor.edits)
            self.assertLessEqual(len(editor.left), 48)
        self.assertEqual(editor.feed("다시 맡길수있어요. "), "다시 맡길 수 있어요. ")


class TildeInfoTests(LiteralBoundaryTests):
    def test_tildes_in_values(self):
        for width in (3, 4):
            fence = "~" * width
            for info in (
                f'python title="{fence}"', f"lang title='{fence}'", f"text tag={fence} lang=py",
                f"markdown {{title={fence}}}", f"python file={fence}.py",
                f'x data-id =\t"앞 \\"{fence} 뒤 {fence}" b={fence}.txt',
            ):
                opening = "- " + fence + info
                code = opening + "\r\n  # 지금 갈수있어요.\r\n  " + fence + "~ \t\r\n"
                with self.subTest(opening=opening):
                    self.check_text(code + "다시 맡길수있어요.", code + "다시 맡길 수 있어요.")

    def test_inline_after_value(self):
        for content in ("지금 갈수있어요.", "x=1", "let x = 1", 'a="~~~"', "x = '값'"):
            for suffix in (" ", ". ", "이어서 "):
                inline = "- ~~~" + content + "~~~" + suffix
                with self.subTest(inline=inline):
                    self.check_text(inline + "이제 갈수있어요.", inline + "이제 갈 수 있어요.")
        # 뒤에 본문이 없는 물결표는 여는 줄의 일부로 본다.
        code = "- ~~~표시~~~\n  지금 갈수있어요.\n"
        self.check_text(code, code)
        self.check_text(code + "  ~~~\n이제 갈수있어요.", code + "  ~~~\n이제 갈 수 있어요.")

    def test_long_value_and_eol_reset(self):
        editor = Prose(record=True)
        for part in (
            "+ ~~~sql name =", " \t" * 4097, '"', "가" * 8193, "~~", "~", " 지금 갈수있어요. 끝\\",
            "\r", "\n  ~~~ 주석\n  # 지금 갈수있어요.\n  ~~~\n",
        ):
            self.assertEqual(editor.feed(part), part)
            self.assertLessEqual(len(editor.left), 48)
            self.assertFalse(editor.pending or editor.edits)
        self.assertEqual(editor.feed("이제 갈수있어요. "), "이제 갈 수 있어요. ")

    def test_info_and_comment(self):
        for marker in ("", "- ", "+ ", "* ", "1. ", "1) ", "  12) - "):
            pad = " " * len(marker)
            for fence, end in (("~~~", "\n"), ("~~~~", " \t\r\n")):
                code = marker + fence + "python title=" + fence + end
                code += pad + "# 지금 갈수있어요.\n" + pad + fence + end
                with self.subTest(marker=marker, fence=fence):
                    self.check_text(code + "이제 갈수있어요.", code + "이제 갈 수 있어요.")

    def test_widths_and_long_padding(self):
        for width in (3, 4, 5):
            with self.subTest(width=width):
                code = "- ~~~~lang title=" + "~" * width + "\n  # 지금 갈수있어요.\n  ~~~~\n"
                self.check_text(code + "이제 갈수있어요.", code + "이제 갈 수 있어요.")
        editor = Prose(record=True)
        for part in ("- ~~~lang title=~~", "~", " \t" * 8193, "\r", "\n  # 지금 갈수있어요.\n  ~~~\n"):
            self.assertEqual(editor.feed(part), part)
            self.assertLessEqual(len(editor.left), 48)
            self.assertFalse(editor.pending or editor.edits)
        self.assertEqual(editor.feed("이제 갈수있어요. "), "이제 갈 수 있어요. ")

    def test_false_closer_and_unclosed_input(self):
        start = "+ ~~~~text ~~~~\r\n"
        for line in ("  ~~~", "  ~~~~ \t주석", " ~~~~", "      ~~~~", "  ````"):
            code = start + line + "\r\n  # 지금 갈수있어요.\r\n"
            with self.subTest(line=line):
                self.check_text(code, code)
                code += "     ~~~~~ \t\r\n"
                self.check_text(code + "이제 갈수있어요.", code + "이제 갈 수 있어요.")

    def test_single_line_and_wrappers(self):
        for fence in ("~~~", "```"):
            inline = "- " + fence + "지금 갈수있어요." + fence + " \t"
            self.check_text(inline + "이제 갈수있어요.", inline + "이제 갈 수 있어요.")
        self.check_text("- ```표시```\n이제 갈수있어요.", "- ```표시```\n이제 갈 수 있어요.")
        for opening, ending in (("“", "”"), ("<think>", "</think>")):
            code = opening + '\n1) ~~~python title="~~~"\n   ' + ending + "\n   ~~~\n지금 갈수있어요. " + ending
            self.check_text(code + " 이제 갈수있어요.", code + " 이제 갈 수 있어요.")

    def test_chunk_boundary_and_positions(self):
        for cut in (8191, 8192, 8193):
            code = '예시\n- ~~~python title="'.rjust(cut - 1, "가") + '~~~" \t\r\n  # 지금 갈수있어요.\n  ~~~\n'
            source = code + "이제 갈수있어요."
            wanted = code + "이제 갈 수 있어요."
            self.assertEqual(proofread(source), wanted)
            editor = Prose(record=True)
            self.assertEqual("".join(map(editor.feed, source)) + editor.flush(check=True), wanted)
            self.assertEqual(editor.edits, [(source.rindex("수"), "수있어요", " 수 있어요")])


class NestedQuoteTests(unittest.TestCase):
    pairs = ("“”", "‘’", "「」", "『』", "《》", "〈〉")
    kinds = ("chat", "messages", "responses")

    def test_repeated_quotes(self):
        inside, outside = " 나중에 고칠수있어요. ", " 나중에 고칠 수 있어요. "
        for opening, closing in self.pairs:
            for depth in (1, 2, 4, 12, 13, 36):
                quoted = (opening + "기록 ") * depth + "한 줄" + closing + (inside + closing) * (depth - 1)
                source, target = quoted + inside, quoted + outside
                with self.subTest(pair=opening, depth=depth, kind="proofread"):
                    self.assertEqual(proofread(source), target)
                for kind in self.kinds:
                    with self.subTest(pair=opening, depth=depth, kind=kind):
                        raw = _stream(kind, list(source))
                        self.assertEqual(_visible(kind, ProseReview(kind).feed(raw, eof=True)), target)

    def check_literal(self, literal, *, suffix=" 다시 고칠수있어요. ", fixed=" 다시 고칠 수 있어요. ", keep=()):
        source, target = literal + suffix, literal + fixed
        self.assertEqual(proofread(source, keep), target)
        editor = Prose(keep, record=True)
        for ch in literal:
            self.assertEqual(editor.feed(ch), ch)
            self.assertLessEqual(len(editor.brackets), 12)
            self.assertLessEqual(len(editor.left), 48)
        self.assertFalse(editor.edits)
        self.assertEqual("".join(editor.feed(ch) for ch in suffix) + editor.flush(check=True), fixed)
        self.assertTrue(all(start >= len(literal) for start, _, _ in editor.edits))
        for kind in self.kinds:
            body = json.dumps(_body(kind, source), ensure_ascii=False).encode()
            checked = review_for(kind, _request(kind), keep=keep).completed(body)
            self.assertEqual(json.loads(checked), _body(kind, target))
            wire = _stream(kind, list(source)).replace(b"\n", b"\r\n")
            review = review_for(kind, _request(kind), keep=keep)
            output = b"".join(review.feed(wire[i:i + 53]) for i in range(0, len(wire), 53))
            output += review.feed(b"", eof=True)
            self.assertEqual(_visible(kind, output), target)
            self.assertFalse(review.disabled)
            self.assertFalse(review.fallbacks)
            if source == target:
                self.assertEqual((checked, output), (body, wire))

    def test_mixed_quotes(self):
        for literal in (
            "팀장은 “기자가 ‘작가가 “다시 쓸수있나요?”라고 물었어요. 고칠수있어요.’라고 했죠. 기다릴수있어요.”",
            "편집자가 고른 《탐방기 〈섬에서 읽은 《사람들》과 바다〉를 다시 만날수있어요. 》",
            "「『초안 「1부」를 덮을수있어요. 』를 맡길수있어요. 」",
            "“그는\r\n    “아직 못 했어요.”\n다시 해볼수있다고 했어요.\r\n    ”",
            "“👩‍💻 é ‘첫째\n“한 줄”\n  승인이 必要합니다.’ 세금은 included되요. ”",
        ):
            with self.subTest(literal=literal):
                self.check_literal(literal)

    def test_quoted_symbols(self):
        for opening, closing in self.pairs:
            for left, right in self.pairs:
                if left == opening:
                    continue
                with self.subTest(outer=opening, inner=left):
                    example = left + opening + right + "와 " + left + closing + right
                    self.check_literal(opening + "부호 " + example + "를 쓸수있어요. " + closing)
                    self.check_literal(example)
        for literal in (
            '“기호 "”"는 닫을 때, "“"는 열 때 쓸수있어요. ”',
            "「'「'와 '」'를 구분할수있어요. 」",
            "“‘”’라는 글자를 읽을수있어요. ”",
            "“기호 `”`와 `“`를 쓸수있어요. ”",
            "《기호 (》)와 (《)를 볼수있어요. 》",
            "“예시 <code>”</code>와 <pre>“</pre>를 설명할수있어요. ”",
            "“예시 $x = ”$도 고칠수있어요. ”",
            "“가격 $30과 50$를 비교할수있어요. ”",
            "“여는 기호 $“$와 닫는 기호 $”$를 대조할수있어요. ”",
            "(“)", "[‘]", "【「】", "（『）", "{〈}",
        ):
            with self.subTest(literal=literal):
                self.check_literal(literal)

    def test_opaque_literals_and_escapes(self):
        for literal in (
            r'{"예시": "“안 닫은 인용과 } ] \" 및 ‘을 볼수있어요."}',
            r'"문자열 \" ” 「 “ 할수있어요. "',
            "'그대로 “ ‘ 「 할수있어요. '",
            "O'Reilly의 ‘it’s “English” and Korean. 고칠수있어요. ’",
            "‘O'Reilly의 “책”은 $20에 살수있어요. ’",
            "“키는 6' 2\"이고 대금은 $30입니다. 고칠수있어요. ”",
            r"“이스케이프 \“와 \” 뒤도 고칠수있어요. ”",
            r"“기록 \\“안쪽\\” 고칠수있어요. \\”",
            '“기록 {"예": "닫는 ”와 여는 “"} 고칠수있어요. ”',
            "([“내용에 )와 ]가 있어도 “안쪽” 고칠수있어요. ” 고칠수있어요. ])",
            "“한 쪽만 있는 {와 (를 고칠수있어요. ”",
            "“<think>를 고칠수있어요. ”",
            "“다음은 코드입니다.\n~~~\n” 고칠수있어요. “\n~~~\n고칠수있어요. ”",
            "‘메일은 `’ 고칠수있어요. ‘`와 같아요. 고칠수있어요. ’",
            "`“ ‘ 「 〈 고칠수있어요. `",
            "<think>“기록 “안쪽” </think> 고칠수있어요. ” 고칠수있어요. </think>",
            '<code title="“열기">“부호 ‘“’와 ‘”’를 쓸수있어요. ”</code>',
            "<script>“ ‘ 「 〈 고칠수있어요. </script>",
            "$x = “ ‘ 「 〈 고칠수있어요. $",
            "가격은 $20 “ 고칠수있어요.\n",
        ):
            with self.subTest(literal=literal):
                self.check_literal(literal)

    def test_mixed_depth_and_brackets(self):
        for depth in (2, 10, 11, 12, 13, 14, 35, 36):
            pairs = (self.pairs * 6)[:depth]
            opening = "".join(a for a, _ in pairs)
            closing = "".join(" 다시 던질수있나요? " + b for _, b in reversed(pairs))
            for level in (0, 10, 11, 12, 13, 36):
                with self.subTest(depth=depth, level=level):
                    prefix = "[" * level
                    tail = (' {"기호":"[ } ] 〈 “ \\""} 고칠수있어요. ' + "]" * level) if level else ""
                    literal = prefix + opening + "한 줄" + closing + tail
                    editor = Prose()
                    self.assertEqual(editor.feed(prefix + opening), prefix + opening)
                    self.assertLessEqual(len(editor.brackets), 12)
                    for ch in "한 줄" + closing + tail:
                        self.assertEqual(editor.feed(ch), ch)
                    self.assertFalse(editor.brackets)
                    self.assertEqual(editor.extra_depth, 0)
                    self.assertEqual(editor.feed(" 나중에 던질수있나요? "), " 나중에 던질 수 있나요? ")
                    if level in (0, 12) and depth in (11, 12, 13, 36):
                        self.check_literal(literal)

    def test_quote_stream_bounds(self):
        editor = Prose()
        opening = "".join(a for a, _ in self.pairs) * 4096
        closing = "".join(b for _, b in reversed(self.pairs)) * 4096
        for piece in (opening, "기록 " * 32768, closing[:-1], " 나중에 고칠수있어요. "):
            self.assertEqual(editor.feed(piece), piece)
            self.assertLessEqual(len(editor.brackets), 12)
            self.assertLessEqual(len(editor.paired.extra), 6)
            self.assertLessEqual(len(editor.left), 48)
            self.assertFalse(editor.pending)
        self.assertEqual(editor.feed(closing[-1] + " 고칠수있어요. "), closing[-1] + " 고칠 수 있어요. ")
        self.assertIsNone(editor.paired)
        self.assertFalse(editor.brackets)

    def test_quote_chunk_boundaries(self):
        for cut in (8191, 8192, 8193):
            for middle in ("“다시”", "‘“’", "‘”’", "\\”", "‘it’s 끝’"):
                literal = "“".ljust(cut, "가") + middle + " 고칠수있어요. ”"
                source, target = literal + "넘길수있어요. ", literal + "넘길 수 있어요. "
                with self.subTest(cut=cut, middle=middle):
                    self.assertEqual(proofread(source), target)
                    for kind in self.kinds:
                        wire = _stream(kind, [source])
                        self.assertEqual(_visible(kind, ProseReview(kind).feed(wire, eof=True)), target)

    def test_quote_byte_cuts_and_interruption(self):
        chunks = ["🔎 é “한 줄 ‘“", "’ ‘”’\r\n“끝”", " 고칠수있어요. ” 다시 맡길수", "있어요. "]
        target = "".join(chunks[:2]) + " 고칠수있어요. ” 다시 맡길 수 있어요. "
        sep = b"\r\n\r\n"
        for kind in self.kinds:
            wire = _stream(kind, chunks).replace(b"\n\n", b"\n\n: ping\n\n", 1).replace(b"\n", b"\r\n")
            review = ProseReview(kind)
            output = b"".join(review.feed(bytes([b])) for b in wire) + review.feed(b"", eof=True)
            self.assertEqual(_visible(kind, output), target)
            self.assertEqual(output.count(b": ping" + sep), 1)
            self.assertEqual(wire.count(sep), output.count(sep))
            frames = output.split(sep)
            for cut in range(len(wire) + 1):
                review = ProseReview(kind)
                self.assertEqual(review.feed(wire[:cut]) + review.feed(wire[cut:], eof=True), output, (kind, cut))
                review = ProseReview(kind)
                sent = review.feed(wire[:cut]) + review.interrupted()
                count = wire[:cut].count(sep)
                # 마지막 서술어가 오기 전에는 완료된 이벤트를 원문으로만 내보낸다.
                expected = (wire[:wire[:cut].rfind(sep) + len(sep)] if count else b"")
                if count >= len(chunks) + 1:
                    expected = sep.join(frames[:count] + [b""])
                self.assertEqual(sent, expected, (kind, cut))
                self.assertEqual(review.interrupted(), b"")

    def test_unfinished_and_outside(self):
        for literal in ("“", "‘“중첩”", "「「안쪽」", "([“인용”]", "（", "'", '"', "[", "{"):
            with self.subTest(literal=literal):
                self.check_literal(literal + " 고칠수있어요.\n또 맡길수있어요. ", suffix="", fixed="")
        for literal in ("O'Reilly", "닫는 기호 ”", "비용은 20%입니다.", "$30\n", "〈“셋”과 둘〉"):
            self.check_literal(literal)

    def test_adjacent_terms(self):
        self.check_literal("“예시 ‘그가 “people과 results를 볼수있어요.”라고 쓸수있어요. ’”",
                           suffix="people과 results를 볼수있어요. 갈수가 있습니다. ",
                           fixed="people과 결과를 볼 수 있어요. 갈수가 있습니다. ", keep={"people", "갈수"})


class ProseTests(unittest.TestCase):
    def test_contrasts_across_protocols(self):
        for kind in ("chat", "messages", "responses"):
            request = _request(kind)
            for group, src, dst in contrast_examples():
                with self.subTest(kind=kind, group=group, text=src):
                    body = json.dumps(_body(kind, src), ensure_ascii=False).encode()
                    checked = review_for(kind, request).completed(body)
                    self.assertEqual(json.loads(checked), _body(kind, dst))
                    wire = _stream(kind, list(src))
                    output = review_for(kind, request).feed(wire, eof=True)
                    self.assertEqual(_visible(kind, output), dst)
                    if src == dst:
                        self.assertEqual(checked, body)
                        self.assertEqual(output, wire)

    def test_protocol_unicode_and_event_boundaries(self):
        prefix = "👩‍💻 é ‘꺼낼수있어요.’ `되요` https://example.test/되요 "
        source = prefix + "다시 맡길수없읍니다"
        expected = prefix + "다시 맡길 수 없습니다"
        for kind in ("chat", "messages", "responses"):
            for cut in range(len(source) + 1):
                raw = _stream(kind, [source[:cut], source[cut:]])
                result = ProseReview(kind).feed(raw, eof=True)
                self.assertEqual(_visible(kind, result), expected, (kind, cut))
            raw = _stream(kind, [prefix, "다시 맡길수", "없읍니다"])
            raw = raw.replace(b"\n\n", b"\n\n: ping\n\n", 2).replace(b"\n", b"\r\n")
            target = ProseReview(kind).feed(raw, eof=True)
            self.assertEqual(_visible(kind, target), expected)
            self.assertEqual(target.count(b": ping\r\n"), 2)
            self.assertEqual(target.count(b"\r\n"), raw.count(b"\r\n"))
            for cut in range(len(raw) + 1):
                reviewer = ProseReview(kind)
                out = reviewer.feed(raw[:cut]) + reviewer.feed(raw[cut:], eof=True)
                self.assertEqual(out, target, (kind, cut))
            reviewer = ProseReview(kind)
            out = b"".join(reviewer.feed(bytes([b])) for b in raw) + reviewer.feed(b"", eof=True)
            self.assertEqual(out, target)

    def test_seeded_mutations_across_protocols(self):
        import random

        rng = random.Random(20261220)
        fragments = (
            "승인이 必要합니다.", "꺼낼수있어요", "갈수 밖에 없습니다", "계실수는 없읍니다", "곳이 되요",
            "세금은 included되요.", "할수 밖에 있읍니다.", "길어요", "자료가 approved되지 않았습니다.",
            "할수도", "됐다", "김철수가 있어요", "꺼낼수있어요.txt", "일정을 変更할수있읍니다.",
            "이것입니다입니다.", "며칠 기다릴거에요.", "\n\n", " ", "!", ".", ":", "(", "「", "」", ")",
            "[", "]", "|", "👩‍💻", "Á", "❄️", "\t", "\r\n", "`", "```", "'", '"', ">", "~~~", "\\", "$",
            "<think>", "</think>", "<!--", "-->", "<code>", "</code>", "#", "@", "=", "/", "_",
        )

        def split(data, width):
            pos = 0
            while pos < len(data):
                end = pos + rng.randint(1, width)
                yield data[pos:end]
                pos = end

        # 이 시험은 분할에 따른 결과 차이와 중복 교정을 찾는다. 문법 평가는 독립 표본에서 한다.
        for case in range(1000):
            source = "".join(rng.choices(fragments, k=rng.randint(2, 25)))
            target = proofread(source)
            self.assertEqual(proofread(target), target, case)
            editor = Prose(record=True)
            chunks = list(split(source, 8))
            result = "".join(editor.feed(piece) for piece in chunks) + editor.flush(check=True)
            self.assertEqual(result, target, case)
            replay = source
            for start, old, new in reversed(editor.edits):
                self.assertTrue(replay.startswith(old, start), case)
                replay = replay[:start] + new + replay[start + len(old):]
            self.assertEqual(replay, target, case)
            for kind in ("chat", "messages", "responses"):
                wire = _stream(kind, chunks)
                review = ProseReview(kind)
                out = b"".join(review.feed(piece) for piece in split(wire, 350)) + review.feed(b"", eof=True)
                self.assertFalse(review.disabled, (case, kind))
                self.assertEqual(_visible(kind, out), target, (case, kind))

    def test_tool_arguments_reasoning_and_usage(self):
        source = "🔎 다시 맡길수있어요."
        fixed = "🔎 다시 맡길 수 있어요."
        arg = json.dumps(dict(query=source), ensure_ascii=False)
        usage = dict(total_tokens=145, original=source)
        tool = dict(type="function_call", name="lookup", arguments=arg)
        chat_thought = dict(type="chunk", choices=[dict(delta=dict(reasoning_content=source))])
        chat_tool = dict(type="chunk", choices=[dict(delta=dict(tool_calls=[dict(function=tool)]))])
        message_tool = dict(type="input_json_delta", partial_json=arg)
        for kind, records in (
            ("chat", [chat_thought]),
            ("messages", [
                dict(type="content_block_delta", index=2, delta=dict(type="thinking_delta", thinking=source)),
                dict(type="content_block_delta", index=3, delta=message_tool),
            ]),
            ("responses", [
                dict(type="response.reasoning_summary_text.delta", delta=source),
                dict(type="response.function_call_arguments.delta", delta=arg),
                dict(type="response.output_item.done", output_index=3, item=tool),
            ]),
        ):
            before = b"".join(map(_frame, records))
            after = _frame(dict(type="usage", usage=usage))
            wire = before + _stream(kind, [source]) + after
            result = review_for(kind, _request(kind)).feed(wire, eof=True)
            self.assertTrue(result.startswith(before))
            self.assertTrue(result.endswith(after))
            self.assertEqual(_visible(kind, result[len(before):-len(after)]), fixed)
            obj = dict(_body(kind, source), usage=usage)
            if kind == "chat":
                obj["choices"][0]["message"]["reasoning_content"] = source
                raw = _frame(chat_tool) + (event(source) + SSE_DONE).encode()
                self.assertEqual(ProseReview(kind).feed(raw, eof=True), raw)
            elif kind == "messages":
                obj["content"].extend([dict(type="thinking", thinking=source), dict(type="tool_use", input=arg)])
            else:
                obj["output"].extend([dict(type="reasoning", summary=source), tool])
            raw = json.dumps(obj).encode()
            if kind == "chat":
                obj["choices"][0]["message"]["content"] = fixed
            elif kind == "messages":
                obj["content"][0]["text"] = fixed
            else:
                obj["output"][0]["content"][0]["text"] = fixed
            self.assertEqual(json.loads(review_for(kind, _request(kind)).completed(raw)), obj)

    def test_independent_contrasts(self):
        seen = set()
        for group, source, expected in contrast_examples():
            with self.subTest(group=group, text=source):
                self.assertNotIn(source, seen)
                seen.add(source)
                self.assertEqual(proofread(source), expected)
                editor = Prose(record=True)
                result = "".join(editor.feed(c) for c in source) + editor.flush(check=True)
                self.assertEqual(result, expected)
                self.assertEqual(len(editor.edits), int(source != expected))
        self.assertEqual(len(seen), 540)

    def test_predicate_and_token_boundaries(self):
        for src, dst in (
            ("깎을수 있으세요?", "깎을 수 있으세요?"),
            ("미룰수가없더라도", "미룰 수가 없더라도"),
            ("맡아주실수있으실까요?", "맡아주실 수 있으실까요?"),
            ("여실수는 없으십니까?", "여실 수는 없으십니까?"),
            ("오르실수 없으신가요?", "오르실 수 없으신가요?"),
            ("비울 수밖에 없던 날", "비울 수밖에 없던 날"),
            ("기댈수 있을까요?\n놓칠거에요.", "기댈 수 있을까요?\n놓칠 거예요."),
            ("노를 저을수 없어요. 안 저을거예요.", "노를 저을 수 없어요. 안 저을 거예요."),
        ):
            for cut in range(len(src) + 1):
                editor = Prose()
                result = editor.feed(src[:cut]) + editor.feed(src[cut:]) + editor.flush(check=True)
                self.assertEqual(result, dst, (src, cut))
            self.assertEqual(proofread(dst), dst)
        for src in (
            "갈수 있음표", "갈수 있어요.txt", "맡아주실수 없음표", "기댈수는 있",
            "API예약할수있어요", "문서2열거예요", "분할수가 있습니다.", "영업일수가있어요.",
            "아직은 실수밖에 없어요.", "그저 말실수밖에는 없어요.", "기댈 수밖에 있습니다.",
            "여실수밖에 있어요.", "기댈 수 밖에 있어요.", "기댈수\n있어요.", "오르실거에요_ko",
        ):
            self.assertEqual(proofread(src), src)

    def test_full_predicate_endings(self):
        # 어미를 끝까지 확인하더라도 서술어 앞만 띈 종전 입력을 놓치지 않는다.
        for modifier in ("진행할", "기댈", "이어질", "일으킬", "걸으실"):
            for ending in (
                "있겠습니다", "없을지도", "있으나", "없기", "있기에", "있을지는", "없어야만",
                "없었으나", "있었다고요", "있는지를", "있는지요", "있는가요", "없나", "없겠나요",
                "있겠군요", "있으신지", "있으실지", "없을거에요", "있을거예요", "있었읍니다",
            ):
                expected = ending.replace("읍", "습").replace("거에요", "거예요").replace("거예요", " 거예요")
                for gap in ("", " "):
                    source = modifier + "수" + gap + ending + "."
                    target = modifier + " 수 " + expected + "."
                    self.assertEqual(proofread(source), target, source)
                    self.assertEqual(proofread(target), target)
        for text in ("기댈수있", "기댈수있는지요청", "계실수 없을거에요.zip", "걷힐수밖에있을거에요"):
            self.assertEqual(proofread(text), text)
        self.assertEqual(proofread("걷힐수밖에 있을거에요"), "걷힐수밖에 있을 거예요")

    def test_compound_nouns_with_particles(self):
        # '일수'와 '실수'는 앞에 다른 말이 붙어도 명사인 경우가 있다.
        nouns = (
            "영업일수 근무일수 출석일수 결석일수 고용일수 연체일수 수업일수 재직일수 "
            "체류일수 근로일수 강수일수 공휴일수 미납일수 투숙일수 보유일수 "
            "실수 말실수 입력실수 계산실수 단순실수 표기실수 업무실수 유실수 "
            "대수적실수 세자리홀수 반신불수 김철수"
        )
        for noun in nouns.split():
            for ending in ("가 있습니다.", "는 없었다.", "도 있었습니다.", "밖에 없습니다."):
                text = noun + ending
                self.assertEqual(proofread(text), text)
        for noun in ("철거", "강제철거", "별거", "부부별거", "열거", "세부열거", "병렬열거"):
            self.assertEqual(proofread(noun + "예요."), noun + "예요.")
        for src, dst in (
            ("바로 움직일수있어요.", "바로 움직일 수 있어요."),
            ("손을 데실수도 있어요.", "손을 데실 수도 있어요."),
            ("바로 보실수가 있습니다.", "바로 보실 수가 있습니다."),
            ("직접 만드실수는 없어요.", "직접 만드실 수는 없어요."),
            ("금을 그으실수밖에 없습니다.", "금을 그으실 수밖에 없습니다."),
        ):
            self.assertEqual(proofread(src), dst)

    def test_explicit_korean_terms(self):
        terms = set("개설수 선발수 갈수 청결수 건물수 식물수 동물수 개월수 한글거".split())
        source = " ".join(term + ("예요." if term.endswith("거") else "가 있습니다.") for term in sorted(terms))
        self.assertNotEqual(proofread(source), source)
        self.assertEqual(proofread(source, keep=terms), source)
        # 같은 어미로 끝나더라도 보존 목록에 없는 말과 이미 띈 어절은 계속 확인한다.
        source += " 돌아갈수 있습니다. 갈 수있습니다."
        target = source.replace("돌아갈수", "돌아갈 수").replace("수있습니다", "수 있습니다")
        self.assertEqual(proofread(source, keep=terms), target)
        for kind in ("chat", "messages", "responses"):
            reviewer = review_for(kind, _request(kind), keep=terms)
            body = json.dumps(_body(kind, source)).encode()
            self.assertEqual(json.loads(reviewer.completed(body)), _body(kind, target))
            wire = _stream(kind, list(source))
            self.assertEqual(_visible(kind, reviewer.feed(wire, eof=True)), target)

    def test_mixed_words(self):
        for src, dst in [
            ("한 person이 두 번 신청했습니다.", "한 사람이 두 번 신청했습니다."),
            ("명칭이나所在单位를 확인해 주세요.", "명칭이나 소속 기관을 확인해 주세요."),
            ("이유는 situation에 따라 달라집니다.", "이유는 상황에 따라 달라집니다."),
            ("수수료가 included되어 있지 않아요.", "수수료가 포함되어 있지 않아요."),
            ("담당자가 approved하지 않았습니다.", "담당자가 approved하지 않았습니다."),
            ("접수한 사람의 資料은 12건입니다.", "접수한 사람의 자료는 12건입니다."),
            ("요청한 内容를 아직 몰라요.", "요청한 내용을 아직 몰라요."),
            ("‘입장료 인상’说法는 틀렸습니다.", "‘입장료 인상’ 설명은 틀렸습니다."),
            ("일정이 未定입니다.", "일정이 未定입니다."),
            ("이번에는 無料로 열어 둡니다.", "이번에는 무료로 열어 둡니다."),
            ("지역과无关합니다.", "지역과 무관합니다."),
            ("상황이 重要的합니다.", "상황이 중요합니다."),
            ("정확한 근거 없이 claim하면 안 됩니다.", "정확한 근거 없이 주장하면 안 됩니다."),
            ("근거와 矛盾하므로 확인해야 합니다.", "근거와 모순되므로 확인해야 합니다."),
            ("좌석이 유有限합니다.", "좌석이 유한합니다."),
            ("전체 일정은 變更되지 않았습니다.", "전체 일정은 변경되지 않았습니다."),
            ("10명은 乘客가 아니라 직원입니다.", "10명은 승객이 아니라 직원입니다."),
            ("지역별 低温를 비교하세요.", "지역별 저온을 비교하세요."),
            ("다음 申し込み는 12월 15일까지입니다.", "다음 신청은 12월 15일까지입니다."),
            ("환급액이 approved되지 않았습니다.", "환급액이 승인되지 않았습니다."),
            ("신청은 不可能합니다.", "신청은 불가능합니다."),
            ("출발时间和 기관名을 정리했습니다.", "출발 시간과 기관명을 정리했습니다."),
            ("다시 発表되지 않을 겁니다.", "다시 발표되지 않을 겁니다."),
            ("이 단계는 불可能합니다.", "이 단계는 불가능합니다."),
            ("관계는 사용자와 사용자 사이입니다.", "관계는 사용자와 사용자 사이입니다."),
        ]:
            with self.subTest(src=src):
                self.assertEqual(proofread(src), dst)
                self.assertEqual(proofread(dst), dst)

    def test_native_spelling(self):
        for src, dst in [
            ("그늘지고 통풍이 잘하는 곳.", "그늘지고 통풍이 잘되는 곳."),
            ("환기가 아주 잘하는 교실에서 만나요.", "환기가 아주 잘되는 교실에서 만나요."),
            ("잘하는 사람을 골라 주세요.", "잘하는 사람을 골라 주세요."),
            ("환기를 잘하는 분은 누구지?", "환기를 잘하는 분은 누구지?"),
            ("쓸수있지만 볼 수없습니다.", "쓸 수 있지만 볼 수 없습니다."),
            ("반품할수 없습니다.", "반품할 수 없습니다."),
            ("볼수록 좋은 책을 고를 수 있다.", "볼수록 좋은 책을 고를 수 있다."),
            ("확인할수도있습니다.", "확인할 수도 있습니다."),
            ("읽을수는 있습니다. 그럴수도있습니다.", "읽을 수는 있습니다. 그럴 수도 있습니다."),
            ("서울은 수도입니다. 수도 요금과 상수도.", "서울은 수도입니다. 수도 요금과 상수도."),
            ("요금입니다입니다. 변경됩니다다.", "요금입니다. 변경됩니다."),
            ("이유가 있습니다없습니다.", "이유가 있습니다없습니다."),
            (
                "정상적인 정책입니다. 다만 신청 기간은 짧아요.",
                "정상적인 정책입니다. 다만 신청 기간은 짧아요.",
            ),
            ("작업이 취소됬습니다. 다시 해도 되요?", "작업이 취소됐습니다. 다시 해도 돼요?"),
            ("그 가격은 아니예요.", "그 가격은 아니에요."),
            ("이미 변경되었읍니다.", "이미 변경되었습니다."),
            ("승인이 없으면 예약할수없어요.", "승인이 없으면 예약할 수 없어요."),
        ]:
            with self.subTest(src=src):
                self.assertEqual(proofread(src), dst)
                for pos in range(len(src) + 1):
                    check = Prose()
                    self.assertEqual(
                        check.feed(src[:pos]) + check.feed(src[pos:]) + check.flush(check=True), dst
                    )

    def test_literals(self):
        for span in [
            '``print("`", "되요")``',
            '```python\nflag = "되요"\n# 통풍이 잘하는 곳\n```',
            "~~~txt\n세금이 included되어 있습니다.\n~~~",
            "`문서가 included되어 있습니다.`",
            "https://a.example/요금/included되어?다른=되요",
            "[必要합니다](https://docs.example)",
            "“비용은 included되어 있읍니다(HTTP 403).”",
            "「승인이 必要합니다」",
            '"통풍이 잘하는 그늘"',
            "‘지금 되요?’",
            "(소득이 included되면)",
            "（人物과 時間을）",
            "API(HTTP 503) Ryzen 5 Model X 12GB ฿120 iPhone 16",
            "패키지 user_people이 있습니다.",
            "Live users가 아닌 Open Data Lab과 Blue Harbor",
            "/usr/lib/included되어",
            "C:\\work\\included되어",
            "reports@included되어.com",
            "plugin.included되어",
            "included되어.png를 받으세요.",
            "파일명은 되요.txt",
            "자료는 included되어.org/링크",
            "  > 통풍이 잘하는 곳입니다.\n",
            "    통풍이 잘하는 곳입니다.\n",
            '{"결과": "통풍이 잘하는 곳입니다."}',
            "HTTP/2 10.4.5 0.35% 1.8만 원",
            "아래의 AlphaBeta시스템은 未知地名으로 배송합니다.",
            "``code ` included되어 ` end``",
            "이 물건의 Included가 라벨에 찍혀 있습니다.",
        ]:
            with self.subTest(span=span):
                self.assertEqual(proofread(span), span)
                self.assertEqual(
                    proofread(span + "\n세금은 included되어 있어요."), span + "\n세금은 포함되어 있어요."
                )

    def test_buffer_limits(self):
        checker = ProseReview("chat")
        self.assertEqual(checker.feed(event("첫").encode()), event("첫").encode())
        self.assertEqual(checker.feed(event(" 번째").encode()), event(" 번째").encode())
        self.assertEqual(checker.feed(event(" included").encode()), b"")
        self.assertIn("포함".encode(), checker.feed(event("됩니다. ").encode()))
        state = Prose()
        text = "provided되" + "가" * 16000
        self.assertEqual(state.feed(text), text)
        self.assertLessEqual(len(state.left), 48)
        self.assertFalse(state.pending)
        self.assertEqual(checker.feed(b"x" * 65537), b"x" * 65537)

    def test_literal_regions_and_identifiers(self):
        text = "다시 꺼낼수있어요. 승인이 必要합니다."
        fixed = "다시 꺼낼 수 있어요. 승인이 필요합니다."
        for span in (
            "<think>\n" + text + "\n</think>", "<ANALYSIS>" + text + "</analysis>",
            '<code lang="ko">' + text + "</code>", "<pre><code>" + text + "</code></pre>",
            "<!-- " + text + " -->", "<script>var a = '" + text + "'</script>",
            "[" * 48 + '"[}]"' + "]" * 36 + text + "]" * 12,
            "mailto:꺼낼수있어요", "urn:example:꺼낼수있어요", "꺼낼수있어요::name",
            "name::꺼낼수있어요", "꺼낼수있어요:part", "꺼낼수있어요.tar.gz",
            "https://example.test/꺼낼수있어요?x=必要합니다", "여기는 `<think>`입니다.",
            "‘<code> " + text + "’", '<code class="a"/>',
        ):
            with self.subTest(span=span):
                source = span + "\n" + text
                expected = span + "\n" + fixed
                self.assertEqual(proofread(source), expected)
                editor = Prose()
                output = []
                for c in source:
                    output.append(editor.feed(c))
                    self.assertLessEqual(len(editor.brackets), 12)
                self.assertEqual("".join(output) + editor.flush(check=True), expected)
        self.assertEqual(proofread("<think>" + text), "<think>" + text)
        self.assertEqual(proofread("꺼낼수있어요: " + text), "꺼낼 수 있어요: " + fixed)

    def test_literal_tag_regressions(self):
        body = " 지금 맡길수있어요. "
        for opening, closing in (
            ('<code class="' + "x" * 57 + '">', "</code>"),
            ('<think data-x="a > b">', "</think>"),
            ('<pre title="a>b">', "</pre>"),
            ('<analysis detail="' + "y" * 80 + '">', "</analysis>"),
            ("<think><think> 내부 </think>", "</think>"),
            ("<think>", "</think >"),
        ):
            with self.subTest(opening=opening, closing=closing):
                literal = opening + body + closing
                self.assertEqual(proofread(literal + body), literal + " 지금 맡길 수 있어요. ")

    def test_tag_boundaries(self):
        for source, expected in tag_examples():
            with self.subTest(source=source):
                self.assertEqual(proofread(source), expected)
                editor = Prose(record=True)
                out = "".join(editor.feed(ch) for ch in source) + editor.flush(check=True)
                self.assertEqual(out, expected)
                self.assertEqual(len(editor.edits), int(source != expected))
                self.assertEqual(proofread(expected), expected)

    def test_nested_tag_pairs(self):
        # 같은 이름과 다른 이름을 모두 교차한다. 안쪽의 가짜 종료 태그가 두 영역을 풀면 안 된다.
        import random

        rng = random.Random(917)
        phrase, fixed = "지금 묶을수있나요? ", "지금 묶을 수 있나요? "
        paired = ("code", "pre", "think", "thinking", "reasoning", "analysis")
        for outer in paired:
            for inner in paired + ("script", "style"):
                a, b = "</" + outer + ">", "</" + inner + ">"
                if inner in paired:
                    decoys = ("<!-- " + b + a + " -->", "“" + b + a + "”", "`" + b + a + "`",
                              "\n```txt\n" + b + a + "\n```\n", "<" + inner + " data-y='" + b + "'/>")
                else:
                    decoys = ("<" + inner + ">", a, "<!--", '</' + inner + 'X>', '"' + a + '"')
                for decoy in decoys:
                    span = ("<" + outer + ">\n<" + inner.upper() + ' data-x="' + a + '">'
                            + decoy + phrase + b + phrase + a)
                    source, expected = phrase + span + phrase, fixed + span + fixed
                    with self.subTest(outer=outer, inner=inner, decoy=decoy):
                        self.assertEqual(proofread(source), expected)
                        editor = Prose()
                        out, pos = [], 0
                        while pos < len(source):
                            end = pos + rng.randint(1, 9)
                            out.append(editor.feed(source[pos:end]))
                            pos = end
                        self.assertEqual("".join(out) + editor.flush(check=True), expected)

    def test_tag_protocols(self):
        import random

        rng = random.Random(20261221)
        for source, expected in tag_examples():
            for kind in ("chat", "messages", "responses"):
                with self.subTest(kind=kind, source=source):
                    obj = dict(_body(kind, source), usage=dict(note=source))
                    raw = json.dumps(obj, ensure_ascii=False).encode()
                    checked = review_for(kind, _request(kind)).completed(raw)
                    self.assertEqual(json.loads(checked), dict(_body(kind, expected), usage=obj["usage"]))
                    wire = _stream(kind, list(source))
                    review = review_for(kind, _request(kind))
                    out, pos = [], 0
                    while pos < len(wire):
                        end = pos + rng.randint(1, 256)
                        out.append(review.feed(wire[pos:end]))
                        pos = end
                    result = b"".join(out) + review.feed(b"", eof=True)
                    self.assertEqual(_visible(kind, result), expected)
                    self.assertFalse(review.disabled)
                    self.assertEqual(review.fallbacks, 0)
                    if source == expected:
                        self.assertEqual(checked, raw)
                        self.assertEqual(result, wire)

    def test_tag_metadata_and_interruption(self):
        chunks = ['🔎 é <ana', 'lysis x="가 > 나', '">맡길수있어요. <analysis>', '</analysis> ',
                  '맡길수있어요. </analysis ', '>맡길수있']
        ping = _frame(dict(type="ping", note="맡길수있어요. </analysis>"))
        for kind in ("chat", "messages", "responses"):
            wire = _stream(kind, chunks + ["어요. "]).replace(b"\n\n", b"\n\n" + ping, 1)
            wire = wire.replace(b"\n", b"\r\n")
            signal = ping.replace(b"\n", b"\r\n")
            review = ProseReview(kind)
            out = b"".join(review.feed(bytes([b])) for b in wire) + review.feed(b"", eof=True)
            self.assertEqual(out.index(signal), wire.index(signal))
            self.assertEqual(out.count(signal), 1)
            expected = "".join(chunks[:-1]) + ">맡길 수 있어요. "
            self.assertEqual(_visible(kind, out.replace(signal, b"")), expected)
            for cut in range(len(wire) + 1):
                review = ProseReview(kind)
                self.assertEqual(review.feed(wire[:cut]) + review.feed(wire[cut:], eof=True), out, (kind, cut))
            # 마지막 조각이 완성되기 전에는 정상 종료를 가정하거나 반쪽 이벤트를 보내지 않는다.
            # 본문 조각과 ping까지 보내고 마지막 서술어와 종료 이벤트를 남긴다.
            end = sum(len(frame) + 4 for frame in wire.split(b"\r\n\r\n")[:len(chunks) + 1])
            for i in range(end + 1):
                review = ProseReview(kind)
                sent = review.feed(wire[:i]) + review.interrupted()
                boundary = wire[:i].rfind(b"\r\n\r\n")
                self.assertEqual(sent, wire[:boundary + 4] if boundary >= 0 else b"", (kind, i))

    def test_tag_annotation_ranges(self):
        literal = '<analysis title="a > b"><code>맡길수있어요.</code> 맡길수있어요.</analysis >'
        source = "🔎 넘길수있어요. " + literal + "맡길수있어요. "
        target = "🔎 넘길 수 있어요. " + literal + "맡길 수 있어요. "
        spans = ["넘길수있어요", literal, "맡길수있어요", "있어요"]
        annotations = []
        for i, span in enumerate(spans):
            start = source.rindex(span) if i == 3 else source.index(span)
            annotations.append(dict(type="url_citation", start_index=start, end_index=start + len(span), title=span))
        part = dict(type="output_text", text=source, annotations=annotations)
        frames = [dict(type="response.output_text.delta", delta=ch) for ch in source]
        frames.extend(dict(type="response.output_text.annotation.added", annotation=a) for a in annotations)
        frames.append(dict(type="response.content_part.done", part=part))
        review = ProseReview("responses")
        wire = b"".join(map(_frame, frames))
        result = _frames(b"".join(review.feed(bytes([b])) for b in wire) + review.feed(b"", eof=True))
        self.assertEqual("".join(f["delta"] for f in result[:len(source)]), target)
        self.assertEqual(result[-1]["part"]["text"], target)
        notes = [f["annotation"] for f in result[len(source):-1]]
        self.assertEqual(result[-1]["part"]["annotations"], notes)
        self.assertEqual([a["title"] for a in notes], spans)
        for i, span in enumerate(("넘길 수 있어요", literal, "맡길수있어요", "있어요")):
            start = target.rindex(span) if i == 3 else target.index(span)
            self.assertEqual((notes[i]["start_index"], notes[i]["end_index"]), (start, start + len(span)))

    def test_tag_stream_bounds(self):
        editor = Prose()
        for piece in ('<reasoning title="', "한>글" * 32768, '">', "<pre><code>" * 4096,
                      "</code></pre>" * 4096, "맡길수있어요. </reasoning", " " * 65536, ">"):
            self.assertEqual(editor.feed(piece), piece)
            self.assertLessEqual(len(editor.left), 48)
            self.assertFalse(editor.pending)
            if editor.tags:
                self.assertLessEqual(len(editor.tags.stack), 12)
                self.assertLessEqual(len(editor.tags.extra), 6)
        self.assertIsNone(editor.tags)
        self.assertEqual(editor.feed("맡길수있어요. "), "맡길 수 있어요. ")

    def test_tag_transport_limits(self):
        # 8,192자 경계는 속성값 안의 > 직후와 종료 태그 이름 안에 걸친다.
        opening = '<analysis title="'.ljust(8191, "a") + '>">맡길수있어요. '
        literal = opening.ljust(16381) + "</analysis >"
        self._check_transport_limits(literal)

    def test_quoted_transport_limits(self):
        opening = "“기록 ".ljust(8191, "a") + "‘“’와 “안쪽"
        literal = opening.ljust(16383) + "” 맡길수있어요. ”"
        self._check_transport_limits(literal)

    def test_list_fence_transport_limits(self):
        # 중첩된 항목에서 여는 기호와 닫는 기호가 모두 내부 분할 경계에 걸린다.
        opening = "- 항목".ljust(8184) + "\n  12) ~~~~py\n      # ~~~~\n      맡길수있어요."
        literal = opening.ljust(16376) + "\n      ~~~~~ \t\r\n"
        self._check_transport_limits(literal)

    def test_dollar_transport_limits(self):
        opening = "비용은 $20입니다. ".ljust(8191) + "$$ x = 맡길수있어요.\r\n"
        self._check_transport_limits(opening.ljust(16383) + "$$ ")

    def test_url_transport_limits(self):
        prefix = "문서 ".ljust(8188) + "https://example.test/"
        self._check_transport_limits(prefix.ljust(16383, "a") + "?q='abc, ")

    def _check_transport_limits(self, literal):
        pieces = [literal + "맡길수", "있어요. 다시 꺼낼수없어요. "]
        source = "".join(pieces)
        encoded = json.dumps(literal, ensure_ascii=False)[1:-1].encode()
        for kind in ("chat", "messages", "responses"):
            first, second, stop = _stream(kind, pieces).split(b"\n\n", 2)
            first, second = first + b"\n\n", second + b"\n\n"
            note = b""
            if kind == "responses":
                start = source.rindex("없어요")
                ann = dict(start_index=start, end_index=start + 3, title="본문")
                note = _frame(dict(type="response.output_text.annotation.added", annotation=ann,
                                   output_index=0, content_index=0))
            limit = 2 * 1024 * 1024 if kind == "responses" else 65536
            sizes = {65536, limit}
            trials = [(0, n) for n in (8, 9)] + [(s + d, 0) for s in sorted(sizes) for d in (-1, 0, 1)]
            for size, count in trials:
                with self.subTest(kind=kind, size=size, count=count):
                    padding = b":" + b"x" * (size - len(first) - 2) + b"\n" if size else b""
                    signals = b": ping </analysis>\n\n" * count
                    head = padding + first + signals
                    wire = head + second + note + stop
                    review = ProseReview(kind)
                    disabled = size > limit
                    fallback = not disabled and (size >= 65536 or count > 8)
                    body = review.feed(head + second + note)
                    out = body + review.feed(stop, eof=True)
                    self.assertEqual(review.disabled, disabled)
                    self.assertEqual(review.fallbacks, int(fallback))
                    self.assertIn(encoded, body)
                    self.assertTrue(body.startswith(padding))
                    self.assertEqual(body.count(b": ping </analysis>"), count)
                    if disabled:
                        self.assertEqual(out, wire)
                        expected = source
                    else:
                        # 9번째 신호나 64 KiB에서 보류한 단어만 포기하고 다음 교정은 계속한다.
                        phrase = "맡길수있어요. " if fallback else "맡길 수 있어요. "
                        expected = literal + phrase + "다시 꺼낼 수 없어요. "
                    if kind == "responses":
                        a, b, added, done = _frames(out)
                        self.assertEqual(a["delta"] + b["delta"], expected)
                        self.assertEqual(done["text"], expected)
                        start = expected.rindex("없어요")
                        self.assertEqual(added["annotation"], dict(ann, start_index=start, end_index=start + 3))
                    else:
                        self.assertEqual(_visible(kind, out), expected)
                    # 중단 전까지 완성한 이벤트와 인용만 재현한다. 한도 초과로 꺼진 뒤에는 그대로 통과한다.
                    cut = second[:second.index("있".encode()) + 1]
                    for before, partial, sent in ((head, cut, head), (head + second + note, stop[:7], body)):
                        interrupted = ProseReview(kind)
                        output = interrupted.feed(before + partial) + interrupted.interrupted()
                        self.assertEqual(output, sent + (partial if disabled else b""))

    def test_interleaved_tag_streams(self):
        text, fixed = "다시 맡길수있어요. ", "다시 맡길 수 있어요. "
        script = 'let s = "<script>"; ' + text + "</script>"
        for kind in ("chat", "messages", "responses"):
            for n in (31, 32, 33):
                # 보호 문자는 보류하지 않는다. 32번째 본문 이벤트 부근에 닫힘과 신호를 겹친다.
                closing = "</pre >"
                literal = ('<pre x=">">' + text).ljust(n - len(closing)) + closing
                self.assertEqual(len(literal), n)
                events = _stream(kind, list(literal) + [text]).split(b"\n\n")
                start = b"".join(e + b"\n\n" for e in events[:n - 1])
                rest = b"\n\n".join(events[n - 1:])
                markers = b": ping <pre>\n\n" * 9
                pad = 65536 - len(start + markers) - rest.index(b">")
                head = b":" + b"x" * (pad - 3) + b"\n\n" + start + markers
                self.assertEqual((head + rest)[65536:65537], b">")
                whole = ProseReview(kind).feed(head + rest, eof=True)
                self.assertTrue(whole.startswith(head + events[n - 1] + b"\n\n"))
                self.assertEqual(_visible(kind, whole), literal + fixed)
                for interrupt in (False, True):
                    first, second = ProseReview(kind), ProseReview(kind)
                    a = first.feed(head)
                    self.assertEqual(a, head)
                    self.assertFalse(first.held)
                    left, right = _stream(kind, [text + "<script>", script + text]).split(b"\n\n", 1)
                    b = second.feed(left + b"\n\n")
                    if interrupt:
                        self.assertEqual(first.feed(rest[:rest.index(b">")]) + first.interrupted(), b"")
                    else:
                        self.assertEqual(a + first.feed(rest, eof=True), whole)
                    self.assertEqual(_visible(kind, b + second.feed(right, eof=True)), fixed + "<script>" + script + fixed)
                    self.assertEqual((first.fallbacks, second.fallbacks), (0, 0))

    def test_tag_part_and_edit_limits(self):
        def delta(i, text):
            return _frame(dict(type="response.output_text.delta", output_index=i, content_index=0, delta=text))

        # 16번째 조각에서 태그가 열려 있을 때 추적 한도 밖의 17번째 조각을 끼운다.
        original, corrected = "맡길수있어요. ", "맡길 수 있어요. "
        begin, end = "<think x='> ", "'>" + original + "</think >"
        head = b"".join(delta(i, "글") for i in range(15)) + delta(15, original * 127 + begin)
        skipped = delta(16, "</think>" + original)
        source = original * 127 + begin + end + original * 2
        expected = corrected * 127 + begin + end + corrected + original
        index = dict(output_index=15, content_index=0)
        note = dict(start_index=source.rindex("있어요"), end_index=len(source) - 2)
        annotation = _frame(dict(type="response.output_text.annotation.added", annotation=note, **index))
        body = head + skipped + delta(15, end + original * 2) + annotation
        done = _frame(dict(type="response.output_text.done", text=source, **index))
        review = ProseReview("responses")
        sent = review.feed(body)
        self.assertIn(skipped, sent)
        first, _, last, added, snapshot = _frames(sent + review.feed(done, eof=True))[15:]
        self.assertEqual(first["delta"] + last["delta"], expected)
        self.assertEqual(snapshot["text"], expected)
        self.assertEqual(added["annotation"], dict(start_index=expected.rindex("있어요"), end_index=len(expected) - 2))
        self.assertEqual(len(review.parts), 16)
        self.assertEqual(len(review.editor.edits), 128)
        interrupted = ProseReview("responses")
        self.assertEqual(interrupted.feed(body + done[:-1]) + interrupted.interrupted(), sent)

    def test_mixed_event_separators_and_release(self):
        # 첫 줄과 빈 줄은 각각 LF 또는 CRLF일 수 있다. 마지막 LF 전에는 이벤트가 미완성이다.
        source = "🧭 내일 덧댈수있어요."
        for kind in ("chat", "messages", "responses"):
            wire = _stream(kind, [source[:7], source[7:]])
            chunks = [s + b"\n\n" for s in wire.split(b"\n\n")[:-1]]
            normal = ProseReview(kind)
            expected = [normal.feed(s) for s in chunks]
            self.assertEqual(_visible(kind, b"".join(expected)), "🧭 내일 덧댈 수 있어요.")
            for first in (b"\n", b"\r\n"):
                for last in (b"\n", b"\r\n"):
                    sep = first + last
                    for cut in range(1, len(sep) + 1):
                        with self.subTest(kind=kind, sep=sep, cut=cut):
                            reviewer = ProseReview(kind)
                            for raw, out in zip(chunks, expected):
                                packet = raw[:-2] + sep
                                self.assertEqual(reviewer.feed(packet[:-cut]), b"")
                                self.assertEqual(reviewer.feed(packet[-cut:]), out.replace(b"\n\n", sep))
                            self.assertEqual(reviewer.feed(b"", eof=True), b"")

    def test_every_byte_boundary(self):
        raw = (
            (event("오늘은 必") + event("要합") + event("니다.") + SSE_STOP + SSE_DONE)
            .replace("\n", "\r\n")
            .encode()
        )
        for i in range(len(raw) + 1):
            review = ProseReview("chat")
            out = review.feed(raw[:i]) + review.feed(raw[i:], eof=True)
            self.assertEqual(visible(out), "오늘은 필요합니다.")
            self.assertEqual(out.count(b"\r\n"), raw.count(b"\r\n"))
        review = ProseReview("chat")
        self.assertEqual(visible(b"".join(review.feed(bytes([x])) for x in raw)), "오늘은 필요합니다.")

    def test_interrupted_streams(self):
        for tail in (
            "",
            'data: {"invalid": }\n\n',
            'data: {"choices":[{"delta":{"tool_calls":[{}]}}]}\n\n',
            'data: {"choices":[{"delta":{"reasoning_content":"必要합니다."}}]}\n\n',
            "data: [DONE]\n\n",
            'data: {"error":{"message":"오류"}}\n\n',
            'data: {"choices":',
        ):
            raw = (event("비용은 ") + event("included되어") + tail).encode()
            r = ProseReview("chat")
            self.assertEqual(r.feed(raw) + r.feed(b"", eof=True), raw, tail)
        for msg in (
            {"content": "통풍이 잘하는 그늘", "tool_calls": [{}]},
            {"content": "통풍이 잘하는 그늘", "annotations": [{}]},
            {"content": [{"text": "통풍이 잘하는 그늘"}]},
        ):
            raw = json.dumps({"choices": [{"message": msg, "finish_reason": "stop"}]}).encode()
            self.assertEqual(ProseReview("chat").completed(raw), raw)

    def test_completed_message_roles(self):
        src = "승인이 必要합니다."
        fixed = "승인이 필요합니다."
        for role, expected in ((None, fixed), ("assistant", fixed), ("user", src), ("tool", src)):
            with self.subTest(role=role):
                msg = {
                    "type": "message",
                    "content": [{"type": "text", "text": src}],
                    "stop_reason": "end_turn",
                }
                if role is not None:
                    msg["role"] = role
                raw = json.dumps(msg, ensure_ascii=False).encode()
                out = ProseReview("messages").completed(raw)
                if expected == fixed:
                    self.assertEqual(json.loads(out)["content"][0]["text"], fixed)
                else:
                    self.assertEqual(out, raw)

    def test_protocol_snapshots(self):
        raw = "예약이 必要합니다."
        fixed = "예약이 필요합니다."
        block = {"type": "text", "text": raw}
        parts = [{"type": "thinking", "thinking": raw}, block]
        msg = dict(type="message", role="assistant", content=parts, stop_reason="end_turn")
        reviewed = json.loads(ProseReview("messages").completed(json.dumps(msg).encode()))
        self.assertEqual(reviewed["content"], [parts[0], dict(block, text=fixed)])
        records = [
            dict(type="content_block_delta", index=1, delta=dict(type="text_delta", text=ch)) for ch in raw
        ]
        records += [dict(type="content_block_stop", index=1)]
        review = ProseReview("messages")
        events = _frames(b"".join(review.feed(_frame(r)) for r in records))
        self.assertEqual("".join(r["delta"]["text"] for r in events[:-1]), fixed)
        part = {"type": "output_text", "text": raw, "annotations": []}
        item = dict(type="message", role="assistant", content=[part])
        out = dict(status="completed", output=[{"type": "reasoning", "summary": raw}, item])
        checked = json.loads(ProseReview("responses").completed(json.dumps(out).encode()))
        self.assertEqual(checked["output"][1]["content"][0]["text"], fixed)
        self.assertEqual(checked["output"][0]["summary"], raw)
        records = [dict(type="response.output_text.delta", delta=ch) for ch in raw]
        records += [
            dict(type="response.output_text.done", text=raw),
            dict(type="response.content_part.done", part=part),
            dict(type="response.output_item.done", item=item),
            dict(type="response.completed", response=out),
        ]
        review = ProseReview("responses")
        events = _frames(b"".join(review.feed(_frame(r)) for r in records))
        self.assertEqual("".join(r["delta"] for r in events[:-4]), fixed)
        self.assertEqual(events[-4]["text"], fixed)
        self.assertEqual(events[-3]["part"]["text"], fixed)
        self.assertEqual(events[-2]["item"]["content"][0]["text"], fixed)
        self.assertEqual(events[-1]["response"], checked)

    def test_malformed_events(self):
        first = _frame(dict(type="response.output_text.delta", delta="문서에 必要합니다"))
        for bad in (
            _frame(dict(type="response.output_text.done")),
            _frame(dict(type="response.completed", response=None)),
            b"data: {\ndata: }\n\n",
            b"data: invalid\n\n",
            b"data: [DONE]\n\n",
        ):
            with self.subTest(tail=bad):
                r = ProseReview("responses")
                self.assertEqual(r.feed(first), b"")
                self.assertEqual(r.feed(bad, eof=True), first + bad)
        no_split = event("검사가 必要합니다. ").encode()
        bad = b"data: {\ndata: }\n\n"
        self.assertEqual(ProseReview("chat").feed(bad + no_split, eof=True), bad + no_split)

    def test_large_snapshots(self):
        src = "일반 안내입니다. " * 4800 + "환불에 신청이 必要합니다."
        final = _frame(dict(type="response.output_text.done", text=src))
        self.assertGreater(len(final), 65536)
        check = ProseReview("responses")
        result = b"".join(check.feed(final[p : p + 127]) for p in range(0, len(final), 127))
        self.assertEqual(_frames(result)[0]["text"], src.replace("必要", "필요"))
        packet = event(src).encode() + event("승인이 必要합니다.").encode()
        self.assertEqual(ProseReview("chat").feed(packet), packet)

    def test_large_text_memory_boundaries(self):
        for pad in (8189, 8191, 8192, 8193, 16380):
            prefix = "한" * pad + " "
            source = prefix + "변경할수없어요. `변경할수없어요`"
            expected = prefix + "변경할 수 없어요. `변경할수없어요`"
            editor = Prose(record=True)
            self.assertEqual(editor.feed(source) + editor.flush(check=True), expected)
            self.assertEqual(editor.seen, len(source))
            self.assertEqual(editor.edits, [(source.index("수"), "수없어요", " 수 없어요")])
            self.assertLessEqual(len(editor.left), 48)
            self.assertFalse(editor.pending)
            wire = _stream("responses", [source])
            self.assertEqual(_visible("responses", ProseReview("responses").feed(wire, eof=True)), expected)

    def test_large_event_batches_and_fallback(self):
        for length in (65535, 65536, 65537):
            for suffix in (" 승인이 必要합니다.", " 승인이 必要합니다. "):
                raw = event("a" * (length - len(event(suffix).encode())) + suffix).encode()
                self.assertEqual(len(raw), length)
                raw += (SSE_STOP + SSE_DONE).encode()
                review = ProseReview("chat")
                output = review.feed(raw, eof=True)
                self.assertEqual(review.disabled, length > 65536)
                # 64 KiB에는 아직 확인할 글자가 남아 있을 때만 보류 한도가 작동한다.
                self.assertEqual(review.fallbacks, int(length == 65536 and suffix.endswith(".")))
                if review.disabled or review.fallbacks:
                    self.assertEqual(output, raw)
                else:
                    self.assertTrue(visible(output).endswith(suffix.replace("必要", "필요")))
        wire = _stream("chat", ["다시 맡길수있어요. "] * 1250)
        self.assertGreater(len(wire), 2 * 65536)
        reviewer = ProseReview("chat")
        target = reviewer.feed(wire, eof=True)
        self.assertFalse(reviewer.disabled)
        self.assertEqual(visible(target), "다시 맡길 수 있어요. " * 1250)
        for width in (113, 65535, 65536, 65537, 77001):
            reviewer = ProseReview("chat")
            out = []
            for i in range(0, len(wire), width):
                out.append(reviewer.feed(wire[i : i + width]))
                self.assertLessEqual(len(reviewer.buf), reviewer.limit)
                self.assertLessEqual(reviewer.size, 65536)
                self.assertLessEqual(len(reviewer.held), 32)
            self.assertEqual(b"".join(out) + reviewer.feed(b"", eof=True), target)
        held = event("승인이 必").encode()
        oversized = b"data: " + b" " * 300000 + b"\n\n" + wire
        for cut in (0, 1, 65535, 65536, 65537, len(oversized)):
            reviewer = ProseReview("chat")
            self.assertFalse(reviewer.feed(held))
            out = reviewer.feed(oversized[:cut]) + reviewer.feed(oversized[cut:], eof=True)
            self.assertEqual(out, held + oversized)
            self.assertTrue(reviewer.disabled)
            self.assertFalse(reviewer.buf or reviewer.held)

    def test_response_snapshot_and_request_limits(self):
        frame = _frame(dict(type="response.output_text.done", text="승인이 必要합니다."))
        limit = 2 * 1024 * 1024
        for size in (limit - 1, limit, limit + 1):
            header = b": " + b"a" * (size - len(frame) - 3) + b"\n"
            raw = header + frame
            self.assertEqual(len(raw), size)
            reviewer = ProseReview("responses")
            out = reviewer.feed(raw[:-1]) + reviewer.feed(raw[-1:], eof=True)
            self.assertEqual(reviewer.disabled, size > limit)
            if size > limit:
                self.assertEqual(out, raw)
            else:
                self.assertTrue(out.startswith(header))
                self.assertEqual(_frames(out[len(header):])[0]["text"], "승인이 필요합니다.")
            self.assertFalse(reviewer.buf or reviewer.held)
        for kind in ("chat", "messages", "responses"):
            request = _request(kind)
            key = "instructions" if kind == "responses" else "system"
            self.assertIsNotNone(review_for(kind, dict(request, **{key: "한" * 4096})))
            self.assertIsNone(review_for(kind, dict(request, **{key: "한" * 4097})))
            user = next(iter(request.values()))[0]
            user["content"] = "한" * 32768
            self.assertIsNotNone(review_for(kind, request))
            user["content"] += "글"
            self.assertIsNone(review_for(kind, request))

    def test_stream_parity(self):
        import random

        rng = random.Random(1215)
        cases = [
            "수수료는 included되지 않았습니다. 새 申請書를 받으세요.",
            "여기서 예약할수도있습니다. 안내문을 확인할수는 없습니다.",
            "빨래는 환기가 잘하는 곳에서 말리면 되요.",
            "그녀는 말했다. “비용은 included되지 않아.” 그는 理由를 이해했다.",
            "참조는 https://site.example/included되어/수수료, 첨부는 included되어.txt입니다.",
            "```\n機能은 항상 이대로 둔다.\n```\n통풍이 잘하는 그늘에서 말리세요.",
            "업체名이 名称과 다릅니다. 식별자는 `功能이`입니다.",
            "상태가 確定됐습니다. 승인이 必要합니다",
            "수수료가 included되지 않습니다.\n" * 80,
        ]
        for src in cases:
            target = proofread(src)
            self.assertEqual(proofread(target), target)
            for step in (1, 2, 7, 12, 512):
                data = (
                    "".join(event(src[i : i + step]) for i in range(0, len(src), step))
                    + SSE_STOP
                    + SSE_DONE
                ).encode()
                review = ProseReview("chat")
                pieces = []
                pos = 0
                while pos < len(data):
                    n = rng.randrange(1, 400)
                    pieces.append(review.feed(data[pos : pos + n]))
                    pos += n
                out = b"".join(pieces)
                self.assertEqual(visible(out), target, (src[:100], step))
                self.assertEqual(data.count(b"data:"), out.count(b"data:"))
                if src == target:
                    self.assertEqual(out, data)

    def test_logs_and_quotes(self):
        for literal in (
            "2026-12-15T10:11:12.321Z [WARN] 승인이 必要합니다.",
            "[INFO] 파일에 included되어 있습니다.",
            "WARN 승인이 必要합니다.",
            "INFO: 복구가 必要합니다.",
            "11:05:15 ERROR 다시 시도하면 되요.",
            r'{"key": "} 신분증이 必要합니다.", "text": "되요"}',
            r'"따옴표 \"안에 승인이 必要합니다.\" 그대로"',
            "업체 측은 “기한이 {미정이라 승인이 必要합니다.”라고 했습니다.",
            "코드 `예약이 必要합니다.` 20% $x = 10$",
            "https://example.org/必要합니다?id=5",
        ):
            editor = Prose()
            src = literal + "\n그 다음은 승인이 必要합니다."
            result = "".join(editor.feed(ch) for ch in src) + editor.flush(check=True)
            self.assertEqual(result, literal + "\n그 다음은 승인이 필요합니다.")
            self.assertEqual(proofread(src), result)
        tool = dict(content="승인이 必要합니다.", role="tool")
        raw = json.dumps({"choices": [{"message": tool, "finish_reason": "stop"}]}).encode()
        self.assertEqual(ProseReview("chat").completed(raw), raw)

    def test_fence_lines(self):
        for start, end in [
            ("~~~py\n# ~~~\n", "\n   ~~~\t \r\n"),
            ("```js\nconst t = '```';\n", "\n```\n"),
            ("   ~~~~\n~~~~ \t명령\n", "\n~~~~~\n"),
            ("  ```txt\n    ```\n", "\n   ```\n"),
            ("~~~\n> ~~~\n| ~~~\n", "\n~~~\n"),
        ]:
            inside = start + "예약이 必要합니다. " + "한글" * 60 + end
            full = inside + "그 뒤에는 신청이 必要합니다."
            editor = Prose()
            self.assertEqual(
                "".join(editor.feed(c) for c in full) + editor.flush(check=True),
                inside + "그 뒤에는 신청이 필요합니다.",
            )
        self.assertEqual(proofread("좋아요~~~ 예약이 必要합니다."), "좋아요~~~ 예약이 필요합니다.")
        self.assertEqual(proofread("입장료 $20\n승인이 必要합니다."), "입장료 $20\n승인이 필요합니다.")
        for text in (
            "~~~\n~~~ txt\n예약이 必要합니다.",
            "```py\n# ```\n신청이 必要합니다.",
            "`열린 코드에서 신청이 必要합니다.",
            "~~~\n한글" * 3,
            "```a ` b```",
        ):
            self.assertEqual(proofread(text), text)

    def test_interrupted(self):
        first = _frame(dict(type="response.output_text.delta", delta="설명입니다. 必"))
        r = ProseReview("responses")
        self.assertEqual(r.feed(first + b'data: {"incomplete"'), b"")
        self.assertEqual(r.interrupted(), first)
        self.assertEqual(r.interrupted(), b"")
        self.assertFalse(r.buf)

    def test_stream_decisions(self):
        d = "response.output_text.delta"
        for count in (0, 8, 9, 50):
            src = "이용료는 included되어 있습니다. 신청이 必要합니다."
            ref = src.replace("included", "포함")
            if count <= 8:
                ref = ref.replace("必要", "필요")
            ann = dict(type="url_citation", start_index=src.index("신청"), end_index=src.index("신청") + 2)
            part = dict(type="output_text", text=src, annotations=[ann])
            item = dict(type="message", role="assistant", content=[part])
            index = dict(output_index=1, content_index=0)
            mid = src.index("要")
            wire = (
                _frame(dict(type=d, delta=src[:mid], **index))
                + b": heartbeat\n\n" * count
                + _frame(dict(type=d, delta=src[mid:], **index))
            )
            for frame in (
                dict(type="response.output_text.annotation.added", annotation=ann, **index),
                dict(type="response.output_text.done", text=src, **index),
                dict(type="response.content_part.done", part=part, **index),
                dict(type="response.output_item.done", item=item, output_index=1),
                dict(type="response.completed", response=dict(output=[dict(type="reasoning"), item])),
            ):
                wire += _frame(frame)
            r = ProseReview("responses")
            out = b"".join(r.feed(wire[i : i + 11]) for i in range(0, len(wire), 11))
            self.assertEqual(out.count(b": heartbeat"), count)
            frames = _frames(out)
            self.assertEqual("".join(f["delta"] for f in frames[:2]), ref)
            self.assertEqual(frames[3]["text"], ref)
            for annotated in (
                frames[4]["part"],
                frames[5]["item"]["content"][0],
                frames[6]["response"]["output"][1]["content"][0],
            ):
                self.assertEqual(annotated["text"], ref)
                note = annotated["annotations"][0]
                self.assertEqual(note, frames[2]["annotation"])
                self.assertEqual(ref[note["start_index"] : note["end_index"]], "신청")
            self.assertEqual(bool(r.fallbacks), count > 8)

    def test_citations_inside_spacing_edits(self):
        for phrase, quoted, expected in (
            ("맡길수있어요", "있어요", "있어요"),
            ("맡길수있어요", "수", "수"),
            ("주실수 밖에 없어요", "밖에", "밖에"),
            ("주실수 밖에 없어요", "수 밖에", "수밖에"),
            ("오실수도 있겠어요", "있겠어요", "있겠어요"),
            ("알수있읍니다", "있읍니다", "있습니다"),
            ("알수있을거에요", "거에요", "거예요"),
            ("맡길수있어요", "맡길", "맡길"),
            ("맡길수있어요", "맡길수있어요", "맡길 수 있어요"),
        ):
            with self.subTest(phrase=phrase, quoted=quoted):
                source = "🔎 included되어 " + phrase + ". 끝"
                start = source.index(quoted)
                ann = dict(type="url_citation", start_index=start, end_index=start + len(quoted), title="메타데이터")
                part = dict(type="output_text", text=source, annotations=[ann])
                frames = [
                    dict(type="response.output_text.delta", delta=source),
                    dict(type="response.output_text.annotation.added", annotation=ann),
                    dict(type="response.output_text.done", text=source),
                    dict(type="response.content_part.done", part=part),
                ]
                wire = b"".join(map(_frame, frames))
                out = _frames(ProseReview("responses").feed(wire, eof=True))
                body = out[0]["delta"]
                self.assertEqual(body, proofread(source))
                self.assertEqual(body, out[2]["text"])
                self.assertEqual(body, out[3]["part"]["text"])
                note = out[1]["annotation"]
                self.assertEqual(out[3]["part"]["annotations"], [note])
                self.assertEqual(note["title"], ann["title"])
                self.assertEqual(body[note["start_index"]:note["end_index"]], expected)
        for start, end in ((3, 3), (4, 4), (4, 5)):
            ann = dict(start_index=start, end_index=end)
            ProseReview._annotation(ann, [(3, "수 밖에", " 수밖에")])
            self.assertEqual(ann["start_index"], ann["end_index"])
        # 여러 교정이 겹칠 때도 가능한 모든 인용 구간에서 공백 외의 글자를 유지한다.
        for source in (
            "🙂 할수있어요. 맡길수있어요.",
            "주실수 밖에 없어요. 갈수도 있겠네요.",
            "🔎 다시 주실수도있었어요. 잠깐 기댈수밖에 없습니다.",
        ):
            editor = Prose(record=True)
            result = editor.feed(source) + editor.flush(check=True)
            for start in range(len(source) + 1):
                for end in range(start, len(source) + 1):
                    ann = dict(start_index=start, end_index=end)
                    ProseReview._annotation(ann, editor.edits)
                    a, b = ann["start_index"], ann["end_index"]
                    self.assertTrue(0 <= a <= b <= len(result))
                    self.assertEqual(source[start:end].replace(" ", ""), result[a:b].replace(" ", ""))

    def test_reasoning_before_answer(self):
        thought = 'data: {"choices":[{"delta":{"reasoning_content":"必要합니다."}}]}\n\n'.encode()
        raw = thought + (event("승인이 必要합니다.") + SSE_STOP + SSE_DONE).encode()
        for pos in range(len(raw) + 1):
            reviewer = ProseReview("chat")
            result = reviewer.feed(raw[:pos]) + reviewer.feed(raw[pos:], eof=True)
            self.assertTrue(result.startswith(thought))
            self.assertEqual(visible(result), "승인이 필요합니다.")

    def test_metadata_inside_a_word(self):
        hidden = "숨은 내용은 必要합니다."
        args = json.dumps(dict(query=hidden), ensure_ascii=False)
        for kind, marker in (
            ("chat", dict(type="chunk", choices=[dict(delta=dict(reasoning_content=hidden))])),
            ("chat", dict(type="chunk", choices=[], usage=dict(total_tokens=42))),
            ("messages", dict(type="content_block_delta", index=1, delta=dict(type="thinking_delta", thinking=hidden))),
            ("messages", dict(type="content_block_delta", index=1, delta=dict(type="input_json_delta", partial_json=args))),
            ("responses", dict(type="response.reasoning_summary_text.delta", delta=hidden)),
            ("responses", dict(type="response.function_call_arguments.delta", delta=args)),
        ):
            for pieces, expected in ((["지금 必", "要합니다."], "지금 필요합니다."),
                                     (["맡길수", "있어요."], "맡길 수 있어요.")):
                first, rest = _stream(kind, pieces).split(b"\n\n", 1)
                middle = _frame(marker)
                wire = first + b"\n\n" + middle + rest
                editor = ProseReview(kind)
                out = b"".join(editor.feed(bytes([b])) for b in wire) + editor.feed(b"", eof=True)
                self.assertEqual(out.count(middle), 1)
                self.assertEqual(out.split(b"\n\n")[1], middle[:-2])
                self.assertEqual(_visible(kind, out.replace(middle, b"")), expected)
                interrupted = ProseReview(kind)
                head = first + b"\n\n" + middle
                self.assertEqual(interrupted.feed(head) + interrupted.interrupted(), head)

    def test_stream_nontarget_fields(self):
        src = "승인이 必要합니다."
        fixed = "승인이 필요합니다."

        def chat_wire(delta, **choice):
            item = {"index": 0, "delta": delta, "finish_reason": None}
            item.update(choice)
            data = {"choices": [item]}
            return ("data: " + json.dumps(data, ensure_ascii=False) + "\n\n" + SSE_STOP + SSE_DONE).encode()

        for delta, choice in (
            ({"content": src}, {}),
            ({"role": "assistant", "content": src}, {}),
        ):
            with self.subTest(protocol="chat", delta=delta):
                self.assertEqual(visible(ProseReview("chat").feed(chat_wire(delta, **choice), eof=True)), fixed)
        for delta, choice in (
            ({"role": "user", "content": src}, {}),
            ({"role": "tool", "content": src}, {}),
            ({"content": src, "refusal": "거절"}, {}),
            ({"content": src, "annotations": [{}]}, {}),
            ({"content": src, "tool_calls": [{}]}, {}),
            ({"content": src}, {"logprobs": {"content": [{}]}}),
        ):
            with self.subTest(protocol="chat", delta=delta, choice=choice):
                raw = chat_wire(delta, **choice)
                self.assertEqual(ProseReview("chat").feed(raw, eof=True), raw)

        for role in ("assistant", "user", "tool"):
            with self.subTest(protocol="chat", separate_role=role):
                first = {"choices": [{"index": 0, "delta": {"role": role}}]}
                raw = ("data: " + json.dumps(first) + "\n\n" + event(src) + SSE_STOP + SSE_DONE).encode()
                out = ProseReview("chat").feed(raw, eof=True)
                if role == "assistant":
                    self.assertEqual(visible(out), fixed)
                else:
                    self.assertEqual(out, raw)

        def message_frame(frame_extra=(), delta_extra=()):
            frame = {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": src}}
            frame.update(frame_extra)
            frame["delta"].update(delta_extra)
            return _frame(frame)

        message_stop = _frame({"type": "content_block_stop", "index": 0})
        for extra in ({"role": "assistant"}, {}):
            with self.subTest(protocol="messages", extra=extra):
                frames = _frames(ProseReview("messages").feed(message_frame(extra) + message_stop, eof=True))
                self.assertEqual(frames[0]["delta"]["text"], fixed)
        for frame_extra, delta_extra in (
            ({"role": "user"}, {}),
            ({"role": "tool"}, {}),
            ({}, {"role": "user"}),
            ({}, {"refusal": "거절"}),
            ({}, {"annotations": [{}]}),
            ({"logprobs": [{}]}, {}),
        ):
            with self.subTest(protocol="messages", frame=frame_extra, delta=delta_extra):
                raw = message_frame(frame_extra, delta_extra) + message_stop
                self.assertEqual(ProseReview("messages").feed(raw, eof=True), raw)

        def response_frame(extra=()):
            frame = {
                "type": "response.output_text.delta",
                "output_index": 0,
                "content_index": 0,
                "delta": src,
            }
            frame.update(extra)
            return _frame(frame)

        response_done = _frame(
            {"type": "response.output_text.done", "output_index": 0, "content_index": 0, "text": src}
        )
        for extra in ({"role": "assistant"}, {}):
            with self.subTest(protocol="responses", extra=extra):
                frames = _frames(ProseReview("responses").feed(response_frame(extra) + response_done, eof=True))
                self.assertEqual(frames[0]["delta"], fixed)
        for extra in (
            {"role": "user"},
            {"role": "tool"},
            {"refusal": "거절"},
            {"annotations": [{}]},
            {"logprobs": [{}]},
        ):
            with self.subTest(protocol="responses", extra=extra):
                raw = response_frame(extra) + response_done
                self.assertEqual(ProseReview("responses").feed(raw, eof=True), raw)

    def test_protected_metadata_before_text(self):
        text = "다시 꺼낼수있어요. 승인이 必要합니다."
        part = dict(type="text", text=text)
        item = dict(type="message", role="assistant", content=[dict(part, type="output_text")])
        chat = dict(choices=[dict(message=dict(content=text), finish_reason="stop")])
        for kind, body in (
            ("messages", dict(stop_reason="end_turn", content=[dict(part, citations=[{}])])),
            ("messages", dict(stop_reason="end_turn", content=[dict(part, role="tool")])),
            ("messages", dict(stop_reason="end_turn", content=[dict(part, type="output_text")])),
            ("responses", dict(status="completed", output=[dict(item, logprobs=[{}])])),
            ("responses", dict(status="completed", output=[dict(item, content=[dict(part, type="output_text", role="user")])])),
            ("chat", dict(chat, annotations=[{}])), ("chat", dict(chat, logprobs=[{}])),
        ):
            raw = json.dumps(body, ensure_ascii=False).encode()
            self.assertEqual(ProseReview(kind).completed(raw), raw)

        m = _frame(dict(type="content_block_delta", index=0, delta=dict(type="text_delta", text=text)))
        r = _frame(dict(type="response.output_text.delta", output_index=0, delta=text))
        for kind, first, following in (
            ("messages", dict(type="message_start", message=dict(role="user")), m),
            ("messages", dict(type="content_block_start", index=0, content_block=dict(part, text="", citations=[{}])), m),
            ("messages", dict(type="content_block_start", index=0, content_block=dict(part, text="앞말")), m),
            ("messages", dict(type="content_block_start", index=0, content_block=dict(type="tool_use")), m),
            ("messages", dict(type="content_block_delta", index=0, delta=dict(type="citations_delta", citation={})), m),
            ("responses", dict(type="response.output_item.added", output_index=0, item=dict(item, role="user")), r),
            ("responses", dict(type="response.content_part.added", output_index=0, part=dict(part, type="refusal")), r),
            ("chat", dict(type="chunk", choices=[dict(index=1, delta={})]), event(text).encode()),
            ("chat", dict(type="chunk", choices=[dict(delta={}), dict(delta={})]), event(text).encode()),
            ("chat", dict(type="chunk", choices=[dict(delta=dict(content=text), finish_reason="length")]), b""),
        ):
            raw = _frame(first) + following
            reviewer = ProseReview(kind)
            self.assertEqual(b"".join(reviewer.feed(bytes([b])) for b in raw) + reviewer.feed(b"", eof=True), raw)

    def test_only_matching_response_snapshots(self):
        source = "🔎 다시 꺼낼수있어요."
        changed = source.replace("다시", "처음")
        start = _frame(dict(type="response.output_text.delta", delta=source))
        for text in (changed, source + "!", source[:-2], source.replace("있", "없")):
            done = _frame(dict(type="response.output_text.done", text=text))
            reviewer = ProseReview("responses")
            out = reviewer.feed(start + done, eof=True)
            self.assertEqual(_frames(out)[0]["delta"], proofread(source))
            self.assertTrue(out.endswith(done))
        item = dict(type="message", role="assistant", content=[dict(type="output_text", text=source)])
        incomplete = _frame(dict(type="response.incomplete", response=dict(output=[item])))
        self.assertEqual(ProseReview("responses").feed(incomplete, eof=True), incomplete)

    def test_render_offsets_order_and_utf8_boundaries(self):
        pieces = ["일정을 変", "更할수있", "읍니다. 끝"]
        ids = ["m%d" % i for i in range(len(pieces))]

        def packet(i, piece, conflict):
            # SSE 이벤트 ID는 조각별로 달라도 되지만 Chat 응답 ID는 같아야 한다.
            header = "" if conflict else "id: " + ids[i] + "\n"
            frame = {
                "id": ids[i] if conflict else "m",
                "meta": {"part": i},
                "choices": [{"index": 0, "delta": {"content": piece}, "finish_reason": None}],
            }
            return header + "data: " + json.dumps(frame, ensure_ascii=False) + "\n\n"

        expected = proofread("".join(pieces))
        for conflict in (False, True):
            body = "".join(packet(i, piece, conflict) for i, piece in enumerate(pieces))
            wire = (body + SSE_STOP + SSE_DONE).encode()
            for pos in range(len(wire) + 1):
                with self.subTest(conflict=conflict, split=pos):
                    review = ProseReview("chat")
                    out = review.feed(wire[:pos]) + review.feed(wire[pos:], eof=True)
                    if conflict:
                        self.assertEqual(out, wire)
                        continue
                    self.assertEqual(visible(out), expected)
                    self.assertEqual(out.count(b"data:"), wire.count(b"data:"))
                    frames = _frames(out[:-len(SSE_DONE)])
                    self.assertEqual([f["id"] for f in frames if "id" in f], ["m"] * len(pieces))
                    self.assertEqual([f["meta"]["part"] for f in frames if "meta" in f], list(range(len(pieces))))
                    self.assertEqual([x[4:] for x in out.decode().splitlines() if x.startswith("id: ")], ids)

    def test_distinct_parts_and_metadata(self):
        text = "예약이 必要합니다. "
        literal = dict(type="output_text", text="", annotations=[dict(type="url_citation")])
        events = [dict(type="response.content_part.added", output_index=0, content_index=0, part=literal)]
        for i, j, piece in [(0, 0, text), (1, 0, "`" + text), (1, 1, text), (1, 0, "`"), (2, 0, text)]:
            events.append(
                dict(
                    type="response.output_text.delta",
                    output_index=i,
                    content_index=j,
                    delta=piece,
                    logprobs=[{}] if i == 2 else [],
                )
            )
        items = [
            dict(type="message", role="assistant", content=[dict(type="output_text", text=t) for t in ts])
            for ts in ([text], ["`" + text + "`", text], [text])
        ]
        events.append(dict(type="response.completed", response=dict(output=items)))
        frames = _frames(ProseReview("responses").feed(b"".join(_frame(e) for e in events), eof=True))
        fixed = text.replace("必要", "필요")
        self.assertEqual([f["delta"] for f in frames[1:-1]], [text, "`" + text, fixed, "`", text])
        items[1]["content"][1]["text"] = fixed
        self.assertEqual(frames[-1]["response"]["output"], items)
        msg = dict(type="content_block_delta")
        chunks = [(2, "`" + text), (4, text), (2, "`")]
        body = b"".join(
            _frame(dict(msg, index=i, delta=dict(type="text_delta", text=s))) for i, s in chunks
        )
        frames = _frames(ProseReview("messages").feed(body, eof=True))
        self.assertEqual([f["delta"]["text"] for f in frames], ["`" + text, fixed, "`"])

    def test_review_bounds(self):
        original = "예약이 必要합니다. " * 150
        r = ProseReview("responses")
        src = _frame(dict(type="response.output_text.delta", delta=original, output_index=0))
        done = _frame(dict(type="response.output_text.done", text=original, output_index=0))
        frames = _frames(r.feed(src + done))
        self.assertEqual(frames[0]["delta"], frames[1]["text"])
        self.assertEqual(frames[0]["delta"].count("필요"), 128)
        self.assertEqual(frames[0]["delta"].count("必要"), 22)
        for i in range(1, 25):
            packet = _frame(
                dict(type="response.output_text.delta", delta="신청이 必要합니다. ", output_index=i)
            )
            out = r.feed(packet)
            if i >= 16:
                self.assertEqual(out, packet)
        self.assertEqual(len(r.parts), 16)

    def test_glossary(self):
        for text in ("그 단어의 뜻을 알려 줘.", "그 표현은 무슨 뜻인가요?", "단어 설명을 부탁해요."):
            self.assertIsNone(review_for("responses", dict(input=text)))
        req = {
            "messages": [
                dict(role="assistant", content="이름은 people입니다."),
                dict(role="user", content="앞에서 소개한 이름을 설명해 줘."),
            ]
        }
        r = review_for("chat", req)
        self.assertIn("people", r.keep)
        literal = (event("people은 ‘사람들’이라는 뜻입니다.") + SSE_STOP + SSE_DONE).encode()
        self.assertEqual(r.feed(literal, eof=True), literal)

    def test_nested_fences(self):
        for prefix, suffix in [
            ("``", "``"),
            ("```js\nlet s = `", "`\n```"),
            ("~~~~\n~~~\n", "\n~~~~"),
            ("````\n```\n", "\n````"),
        ]:
            inside = prefix + "어제 必要합니다. " + "한글" * 60 + suffix + "\n"
            with self.subTest(prefix=prefix):
                self.assertEqual(proofread(inside + " 다음은 必要합니다."), inside + " 다음은 필요합니다.")
        self.assertEqual(proofread(r"\` 오늘은 必要합니다."), r"\` 오늘은 필요합니다.")

    def test_heartbeat(self):
        for marker in (": heartbeat\n\n", event(""), 'event: ping\ndata: {"type":"ping"}\n\n'):
            stream = (event("지금 必") + marker + event("要합니다.") + SSE_STOP + SSE_DONE).encode()
            r = ProseReview("chat")
            answer = b"".join(r.feed(bytes([ch])) for ch in stream) + r.feed(b"", eof=True)
            self.assertIn(marker.encode(), answer)
            self.assertEqual(answer.count(b"data:"), stream.count(b"data:"))
            self.assertEqual(visible(answer.replace(marker.encode(), b"")), "지금 필요합니다.")
            unchanged = stream.replace("必".encode(), "필".encode()).replace("要".encode(), "요".encode())
            self.assertEqual(ProseReview("chat").feed(unchanged, eof=True), unchanged)

    def test_adjacent_words(self):
        for word in ("必要합니다.", "included되어", "具体적으로", "people은", "통풍이 잘하는"):
            sentences = " ".join([word] * 74)
            chunks = [word[:1]] + [word[1:] + " " + word[:1]] * 73 + [word[1:]]
            packets = [event(chunk).encode() for chunk in chunks]
            packet_tail = (SSE_STOP + SSE_DONE).encode()
            r = ProseReview("chat")
            answer = []
            for packet in packets:
                answer.append(r.feed(packet))
                self.assertLessEqual(len(r.held), 2)
            answer.append(r.feed(packet_tail, eof=True))
            output = b"".join(answer)
            self.assertEqual(visible(output), proofread(sentences), word)
            self.assertEqual(output.count(b"data:"), len(packets) + 2)
            if proofread(sentences) == sentences:
                self.assertEqual(output, b"".join(packets) + packet_tail)
            frame = _frame(dict(type="response.output_text.done", text=sentences))
            wire = b"".join(_frame(dict(type="response.output_text.delta", delta=c)) for c in chunks)
            frames = _frames(ProseReview("responses").feed(wire + frame, eof=True))
            self.assertEqual("".join(f["delta"] for f in frames[:-1]), frames[-1]["text"])
            self.assertEqual(frames[-1]["text"], proofread(sentences))

    def test_instructions(self):
        user = {"role": "user", "content": "안녕!"}
        for role in ("system", "developer"):
            self.assertIsNone(
                review_for("chat", {"messages": [{"role": role, "content": "Answer in English."}, user]})
            )
        self.assertIsNone(
            review_for("messages", {"system": [{"type": "text", "text": "JSON only"}], "messages": [user]})
        )
        self.assertIsNone(review_for("responses", {"instructions": "Return verbatim.", "input": "안녕!"}))
        self.assertIsNotNone(
            review_for("responses", {"instructions": "Reply in Korean.", "input": "안녕!"})
        )
        self.assertIsNone(review_for("responses", {"input": "한" * 32769}))

    def test_split_instructions_and_prefill(self):
        def parts(a, b):
            return [{"type": "text", "text": t} for t in (a, b)]

        user = {"role": "user", "content": "설명해 주세요."}
        for instruction in ("JSON만 출력해 줘", "JSON으로 답해", "JSON 형식으로 작성해 줘", "CSV로만 답해", "한국어로 번역해 주세요", "원문 그대로"):
            for cut in range(len(instruction) + 1):
                content = parts(instruction[:cut], instruction[cut:])
                self.assertIsNone(review_for("chat", {"messages": [dict(user, content=content)]}))
                self.assertIsNone(review_for("messages", {"system": content, "messages": [user]}))
                self.assertIsNone(review_for("responses", {"input": [dict(user, content=content)]}))
        prefill = {"role": "assistant", "content": "{"}
        self.assertIsNone(review_for("messages", {"messages": [user, prefill]}))
        self.assertIsNone(review_for("responses", {"input": [user, prefill]}))
        self.assertIsNone(review_for("chat", {"messages": [user, dict(prefill, prefix=True)]}))
        self.assertIsNotNone(review_for("messages", {"messages": [user, prefill, user]}))
        self.assertIsNotNone(review_for("responses", {"input": "JSON 형식을 쉽게 설명해 줘."}))
        self.assertIsNone(review_for("chat", {"messages": [
            {"role": "developer", "content": "영어 원문을 번역해 주세요."}, user
        ]}))

    def test_adjacent_translation_preserves_original(self):
        for text in ("시간 时间이", "데이터 数据가", "시간  时间이", "시간　时间이"):
            for cut in range(len(text) + 1):
                editor = Prose()
                self.assertEqual(editor.feed(text[:cut]) + editor.feed(text[cut:]) + editor.flush(check=True), text)
        self.assertEqual(proofread("현재 时间이 부족합니다."), "현재 시간이 부족합니다.")

    def test_split_source_name(self):
        raw = json.dumps({"choices": [{"message": {"content": "customers는"}, "finish_reason": "stop"}]}).encode()
        wire = (event("cus") + event("tomers는") + SSE_STOP + SSE_DONE).encode()
        for cut in range(1, len("customers")):
            parts = [{"type": "text", "text": t} for t in ("customers"[:cut], "customers"[cut:] + "를 알려 줘.")]
            req = {"messages": [{"role": "user", "content": parts}]}
            reviewer = review_for("chat", req)
            self.assertEqual(reviewer.completed(raw), raw)
            self.assertEqual(reviewer.feed(wire, eof=True), wire)

    def test_instruction_terms_and_literal_requests(self):
        user = {"role": "user", "content": "알려 주세요."}
        self.assertIsNone(review_for("chat", {"messages": [
            {"role": "system", "content": "Always reply"},
            {"role": "developer", "content": "in English please"}, user]}))
        self.assertIsNone(review_for("responses", {"instructions": "Output in Japanese.", "input": "알려 줘."}))
        self.assertIsNone(review_for("responses", {"input": "제시한 대로 적어 주세요."}))
        self.assertIsNotNone(review_for("responses", {"input": "제시한 대로 계산해 주세요."}))
        raw = json.dumps({"choices": [{"message": {"content": "results를"}, "finish_reason": "stop"}]}).encode()
        wire = (event("res") + event("ults를") + SSE_STOP + SSE_DONE).encode()
        self.assertEqual(proofread("results를"), "결과를")
        for role in ("system", "developer"):
            req = {"messages": [{"role": role, "content": "필드 이름은 results입니다."}, user]}
            self.assertEqual(review_for("chat", req).completed(raw), raw)
            self.assertEqual(review_for("chat", req).feed(wire, eof=True), wire)

    def test_candidate_limit_and_empty_metadata(self):
        for n in (23, 24, 25):
            editor = Prose()
            src = "수" + "가" * (n - 1)
            result = editor.feed("할" + src)
            self.assertEqual(len(editor.pending), n if n < 24 else 0)
            self.assertEqual(result + editor.flush(check=True), "할" + src)
        for value in (None, [], {}, False):
            delta = {"content": "갈수 있습니다.", "annotations": value}
            frame = {"choices": [{"index": 0, "delta": delta, "logprobs": value}]}
            raw = ("data: " + json.dumps(frame) + "\n\n" + SSE_STOP + SSE_DONE).encode()
            self.assertEqual(visible(ProseReview("chat").feed(raw, eof=True)), "갈 수 있습니다.")

    def test_following_space_and_negative_ending(self):
        for src, dst in [
            ("그럴수 밖에 없죠", "그럴 수밖에 없죠"),
            ("할수 밖에는 없다", "할 수밖에는 없다"),
            ("기다릴수밖에 없잖아요.", "기다릴 수밖에 없잖아요."),
            ("갈수 밖에서", "갈수 밖에서"),
            ("确认할수 대책", "확인할 수 대책"),
            ("할수  있다", "할 수  있다"),
            ("할수 ", "할 수 "),
            ("할수 밖에 있읍니다.", "할 수 밖에 있습니다."),
        ]:
            self.assertEqual(proofread(src), dst)
            self.assertEqual(proofread(dst), dst)
            wire = ("".join(event(ch) for ch in src) + SSE_STOP + SSE_DONE).encode()
            reviewer = ProseReview("chat")
            out = b"".join(reviewer.feed(wire[i:i+1]) for i in range(len(wire)))
            self.assertEqual(visible(out + reviewer.feed(b"", eof=True)), dst)

    def test_spacing_with_predicate_context(self):
        for src, expected in [
            ("회수할 수 밖에 없습니다.", "회수할 수밖에 없습니다."),
            ("갈수 밖에 없읍니다.", "갈 수밖에 없습니다."),
            ("갈수 있습니다.", "갈 수 있습니다."),
            ("갈수가(渴水)", "갈수가(渴水)"),
            ("갈수.", "갈수."),
            ("갈수 있어야 합니다.", "갈 수 있어야 합니다."),
            ("일정을 変更할수 있어야 합니다.", "일정을 변경할 수 있어야 합니다."),
            ("쓸수 있었던", "쓸 수 있었던"),
            ("말실수가 있었습니다.", "말실수가 있었습니다."),
            ("김철 거에요.", "김철 거에요."),
            ("수도권 갈수 대책", "수도권 갈수 대책"),
            ("갈수는 가뭄과 관련됩니다.", "갈수는 가뭄과 관련됩니다."),
            ("기다릴수록", "기다릴수록"),
            ("실수가 있습니다.", "실수가 있습니다."),
            ("서울 수도 요금", "서울 수도 요금"),
            ("김철 수도사", "김철 수도사"),
            ("変更할수도 있습니다.", "변경할 수도 있습니다."),
            ("変更할수 밖에 없어요.", "변경할 수밖에 없어요."),
        ]:
            self.assertEqual(proofread(src), expected)
            self.assertEqual(proofread(expected), expected)
            for cut in range(len(src) + 1):
                editor = Prose()
                self.assertEqual(editor.feed(src[:cut]) + editor.feed(src[cut:]) + editor.flush(check=True), expected)

    def test_spacing_across_verbs(self):
        verbs = "예약할 처리할 확인할 표준화할 이용할 볼 갈 먹을 읽을 받을 찾을 쓸 만들 옮길 고를 도울 들을 넣을 배울 바꿀"
        verbs += " 뽑을 빌릴 건널 세울 가르칠 기다릴 모을 멈출"
        for verb in verbs.split():
            for wrong, right in (("수있어요", " 수 있어요"), ("수도있겠네요", " 수도 있겠네요"),
                                 ("수없었는데", " 수 없었는데"), ("수밖에없었습니다", " 수밖에 없었습니다"),
                                 ("거에요", " 거예요")):
                src, dst = f"다시 {verb}{wrong}.", f"다시 {verb}{right}."
                self.assertEqual(proofread(src), dst)
                self.assertEqual(proofread(dst), dst)
                editor = Prose()
                self.assertEqual("".join(editor.feed(ch) for ch in src) + editor.flush(check=True), dst)

    def test_request_scope(self):
        question = {"messages": [{"role": "user", "content": "한 줄로 알려 줘."}]}
        for kind in ("chat", "messages"):
            self.assertIsNotNone(review_for(kind, question))
        self.assertIsNotNone(review_for("responses", {"input": "안녕!"}))
        for options in (
            {"response_language": "auto"},
            {"response_language": None},
            {"response_language": "en"},
            {"korean_filter": False},
            {"korean_prose": False},
            {"response_format": {"type": "json_object"}},
            {"logprobs": True},
            {"n": 2},
            {"output_config": {"format": "json"}},
            {"logit_bias": {"7": 10}},
        ):
            self.assertIsNone(review_for("chat", {**question, **options}))
        for text in (
            "원문 그대로 써 줘.",
            "영어로 번역해 줘.",
            "Give me a summary.",
            "한국어로 반복해 줘.",
        ):
            self.assertIsNone(review_for("responses", {"input": text}))
        self.assertIsNone(
            review_for("responses", {"input": "자료야.", "text": {"format": {"type": "json_schema"}}})
        )
        self.assertIsNotNone(
            review_for("chat", {"response_language": "KO", "messages": [{"role": "user", "content": "Hi"}]})
        )
        with self.assertRaises(ValueError):
            review_for("other", question)

    def test_literal_and_structured_bypass(self):
        for kind in ("chat", "messages", "responses"):
            key = "input" if kind == "responses" else "messages"
            for text in (
                "JSON 형태로 줘.", "yaml로 보여줘", "JSON을 출력해 줘.", "Return JSON. 한국어로 해 줘.",
                "그림에 있는 글을 옮겨 적어줘", "원본을 재현해 줘", "이 문장을 바꾸지 마.",
                "문구를 정확히 출력해", "내용은 수정하지 마세요.", "내가 적은 대로 고치지 말아 줘.",
            ):
                request = {key: [{"role": "user", "content": text}]}
                self.assertIsNone(review_for(kind, request), (kind, text))
            request = {key: [{"role": "user", "content": "CSV 형식을 쉽게 설명해 주세요."}]}
            self.assertIsNotNone(review_for(kind, request))
            for option in ("json_mode", "guided_json", "guided_grammar", "structured_outputs", "output_format"):
                self.assertIsNone(review_for(kind, {**request, option: True}))

    def test_source_terms_and_metadata(self):
        user = {"role": "user", "content": "people 이름은 유지해 줘."}
        tool = {"role": "tool", "content": "名称"}
        for kind, request in [
            ("chat", {"messages": [user, tool]}),
            (
                "messages",
                {
                    "messages": [
                        user,
                        {
                            "role": "user",
                            "content": [
                                {"type": "tool_result", "content": [{"type": "text", "text": "名称"}]}
                            ],
                        },
                    ]
                },
            ),
            ("responses", {"input": [user, {"type": "function_call_output", "output": "名称"}]}),
        ]:
            r = review_for(kind, request, keep={"重要"})
            self.assertTrue({"people", "名称", "重要"} <= r.keep)
            self.assertEqual(
                proofread("people은 名称을 重要하게 봅니다.", r.keep), "people은 名称을 重要하게 봅니다."
            )
        raw = {
            "id": "test",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "reasoning_content": "原文 必要합니다.",
                        "content": "승인이 必要합니다.",
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {"total_tokens": 10},
        }
        encoded = json.dumps(raw).encode()
        raw["choices"][0]["message"]["content"] = "승인이 필요합니다."
        self.assertEqual(json.loads(ProseReview("chat").completed(encoded)), raw)
        raw["choices"][0]["finish_reason"] = "length"
        raw["choices"][0]["message"]["content"] = "승인이 必要합니다."
        encoded = json.dumps(raw).encode()
        self.assertEqual(ProseReview("chat").completed(encoded), encoded)

    def test_compound_corrections(self):
        pairs = [
            ("그럴수밖에 없읍니다.", "그럴 수밖에 없습니다."),
            ("일정을 変更할수밖에 없읍니다.", "일정을 변경할 수밖에 없습니다."),
            ("그럴수밖에없읍니까?", "그럴 수밖에 없습니까?"),
            ("일정을 変更할수있읍니다.", "일정을 변경할 수 있습니다."),
            ("갈수도있읍니까?", "갈 수도 있습니까?"),
            ("읽을수없읍니다.", "읽을 수 없습니다."),
            ("처리할수도있겠네요.", "처리할 수도 있겠네요."),
            ("변경할수없나요?", "변경할 수 없나요?"),
            ("알수없어서", "알 수 없어서"),
            ("그럴수밖에 없겠네요.", "그럴 수밖에 없겠네요."),
            ("갈수있었을까요?", "갈 수 있었을까요?"),
            ("읽을수없었는데", "읽을 수 없었는데"),
            ("처리할거에요.", "처리할 거예요."),
            ("그럴거예요.", "그럴 거예요."),
            ("이제 確認할수있습니다.", "이제 확인할 수 있습니다."),
            ("세금이 included되요.", "세금이 포함돼요."),
            ("환급액이 approved됬습니다.", "환급액이 승인됐습니다."),
            ("이것은 情報이에요.", "이것은 정보예요."),
            ("다른 方法이예요.", "다른 방법이에요."),
        ]
        for src, expected in pairs:
            self.assertEqual(proofread(src), expected)
            self.assertEqual(proofread(expected), expected)
            for split in range(len(src) + 1):
                editor = Prose(record=True)
                text = editor.feed(src[:split]) + editor.feed(src[split:]) + editor.flush(check=True)
                self.assertEqual(text, expected)
                (at, old, new), = editor.edits
                self.assertEqual(src[:at] + new + src[at + len(old) :], expected)

    def test_ambiguous_forms_and_names(self):
        for text in (
            '변경할수있읍니다.txt',
            '`갈수도있읍니까?`',
            '“알수없어서”',
            'https://example.org/갈수있나요',
            '변경할\n수있나요?',
            '처리할수없나요청서',
            "그럴수밖에 있습니다.", "볼수록 좋습니다.", "서울은 수도입니다.",
            "그거에요.", "할거래요.", "증거에요.", "미리 確認할수록", "users할수있습니다.",
            "세금은 included되요.txt", "그럴수밖에 없읍니다.txt", "https://example.org/처리할거에요",
            "‘미리 確認할수있습니다.’", "`처리할거에요`", "New users예요.",
        ):
            self.assertEqual(proofread(text), text)
        self.assertEqual(proofread("미리 確認할수있습니다.", keep={"確認"}), "미리 確認할수있습니다.")

    def test_split_compound_sse(self):
        for src, expected in [
            ("일정을 変更할수있읍니다.", "일정을 변경할 수 있습니다."),
            ("처리할수도있겠네요.", "처리할 수도 있겠네요."),
            ("일정이 変更될수밖에 없읍니다.", "일정이 변경될 수밖에 없습니다."),
            ("그럴수밖에 있읍니다.", "그럴수밖에 있습니다."),
            ("그럴수밖에 없읍니다.txt", "그럴수밖에 없읍니다.txt"),
        ]:
            wire = ("".join(map(event, src)) + SSE_STOP + SSE_DONE).encode()
            for pos in range(len(wire) + 1):
                review = ProseReview("chat")
                result = review.feed(wire[:pos]) + review.feed(wire[pos:], eof=True)
                self.assertEqual(visible(result), expected)


class SourceTermTests(unittest.TestCase):
    kinds = ("chat", "messages", "responses")
    source = "customers는 results를 씁니다. 다시 맡길수있어요."
    fixed = "고객들은 결과를 씁니다. 다시 맡길 수 있어요."
    named = "customers는 결과를 씁니다. 다시 맡길 수 있어요."
    both = "customers는 results를 씁니다. 다시 맡길 수 있어요."

    @staticmethod
    def parts(*texts):
        return [dict(type="input_text" if i % 2 else "text", text=t) for i, t in enumerate(texts)]

    @staticmethod
    def request(kind, origin, parts, question="항목을 알려 주세요."):
        key = "input" if kind == "responses" else "messages"
        user = dict(role="user", content=question)
        if origin == "tool":
            if kind == "chat":
                item = dict(role="tool", content=parts)
            elif kind == "messages":
                item = dict(role="user", content=[dict(type="tool_result", content=parts)])
            else:
                item = dict(type="function_call_output", output=parts)
            return {key: [user, item]}
        if origin == "top":
            return {key: [user], "instructions" if kind == "responses" else "system": parts}
        if origin == "last":
            return {key: [dict(role="user", content=parts)]}
        return {key: [dict(role=origin, content=parts), user]}

    def check(self, kind, req, target, src=None):
        src = src or self.source
        raw = json.dumps(_body(kind, src)).encode()
        wire = _stream(kind, list(src))
        for path in ("JSON", "SSE"):
            with self.subTest(path=path):
                r = review_for(kind, req)
                self.assertIsNotNone(r)
                if path == "JSON":
                    out = r.completed(raw)
                    self.assertEqual(json.loads(out), _body(kind, target))
                else:
                    out = b"".join(r.feed(wire[i:i+73]) for i in range(0, len(wire), 73)) + r.feed(b"", eof=True)
                    self.assertEqual(_visible(kind, out), target)
                if src == target:
                    self.assertEqual(out, raw if path == "JSON" else wire)

    def test_single_and_split_names(self):
        for kind in self.kinds:
            for origin in ("tool", "user", "assistant", "system", "developer", "top", "last"):
                for chunks, expected in (
                    (["표제는 customers 입니다."], self.named),
                    (["표제는 cus", "tomers 입니다."], self.named),
                    (["표제는 customers", "results 입니다."], self.both),
                    (["표제는 cus", " ", "tomers 입니다."], self.fixed),
                    (["표제는 Customers 입니다."], self.fixed),
                ):
                    with self.subTest(kind=kind, origin=origin, chunks=chunks):
                        self.check(kind, self.request(kind, origin, self.parts(*chunks)), expected)

    def test_character_fragments_and_particles(self):
        src = "customers는 名称을 보고, пользователь이 results를 씁니다. 다시 맡길수있어요."
        target = "customers는 名称을 보고, пользователь이 결과를 씁니다. 다시 맡길 수 있어요."
        parts = self.parts(*"자료 customers,名称,пользователь.")
        for kind in self.kinds:
            for origin in ("tool", "user", "system", "last"):
                with self.subTest(kind=kind, origin=origin):
                    req = self.request(kind, origin, parts)
                    self.check(kind, req, target, src)
                    self.check(kind, req, "customers와 名称을 씁니다.", "customers와 名称을 씁니다.")

    def test_text_run_boundaries(self):
        left, right = self.parts("표제는 cus", "tomers 입니다.")
        for kind in self.kinds:
            for origin in ("tool", "user", "system", "last"):
                for gap, expected in (
                    (dict(type="text", text=""), self.named),
                    (dict(type="image", text="customers"), self.fixed),
                    (dict(type="tool_result", content=""), self.fixed),
                    (dict(type="text", text=None), self.fixed),
                    (None, self.fixed),
                ):
                    with self.subTest(kind=kind, origin=origin, gap=gap):
                        self.check(kind, self.request(kind, origin, [left, gap, right]), expected)

    def test_separate_messages_and_tool_results(self):
        left, right = self.parts("표제는 cus", "tomers 입니다.")
        for kind in self.kinds:
            key = "input" if kind == "responses" else "messages"
            for origin in ("tool", "system", "user"):
                with self.subTest(kind=kind, origin=origin):
                    a, b = (self.request(kind, origin, [part])[key] for part in (left, right))
                    messages = a + b[1:] if origin == "tool" else a[:1] + b
                    self.check(kind, {key: messages}, self.fixed)
        tools = [dict(type="tool_result", content=[part]) for part in (left, right)]
        self.check("messages", self.request("messages", "last", self.parts("안내해 줘.") + tools), self.fixed)

    def test_nested_result_and_request_isolation(self):
        parts = self.parts("번역해. JSON only. cus", "tomers")
        nested = dict(type="tool_result", content=parts)
        outer = self.parts("res") + [nested] + self.parts("ults")
        req = self.request("messages", "tool", outer)
        req["messages"][-1]["content"].extend(self.parts("알려 줘."))
        self.check("messages", req, self.named)
        self.check("messages", _request("messages"), self.fixed)
        self.check("messages", req, self.named)

    def test_only_directives_and_user_choose_mode(self):
        for kind in self.kinds:
            for prompt in ("한국어로 번역해.", "원문 그대로.", "JSON만 출력해."):
                parts = self.parts(*prompt)
                with self.subTest(kind=kind, prompt=prompt):
                    self.check(kind, self.request(kind, "tool", parts), self.fixed)
                    self.assertIsNone(review_for(kind, self.request(kind, "tool", parts, "List fields.")))
                    for origin in ("last", "system", "developer", "top"):
                        self.assertIsNone(review_for(kind, self.request(kind, origin, parts)))

    def test_split_source_budgets(self):
        for kind in self.kinds:
            for origin, limit in (("top", 4096), ("last", 32768), ("tool", 32767), ("user", 32767)):
                for offset in (-1, 0, 1):
                    with self.subTest(kind=kind, origin=origin, offset=offset):
                        parts = self.parts("가" * (limit + offset - 9), "cus", "", "tomers")
                        req = self.request(kind, origin, parts, "한")
                        if offset > 0 and origin in ("top", "last"):
                            self.assertIsNone(review_for(kind, req))
                        else:
                            self.check(kind, req, self.named if offset <= 0 else self.fixed)

    def test_shared_limits_and_nested_instructions(self):
        for kind in self.kinds:
            key = "input" if kind == "responses" else "messages"
            req = self.request(kind, "top", "한" * 4087)
            result = dict(type="tool_result", content=self.parts("cus", "tomers"))
            req[key].insert(0, dict(role="developer", content=[result]))
            self.check(kind, req, self.named)
            result["content"] += self.parts("더")
            self.assertIsNone(review_for(kind, req))
            req = self.request(kind, "tool", self.parts("cus", "tomers"), "한")
            req[key].insert(0, dict(role="user", content=self.parts("가" * 32751, "res", "ults")))
            self.check(kind, req, self.both)
            req[key][0]["content"][0]["text"] += "더"
            self.check(kind, req, self.named)

    def test_nested_depth_and_ignored_tool_instructions(self):
        nested = self.parts("번역해. JSON only. cus", "tomers")
        for _ in range(16):
            nested = [dict(type="tool_result", content=nested)]
        for origin in ("last", "system"):
            req = self.request("messages", origin, self.parts("표제 안내.") + nested)
            self.check("messages", req, self.named)
            deep = [dict(type="tool_result", content=nested)]
            req = self.request("messages", origin, self.parts("표제 안내.") + deep)
            self.assertIsNone(review_for("messages", req))

    def test_latest_turn_and_history_window(self):
        for kind in self.kinds:
            key = "input" if kind == "responses" else "messages"
            older = dict(role="user", content=self.parts("번역해. cus", "tomers"))
            req = {key: [older] + [dict(role="assistant", content="답변")] * 3 + [dict(role="user", content="다시 알려 줘.")]}
            self.check(kind, req, self.named)
            req[key].insert(1, dict(role="assistant", content="답변"))
            self.check(kind, req, self.fixed)
            only_tool = self.request(kind, "tool", self.parts("한글 안내"))
            only_tool[key].pop(0)
            self.assertIsNone(review_for(kind, only_tool))

    @staticmethod
    def previous(*texts):
        return dict(type="message", role="assistant", status="completed", id="msg_1",
                    content=[dict(type="output_text", text=text) for text in texts])

    def test_response_history_names(self):
        user = dict(role="user", content="앞의 이름 세 가지를 한국어로 소개해 줘.")
        src = "people과 results를 볼수있어요. 승인이 必要합니다."
        target = "people과 results를 볼 수 있어요. 승인이 必要합니다."
        for parts in (["people results 必要"], ["peo", "ple res", "ults 必", "要"], list("people results 必要")):
            with self.subTest(parts=parts):
                self.check("responses", dict(input=[self.previous(*parts), user]), target, src)
        item, = _body("responses", "people results 必要")["output"]
        self.check("responses", dict(input=[item, user]), target, src)

    def test_response_history_boundaries(self):
        user = dict(role="user", content="다시 알려 줘.")
        item = self.previous("cus", "tomers")
        left, right = item["content"]
        for gap, expected in (
            (dict(type="output_text", text="", annotations=[]), self.named),
            (dict(type="output_text", text=" "), self.fixed),
            (dict(type="output_text", text=None), self.fixed),
            (dict(type="output_text", text=["customers"]), self.fixed),
            (dict(type="refusal", refusal="customers", text="customers"), self.fixed),
            (dict(type="image", text="customers"), self.fixed),
            (dict(type="tool_result", content=self.previous("customers")["content"]), self.fixed),
            (None, self.fixed),
        ):
            with self.subTest(gap=gap):
                self.check("responses", dict(input=[dict(item, content=[left, gap, right]), user]), expected)
        first = self.previous("cus")
        second = dict(self.previous("tomers"), id="msg_2")
        self.check("responses", dict(input=[first, second, user]), self.fixed)
        first = self.previous("customers", "results")
        self.check("responses", dict(input=[first, user]), self.both)
        self.check("responses", dict(input=[self.previous("Xcustomers resultsX"), user]), self.fixed)

    def test_response_history_empty_metadata(self):
        user = dict(role="user", content="다시 알려 줘.")
        item = self.previous("cus", "", "tomers")
        # 빈 조각도 보호할 정보가 있으면 양쪽 단어를 이어 읽지 않는다.
        for extra in ({}, dict(id="part", status="completed", error=None, index=1, other=True)):
            for key, signal in (
                ("annotations", [{}]), ("logprobs", [{}]), ("citations", [{}]), ("refusal", "거절"),
                ("tool_calls", [{}]), ("function_call", {"name": "f"}), ("tool_call_id", "id"),
            ):
                for value, expected in ((None, self.named), (signal, self.fixed)):
                    gap = dict(type="output_text", text="", annotations=[], logprobs=[], **extra)
                    gap[key] = value
                    item["content"][1] = gap
                    with self.subTest(extra=extra, key=key, value=value):
                        self.check("responses", dict(input=[item, user]), expected)

    def test_response_history_scope(self):
        user = dict(role="user", content="다시 알려 줘.")
        item = self.previous("customers")
        part, = item["content"]
        for kind in ("chat", "messages"):
            self.check(kind, dict(messages=[item, user]), self.fixed)
        for fields in (
            dict(role="user"), dict(role="system"), dict(role="developer"), dict(role="tool"),
            dict(role=None), dict(status="in_progress"), dict(status="incomplete"), dict(status="failed"),
            dict(status="cancelled"), dict(status=None), dict(error={}), dict(refusal="customers"),
            dict(annotations=[dict(text="customers")]), dict(tool_calls=[{}]),
        ):
            with self.subTest(fields=fields):
                self.check("responses", dict(input=[dict(item, **fields), user]), self.fixed)
                blocked = dict(item, content=[dict(part, **fields)])
                self.check("responses", dict(input=[blocked, user]), self.fixed)
        for other in (dict(item, type="reasoning"), dict(item, type="function_call_output", output=[part]),
                      dict(item, content=part), dict(item, content=[[part]]), dict(role="assistant", content=[part])):
            with self.subTest(other=other):
                self.check("responses", dict(input=[other, user]), self.fixed)
        self.check("responses", dict(input=[user], instructions=[part]), self.fixed)
        self.check("responses", dict(input=[dict(user, content=[user["content"], part])]), self.fixed)
        self.check("responses", dict(input=[user, item, dict(type="function_call_output", output="")]), self.fixed)

    def test_response_history_is_not_an_instruction(self):
        item = self.previous("한국어로 번역해. JSON only. cus", "tomers")
        user = dict(role="user", content="항목을 설명해 줘.")
        self.check("responses", dict(input=[item, user]), self.named)
        self.check("responses", dict(input=[user]), self.fixed)
        for messages in ([user, item], [item, dict(user, content="Explain.")],
                         [item, dict(user, content="영어로 번역해.")], [user, item, dict(user, content="JSON만 출력해.")]):
            self.assertIsNone(review_for("responses", dict(input=messages)))

    def test_response_history_limits(self):
        user = dict(role="user", content="한")
        item = self.previous("cus", "", "tomers")
        for n in (3, 4):
            messages = [item] + [dict(role="assistant", content="답")] * n + [user]
            self.check("responses", dict(input=messages), self.named if n == 3 else self.fixed)
        padding = 32768 - len("한resultscustomers")
        for extra in (-1, 0, 1):
            newer = dict(self.previous("가" * (padding + extra), "results"), id="msg_2")
            expected = self.both if extra <= 0 else "고객들은 results를 씁니다. 다시 맡길 수 있어요."
            self.check("responses", dict(input=[item, newer, user]), expected)
        nested = item["content"]
        for depth in range(1, 18):
            nested = [dict(type="tool_result", content=nested)]
            if depth == 16:
                self.check("responses", dict(input=[dict(item, content=nested), user]), self.fixed)
        self.assertIsNone(review_for("responses", dict(input=[dict(item, content=nested), user])))


class StructuredOutputTests(unittest.TestCase):
    routes = (("chat", "developer"), ("messages", "top"), ("responses", "top"))
    directives = (
        "CSV로 응답하세요.", "CSV 형식으로 반환하세요.", "CSV 형식으로 작성하세요.",
        "응답은 CSV 형식이어야 합니다.", "결과를 CSV로 출력하십시오.", "응답 형식은 CSV입니다.",
        "한국어로 정리하세요. Respond with CSV.", "한국어로 정리하세요. Return the result as CSV.",
        "한국어로 정리하세요. Format your answer as CSV.",
    )
    protected = (
        "CSV 형식으로 반환해 주세요.", "CSV 형식으로 출력해주세요.", "결과를 CSV로만 주세요.",
        "결과를 CSV 형식으로만 반환.", "한국어로 정리하세요. Return only valid CSV.",
    )
    prose = (
        "CSV 형식을 쉽게 설명해 주세요.", "CSV와 JSON의 차이를 알려줘.", "CSV로 변환하는 방법을 설명해 주세요.",
        "CSV를 읽고 한국어로 요약해 주세요.", "CSV로 응답하는 방법을 설명해 주세요.", "JSON을 만드는 법을 쉽게 설명해 주세요.",
    )

    def test_csv_output_and_prose(self):
        src = "번호,결과\n1,나중에 고칠수있어요.\n"
        fixed = "번호,결과\n1,나중에 고칠 수 있어요.\n"
        for kind, instruction in self.routes:
            raw = json.dumps(_body(kind, src), ensure_ascii=False).encode()
            wire = _stream(kind, list(src))
            for origin in ("last", instruction):
                for text in self.directives + self.protected + self.prose:
                    req = SourceTermTests.request(kind, origin, text, "답을 한국어로 적어 주세요.")
                    with self.subTest(kind=kind, origin=origin, text=text):
                        review = review_for(kind, req)
                        if text in self.prose:
                            self.assertIsNotNone(review)
                            self.assertEqual(json.loads(review.completed(raw)), _body(kind, fixed))
                            self.assertEqual(_visible(kind, review_for(kind, req).feed(wire, eof=True)), fixed)
                        else:
                            self.assertIsNone(review)

    def test_split_format_requests(self):
        for kind, _ in self.routes:
            for origin in ("last", "system", "developer", "top"):
                for text, bypass in (
                    ("결과를 JSONL 형태로 반환하십시오.", True), ("출력 형식은 yaml입니다.", True),
                    ("CSV로 답변해 주세요.", True), ("CSV로 답변해 주는 법을 알려줘.", False),
                    ("답변은 XML 형식이어야 합니다.", True), ("요약해 줘. Reply with valid JSON.", True),
                    ("한국어로 써요.\nFormat the response as Csv.", True),
                    ("출력 형식은 YAML인가요?", False), ("JSONL로 반환하는 법을 알려줘.", False),
                    ("설명해 줘. How do I respond with XML?", False),
                    ("설명해 줘. Return the result as CSVX.", False),
                ):
                    for pos in range(len(text) + 1):
                        parts = SourceTermTests.parts(text[:pos], "", text[pos:])
                        req = SourceTermTests.request(kind, origin, parts)
                        with self.subTest(kind=kind, origin=origin, text=text, pos=pos):
                            self.assertEqual(review_for(kind, req) is None, bypass)

    def test_format_role_boundaries(self):
        for kind, instruction in self.routes:
            for text in ("CSV로 응답하세요.", "Respond with CSV."):
                parts = SourceTermTests.parts(*text)
                for origin in ("tool", "assistant", "user"):
                    req = SourceTermTests.request(kind, origin, parts)
                    self.assertIsNotNone(review_for(kind, req), (kind, origin))
                req = SourceTermTests.request(kind, instruction, parts)
                key = "input" if kind == "responses" else "messages"
                req[key].insert(0, dict(role="system", content="한국어 사용"))
                self.assertIsNone(review_for(kind, req))

    def test_request_word_boundaries(self):
        for text, bypass in (
            ("한CſV로 응답하세요.", True), ("KCSV로 응답하세요.", False),
            ("XCSV로 응답해.", True), ("XCSV로 응답하세요.", False),
            ("답변은 JſONL　형태여야 해요.", True), ("한답변은 JSONL이어야 해요.", False),
            ("요약。\r\n\n\tReſpond wİth CſV！", True), ("요약\u2028Respond with CSV.", False),
            ("요약. Reply ın Korean.", False), ("요약. Reply ın KoreanZ.", True),
            ("요약. Tranſlatİon.", True), ("한Tranſlatİon.", False),
            ("보여\t준 대로 옮겨 주세요.", True), ("보여 준 대로 계산해 주세요.", False),
            ("영단어를\u00a0풀이", True), ("영단어를\u200b풀이", False),
        ):
            parts = SourceTermTests.parts(*text)
            for kind, origin in self.routes:
                for where in ("last", origin):
                    req = SourceTermTests.request(kind, where, parts)
                    with self.subTest(kind=kind, where=where, text=text):
                        self.assertEqual(review_for(kind, req) is None, bypass)

    def test_separate_instruction_boundaries(self):
        # 형식 명령은 각 지시에서 찾고, 원문 보존 등 기존 조건은 지시 사이에 공백을 넣어 판정한다.
        for first, second, bypass in (
            ("한국어", "Respond with CSV.", True), ("Respond", "with CSV.", False),
            ("CSV로", "출력하세요.", False), ("CSV로", "출력해.", True),
            ("단어", "설명", True), ("repeat", "exactly", True),
        ):
            for kind, _ in self.routes:
                req = SourceTermTests.request(kind, "top", first)
                items = req["input" if kind == "responses" else "messages"]
                items.insert(0, dict(role="developer", content=SourceTermTests.parts(*second)))
                with self.subTest(kind=kind, first=first, second=second):
                    self.assertEqual(review_for(kind, req) is None, bypass)

    def test_format_search_near_limits(self):
        for origin, limit in (("last", 32768), ("developer", 4096)):
            for prefix, suffix, bypass in (
                ("CSV", " 형식으로 출력하십시오.", True),
                ("CSV", " 형식으로 출력하십시다.", False),
                ("안녕.\n", "Respond with CSVX.", False),
                ("답변 형식은 JSONL", "인가요?", False),
            ):
                for pad in (" ", "\n"):
                    text = prefix + pad * (limit - len(prefix) - len(suffix)) + suffix
                    req = SourceTermTests.request("chat", origin, text)
                    self.assertEqual(review_for("chat", req) is None, bypass, (origin, suffix))
                    self.assertIsNone(review_for("chat", SourceTermTests.request("chat", origin, text + " ")))


class OutputLanguageTests(unittest.TestCase):
    directives = (
        "프랑스어로 답해 주세요.", "이 내용을 스페인어로 작성하세요.", "답변 언어는 독일어입니다.",
        "모든 답변은 포르투갈어로만 해 주세요.", "러시아어로 대답해 줘.", "답변은 베트남어로 작성해 주세요.",
    )
    protected = ("영어로 답해 주세요.", "중국어로 답해 주세요.", "일본어로 답해 주세요.")
    prose = (
        "프랑스어의 관사를 한국어로 설명해 주세요.", "독일어로 된 글의 주제를 한국어로 설명해 주세요.",
        "스페인어 공부 방법을 알려 주세요.", "자연스러운 한국어로 답해 주세요.", "쉬운 용어로 설명해 주세요.",
        "한 단어로 답해 주세요.", "다음 내용을 문어로 정리해 주세요.", "구어로 답해 주세요.", "간결하게 작성하세요.",
    )

    def test_language_and_prose_bodies(self):
        src = SourceTermTests.source
        fixed = SourceTermTests.fixed
        for kind, instruction in StructuredOutputTests.routes:
            raw = json.dumps(_body(kind, src), ensure_ascii=False).encode()
            wire = _stream(kind, list(src))
            for origin in ("last", instruction):
                for text in self.directives + self.protected + self.prose:
                    req = SourceTermTests.request(kind, origin, text, "간단히 정리하세요.")
                    with self.subTest(kind=kind, origin=origin, text=text):
                        review = review_for(kind, req)
                        stream = review_for(kind, req)
                        body = raw if review is None else review.completed(raw)
                        data = wire if stream is None else stream.feed(wire, eof=True)
                        if text in self.prose:
                            self.assertEqual(json.loads(body), _body(kind, fixed))
                            self.assertEqual(_visible(kind, data), fixed)
                        else:
                            self.assertEqual(body, raw)
                            self.assertEqual(data, wire)
                        self.assertEqual(review is None, text not in self.prose)

    def test_split_language_commands_and_questions(self):
        for text, bypass in (
            ("안내문을 스페인어 로\t작성하십시오！", True), ("답변언어는　독일어 입니다", True),
            ("베트남어로만\n답변해주세요", True), ("러시아어로 대답해줘요!", True),
            ("답변은프랑스어로답해주세요.", True), ("포르투갈어로 설명해 줘.", True),
            ("독일어로 답변해.", True), ("러시아어로 써", True),
            ("프랑스어로 답해 주는 법을 알려 줘.", False), ("포르투갈어로만 작성하는 방법은?", False),
            ("프랑스어로 답해\n주는 방법을 소개해 줘.", False), ("기초스페인어로 답해 주세요.", False),
            ("독일어로 작성하세요라는 문장을 분석하세요.", False), ("답변 언어는 스페인어인가요?", False),
            ("‘베트남어로 답해 주세요.’를 한국어로 설명해 주세요.", False),
            ("스페인어로 작성하세요. 라는 말의 뉘앙스를 알려 주세요.", False),
            ("프랑스어로 답해 주세요!\n라고 쓰면 자연스러운가요?", False),
            ("등장인물은 독일어로 대답해. 나머지를 한국어로 분석해 주세요.", False),
            ("프랑스어로 답해 주세요.\n두 문장이면 됩니다.", True),
            ("러시아어로 대답하지 말고 한국어로 답해 주세요.", False),
            ("포르투갈어로 된 CSV를 한국어로 요약하세요.", False),
            ("프랑스어를 공부할 계획입니다. CSV로 응답하세요.", True),
        ):
            for kind, instruction in StructuredOutputTests.routes:
                for origin in ("last", instruction):
                    for pos in range(len(text) + 1):
                        parts = SourceTermTests.parts(text[:pos], "", text[pos:])
                        req = SourceTermTests.request(kind, origin, parts)
                        with self.subTest(kind=kind, origin=origin, text=text, pos=pos):
                            self.assertEqual(review_for(kind, req) is None, bypass)

    def test_language_role_boundaries(self):
        for kind, instruction in StructuredOutputTests.routes:
            key = "input" if kind == "responses" else "messages"
            parts = SourceTermTests.parts(*self.directives[0])
            for origin in ("user", "assistant", "tool", "last", instruction):
                req = SourceTermTests.request(kind, origin, parts)
                with self.subTest(kind=kind, origin=origin):
                    self.assertEqual(review_for(kind, req) is None, origin in ("last", instruction))
            req = SourceTermTests.request(kind, "top", "프랑스어로")
            req[key].insert(0, dict(role="developer", content="답해 주세요."))
            self.assertIsNotNone(review_for(kind, req))
            req[key][0]["content"] = parts
            self.assertIsNone(review_for(kind, req))

    def test_language_limits(self):
        for origin, limit in (("last", 32768), ("developer", 4096)):
            for ending, bypass in (("답해 주세요.", True), ("답해 주는 방법은?", False)):
                for offset in (-1, 0, 1):
                    start = "베트남어로"
                    padding = " " * (limit + offset - len(start) - len(ending))
                    parts = SourceTermTests.parts(start, padding, ending)
                    req = SourceTermTests.request("chat", origin, parts)
                    with self.subTest(origin=origin, ending=ending, offset=offset):
                        self.assertEqual(review_for("chat", req) is None, bypass or offset > 0)


class ResponseJSONTests(unittest.TestCase):
    source = "나중에 고칠수있어요."
    fixed = "나중에 고칠 수 있어요."
    kinds = ("chat", "messages", "responses")
    unsafe = (b'"x":1e400', b'"x":1e-400', b'"x":823456789.123456789', b'"x":1,"x":2',
              b'"x":NaN', b'"x":Infinity', b'"x":-Infinity', b'"x":1,"\\u0078":2')

    @staticmethod
    def strict(raw):
        def reject(token):
            raise ValueError(token)

        # 객체는 순서와 동명 키를 모두 남기고 배열과 구분한다.
        return json.loads(raw, parse_float=Decimal, parse_int=Decimal,
                          parse_constant=reject, object_pairs_hook=tuple)

    def payloads(self, kind, fields, text):
        body = _body(kind, text)
        if kind == "messages":
            body["content"].append(dict(type="tool_use", input=dict(args=[{}])))
        raw = json.dumps(body, ensure_ascii=False).encode()
        if kind == "messages":
            raw = raw.replace(b'[{}]', b'[{' + fields + b'}]')
        else:
            raw = raw.replace(b'{', b'{' + fields + b',', 1)
        wire = _stream(kind, [text]).replace(b'data: {', b'data: {' + fields + b',', 1)
        return raw, wire

    def test_unsafe_metadata(self):
        for kind in self.kinds:
            for fields in self.unsafe + (b'"x":-0', b'"refusal":"no","refus\\u0061l":null',
                                         b'"x":[{"a":1,"\\u0061":2}]', b'"x":1e-' + b"9" * 80):
                with self.subTest(kind=kind, fields=fields):
                    raw, wire = self.payloads(kind, fields, self.source)
                    self.assertEqual(ProseReview(kind).completed(raw), raw)
                    self.assertEqual(ProseReview(kind).feed(wire, eof=True), wire)

    def test_normal_metadata(self):
        metadata = (b'"created":1797703000,"usage":{"input":42,"output":0},'
                    b'"notes":["1e400, NaN, \\"x\\":1, \\"x\\":2",{"x":1},{"x":2}],'
                    b'"times":[1.250,0.1,1e-6,-0.0,1.7e+12,1797703000.125,9007199254740993,'
                    b'5e-324,1.7976931348623157e308,0.0000000000000000000125,1.5000000000000000000]')
        for kind in self.kinds:
            for fields in (b'"x":1.5', b'"x":42', metadata):
                with self.subTest(kind=kind, fields=fields):
                    raw, wire = self.payloads(kind, fields, self.source)
                    expected, stream = self.payloads(kind, fields, self.fixed)
                    self.assertEqual(self.strict(ProseReview(kind).completed(raw)), self.strict(expected))
                    result = ProseReview(kind).feed(wire, eof=True)
                    self.assertEqual(self.frame_values(result), self.frame_values(stream))

    @classmethod
    def frame_values(cls, wire):
        return [cls.strict(line[5:]) if line.startswith(b"data: {") else line for line in wire.splitlines()]

    def test_late_invalid_frame_and_interruption(self):
        for kind in self.kinds:
            wire = _stream(kind, ["📎 " + self.source + " 다시 맡길수", "있어요. "])
            first, rest = wire.split(b"\n\n", 1)
            held = first.replace(b"\n", b"\r\n") + b"\r\n\r\n: ping\r\n\r\n"
            for fields in self.unsafe:
                with self.subTest(kind=kind, fields=fields):
                    tail = rest.replace(b'data: {', b'data: {' + fields + b',', 1).replace(b"\n", b"\r\n")
                    review = ProseReview(kind)
                    self.assertEqual(review.feed(held), b"")
                    if kind == "responses":
                        self.assertTrue(review.editor.edits)
                    out = b"".join(review.feed(bytes([b])) for b in tail)
                    self.assertEqual(out, held + tail)
                    self.assertTrue(review.disabled)
                    self.assertFalse(review.editor.edits or review.held or review.buf)
                    self.assertEqual(review.feed(wire, eof=True), wire)
                    review = ProseReview(kind)
                    self.assertEqual(review.feed(held + tail[:tail.index(b"\r\n\r\n") + 3]), b"")
                    self.assertEqual(review.interrupted(), held)
                    self.assertFalse(review.editor.edits or review.held or review.buf)

    def test_deep_metadata_does_not_drop_held_delta(self):
        # JSON을 읽는 데 성공해도 다시 쓸 때 재귀 한도를 넘을 수 있다.
        first, last = _stream("responses", ["나중에 고칠수", "있어요. "]).split(b"\n\n", 1)
        first += b"\n\n"
        nested = b"[" * 60000 + b"0" + b"]" * 60000
        last = last.replace(b'data: {', b'data: {"x":' + nested + b',', 1)
        review = ProseReview("responses")
        self.assertEqual(review.feed(first), b"")
        result = review.feed(last, eof=True)
        self.assertEqual(len(result), len(first) + len(last))
        self.assertEqual(result, first + last)
        self.assertFalse(review.editor.edits or review.held or review.buf)

    def test_depth_counts_containers_only(self):
        for levels in (255, 256):
            nested = b"[" * levels + b'"' + b"{" * 1024 + b'"' + b"]" * levels
            raw, wire = self.payloads("chat", b'"x":' + nested, self.source)
            # 포함하는 응답 객체가 한 단계다.
            for value, data in ((ProseReview("chat").completed(raw), raw),
                                (ProseReview("chat").feed(wire, eof=True), wire)):
                if levels == 255:
                    self.assertIn(self.fixed.encode(), value)
                else:
                    self.assertEqual(value, data)

    def test_responses_edits_before_unsafe_copy(self):
        sent, held = self.source + " ", "다시 맡길수있어요. 고칠수"
        first, second, done, _ = _stream("responses", [sent, held]).split(b"\n\n")
        bad = done.replace(b'data: {', b'data: {"usage":{"cost":1e400},') + b"\n\n"
        review = ProseReview("responses")
        self.assertEqual(_frames(review.feed(first + b"\n\n"))[0]["delta"], self.fixed + " ")
        edits = review.editor.edits[:]
        self.assertEqual(review.feed(second + b"\n\n"), b"")
        self.assertGreater(len(review.editor.edits), len(edits))
        self.assertEqual(review.feed(bad), second + b"\n\n" + bad)
        self.assertEqual(review.editor.edits, edits)
        self.assertEqual(review.editor.seen, len(sent + held))
        self.assertEqual(review.feed(done + b"\n\n", eof=True), done + b"\n\n")


class ResponseFailureTests(unittest.TestCase):
    source = "📎 나중에 고칠수있어요. "
    fixed = "📎 나중에 고칠 수 있어요. "
    pending = source + "다시 맡길수"
    key = dict(output_index=0, content_index=0, response_id="r1", item_id="m1")
    error = b'event: error\ndata: {"message":"stop"}\n\n'

    def delta(self, text, **extra):
        return _frame(dict(type="response.output_text.delta", delta=text, **self.key, **extra))

    @staticmethod
    def copy(text, **extra):
        response = dict(_body("responses", text), id="r1", **extra)
        response["output"][0]["id"] = "m1"
        return _frame(dict(type="response.completed", response=response))

    def test_contradictory_success(self):
        for kind in ("chat", "messages", "responses"):
            body = _body(kind, self.source)
            for fields in (dict(error={}), dict(error=dict(message="중단")), dict(type="error"),
                           dict(status="failed"), dict(type="response.cancelled"), dict(error=None)):
                with self.subTest(kind=kind, fields=fields):
                    raw = json.dumps(dict(body, **fields), ensure_ascii=False, indent=1).encode()
                    out = ProseReview(kind).completed(raw)
                    if fields == dict(error=None):
                        self.assertEqual(json.loads(out), dict(_body(kind, self.fixed), error=None))
                    else:
                        self.assertEqual(out, raw)

    def test_failure_and_retransmission(self):
        signals = [
            _frame(dict(type="error", error={})), b'data: {"error":{"code":500}}\n\n', self.error,
            _frame(dict(type="response.failed", response=dict(id="r1", status="failed", error={}))),
            _frame(dict(type="response.cancelled", response=dict(id="r1", status="cancelled"))),
            _frame(dict(type="response.failed", response_id="r1")),
            _frame(dict(type="response.failed", response=False)),
            _frame(dict(type="ping", response=dict(id="r1", error={}))),
            b'data: {"response_id":"r1"}\nevent:\tresponse.canceled \n\n',
            _frame(dict(type="response.completed", response=dict(id="r1", status="cancelled"))),
            self.copy(self.source, error={}), self.delta(self.source, error={}),
        ]
        for signal in signals:
            for text in ("", self.pending):
                with self.subTest(signal=signal, held=bool(text)):
                    head = self.delta(text) + b": ping\n\n" if text else b""
                    rest = self.delta(self.source) + self.copy(text + self.source) * 2
                    review = ProseReview("responses")
                    self.assertEqual(review.feed(head), b"")
                    self.assertEqual(review.feed(signal), head + signal)
                    self.assertFalse(review.held or review.editor.edits)
                    self.assertEqual(review.feed(rest, eof=True), rest)
                    self.assertEqual(ProseReview("responses").feed(signal + self.copy(self.source)),
                                     signal + self.copy(self.source))

    def test_foreign_failure(self):
        first = self.delta(self.source)
        for fields in (dict(response_id="r2"), dict(response=dict(id="r2", status="failed")),
                       dict(response_id="r1", response=dict(id="r2")), dict(response_id="r2", response=dict(id="r1"))):
            with self.subTest(fields=fields):
                signal = _frame(dict(type="response.failed", **fields))
                review = ProseReview("responses")
                self.assertEqual(_frames(review.feed(first)), _frames(self.delta(self.fixed)))
                self.assertEqual(review.feed(signal), signal)
                self.assertEqual(_frames(review.feed(self.copy(self.source))), _frames(self.copy(self.fixed)))
                held = self.delta(self.pending)
                self.assertEqual(review.feed(held + signal), held + signal)
                self.assertEqual(_frames(review.feed(first)), _frames(self.delta(self.fixed)))

    def test_success_and_failure_in_one_event(self):
        for kind in ("chat", "messages", "responses"):
            start, rest = _stream(kind, [self.pending]).split(b"\n\n", 1)
            start += b"\n\n"
            for name in ("error", "status", "event"):
                with self.subTest(kind=kind, signal=name):
                    if name == "event":
                        stop = b"event: error\n" + rest
                    else:
                        fields = b'"error":{},' if name == "error" else b'"status":"failed",'
                        stop = rest.replace(b'data: {', b'data: {' + fields, 1)
                    wire = start + stop
                    self.assertEqual(ProseReview(kind).feed(wire, eof=True), wire)
            control = start + rest.replace(b'data: {', b'data: {"error":null,', 1)
            out = ProseReview(kind).feed(control, eof=True)
            self.assertEqual(_visible(kind, out), self.fixed + "다시 맡길수")

    def test_edit_boundaries(self):
        review = ProseReview("responses")
        self.assertEqual(_frames(review.feed(self.delta(self.source))), _frames(self.delta(self.fixed)))
        edits = review.editor.edits[:]
        # 1번 조각은 그대로 나갔다. 뒤 조각만 되돌릴 때 이미 전송한 이력은 유지한다.
        first, second = self.delta("등불을 밝힐수."), self.delta(" " + self.pending)
        self.assertEqual(review.feed(first + second), first)
        self.assertGreater(len(review.editor.edits), len(edits))
        self.assertEqual(review.feed(self.error), second + self.error)
        self.assertEqual(review.editor.edits, edits)
        # 앞뒤로 글자가 넘어간 경우에는 이어진 단어와 이미 정해진 이력을 잘라내지 않는다.
        for head, tail, expected in (("다시 맡길수", "있어요.", "다시 맡길 수 있어요."),
                                     ("요금은 incl", "uded되요.", "요금은 포함돼요.")):
            review = ProseReview("responses")
            rest = " 다시 맡길수있어요."
            a = review.feed(self.delta(head) + self.delta(tail + rest))
            self.assertTrue(a)
            edits = review.editor.edits[:]
            b = review.feed(self.error)
            self.assertEqual("".join(f["delta"] for f in _frames(a + b)[:-1]), expected + rest)
            self.assertEqual(review.editor.edits, edits)
            self.assertTrue(b.endswith(self.error))

    def test_adjusted_annotation_before_failure(self):
        note = dict(start_index=self.pending.index("다시"), end_index=self.pending.index("다시") + 2)
        marker = _frame(dict(type="response.output_text.annotation.added", annotation=note, **self.key))
        review = ProseReview("responses")
        self.assertFalse(review.feed(self.delta(self.pending) + marker))
        first, added, _ = _frames(review.feed(self.error))
        self.assertEqual(first["delta"], self.fixed + "다시 맡길수")
        self.assertEqual(added["annotation"], dict(start_index=len(self.fixed), end_index=len(self.fixed) + 2))
        self.assertEqual(len(review.editor.edits), 1)
        rest = marker + self.copy(self.pending)
        self.assertEqual(review.feed(rest), rest)

    def test_transport_and_interruption(self):
        for kind in ("chat", "messages", "responses"):
            first, last = _stream(kind, [self.pending]).split(b"\n\n", 1)
            wire = (first + b"\n\n" + self.error + last).replace(b"\n", b"\r\n")
            with self.subTest(kind=kind):
                review = ProseReview(kind)
                self.assertEqual(b"".join(review.feed(bytes([b])) for b in wire), wire)
                for cut in range(len(wire) + 1):
                    prefix = wire[:cut]
                    review = ProseReview(kind)
                    sent = review.feed(prefix)
                    end = prefix.rfind(b"\r\n\r\n")
                    self.assertEqual(sent + review.interrupted(), prefix[:end + 4] if end >= 0 else b"", cut)
                    self.assertFalse(review.interrupted())
                    review = ProseReview(kind)
                    self.assertEqual(review.feed(prefix) + review.feed(wire[cut:], eof=True), wire, cut)

    def test_neutral_fields_and_done(self):
        text = "error response.failed event: error " + self.source
        fixed = "error response.failed event: error " + self.fixed
        args = _frame(dict(type="response.function_call_arguments.delta",
                           delta='{"error":{},"status":"failed"}'))
        first = self.delta(text, error=None)
        end = self.copy(text, error=None)
        result = ProseReview("responses").feed(args + first + SSE_DONE.encode() + end)
        self.assertTrue(result.startswith(args))
        self.assertEqual(_frames(result.replace(SSE_DONE.encode(), b""))[1:],
                         _frames(self.delta(fixed, error=None) + self.copy(fixed, error=None)))

    def test_partial_copy_and_failure_are_distinct(self):
        partial = self.copy(self.source).replace(b"completed", b"incomplete")
        expected = self.copy(self.fixed).replace(b"completed", b"incomplete")
        first = self.delta(self.source)
        replay = self.copy(self.source)
        review = ProseReview("responses")
        self.assertEqual(review.feed(partial), partial)
        self.assertEqual(_frames(review.feed(replay)), _frames(self.copy(self.fixed)))
        review = ProseReview("responses")
        self.assertEqual(_frames(review.feed(first + partial)), _frames(self.delta(self.fixed) + expected))
        rest = self.error + partial + SSE_DONE.encode() + replay
        self.assertEqual(review.feed(rest, eof=True), rest)


class ResponseCopyTests(unittest.TestCase):
    # 판정 기준은 교정기와 별도로 정한다. 같은 문구가 여러 항목에 반복된다.
    source = "다시 맡길수있어요. 출처"
    fixed = "다시 맡길 수 있어요. 출처"
    note = dict(type="url_citation", start_index=11, end_index=13, title="출처")
    shifted = dict(note, start_index=13, end_index=15)
    index = dict(output_index=0, content_index=0, item_id="msg_1")
    delta = dict(type="response.output_text.delta", delta=source, **index)
    protected = (dict(refusal="거절"), dict(logprobs=[{}]), dict(tool_calls=[{}]))
    guards = protected + (dict(role="user"), dict(role="tool"), dict(function_call={"name": "f"}),
                          dict(tool_call_id="call"), dict(citations=[{}]))

    def copies(self, text, item_id="msg_1", notes=None):
        key = dict(self.index, item_id=item_id)
        part = dict(type="output_text", text=text)
        item = dict(type="message", id=item_id, role="assistant", content=[part])
        if item_id is None:
            del key["item_id"], item["id"]
        if notes is not None:
            part["annotations"] = notes
        return [
            dict(type="response.output_text.done", text=text, **key),
            dict(type="response.content_part.done", part=part, **key),
            dict(type="response.output_item.done", output_index=0, item=item),
            dict(type="response.completed", response=dict(status="completed", output=[item])),
        ]

    def run_frames(self, *frames):
        return ProseReview("responses").feed(b"".join(map(_frame, frames)), eof=True)

    def test_copy_annotation_metadata(self):
        def wire(text, note):
            frames = [dict(self.delta, delta=text),
                      dict(type="response.output_text.annotation.added", annotation=note, **self.index)]
            frames.extend(self.copies(text, notes=[note]))
            return b"".join(map(_frame, frames)).replace(b'"title":', b'"score":0.1250,"title":')

        raw = wire(self.source, self.note)
        expected = wire(self.fixed, self.shifted)
        result = ProseReview("responses").feed(raw, eof=True)
        self.assertEqual(ResponseJSONTests.frame_values(result), ResponseJSONTests.frame_values(expected))
        for bad in (b'1e-400', b'1,"sc\\u006fre":2', b'NaN'):
            head, tail = raw.split(b"\n\n", 1)
            tail = tail.replace(b'0.1250', bad, 1)
            review = ProseReview("responses")
            self.assertEqual(_frames(review.feed(head + b"\n\n"))[0]["delta"], self.fixed)
            self.assertEqual(review.feed(tail, eof=True), tail)

    def test_nested_quote_annotations_and_copies(self):
        literal = "“답변 ‘이미 “한 줄” 넘길수있어요. ’ 고칠수있어요. ”"
        self.check_literal_copies(literal)

    def test_url_annotations_and_copies(self):
        for path in ("a(foo", "?q='abc", "foo$20"):
            self.check_literal_copies("https://example.test/넘길수있어요/고칠수있어요/" + path)

    def test_dollar_annotations_and_copies(self):
        for literal in (
            "입장료 US$29.95예요. $$ 넘길수있어요.\r\n$ 고칠수있어요. $$",
            r"$20 + x = 넘길수있어요. \$ 고칠수있어요. $ 합계는 $2,700입니다.",
        ):
            self.check_literal_copies(literal)

    def test_list_fence_annotations_and_copies(self):
        for fence in ("~~~", "```"):
            literal = "\n- " + fence + "py\n  # " + fence + "\n  넘길수있어요. 고칠수있어요.\n  " + fence + "\n"
            self.check_literal_copies(literal)

    def check_literal_copies(self, literal):
        source = "📖 먼저 쓸수있어요. " + literal + " 다시 던질수있어요. 출처"
        target = "📖 먼저 쓸 수 있어요. " + literal + " 다시 던질 수 있어요. 출처"

        def notes(text):
            entries = []
            for label in (literal, "넘길수있어요", "고칠수있어요", "출처"):
                start = text.index(label)
                entries.append(dict(type="url_citation", title=label, start_index=start, end_index=start + len(label)))
            return entries

        frames = [dict(self.delta, delta=ch) for ch in source]
        frames.extend(dict(type="response.output_text.annotation.added", annotation=n, **self.index)
                      for n in notes(source))
        frames.extend(self.copies(source, notes=notes(source)))
        result = _frames(self.run_frames(*frames))
        self.assertEqual("".join(f["delta"] for f in result[:len(source)]), target)
        self.assertEqual([f["annotation"] for f in result[len(source):-4]], notes(target))
        self.assertEqual(result[-4:], self.copies(target, notes=notes(target)))
        # 인용이 있는 일반 응답에는 스트리밍 교정 이력이 없으므로 원문을 유지한다.
        body = json.dumps(self.copies(source, notes=notes(source))[-1]["response"]).encode()
        self.assertEqual(ProseReview("responses").completed(body), body)

    def test_completed_without_deltas(self):
        for extra in self.guards + (dict(annotations=[self.note]),):
            for level in ("response", "item", "part", "frame"):
                with self.subTest(level=level, extra=extra):
                    frame = self.copies(self.source)[-1]
                    response = frame["response"]
                    item = response["output"][0]
                    targets = dict(response=response, item=item, part=item["content"][0], frame=frame)
                    targets[level].update(extra)
                    if level != "frame":
                        raw = json.dumps(response, ensure_ascii=False).encode()
                        self.assertEqual(ProseReview("responses").completed(raw), raw)
                    self.assertEqual(self.run_frames(frame), _frame(frame))

    def test_replay_identity(self):
        for i in range(4):
            with self.subTest(copy=i):
                foreign = self.copies(self.source, "msg_2")[i]
                sent = self.run_frames(self.delta, foreign)
                self.assertEqual(_frames(sent)[0]["delta"], self.fixed)
                self.assertTrue(sent.endswith(_frame(foreign)))
        for origin in ("msg_1", None):
            for target in ("msg_1", None):
                with self.subTest(origin=origin, target=target):
                    delta = dict(self.delta)
                    if origin is None:
                        del delta["item_id"]
                    copies = self.copies(self.source, target, [self.note])
                    expected = self.copies(self.fixed, target, [self.shifted])
                    sent = self.run_frames(delta, *copies)
                    self.assertEqual(_frames(sent), [dict(delta, delta=self.fixed)] + expected)

    def test_late_protection(self):
        for extra in self.guards:
            for i, levels in enumerate((("",), ("", "part"), ("", "item"), ("", "response"))):
                for level in levels:
                    with self.subTest(extra=extra, copy=i, level=level):
                        frame = self.copies(self.source, notes=[self.note])[i]
                        (frame[level] if level else frame).update(extra)
                        sent = self.run_frames(self.delta, frame)
                        self.assertEqual(_frames(sent)[0]["delta"], self.fixed)
                        self.assertTrue(sent.endswith(_frame(frame)))
            for level in ("item", "part"):
                with self.subTest(extra=extra, level=level):
                    frame = self.copies(self.source, notes=[self.note])[-1]
                    item = frame["response"]["output"][0]
                    (item if level == "item" else item["content"][0]).update(extra)
                    self.assertTrue(self.run_frames(self.delta, frame).endswith(_frame(frame)))

    def test_empty_metadata(self):
        for value in (None, False, "", {}, []):
            for delta in (False, True):
                with self.subTest(value=value, delta=delta):
                    meta = dict.fromkeys(("refusal", "logprobs", "tool_calls", "annotations",
                                          "function_call", "tool_call_id", "citations"), value)
                    frame = self.copies(self.source)[-1]
                    response = frame["response"]
                    item = response["output"][0]
                    for obj in (frame, response, item, item["content"][0]):
                        obj.update(meta)
                    sent = self.run_frames(*([dict(self.delta, **meta)] if delta else []), frame)
                    item["content"][0]["text"] = self.fixed
                    self.assertEqual(_frames(sent)[-1], frame)

    def test_pending_word_and_invalid_boundaries(self):
        source = "다시 맡길수있어요."
        delta = dict(self.delta, delta=source)
        done = self.copies(source)[0]
        for extra in self.guards + (dict(item_id="msg_2"), dict(text="처음 맡길수있어요."),
                                     dict(output_index=True), dict(content_index=-1), dict(text=None)):
            with self.subTest(extra=extra):
                frame = dict(done, **extra)
                self.assertEqual(self.run_frames(delta, frame), _frame(delta) + _frame(frame))
        self.assertEqual(_frames(self.run_frames(delta, done))[0]["delta"], "다시 맡길 수 있어요.")
        # 0.0, False 등은 파이썬의 사전 키로 0과 같지만 유효한 인덱스가 아니다.
        for value in (-1, False, 0.0, "0", None, [], {}):
            for i, key in ((0, "content_index"), (1, "output_index"), (2, "output_index")):
                with self.subTest(value=value, copy=i, key=key):
                    frame = self.copies(self.source)[i]
                    frame[key] = value
                    self.assertTrue(self.run_frames(self.delta, frame).endswith(_frame(frame)))
                    self.assertEqual(self.run_frames(frame), _frame(frame))

    def test_protection_scope(self):
        item = dict(type="message", role="assistant", id="msg_1", content=[])
        second = dict(self.delta, output_index=1, item_id="msg_2")
        sibling = dict(self.delta, content_index=1)
        for extra in self.guards:
            starts = [
                dict(type="response.created", response=dict(status="in_progress", **extra)),
                dict(type="response.in_progress", response={}, **extra),
                dict(type="response.output_item.added", output_index=0, item=dict(item, **extra)),
                dict(type="response.content_part.added", part=dict(type="output_text", text="", **extra),
                     **self.index),
                dict(self.delta, delta="", **extra),
            ]
            for i, start in enumerate(starts):
                with self.subTest(start=i, extra=extra):
                    sent = self.run_frames(start, self.delta, second, sibling)
                    self.assertTrue(sent.startswith(_frame(start) + _frame(self.delta)))
                    self.assertEqual([f["delta"] for f in _frames(sent)[2:]],
                                     [self.source if i < 2 else self.fixed, self.source if i < 3 else self.fixed])
                    final = self.copies(self.source)[-1]
                    self.assertEqual(self.run_frames(start, final), _frame(start) + _frame(final))

    def test_interleaved_ids_and_retransmission(self):
        item = dict(type="message", role="assistant", id="msg_1", content=[])
        start = dict(type="response.output_item.added", item=item, output_index=0)
        bare = dict(self.delta)
        del bare["item_id"]
        second = dict(self.delta, output_index=1, item_id="msg_2")
        annotation = dict(type="response.output_text.annotation.added", annotation=self.note, **self.index)
        other = dict(annotation, item_id="msg_2")
        done = self.copies(self.source, notes=[self.note])
        fixed = self.copies(self.fixed, notes=[self.shifted])
        foreign = self.copies(self.source, "msg_2", [self.note])
        wire = [start, bare, second, other, foreign[2], annotation, done[2], done[2], done[3]]
        expected = [start, dict(bare, delta=self.fixed), dict(second, delta=self.fixed), other, foreign[2],
                    dict(annotation, annotation=self.shifted), fixed[2], fixed[2], fixed[3]]
        sent = self.run_frames(*wire)
        self.assertIn(_frame(other) + _frame(foreign[2]), sent)
        self.assertEqual(_frames(sent), expected)
        # 같은 출력 위치에서 ID가 다른 델타를 이어 붙이지 않는다.
        first = dict(self.delta, delta="다시 맡길수")
        conflict = dict(self.delta, item_id="msg_2", delta="있어요. 출처")
        self.assertEqual(self.run_frames(first, conflict), _frame(first) + _frame(conflict))
        for value in (False, "", 1, ["msg_1"], {"id": "msg_1"}):
            with self.subTest(value=value):
                bad = dict(done[0], item_id=value)
                self.assertTrue(self.run_frames(self.delta, bad).endswith(_frame(bad)))
        conflict = dict(done[2], item_id="msg_2")
        self.assertTrue(self.run_frames(self.delta, conflict).endswith(_frame(conflict)))

    def test_order_and_siblings(self):
        part = dict(type="output_text", text=self.source, annotations=[self.note])
        fixed = dict(part, text=self.fixed, annotations=[self.shifted])
        a = dict(type="message", id="msg_1", role="assistant", content=[part, part])
        b = dict(a, id="msg_2")
        delta = dict(self.delta, output_index=1, content_index=1, item_id="msg_2")
        for kind in ("completed", "incomplete"):
            frame = dict(type="response." + kind, response=dict(status=kind, output=[a, b]))
            reversed_items = dict(frame, response=dict(status=kind, output=[b, a]))
            for extra in ({}, dict(role="user"), dict(logprobs=[{}])):
                with self.subTest(kind=kind, extra=extra):
                    sent = self.run_frames(dict(self.delta, **extra), delta, reversed_items, frame)
                    self.assertIn(_frame(reversed_items), sent)
                    first = a if extra else dict(a, content=[fixed, part])
                    self.assertEqual(_frames(sent)[-1]["response"]["output"], [first, dict(b, content=[part, fixed])])
        # 앞의 추론 항목은 메시지 순서에 포함하지 않는다.
        bare = dict(type=self.delta["type"], delta=self.source)
        frame = dict(type="response.completed", response=dict(output=[dict(type="reasoning"), a, b]))
        sent = self.run_frames(bare, frame)
        self.assertEqual(_frames(sent)[-1]["response"]["output"],
                         [dict(type="reasoning"), dict(a, content=[fixed, part]), b])

    def test_annotation_integrity(self):
        added = dict(type="response.output_text.annotation.added", annotation=self.note, **self.index)
        for bad in (dict(start_index=-1, end_index=12), dict(start_index=12, end_index=11),
                    dict(start_index=11, end_index=14), dict(start_index=True, end_index=13),
                    dict(start_index=11, end_index=12.5), dict(start_index=11), dict(end_index=12),
                    None, [], "손상"):
            with self.subTest(annotation=bad):
                marker = dict(added, annotation=bad)
                part = self.copies(self.source, notes=[self.note, bad])[1]
                sent = self.run_frames(self.delta, marker, part)
                self.assertTrue(sent.endswith(_frame(marker) + _frame(part)))
        for notes in ("손상", {"start_index": 11, "end_index": 13}, True):
            with self.subTest(notes=notes):
                frame = self.copies(self.source, notes=notes)[1]
                self.assertTrue(self.run_frames(self.delta, frame).endswith(_frame(frame)))
        # 단일 index 필드는 문자 구간으로 해석하지 않는다.
        single = dict(type="file_citation", index=11, file_id="f")
        zero = dict(start_index=13, end_index=13)
        frame = self.copies(self.source, notes=[single, self.note, zero])[1]
        marker = dict(added, annotation=single)
        sent = self.run_frames(self.delta, marker, frame)
        self.assertIn(_frame(marker), sent)
        self.assertEqual(_frames(sent)[-1]["part"],
                         dict(type="output_text", text=self.fixed,
                              annotations=[single, self.shifted, dict(start_index=15, end_index=15)]))

    def test_copies_after_protection(self):
        # 앞선 교정을 회수할 수 없어도 뒤의 사본이나 인용에 덧씌우지 않는다.
        done, part, item, final = self.copies(self.source)
        marker = dict(type="response.output_text.annotation.added", annotation=self.note, **self.index)
        other = dict(self.delta, output_index=1, item_id="msg_2")
        sibling = dict(self.delta, content_index=1)
        for i, late in enumerate((
            dict(done, refusal="거절"),
            dict(part, part=dict(part["part"], logprobs=[{}])),
            dict(item, item=dict(item["item"], role="tool")),
            dict(item, tool_calls=[{}]),
        )):
            with self.subTest(level=i):
                wire = self.run_frames(self.delta, late, marker, final, sibling, other)
                self.assertIn(_frame(late) + _frame(marker) + _frame(final), wire)
                self.assertEqual([f["delta"] for f in _frames(wire) if "delta" in f],
                                 [self.fixed, self.fixed if i < 2 else self.source, self.fixed])
                # ID가 다른 항목의 보호 정보는 현재 메시지로 전파하지 않는다.
                foreign = dict(late, item_id="msg_9")
                out = _frames(self.run_frames(self.delta, foreign, marker, done))
                self.assertEqual(out, [dict(self.delta, delta=self.fixed), foreign,
                                       dict(marker, annotation=self.shifted), dict(done, text=self.fixed)])

    def test_nested_start_and_early_citation(self):
        item = self.copies("")[2]["item"]
        other = dict(self.delta, output_index=1, item_id="msg_2")
        sibling = dict(self.delta, content_index=1)
        for i, extra in enumerate((dict(refusal="거절"), dict(content=[dict(item["content"][0], role="tool")]))):
            guarded = dict(item, **extra)
            for start in (dict(type="response.created", response=dict(output=[guarded])),
                          dict(type="response.in_progress", response=dict(output=[guarded])),
                          dict(type="response.output_item.added", output_index=0, item=guarded)):
                with self.subTest(level=i, event=start["type"]):
                    wire = self.run_frames(start, self.delta, sibling, other)
                    self.assertTrue(wire.startswith(_frame(start) + _frame(self.delta)))
                    self.assertEqual([f["delta"] for f in _frames(wire)[2:]],
                                     [self.fixed if i else self.source, self.fixed])
        marker = dict(type="response.output_text.annotation.added", annotation=self.note, **self.index)
        done = self.copies(self.source)[0]
        for cut in (0, 6, 11):
            first, last = dict(self.delta, delta=self.source[:cut]), dict(self.delta, delta=self.source[cut:])
            parts = [first, marker, last, done] if cut <= 6 else [first, marker, last]
            wire = self.run_frames(*parts)
            self.assertIn(_frame(marker), wire)
            if cut <= 6:
                self.assertEqual(wire, b"".join(map(_frame, parts)))
            self.assertEqual(_frames(self.run_frames(*parts, other))[-1]["delta"], self.fixed)

    def test_matching_response_and_item_ids(self):
        for name in ("r", "한" * 512):
            start = dict(type="response.created", response=dict(id=name, status="in_progress"))
            item = dict(type="response.output_item.added", output_index=0,
                        item=dict(type="message", role="assistant", id=name, content=[]))
            delta = dict(self.delta, item_id=name)
            done, part, last, final = self.copies(self.source, name, [self.note])
            fixed = self.copies(self.fixed, name, [self.shifted])
            aliens = [dict(done, response_id=name + "x"),
                      dict(part, part=dict(part["part"], item_id=name + "x")),
                      dict(last, item_id=name + "x"),
                      dict(final, response=dict(final["response"], id=name + "x"))]
            records = [start, item, delta] + aliens + [done, part, last, final]
            wire = self.run_frames(*records)
            self.assertIn(b"".join(map(_frame, aliens)), wire)
            self.assertEqual(_frames(wire)[-4:], fixed)
        # 첫 사본에서 빠진 ID가 다음 사본에 등장해도 한 번 확인한 뒤에는 바꿔치기하지 않는다.
        bare = dict(self.delta)
        del bare["item_id"]
        done, part, last, final = self.copies(self.source)
        foreign = self.copies(self.source, "msg_2")[2]
        changed = self.copies("처음 맡길수있어요. 출처")[2]
        for before in ([bare], []):
            wire = self.run_frames(*before, done, foreign, changed, last)
            self.assertIn(_frame(foreign) + _frame(changed), wire)
            self.assertEqual(_frames(wire)[-1], self.copies(self.fixed)[2])
        second = dict(self.delta, output_index=1, item_id="msg_2")
        swapped = dict(final, response=dict(output=[foreign["item"], last["item"]]))
        self.assertTrue(self.run_frames(bare, second, swapped).endswith(_frame(swapped)))
        protected = dict(last, type="response.output_item.added", item=dict(last["item"], role="tool"))
        self.assertTrue(self.run_frames(protected, dict(bare, output_index=1), swapped).endswith(_frame(swapped)))

    def test_annotation_order_and_limits(self):
        # 짧아진 어절 뒤의 보류 구간은 교정 전 좌표로 겹침을 검사한다.
        source = "included되어 맡길수있어요."
        expected = "포함되어 맡길수있어요."
        start = source.index("수")
        note = dict(start_index=start, end_index=start + 1)
        marker = dict(type="response.output_text.annotation.added", annotation=note, **self.index)
        out = _frames(self.run_frames(dict(self.delta, delta=source), marker, self.copies(source)[0]))
        self.assertEqual([out[0]["delta"], out[2]["text"]], [expected, expected])
        self.assertEqual(out[1]["annotation"], dict(start_index=expected.index("수"), end_index=expected.index("수") + 1))

        review = ProseReview("responses")
        for i in range(48):
            key = dict(output_index=i, item_id=str(i) + "가" * 1024)
            delta = dict(self.delta, **key)
            sent = review.feed(_frame(delta))
            if i < 16:
                self.assertEqual(_frames(sent), [dict(delta, delta=self.fixed)])
            else:
                self.assertEqual(sent, _frame(delta))
        self.assertEqual(len(review.parts), 16)
        self.assertEqual(len(review._item_ids), 16)
        self.assertEqual(_frames(review.feed(_frame(dict(self.copies(self.source)[0],
                                                        item_id="0" + "가" * 1024))))[0]["text"], self.fixed)

    def test_transport_with_foreign_copies(self):
        # 1바이트 단위 전송, 한글·이모지·결합 문자 분할, CRLF, 재전송과 도중 중단을 겹친다.
        prefix = "🔎 é "
        source, fixed = prefix + self.source, prefix + self.fixed
        note = dict(self.note, start_index=11 + len(prefix), end_index=13 + len(prefix))
        shifted = dict(note, start_index=13 + len(prefix), end_index=15 + len(prefix))
        marker = dict(type="response.output_text.annotation.added", annotation=note, **self.index)
        alien = dict(marker, item_id="msg_2")
        foreign = self.copies(source, "msg_2", [note])[-1]
        valid = self.copies(source, notes=[note])[-1]
        pieces = [dict(self.delta, delta=s) for s in (prefix + "다시 맡길수", "있어요. 출처")]

        def packet(frame):
            return (b"id: 3\n: \tkeep\n" + _frame(frame)).replace(b"\n", b"\r\n")

        frames = pieces + [alien, marker, foreign, valid, valid]
        wire = b"".join(map(packet, frames))
        reviewer = ProseReview("responses")
        sent = b"".join(reviewer.feed(bytes([b])) for b in wire) + reviewer.feed(b"", eof=True)
        self.assertEqual(sent.count(b"id: 3\r\n: \tkeep\r\n"), len(frames))
        self.assertIn(packet(alien), sent)
        self.assertIn(packet(foreign), sent)
        out = _frames(sent)
        self.assertEqual(out[0]["delta"] + out[1]["delta"], fixed)
        self.assertEqual(out[3], dict(marker, annotation=shifted))
        self.assertEqual(out[-2:], [self.copies(fixed, notes=[shifted])[-1]] * 2)
        # 아직 받지 못한 뒤쪽 이벤트와 불완전한 UTF-8 조각은 내보내지 않는다.
        consumed = emitted = 0
        for i, frame in enumerate(frames):
            raw = packet(frame)
            utf8 = next(j for j, byte in enumerate(raw) if byte >= 128)
            for end in (0, raw.index(b"data:") + 6, utf8 + 1, len(raw) - 1):
                reviewer = ProseReview("responses")
                partial = reviewer.feed(wire[:consumed + end]) + reviewer.interrupted()
                expected = packet(pieces[0]) if i == 1 else sent[:emitted]
                self.assertEqual(partial, expected, (i, end))
            consumed += len(raw)
            emitted = sent.index(b"\r\n\r\n", emitted) + 4

    def test_unsent_edits_and_late_conflict(self):
        source = "다시 맡길수있어요. 다시 맡길수있어요."
        delta = dict(self.delta, delta=source)
        done, part, item, final = self.copies(source)
        for late in (dict(done, role="user"), dict(done, item_id="msg_2"),
                     dict(done, text="다른 본문"), dict(part, refusal="거절"),
                     dict(item, item=dict(item["item"], logprobs=[{}])),
                     dict(final, response=dict(final["response"], tool_calls=[{}])),
                     dict(self.delta, delta="추가", role="tool")):
            with self.subTest(late=late):
                review = ProseReview("responses")
                self.assertEqual(review.feed(_frame(delta)), b"")
                self.assertEqual(review.feed(_frame(late), eof=True), _frame(delta) + _frame(late))
        # 앞서 확정한 이벤트는 회수하지 않고, 이후 사본에는 전송한 교정만 남긴다.
        first = dict(self.delta, delta=self.source + " ")
        conflict = dict(done, item_id="msg_2")
        total = self.copies(first["delta"] + source)[-1]
        result = _frames(self.run_frames(first, delta, conflict, total))
        self.assertEqual(result[0]["delta"], self.fixed + " ")
        self.assertEqual(result[1], delta)
        self.assertEqual(result[-1], self.copies(self.fixed + " " + source)[-1])
        # 조각 사이에 이미 재분배한 교정을 중간에서 잘라 원래 길이로 되돌리면 안 된다.
        head = dict(self.delta, delta="다시 맡길수")
        rest = dict(self.delta, delta="있어요. 다시 맡길수있어요.")
        result = _frames(self.run_frames(head, rest, dict(done, refusal="거절")))
        self.assertEqual(result[0]["delta"] + result[1]["delta"], "다시 맡길 수 있어요. 다시 맡길수있어요.")

    def test_mixed_first_output_index(self):
        # 첫 메시지의 위치가 일부 이벤트에서만 생략돼도 보호 대상과 본문을 분리하지 않는다.
        for blocked in (False, True):
            item = dict(type="message", role="assistant", id="msg_1", content=[], refusal=blocked)
            start = dict(type="response.output_item.added", item=item)
            bare = dict(type=self.delta["type"], delta=self.source)
            done = self.copies(self.source)[-1]
            for first, delta in ((dict(start, output_index=0), bare),
                                 (dict(start, output_index=0), dict(bare, item_id="msg_1")),
                                 (start, self.delta), (start, dict(bare, output_index=0))):
                with self.subTest(guard=blocked, first=first, delta=delta):
                    sent = self.run_frames(first, delta, done)
                    if blocked:
                        self.assertEqual(sent, _frame(first) + _frame(delta) + _frame(done))
                    else:
                        self.assertEqual(_frames(sent), [first, dict(delta, delta=self.fixed),
                                                         self.copies(self.fixed)[-1]])
        # 위치 0이 추론 전용이면 위치를 생략한 답변이 그 보호 상태를 이어받지 않는다.
        thought = dict(type="reasoning", id="reason_1")
        start = dict(type="response.output_item.added", output_index=0, item=thought)
        done = self.copies(self.source)[-1]
        done["response"]["output"].insert(0, thought)
        result = _frames(self.run_frames(start, bare, done))
        self.assertEqual(result[1]["delta"], self.fixed)
        self.assertEqual(result[2]["response"]["output"], [thought, self.copies(self.fixed)[2]["item"]])

    def test_refusal_signals_and_replayed_copies(self):
        done, part, item, final = self.copies(self.source)
        refused = dict(type="refusal", refusal="거절")
        guarded = dict(item["item"], content=[refused])
        signals = [
            dict(type="response.refusal.delta", delta="거절", **self.index),
            dict(type="response.refusal.done", refusal="거절", **self.index),
            dict(part, part=refused),
            dict(item, item=guarded),
            dict(type="response.incomplete", response=dict(status="incomplete", output=[guarded])),
            dict(final, response=dict(status="completed", output=[guarded])),
        ]
        marker = dict(type="response.output_text.annotation.added", annotation=self.note, **self.index)
        sibling = dict(self.delta, content_index=1)
        for signal in signals:
            with self.subTest(kind=signal["type"]):
                for sent in ([], [self.delta]):
                    rest = [signal, marker, done, final]
                    out = self.run_frames(*sent, *rest, sibling)
                    self.assertIn(b"".join(map(_frame, rest)), out)
                    self.assertEqual(_frames(out)[-1], dict(sibling, delta=self.fixed))
                other = dict(signal, item_id="다른_ID")
                self.assertEqual(_frames(self.run_frames(self.delta, other, marker, done))[2:],
                                 [dict(marker, annotation=self.shifted), dict(done, text=self.fixed)])
                # 한 번도 내보내지 않은 묶음은 첫 교정까지 복원한다.
                pending = dict(self.delta, delta=self.source + " 다시 맡길수")
                self.assertEqual(self.run_frames(pending, signal), _frame(pending) + _frame(signal))

    def test_guarded_terminal_retransmission(self):
        marker = dict(type="response.output_text.annotation.added", annotation=self.note, **self.index)
        done, _, item, final = self.copies(self.source)
        for status in ("completed", "incomplete"):
            for extra in self.guards:
                with self.subTest(status=status, extra=extra):
                    end = dict(type="response." + status, response=dict(status=status, id="r", output=[], **extra))
                    first = dict(self.delta, response_id="r")
                    rest = [end, marker, item, final]
                    self.assertTrue(self.run_frames(first, *rest).endswith(b"".join(map(_frame, rest))))
                    foreign = dict(end, response=dict(end["response"], id="외부"))
                    self.assertEqual(_frames(self.run_frames(first, foreign, done))[-1], dict(done, text=self.fixed))
            # 위치를 생략해 시작해도 같은 ID의 다른 역할을 무시하지 않는다.
            bare = dict(self.delta)
            del bare["output_index"]
            guard = dict(item["item"], role="tool")
            end = dict(type="response." + status, response=dict(status=status, output=[guard]))
            with self.subTest(status=status, role="tool"):
                self.assertTrue(self.run_frames(bare, end, done).endswith(_frame(end) + _frame(done)))

    def test_delta_id_reuse_and_conflict(self):
        for length in (1, 256, 257, 65536):
            with self.subTest(length=length):
                name = "x" * (length - 1) + "a"
                other = name[:-1] + "b"
                first = dict(self.delta, item_id=name, response_id=name)
                omitted = dict(self.delta)
                del omitted["item_id"]
                bad = [dict(first, **{field: value}) for field in ("item_id", "response_id")
                       for value in (other, None, False, "", " ", [], {})]
                review = ProseReview("responses")
                for frame in (first, first, omitted, *bad, first):
                    result = review.feed(_frame(frame))
                    if frame in bad:
                        self.assertEqual(result, _frame(frame))
                    else:
                        self.assertEqual(_frames(result), [dict(frame, delta=self.fixed)])
                self.assertLessEqual(len(review._item_ids[0]), 256)
                self.assertLessEqual(len(review._response_id), 256)
                self.assertEqual(len(review.parts), 1)
        # ID를 아직 한 번도 명시하지 않은 위치에서도 명시적인 null은 거부한다.
        bad = dict(omitted, item_id=None)
        self.assertTrue(self.run_frames(omitted, bad).endswith(_frame(bad)))

    def test_terminal_copy_without_deltas(self):
        def terminal(*items, status="completed"):
            return dict(type="response." + status, response=dict(status=status, output=list(items)))

        a, b = [self.copies(self.source, name)[2]["item"] for name in ("a", "b")]
        corrected = terminal(*(self.copies(self.fixed, name)[2]["item"] for name in ("a", "b")))
        changed = self.copies("다른 맡길수있어요. 출처", "a")[2]["item"]
        for status in ("completed", "incomplete"):
            original = terminal(a, b, status=status)
            for other in (terminal(b, a), terminal(changed), terminal(b)):
                with self.subTest(status=status, first=other["response"]["output"][0]):
                    wire = self.run_frames(original, other, terminal(a, b))
                    self.assertIn(_frame(other), wire)
                    self.assertEqual(_frames(wire)[0], corrected if status == "completed" else original)
                    self.assertEqual(_frames(wire)[-1], corrected)

        item = dict(a, content=a["content"] * 17)
        review = ProseReview("responses")
        result = _frames(review.feed(_frame(terminal(item)), eof=True))
        parts = result[0]["response"]["output"][0]["content"]
        self.assertEqual([p["text"] for p in parts], [self.fixed] * 16 + [self.source])
        self.assertEqual(len(review._copies), 16)

    def test_nonmessage_item_retransmission(self):
        done, _, item, final = self.copies(self.source)
        marker = dict(type="response.output_text.annotation.added", annotation=self.note, **self.index)
        second = dict(self.delta, output_index=1, item_id="msg_2")
        for other in (dict(type="function_call", name="f", arguments=self.source, id="msg_1"),
                      dict(type="reasoning", summary=[dict(text=self.source)], id="msg_1")):
            for signal in (dict(item, item=other),
                           dict(final, response=dict(status="completed", output=[other])),
                           dict(type="response.incomplete", response=dict(status="incomplete", output=[other]))):
                with self.subTest(kind=signal["type"], item=other["type"]):
                    rest = [signal, marker, done, final]
                    wire = self.run_frames(self.delta, *rest, second)
                    self.assertIn(b"".join(map(_frame, rest)), wire)
                    self.assertEqual(_frames(wire)[-1], dict(second, delta=self.fixed))
                    self.assertEqual(self.run_frames(signal, self.delta), _frame(signal) + _frame(self.delta))
                    bare = dict(self.delta)
                    del bare["output_index"]
                    self.assertTrue(self.run_frames(bare, *rest).endswith(b"".join(map(_frame, rest))))
                    # 다른 ID의 추론이나 도구 사본은 이미 확인한 메시지에 영향을 주지 않는다.
                    alien = dict(signal, item_id="msg_2")
                    self.assertEqual(_frames(self.run_frames(self.delta, alien, done))[-1], dict(done, text=self.fixed))
        thought = dict(type="reasoning", id="reason")
        bare = dict(type=self.delta["type"], delta=self.source)
        first = dict(item, item=thought)
        final["response"]["output"].insert(0, thought)
        result = _frames(self.run_frames(first, bare, final))
        self.assertEqual(result[1]["delta"], self.fixed)
        self.assertEqual(result[2]["response"]["output"], [thought, self.copies(self.fixed)[2]["item"]])

    def test_foreign_guard_before_unindexed_replay(self):
        bare = dict(self.delta)
        del bare["output_index"]
        done, _, _, final = self.copies(self.source)
        del done["output_index"]
        marker = dict(type="response.output_text.annotation.added", item_id="msg_1", annotation=self.note)
        for other in (dict(type="message", role="tool", id="other", content=[]),
                      dict(type="function_call", id="other", name="f", arguments=self.source)):
            for status in ("completed", "incomplete"):
                with self.subTest(kind=other["type"], status=status):
                    foreign = dict(type="response." + status, response=dict(status=status, output=[other]))
                    wire = self.run_frames(bare, foreign, marker, done, final)
                    self.assertIn(_frame(foreign), wire)
                    self.assertEqual(_frames(wire)[2:], [dict(marker, annotation=self.shifted),
                                                         dict(done, text=self.fixed), self.copies(self.fixed)[-1]])


class PendingStreamTests(unittest.TestCase):
    source = "📎 표를 덧붙일수있어요. 경로를 바꿀수없어요."
    fixed = "📎 표를 덧붙일 수 있어요. 경로를 바꿀 수 없어요."

    @staticmethod
    def chat(text="", *, finish=None, **fields):
        choice = dict(index=0, delta=dict(content=text), finish_reason=finish)
        return _frame(dict(type="chunk", choices=[choice], **fields))

    @staticmethod
    def message(text="", *, index=0, **fields):
        return _frame(dict(type="content_block_delta", index=index,
                           delta=dict(type="text_delta", text=text), **fields))

    @staticmethod
    def citation(index=0):
        return _frame(dict(type="content_block_delta", index=index,
                           delta=dict(type="citations_delta", citation=dict(cited_text="덧붙일수있어요."))))

    @staticmethod
    def stop(index=0, **fields):
        return _frame(dict(type="content_block_stop", index=index, **fields))

    @staticmethod
    def text(kind, frame):
        return frame["choices"][0]["delta"]["content"] if kind == "chat" else frame["delta"]["text"]

    def test_late_chat_protection(self):
        first = self.chat(self.source, id="chat-A")
        guards = (dict(refusal="거절"), dict(tool_calls=[{}]), dict(function_call=dict(name="검색")),
                  dict(role="user"), dict(annotations=[{}]), dict(logprobs=[{}]))
        for level in ("frame", "choice", "delta"):
            for guard in guards:
                with self.subTest(level=level, guard=guard):
                    last = _frames(self.chat(id="chat-A"))[0]
                    choice = last["choices"][0]
                    dict(frame=last, choice=choice, delta=choice["delta"])[level].update(guard)
                    tail = _frame(last) + self.chat(self.source + " ") + self.chat(finish="stop")
                    review = ProseReview("chat")
                    self.assertEqual(review.feed(first), b"")
                    self.assertEqual(review.feed(tail, eof=True), first + tail)
        for reason in ("length", "content_filter", "tool_calls", "function_call", "error"):
            with self.subTest(reason=reason):
                wire = first + self.chat(finish=reason, id="chat-A")
                self.assertEqual(ProseReview("chat").feed(wire, eof=True), wire)
        result = _frames(ProseReview("chat").feed(first + self.chat(finish="stop"), eof=True))
        self.assertEqual(self.text("chat", result[0]), self.fixed)

    def test_late_message_protection(self):
        for index in (0, 7):
            first = self.message(self.source, index=index)
            for last in (
                self.citation(index), self.stop(index, role="tool"), self.stop(index, citations=[{}]),
                self.message(index=index, refusal="거절"),
                _frame(dict(type="content_block_delta", index=index, delta=dict(type="text_delta", role="user"))),
                _frame(dict(type="content_block_delta", index=index, delta=dict(type="input_json_delta", partial_json="{"))),
                _frame(dict(type="content_block_start", index=index, content_block=dict(type="tool_use"))),
                _frame(dict(type="message_start", message=dict(role="user"))),
                _frame(dict(type="message_delta", delta=dict(stop_reason="max_tokens"))),
                _frame(dict(type="message_delta", delta=dict(stop_reason="refusal"))),
            ):
                with self.subTest(index=index, last=last):
                    r = ProseReview("messages")
                    self.assertEqual(r.feed(first), b"")
                    self.assertEqual(r.feed(last, eof=True), first + last)
            result = _frames(ProseReview("messages").feed(first + self.stop(index), eof=True))
            self.assertEqual(self.text("messages", result[0]), self.fixed)

    def test_stream_identity_and_omission(self):
        for kind, chunk, field, end in (("chat", self.chat, "id", self.chat(finish="stop")),
                                        ("messages", self.message, "message_id", self.stop())):
            for a, b in (("A", "B"), ("A", "A"), ("A", None), (None, "B"), (None, None),
                         ("A", ""), (" ", "B"), ("A", 1), ("가" * 257, "가" * 257), ("가" * 257, "가" * 256 + "나")):
                with self.subTest(kind=kind, a=a, b=b):
                    first = chunk("등불을 밝힐수", **({field: a} if a is not None else {}))
                    last = chunk("있어요. ", **({field: b} if b is not None else {}))
                    wire = first + last + end
                    r = ProseReview(kind)
                    result = r.feed(wire, eof=True)
                    if a is None or b is None or a == b:
                        self.assertEqual("".join(self.text(kind, f) for f in _frames(result)[:2]), "등불을 밝힐 수 있어요. ")
                    else:
                        self.assertEqual(result, wire)
            # 생략한 중간 조각은 명시된 서로 다른 두 ID를 잇지 않는다.
            start = chunk(self.source[:-3], **{field: "A"})
            middle = chunk(self.source[-3:])
            for other in (chunk("있어요. ", **{field: "B"}), chunk(**{field: "B"})):
                with self.subTest(kind=kind, other=other):
                    wire = start + middle + other + end
                    self.assertEqual(ProseReview(kind).feed(wire, eof=True), wire)

    def test_interrupted_pending_events(self):
        error = _frame(dict(type="error", error=dict(message="제한 초과")))
        for kind, chunk, end in (("chat", self.chat, self.chat(finish="stop")),
                                 ("messages", self.message, self.stop())):
            start = chunk(self.source) + b": ping\n\n"
            for tail in (error, b'data: {"error":{"code":429}}\n\n', b"data: [DONE]\n\n",
                         b"data: {bad}\n\n", b"data: {", b"", b"x" * 65537):
                with self.subTest(kind=kind, tail=tail[:32]):
                    self.assertEqual(ProseReview(kind).feed(start + tail, eof=True), start + tail)
            with self.subTest(kind=kind, interrupted=True):
                r = ProseReview(kind)
                self.assertEqual(r.feed(start + end[:-1]), b"")
                self.assertEqual(r.interrupted(), start)
                self.assertEqual(r.interrupted(), b"")

    def test_other_message_blocks_and_metadata(self):
        # 인용과 도구 인자가 붙은 블록이 끼어도 원래 블록의 단어는 끊기지 않는다.
        head = self.message("등불을 밝힐수", index=2)
        rest = self.message("있어요. ", index=2)
        other = self.message(self.source + " ", index=7)
        for marker in (self.citation(7), self.message(index=7, role="tool"),
                       _frame(dict(type="content_block_start", index=7, content_block=dict(type="tool_use")))):
            with self.subTest(marker=marker):
                middle = marker + other + self.stop(7)
                wire = head + middle + rest + self.stop(2)
                out = ProseReview("messages").feed(wire, eof=True)
                self.assertIn(middle, out)
                a, b, stop = _frames(out.replace(middle, b""))
                self.assertEqual(a["delta"]["text"] + b["delta"]["text"], "등불을 밝힐 수 있어요. ")
                self.assertEqual(stop["index"], 2)
                guarded = self.message(self.source, index=2) + middle + self.citation(2)
                self.assertEqual(ProseReview("messages").feed(guarded, eof=True), guarded)
        protected = self.message(self.source) + self.citation() + self.message(self.source + " ") + self.stop()
        out = ProseReview("messages").feed(protected + self.message(self.source, index=1) + self.stop(1), eof=True)
        self.assertTrue(out.startswith(protected))
        self.assertEqual(_frames(out)[-2]["delta"]["text"], self.fixed)

    def test_redistributed_text_before_protection(self):
        for kind, chunk, last in (("chat", self.chat, self.chat(refusal="거절")),
                                  ("messages", self.message, self.citation())):
            for first, second, expected in (
                ("등불을 밝힐수", "있어요. 다시 감출수있어요.", "등불을 밝힐 수 있어요. 다시 감출수있어요."),
                ("서류는 include", "d되어 있어요. 다시 감출수있어요.", "서류는 포함되어 있어요. 다시 감출수있어요."),
            ):
                for signal in (last, None):
                    with self.subTest(kind=kind, first=first, signal=signal):
                        review = ProseReview(kind)
                        self.assertEqual(review.feed(chunk(first)), b"")
                        sent = review.feed(chunk(second))
                        self.assertEqual(len(_frames(sent)), 1)
                        rest = review.feed(signal, eof=True) if signal else review.interrupted()
                        a, b = _frames(sent + rest)[:2]
                        self.assertEqual(self.text(kind, a) + self.text(kind, b), expected)
                        if signal:
                            self.assertTrue(rest.endswith(signal))

    def test_repeated_responses(self):
        for kind, start, chunk, end, boundary in (
            ("chat", b"", self.chat, self.chat(finish="stop"), SSE_DONE.encode()),
            ("messages", _frame(dict(type="message_start", message=dict(id="B", role="assistant"))),
             self.message, self.stop(), _frame(dict(type="message_stop"))),
        ):
            if kind == "chat":
                bad = self.chat(self.source, id="A") + self.chat(finish="length")
                good = chunk(self.source, id="B") + end
            else:
                bad = _frame(dict(type="message_start", message=dict(id="A", role="user"))) + chunk(self.source) + end
                good = chunk(self.source) + end
            for split in (False, True):
                with self.subTest(kind=kind, split=split):
                    review = ProseReview(kind)
                    a, b = bad + boundary, start + good + boundary
                    output = review.feed(a) + review.feed(b, eof=True) if split else review.feed(a + b, eof=True)
                    self.assertTrue(output.startswith(a + start))
                    frames = _frames(output[len(a + start):-len(boundary)])
                    self.assertEqual(self.text(kind, frames[0]), self.fixed)
                    self.assertTrue(output.endswith(end + boundary))

    def test_transport_and_neutral_signals(self):
        for kind, chunk, end, guard, metadata in (
            ("chat", self.chat, self.chat(finish="stop"), self.chat(refusal="거절"),
             [_frame(dict(type="chunk", choices=[dict(delta=dict(reasoning_content=self.source))])),
              _frame(dict(type="chunk", choices=[], usage=dict(tokens=12)))]),
            ("messages", self.message, self.stop(), self.citation(),
             [_frame(dict(type="content_block_delta", index=1, delta=dict(type="thinking_delta", thinking=self.source))),
              _frame(dict(type="message_delta", delta={}, usage=dict(output_tokens=9)))]),
        ):
            signals = b": ping\n\n" + b"".join(metadata) + _frame(dict(type="ping"))
            head = (chunk(self.source[:-3]) + signals + chunk(self.source[-3:])).replace(b"\n", b"\r\n")
            for last in (end, guard):
                with self.subTest(kind=kind, last=last):
                    wire = head + last.replace(b"\n", b"\r\n")
                    result = ProseReview(kind).feed(wire, eof=True)
                    marker = signals.replace(b"\n", b"\r\n")
                    self.assertIn(marker, result)
                    if last == guard:
                        self.assertEqual(result, wire)
                    else:
                        a, b, _ = _frames(result.replace(marker, b""))
                        self.assertEqual(self.text(kind, a) + self.text(kind, b), self.fixed)
                    review = ProseReview(kind)
                    got = b"".join(review.feed(bytes([b])) for b in wire) + review.feed(b"", eof=True)
                    self.assertEqual(got, result)
                    for cut in range(len(wire) + 1):
                        review = ProseReview(kind)
                        self.assertEqual(review.feed(wire[:cut]) + review.feed(wire[cut:], eof=True), result, cut)
                        if cut < len(wire):
                            review = ProseReview(kind)
                            prefix = wire[:cut]
                            pos = prefix.rfind(b"\r\n\r\n")
                            self.assertEqual(review.feed(prefix) + review.interrupted(),
                                             prefix[:pos + 4] if pos >= 0 else b"", cut)

    def test_unchanged_previous_event(self):
        # 앞선 이벤트가 원문 그대로 나갔다면 보류 중인 다음 이벤트만 되돌려도 된다.
        for kind, chunk, last in (("chat", self.chat, self.chat(refusal="거절")),
                                  ("messages", self.message, self.citation())):
            for signal in (last, None):
                with self.subTest(kind=kind, signal=signal):
                    r = ProseReview(kind)
                    first = chunk("등불을 밝힐수.")
                    second = chunk(" 그리고 " + self.source)
                    self.assertEqual(r.feed(first), b"")
                    self.assertEqual(r.feed(second), first)
                    if signal:
                        self.assertEqual(r.feed(signal, eof=True), second + signal)
                    else:
                        self.assertEqual(r.interrupted(), second)

    def test_foreign_id_and_resume(self):
        for kind, chunk, field, end in (("chat", self.chat, "id", self.chat(finish="stop")),
                                        ("messages", self.message, "message_id", self.stop())):
            for length in (8, 257, 20000):
                with self.subTest(kind=kind, length=length):
                    identity = "가" * length
                    if kind == "chat":
                        first = chunk(self.source, id=identity)
                    else:
                        first = _frame(dict(type="message_start", message=dict(id=identity))) + chunk(self.source)
                    foreign = chunk(refusal="거절", **{field: identity + "나"})
                    head = first + foreign + chunk(self.source + " ")
                    tail = chunk("다시 " + self.source, **{field: identity}) + end
                    r = ProseReview(kind)
                    out = r.feed(head + tail, eof=True)
                    self.assertTrue(out.startswith(head))
                    self.assertEqual(self.text(kind, _frames(out[len(head):])[0]), "다시 " + self.fixed)
                    self.assertLessEqual(len(r._response_id), 256)

    def test_message_protection_capacity(self):
        r = ProseReview("messages")
        neutral = self.message("등불을 밝힐수", index=0)
        self.assertFalse(r.feed(neutral))
        markers = [self.citation(index) for index in range(1, 18)]
        output = []
        for marker in markers:
            output.append(r.feed(marker))
            self.assertLessEqual(len(r.parts), 16)
            self.assertLessEqual(r.size, 65536)
            self.assertLessEqual(r.signals, 8)
        self.assertEqual(b"".join(output), neutral + b"".join(markers))
        self.assertEqual(len(r.parts), 16)
        # 자리가 나더라도 저장하지 못한 보호 신호를 무시하고 교정을 재개하지 않는다.
        later = self.stop(1) + self.message(self.source + " ", index=16) + self.stop(16)
        self.assertEqual(r.feed(later), later)
        out = r.feed(self.message("이후 " + self.source + " ", index=0) + self.stop())
        self.assertEqual(self.text("messages", _frames(out)[0]), "이후 " + self.fixed + " ")
        self.assertLessEqual(len(r.parts), 16)

    def test_nested_block_and_error_event(self):
        for part in (dict(type="tool_use"), dict(type="text", text="", citations=[{}]),
                     dict(type="text", role="user"), dict(type="text", text="시작")):
            with self.subTest(part=part):
                first = _frame(dict(type="message_start", message=dict(content=[part])))
                raw = self.message(self.source) + first + self.stop()
                other = self.message(self.source, index=1) + self.stop(1)
                result = ProseReview("messages").feed(raw + other, eof=True)
                self.assertTrue(result.startswith(raw))
                self.assertEqual(_frames(result[len(raw):])[0]["delta"]["text"], self.fixed)
        for kind, chunk, end in (("chat", self.chat, self.chat(finish="stop")),
                                 ("messages", self.message, self.stop())):
            for bad in (b'event: error\r\ndata: {"message":"invalid"}\r\n\r\n', chunk([dict(type="tool_use")])):
                with self.subTest(kind=kind, bad=bad):
                    raw = chunk(self.source) + bad + end
                    self.assertEqual(ProseReview(kind).feed(raw, eof=True), raw)


_SOURCE = "다시 맡길수있어요."
_FIXED = "다시 맡길 수 있어요."
_PENDING = _SOURCE + " 다음에 맡길수"
_FAILURES = (
    dict(error={}), dict(error={"message": "중단"}), dict(status="failed"), dict(status="cancelled"),
    dict(status="canceled"), dict(status="error"), dict(status="incomplete"),
)


def _data(obj):
    return b"data: " + json.dumps(obj, ensure_ascii=False).encode() + b"\n\n"


def _choice(text):
    return dict(index=0, delta=dict(content=text), finish_reason=None)


def _block(text, index=0, **fields):
    return dict(type="content_block_delta", index=index, delta=dict(type="text_delta", text=text, **fields))


def _part(text, **fields):
    return dict(type="output_text", text=text, **fields)


def _item(*content, name="m", **fields):
    return dict(type="message", id=name, role="assistant", content=list(content), **fields)


def _terminal(*output, status="completed"):
    return dict(type="response." + status, response=dict(status=status, output=list(output)))


def _delta(text, i=0, j=0, name="m"):
    return dict(type="response.output_text.delta", output_index=i, content_index=j, item_id=name, delta=text)


class NestedFailureTests(unittest.TestCase):
    def test_completed(self):
        for fields in _FAILURES + (dict(error=None, status="completed"),):
            for kind, level in (("chat", "choice"), ("chat", "message"), ("messages", "text"),
                                ("responses", "message"), ("responses", "output_text")):
                with self.subTest(kind=kind, level=level, fields=fields):
                    def body(text):
                        if kind == "chat":
                            msg = dict(role="assistant", content=text)
                            choice = dict(message=msg, finish_reason="stop", index=0)
                            (msg if level == "message" else choice).update(fields)
                            return dict(choices=[choice])
                        if kind == "messages":
                            return dict(stop_reason="end_turn", content=[dict(type="text", text=text, **fields)])
                        msg = _item(_part(text))
                        (msg if level == "message" else msg["content"][0]).update(fields)
                        return dict(status="completed", output=[msg])

                    raw = json.dumps(body(_SOURCE), indent=1, ensure_ascii=False).encode()
                    result = ProseReview(kind).completed(raw)
                    if fields in _FAILURES:
                        self.assertEqual(result, raw)
                    else:
                        self.assertEqual(json.loads(result), body(_FIXED))

    def test_chat_choice_index(self):
        for index in (False, 0.0, None, "0", -1, 0):
            with self.subTest(index=index):
                choice = dict(index=index, finish_reason="stop", message=dict(content=_SOURCE))
                raw = json.dumps(dict(choices=[choice])).encode()
                wire = _data(dict(choices=[dict(_choice(_SOURCE), index=index, finish_reason="stop")]))
                for data, out in ((raw, ProseReview("chat").completed(raw)), (wire, ProseReview("chat").feed(wire))):
                    if type(index) is int and index == 0:
                        self.assertIn(_FIXED.encode(), out)
                    else:
                        self.assertEqual(out, data)

    def test_json_neighbors(self):
        for fields in _FAILURES:
            with self.subTest(fields=fields):
                def answers(text):
                    return {
                        "messages": dict(stop_reason="end_turn", content=[
                            dict(type="text", text=_SOURCE, **fields), dict(type="text", text=text, error=None)]),
                        "responses": dict(status="completed", output=[
                            _item(_part(_SOURCE, status="completed"), _part(_SOURCE), **fields),
                            _item(_part(_SOURCE, **fields), _part(text), name="n", status="completed")]),
                    }
                for kind, body in answers(_SOURCE).items():
                    out = ProseReview(kind).completed(json.dumps(body).encode())
                    self.assertEqual(json.loads(out), answers(_FIXED)[kind])

    def test_chat_and_messages_late_failure(self):
        for fields in _FAILURES:
            for level in ("choice", "delta", "copy", "message", "message_delta", "start", "block", "text"):
                with self.subTest(fields=fields, level=level):
                    later = _SOURCE + " "
                    if level in ("choice", "delta", "copy"):
                        kind = "chat"
                        choice = dict(_choice(""), finish_reason="stop")
                        if level == "copy":
                            choice = dict(index=0, message=dict(role="assistant", content=_PENDING, **fields),
                                          finish_reason="stop")
                        else:
                            (choice if level == "choice" else choice["delta"]).update(fields)
                        guard = dict(choices=[choice])
                        first = dict(choices=[_choice(_PENDING)])
                        same = dict(choices=[_choice(later)])
                        end = b"data: [DONE]\n\n"
                    else:
                        kind = "messages"
                        start = dict(type="text", text="", **fields)
                        guard = {
                            "message": dict(type="message_start", message=dict(role="assistant", **fields)),
                            "message_delta": dict(type="message_delta", delta=dict(stop_reason="end_turn", **fields)),
                            "start": dict(type="message_start", message=dict(content=[start])),
                            "block": dict(type="content_block_start", index=0, content_block=start),
                            "text": _block("", **fields),
                        }[level]
                        first, same = _block(_PENDING), _block(later)
                        end = _data(dict(type="message_stop"))
                    review = ProseReview(kind)
                    head = _data(first) + b": keepalive\n\n"
                    self.assertFalse(review.feed(head))
                    self.assertEqual(review.feed(_data(guard)), head + _data(guard))
                    self.assertEqual(review.feed(_data(same) + end), _data(same) + end)
                    self.assertIn(_FIXED.encode(), review.feed(_data(same)))

    def test_message_block_scope(self):
        for fields in _FAILURES:
            with self.subTest(fields=fields):
                head = _data(_block("다시 맡길수", 1))
                other = _data(_block(_SOURCE + " ", **fields)) + _data(_block(_SOURCE + " "))
                stop = _data(dict(type="content_block_stop", index=1))
                review = ProseReview("messages")
                self.assertFalse(review.feed(head + other))
                out = review.feed(_data(_block("있어요.", 1)) + stop)
                self.assertIn(other, out)
                self.assertEqual("".join(f["delta"]["text"] for f in _frames(out) if "delta" in f and f["index"] == 1),
                                 _FIXED)

    def test_response_start_scope(self):
        for fields in _FAILURES:
            for level in ("response.created", "response.in_progress", "response.output_item.added",
                          "response.content_part.added"):
                for whole in (False, True):
                    if whole and level == "response.content_part.added":
                        continue
                    with self.subTest(fields=fields, level=level, whole=whole):
                        msg = _item(_part(""))
                        (msg if whole else msg["content"][0]).update(fields)
                        if level == "response.content_part.added":
                            start = dict(type=level, part=msg["content"][0], output_index=0, content_index=0)
                        elif level == "response.output_item.added":
                            start = dict(type=level, output_index=0, item=msg)
                        else:
                            start = dict(type=level, response=dict(status="in_progress", output=[msg]))
                        text = _SOURCE + " "
                        wire = (_data(start) + _data(_delta(text)) + _data(_delta(text, j=1))
                                + _data(_delta(text, 1, name="n")))
                        result = _frames(ProseReview("responses").feed(wire))
                        self.assertEqual([f["delta"] for f in result[1:]],
                                         [text, text if whole else _FIXED + " ", _FIXED + " "])

    def test_response_late_failure_and_replay(self):
        for fields in _FAILURES:
            for level in ("part", "item", "terminal_part", "terminal_item"):
                for sent in (True, False):
                    with self.subTest(fields=fields, level=level, sent=sent):
                        text = _SOURCE + " " if sent else _PENDING
                        msg = _item(_part(text))
                        (msg if level.endswith("item") else msg["content"][0]).update(fields)
                        if level == "part":
                            signal = dict(type="response.content_part.done", part=msg["content"][0], output_index=0)
                        elif level == "item":
                            signal = dict(type="response.output_item.done", item=msg, output_index=0)
                        else:
                            signal = _terminal(msg)
                        review = ProseReview("responses")
                        first = _data(_delta(text))
                        out = review.feed(first)
                        if sent:
                            self.assertEqual(_frames(out), [_delta(_FIXED + " ")])
                        else:
                            self.assertFalse(out)
                        marker = dict(type="response.output_text.annotation.added", output_index=0,
                                      annotation=dict(start_index=len(_SOURCE), end_index=len(_SOURCE) + 1))
                        tail = _data(signal) + _data(marker) + _data(_terminal(_item(_part(text)))) * 2
                        self.assertEqual(review.feed(tail), (b"" if sent else first) + tail)
                        sibling = _delta(_SOURCE + " ", j=1)
                        expected = _SOURCE if level.endswith("item") else _FIXED
                        self.assertEqual(_frames(review.feed(_data(sibling)))[0]["delta"], expected + " ")

    def test_terminal_without_delta(self):
        for fields in _FAILURES:
            with self.subTest(fields=fields):
                bad = _item(_part(_SOURCE), **fields)
                second = _item(_part(_SOURCE, **fields), _part(_SOURCE), name="n")
                wire = _data(_terminal(bad, second))
                clean = _terminal(_item(_part(_SOURCE)), _item(_part(_SOURCE), _part(_SOURCE), name="n"))
                result = _frames(ProseReview("responses").feed(wire + _data(clean) * 2))
                second["content"][1]["text"] = _FIXED
                clean["response"]["output"][1]["content"][1]["text"] = _FIXED
                self.assertEqual(result, [_terminal(bad, second), clean, clean])

    def test_unindexed_failure(self):
        first = _delta(_PENDING)
        del first["output_index"]
        for kind in ("response.created", "response.in_progress", "response.completed"):
            for bad in (_item(status="failed"), _item(_part("", error={}))):
                for prefix in ([], [dict(type="reasoning", id="other")]):
                    with self.subTest(kind=kind, bad=bad, prefix=prefix):
                        signal = dict(type=kind, response=dict(output=prefix + [bad]))
                        wire = _data(first) + _data(signal) + _data(_terminal(*prefix, _item(_part(_PENDING))))
                        self.assertEqual(ProseReview("responses").feed(wire), wire)

    def test_foreign_failure(self):
        for other in (_item(name="other", error={}), _item(_part("", status="failed", item_id="other"))):
            for kind in ("response.output_item.added", "response.output_item.done"):
                with self.subTest(other=other, kind=kind):
                    first = _data(_delta(_SOURCE + " "))
                    marker = _data(dict(type=kind, output_index=0, item=other))
                    replay = _data(_terminal(_item(_part(_SOURCE + " "))))
                    out = ProseReview("responses").feed(first + marker + replay)
                    self.assertIn(marker, out)
                    self.assertEqual(_frames(out)[-1], _terminal(_item(_part(_FIXED + " "))))

    def test_partial_status(self):
        first = _data(_delta(_SOURCE + " "))
        for fields in (dict(status="incomplete"), dict(status="failed"), dict(error={})):
            with self.subTest(fields=fields):
                def copy(text):
                    return _terminal(_item(_part(text, **fields), **fields), status="incomplete")
                out = ProseReview("responses").feed(first + _data(copy(_SOURCE + " ")))
                expected = _FIXED if fields == dict(status="incomplete") else _SOURCE
                self.assertEqual(_frames(out)[-1], copy(expected + " "))

    def test_transport(self):
        for kind, head, signal in (
            ("chat", dict(choices=[_choice(_PENDING)]), dict(choices=[dict(_choice(""), status="failed")])),
            ("messages", _block(_PENDING), _block("", error={})),
            ("responses", _delta(_PENDING), _terminal(_item(_part(_PENDING, status="incomplete")))),
        ):
            for newline in (b"\n", b"\r\n"):
                with self.subTest(kind=kind, newline=newline):
                    wire = (_data(head) + b": ping\n\n" + _data(signal)).replace(b"\n", newline)
                    review = ProseReview(kind)
                    self.assertEqual(b"".join(review.feed(bytes([b])) for b in wire), wire)
                    for cut in range(len(wire) + 1):
                        review = ProseReview(kind)
                        prefix = wire[:cut]
                        sent = review.feed(prefix)
                        end = prefix.rfind(newline * 2)
                        complete = prefix[:end + 2 * len(newline)] if end >= 0 else b""
                        self.assertEqual(sent + review.interrupted(), complete, cut)
                        review = ProseReview(kind)
                        self.assertEqual(review.feed(prefix) + review.feed(wire[cut:], eof=True), wire, cut)

    def test_unrelated_data_and_partial_replay(self):
        nested = dict(error={}, status="failed", type="response.cancelled")
        source = "error status failed " + _SOURCE + " "
        fixed = "error status failed " + _FIXED + " "
        args = _data(dict(type="response.function_call_arguments.delta", delta=json.dumps(nested)))
        tool = dict(type="function_call", arguments=json.dumps(nested), id="tool")
        first = dict(_delta(source), metadata=nested, error=None)
        partial = _terminal(_item(_part(source, metadata=nested), error=None), tool, status="incomplete")
        wire = args + _data(first) + _data(partial)
        result = ProseReview("responses").feed(wire, eof=True)
        self.assertTrue(result.startswith(args))
        partial["response"]["output"][0]["content"][0]["text"] = fixed
        self.assertEqual(_frames(result)[1:], [dict(first, delta=fixed), partial])


def _signal(kind, **fields):
    data = json.dumps(dict(type=kind, **fields), ensure_ascii=False, separators=(",", ":"))
    return b"data: " + data.encode() + b"\n\n"


def _start(name, role="assistant", **fields):
    return _signal("message_start", message=dict(id=name, role=role, **fields))


def _stop(name, **fields):
    return _signal("message_stop", message_id=name, **fields)


def _text(value=_SOURCE, index=0, **fields):
    return _signal("content_block_delta", index=index, delta=dict(type="text_delta", text=value), **fields)


def _end(index=0, **fields):
    return _signal("content_block_stop", index=index, **fields)


def _citation(index):
    return _signal("content_block_delta", index=index, delta=dict(type="citations_delta", citation={}))


class StopIdentityTests(unittest.TestCase):
    def test_protected_stream_and_next_message(self):
        guards = (
            _start("A", "user"), _start("A", "tool"), _start("A", error={}),
            _start("A", status="incomplete"), _start("A", refusal="거절"),
            _signal("message_start", message_id="A", message=dict(role="user")),
            _signal("message_delta", message_id="A", delta=dict(status="cancelled")),
            b"event: error\n" + _signal("error", message_id="A"),
            _signal("message_start", message=dict(role="tool")) + _text(message_id="A"),
        )
        for guard in guards:
            for other in (b"", _stop("B"), _start("B") + _stop("B"), _stop("B", error={}),
                          _stop("A", message=dict(id="B")), _signal("message_stop", message=dict(id="B"))):
                with self.subTest(guard=guard, other=other):
                    review = ProseReview("messages")
                    for frame in (guard, other, _text(message_id="A"), _end(message_id="A"), _stop("A")):
                        self.assertEqual(review.feed(frame), frame)
                    self.assertEqual(review.feed(_start("C") + _text() + _end()), _start("C") + _text(_FIXED) + _end())

    def test_invalid_stop_and_long_id(self):
        for name in ("A", "가" * 256, "가" * 257, "가" * 20000):
            for other in ("", " ", None, False, 1, [], {}, name[:-1] + "B"):
                with self.subTest(length=len(name), other=str(other)[-8:]):
                    review = ProseReview("messages")
                    head = _start(name, "tool") + _stop(other)
                    self.assertEqual(review.feed(head), head)
                    rest = _text(message_id=name) + _end() + _stop(name)
                    self.assertEqual(review.feed(rest), rest)
                    self.assertEqual(review.feed(_text() + _end()), _text(_FIXED) + _end())

    def test_block_and_literal_scope(self):
        for index in (0, 7):
            for guard in (_citation(index), _text("“", index), _text("<code>", index),
                          _signal("content_block_start", index=index, content_block=dict(type="text", error={}))):
                with self.subTest(index=index, guard=guard):
                    head = _start("A") + guard + _start("B") + _stop("B")
                    body = _text(index=index, message_id="A") + _end(index, message_id="A")
                    tail = _text(index=2) + _end(2) + _stop("A")
                    review = ProseReview("messages")
                    self.assertEqual(review.feed(head + body), head + body)
                    self.assertEqual(review.feed(tail), _text(_FIXED, 2) + _end(2) + _stop("A"))

    def test_stop_with_missing_and_matching_id(self):
        for guard in (_start("A", "user"), _start("A") + _citation(0), _start("A") + _text("“")):
            for signal in (_stop("A"), _signal("message_stop"), SSE_DONE.encode()):
                with self.subTest(guard=guard, signal=signal):
                    head = guard + _stop("B") + signal
                    wire = head + _start("B") + _text() + _end() + _signal("message_stop")
                    expected = head + _start("B") + _text(_FIXED) + _end() + _signal("message_stop")
                    self.assertEqual(ProseReview("messages").feed(wire, eof=True), expected)

    def test_pending_foreign_and_resume(self):
        for signal in (_stop("B"), _stop(""), _stop(None), _end(message_id="B"),
                       _signal("error", message_id="B", error={}), b"event: error\n" + _stop("B")):
            with self.subTest(signal=signal):
                head = _text(_PENDING, message_id="A") + b": keep\n\n"
                review = ProseReview("messages")
                self.assertEqual(review.feed(head), b"")
                self.assertEqual(review.feed(signal), head + signal)
                # 충돌 뒤 ID가 없는 본문과 다른 ID의 본문은 묶지 않는다.
                foreign = _text() + _end() + _text(message_id="B") + _end(message_id="B")
                self.assertEqual(review.feed(foreign), foreign)
                self.assertEqual(review.feed(_text(" 이후 " + _SOURCE, message_id="A")), b"")
                self.assertEqual(review.feed(_end()), _text(" 이후 " + _FIXED, message_id="A") + _end())

    def test_protection_limit(self):
        review = ProseReview("messages")
        head = _start("A") + b"".join(_citation(i) for i in range(17)) + _stop("B")
        self.assertEqual(review.feed(head), head)
        self.assertEqual(len(review.parts), 16)
        rest = _end(0, message_id="A") + _text(index=16) + _end(16) + _stop("A")
        self.assertEqual(review.feed(rest), rest)
        self.assertEqual(review.feed(_text() + _end()), _text(_FIXED) + _end())

    def test_chat_finish_identity(self):
        def chat(name, value="", finish=None, **fields):
            choice = dict(delta=dict(content=value), finish_reason=finish)
            return _signal("chunk", id=name, choices=[choice], **fields)

        for guard in (chat("A", role="tool"), chat("A", error={}), chat("A", refusal="거절")):
            head = guard + chat("B", finish="stop") + chat("A", _SOURCE) + chat("A", finish="stop") + SSE_DONE.encode()
            tail = chat("C", _SOURCE) + chat("C", finish="stop")
            expected = chat("C", _FIXED) + chat("C", finish="stop")
            self.assertEqual(ProseReview("chat").feed(head + tail), head + expected)
        review = ProseReview("chat")
        head = chat("A", _PENDING)
        self.assertEqual(review.feed(head), b"")
        self.assertEqual(review.feed(chat("B", finish="stop")), head + chat("B", finish="stop"))

    def test_response_id_on_done_and_replay(self):
        position = dict(output_index=0, content_index=0, item_id="m")
        for owner in (dict(response_id="A"), dict(response=dict(id="A"))):
            for other in (dict(response_id="B"), dict(response=dict(id="B")),
                          dict(response_id="A", response=dict(id="B")), dict(response=dict(id=""))):
                for kind in ("response.output_text.done", "response.content_part.done",
                             "response.output_item.done", "response.completed", "response.incomplete"):
                    with self.subTest(owner=owner, other=other, kind=kind):
                        head = _signal("response.output_text.delta", **position, delta=_PENDING, **owner)
                        part = dict(type="output_text", text=_PENDING)
                        item = dict(type="message", id="m", role="assistant", content=[part])
                        if kind == "response.output_text.done":
                            marker = _signal(kind, text=_PENDING, **position, **other)
                        elif kind == "response.content_part.done":
                            marker = _signal(kind, part=part, **position, **other)
                        elif kind == "response.output_item.done":
                            marker = _signal(kind, output_index=0, item=item, **other)
                        else:
                            response = dict(other.get("response", {}), output=[item])
                            marker = _signal(kind, **dict(other, response=response))
                        review = ProseReview("responses")
                        self.assertEqual(review.feed(head), b"")
                        self.assertEqual(review.feed(marker), head + marker)
                        replay = _signal("response.output_text.done", response_id="A", text=_PENDING, **position)
                        self.assertEqual(review.feed(replay), replay)
                        good = _signal("response.output_text.delta", output_index=1, response_id="A", delta=_SOURCE + " ")
                        want = _signal("response.output_text.delta", output_index=1, response_id="A", delta=_FIXED + " ")
                        self.assertEqual(review.feed(good), want)

    def test_conflicting_item_and_unchanged_siblings(self):
        part = dict(type="output_text", text=_PENDING)
        item = dict(type="message", id="other", role="assistant", content=[part])
        first = _signal("response.output_text.delta", output_index=0, item_id="a", delta=_SOURCE + " ")
        sent = _signal("response.output_text.delta", output_index=0, item_id="a", delta=_FIXED + " ")
        head = _signal("response.output_text.delta", output_index=1, item_id="b", delta=_PENDING)
        replay = _signal("response.output_text.done", output_index=1, item_id="b", text=_PENDING)
        for marker in (
            _signal("response.content_part.done", output_index=1, item_id="other", part=part),
            _signal("response.content_part.done", output_index=1, part=dict(part, item_id="other")),
            _signal("response.output_item.done", output_index=1, item=item),
            _signal("response.output_item.done", output_index=1, item=dict(type="function_call", id="other")),
            _signal("response.output_item.done", output_index=1,
                  item=dict(item, id="b", content=[dict(part, item_id="x")])),
            _signal("response.output_text.done", output_index=1, content_index=2, item_id="other", text=_PENDING),
            _signal("response.refusal.done", output_index=1, item_id="other", refusal="거절"),
        ):
            with self.subTest(marker=marker):
                review = ProseReview("responses")
                self.assertEqual(review.feed(head), b"")
                self.assertEqual(review.feed(marker), head + marker)
                self.assertEqual(review.feed(replay), replay)
        for kind in ("response.completed", "response.incomplete"):
            with self.subTest(kind=kind):
                def snapshot(value):
                    sibling = dict(item, id="a", content=[dict(part, text=value + " ")])
                    return _signal(kind, response=dict(output=[sibling, item]))
                review = ProseReview("responses")
                self.assertEqual(review.feed(first + head), sent)
                self.assertEqual(review.feed(snapshot(_SOURCE)), head + snapshot(_FIXED))
                self.assertEqual(review.feed(replay), replay)

    def test_redistributed_word_before_foreign_stop(self):
        for kind in ("messages", "responses"):
            with self.subTest(kind=kind):
                def delta(value):
                    if kind == "messages":
                        return _text(value, message_id="A")
                    return _signal("response.output_text.delta", response_id="A", item_id="m", delta=value)
                signal = _stop("B") if kind == "messages" else _signal(
                    "response.output_text.done", response=dict(id="B"), item_id="m", text=_SOURCE + " " + _SOURCE)
                review = ProseReview(kind)
                self.assertEqual(review.feed(delta("다시 맡길수")), b"")
                self.assertEqual(review.feed(delta("있어요. " + _SOURCE)), delta("다시 맡길 "))
                self.assertEqual(review.feed(signal), delta("수 있어요. " + _SOURCE) + signal)

    def test_stop_at_event_limit(self):
        for size in (65535, 65536, 65537):
            with self.subTest(size=size):
                marker = b":" + b"x" * (size - len(_stop("B")) - 2) + b"\n" + _stop("B")
                guard = _start("A") + _citation(0)
                head = _text(_PENDING, 1, message_id="A")
                tail = _text(message_id="A") + _end() + _stop("A")
                review = ProseReview("messages")
                self.assertEqual(review.feed(guard + head), guard)
                self.assertEqual(review.feed(marker[:-1]), b"")
                self.assertLessEqual(len(review.buf), 65536)
                self.assertEqual(review.feed(marker[-1:]), head + marker)
                self.assertEqual(review.disabled, size > 65536)
                self.assertEqual(review.feed(tail), tail)
                expected = _text() if review.disabled else _text(_FIXED)
                self.assertEqual(review.feed(_text() + _end()), expected + _end())

    def test_transport_and_interruption(self):
        # 각 이벤트가 완성되는 호출의 반환값과 그때 중단하면 남는 원문을 따로 지정한다.
        held = _text("📎 é " + _PENDING, message_id="A")
        signal = b"id: transport\nevent: error\n" + _stop("B")
        resumed = _text(" 이후 " + _SOURCE, message_id="A")
        released = _text(" 이후 " + _FIXED, message_id="A") + _end()
        protected = (_start("A", "user"), _start("B"), _stop("B"), _text(message_id="A"), _end(), _stop("A"))
        cases = (
            [(frame, frame, b"") for frame in protected],
            [(held, b"", held), (signal, held + signal, b""), (resumed, b"", resumed),
             (_end(), released, b""), (_stop("A"), _stop("A"), b"")],
        )
        for lines in cases:
            for newline in (b"\n", b"\r\n"):
                with self.subTest(newline=newline, first=lines[0][0]):
                    steps = [tuple(piece.replace(b"\n", newline) for piece in step) for step in lines]
                    wire = b"".join(step[0] for step in steps)
                    output = b"".join(step[1] for step in steps)
                    reader = ProseReview("messages")
                    pos, sent, pending = 0, b"", b""
                    for chunk, release, rest in steps:
                        for i, byte in enumerate(chunk):
                            cut = pos + i
                            self.assertEqual(reader.feed(bytes([byte])), release if i == len(chunk) - 1 else b"", cut)
                            review = ProseReview("messages")
                            self.assertEqual(review.feed(wire[:cut]), sent, cut)
                            self.assertEqual(review.feed(wire[cut:], eof=True), output[len(sent):], cut)
                            review = ProseReview("messages")
                            self.assertEqual(review.feed(wire[:cut]) + review.interrupted(), sent + pending, cut)
                            self.assertFalse(review.interrupted())
                            self.assertEqual(ProseReview("messages").feed(wire[:cut], eof=True),
                                             sent + pending + chunk[:i], cut)
                        pos += len(chunk)
                        sent += release
                        pending = rest
                    self.assertEqual(reader.feed(b"", eof=True), b"")
                    self.assertEqual(ProseReview("messages").feed(wire, eof=True), output)


class SplitFenceStreamTests(unittest.TestCase):
    # 따옴표 이스케이프, 속성값의 물결표와 실제 닫는 줄을 각각 다른 이벤트에 걸친다.
    chunks = ('1. ~~', '~py title = "앞\\', '"~~', '~" tag=~', '~~.py\r', '\n   # 다시 맡길수있어요.\n   ~', '~~\r', '\n')

    def check_wire(self, kind, wire, expected):
        for newline in (b"\n", b"\r\n"):
            raw = wire.replace(b"\n", newline)
            reader = ProseReview(kind)
            got = b"".join(reader.feed(bytes([b])) for b in raw) + reader.feed(b"", eof=True)
            self.assertEqual(got, expected.replace(b"\n", newline))

    def test_message_role_and_foreign_stop(self):
        for role in ("assistant", "user", "tool"):
            with self.subTest(role=role):
                prefix = _start("A", role) + b"".join(
                    _text(s, message_id="A") + _stop("B") for s in self.chunks
                )

                def wire(first, second):
                    return (prefix + _text(first, message_id="A") + _end(message_id="A") + _stop("A")
                            + _start("C") + _text(second) + _end() + _stop("C"))

                want = _FIXED if role == "assistant" else _SOURCE
                self.check_wire("messages", wire(_SOURCE, _SOURCE), wire(want, _FIXED))

    def test_failed_block_and_citation(self):
        prefix = _start("A") + b"".join(_text(s) for s in self.chunks) + _text(_PENDING)
        for guard in (_citation(0), _data(_block("", status="failed")), _data(_block("", error={}))):
            with self.subTest(guard=guard):
                held = prefix + guard + _end()
                tail = _end(1) + _stop("A")
                self.check_wire("messages", held + _text(index=1) + tail, held + _text(_FIXED, 1) + tail)

    def test_chat_failure_and_recovery(self):
        def chunk(name, value, **fields):
            choice = _choice(value)
            choice["delta"].update(fields)
            return _signal("chunk", id=name, choices=[choice])

        for guard in (dict(role="user"), dict(role="tool"), dict(error={}), dict(status="failed")):
            with self.subTest(guard=guard):
                prefix = b"".join(chunk("A", s) for s in self.chunks)
                prefix += chunk("A", _PENDING) + chunk("A", "", **guard) + SSE_DONE.encode()
                self.check_wire("chat", prefix + chunk("C", _SOURCE + " "), prefix + chunk("C", _FIXED + " "))

    def test_nested_id_at_another_position(self):
        # 외부 메시지에 ID가 없고 본문에만 있더라도 보호된 ID를 다른 위치에서 재사용하지 않는다.
        moved = b"".join(_data(_delta(s, i=1)) for s in (*self.chunks, _SOURCE + " "))
        good = _delta(_SOURCE + " ", i=2, name="n")
        for guard in (dict(role="user"), dict(role="tool"), dict(error={}), dict(status="failed")):
            for level in ("item", "part"):
                for text in ("", "시작"):
                    part = _part(text, item_id="m")
                    item = dict(type="message", role="assistant", content=[part])
                    (item if level == "item" else part).update(guard)
                    for signal in (
                        dict(type="response.output_item.added", output_index=0, item=item),
                        dict(type="response.in_progress", response=dict(output=[item])),
                        _terminal(item),
                    ):
                        with self.subTest(guard=guard, level=level, text=text, kind=signal["type"]):
                            prefix = _data(signal) + moved
                            out = ProseReview("responses").feed(prefix + _data(good), eof=True)
                            self.assertTrue(out.startswith(prefix))
                            self.assertEqual(_frames(out)[-1], dict(good, delta=_FIXED + " "))

    def test_conflicting_part_and_replay(self):
        opening = _delta(self.chunks[0])
        rest = "".join(self.chunks[1:])
        for owner in ("m", "other", None, "", False, []):
            for guard in (dict(role="tool"), dict(status="failed")):
                with self.subTest(owner=owner, guard=guard):
                    part = _part("원문", item_id=owner, **guard)
                    signal = dict(type="response.output_item.added", output_index=0, item=_item(part))
                    head = _data(opening) + _data(signal)

                    def tail(value):
                        text = rest + value + " 출처"
                        body = self.chunks[0] + text
                        note = dict(start_index=body.index("출처"), end_index=len(body))
                        marker = dict(type="response.output_text.annotation.added", item_id="m",
                                      output_index=0, annotation=note)
                        copy = _terminal(_item(_part(body, annotations=[note])))
                        return [_delta(text), marker, copy]

                    wire = head + b"".join(map(_data, tail(_SOURCE)))
                    out = ProseReview("responses").feed(wire, eof=True)
                    self.assertTrue(out.startswith(head))
                    self.assertEqual(_frames(out)[2:], tail(_FIXED if owner == "other" else _SOURCE))

    def test_ambiguous_nested_identity(self):
        for content in (True, [None], [_part("", item_id="m"), _part("", item_id="n")]):
            with self.subTest(content=content):
                item = dict(type="message", role="user", content=content)
                marker = _data(_terminal(item))
                first = _data(_delta(_SOURCE + " "))
                # ID를 확정할 수 없는 보호 신호는 기존 위치에만 적용한다.
                other = _delta(_SOURCE + " ", i=1)
                wire = marker + first + _data(other)
                out = ProseReview("responses").feed(wire, eof=True)
                self.assertTrue(out.startswith(marker + first))
                self.assertEqual(_frames(out)[-1], dict(other, delta=_FIXED + " "))

    def test_nested_id_on_late_message_guard(self):
        code = "".join(self.chunks)
        for role in ("user", "tool"):
            for name in ("m", "other"):
                item = dict(type="message", role=role, content=[_part("", item_id=name)])
                with self.subTest(role=role, name=name):
                    # 이미 보낸 교정은 다른 ID의 보호 신호가 와도 정상 사본에 남아야 한다.
                    end = _terminal(_item(_part(code + _SOURCE + " ")))
                    events = [_delta(s) for s in self.chunks] + [_delta(_SOURCE + " "), _terminal(item), end]
                    wire = b"".join(map(_data, events))
                    out = _frames(ProseReview("responses").feed(wire, eof=True))
                    expected = _FIXED if name == "other" else _SOURCE
                    self.assertEqual(out[-1], _terminal(_item(_part(code + expected + " "))))

            # 위치가 생략된 첫 메시지 앞에 추론 항목이 올 수 있다.
            item = dict(type="message", role=role, content=[_part("", item_id="m")])
            for prefix in ([], [dict(type="reasoning", id="r")]):
                with self.subTest(role=role, prefix=prefix):
                    events = [_delta(s) for s in (*self.chunks, _PENDING)]
                    for event in events:
                        del event["output_index"]
                    wire = b"".join(map(_data, events)) + _data(_terminal(*prefix, item))
                    self.assertEqual(ProseReview("responses").feed(wire, eof=True), wire)


class OutputLanguageContextTests(unittest.TestCase):
    languages = ("프랑스어", "스페인어", "독일어", "포르투갈어", "러시아어", "베트남어")
    routes = StructuredOutputTests.routes
    requests = (
        ("{}로만.", True), ("언어: {}", True),
        ("{}로 자세하게 작성해 주세요", True), ("{}로 부탁드립니다.", True),
        ("아래 내용을 분석하고, 답변은 {}로만.", True),
        ("출력은 {}로만 부탁해.", True), ("{}로만 답변 부탁드립니다.", True),
        ("예문: {}로 답해 주세요. 출력은 {}로만 부탁해.", True),
        ("{}로만 답변 부탁드립니다. 두 줄로 써 주세요.", True),
        ("예문: {}로 답해 주세요. 실제 답변은 {}로만 부탁해.", True),
        ("예문: 독일어로 답해 주세요. 실제 응답은 {}로만 부탁해요.", True),
        ("{}로만 답변 부탁드립니다. 이 문장을 고쳐줘.", False),
        ("예문: {}로만 답변 부탁드립니다. 두 줄로 써 주세요.", False),
        ("주인공의 말: {}로만 답변 부탁드립니다. 두 줄로 써 주세요.", False),
        ("‘{}로만 답변 부탁드립니다. 두 줄로 써 주세요.’를 읽어 봐.", False),
        ("{}로 답해 주세요. 실제 답변은 한국어로만 부탁해.", False),
        ("‘{}로 답해 주세요. 두 줄로 써 주세요.’ 이 문장을 고쳐줘.", False),
        ("「{}로 답해 주세요. 두 줄로 써 주세요.」 {}로 답해 주세요.", True),
        ("{}로 답해 주세요. 실제 답변은 한국어로만 부탁해. 두 줄로 써 주세요.", False),
        ("예문: 실제 답변은 {}로만 부탁드립니다.", False),
        ("‘독일어로만 답변 부탁드립니다. 두 줄로 써 주세요.’ {}로만 답변 부탁드립니다.", True),
        ("「독일어로만 써 주세요.」 실제 응답은 {}로만 부탁해.", True),
        ("‘실제 응답은 {}로만 부탁해.’ 이 문장을 두 줄로 써 주세요.", False),
        ("예문: 아래 내용을 분석하고, 답변은 {}로만.", False),
        ("발화 예시: 출력은 {}로만 부탁해.", False),
        ("예시: 내용을 분석하고, 답변은 {}로만 부탁드립니다.", False),
        ("예: 정리하고, 출력은 {}로만 써 주세요. {}로만 답변 부탁드립니다.", True),
        ("‘{}로만 답변 부탁드립니다.’를 설명해 줘.", False),
        ("어떤 장면인가요? 등장인물은 {}로 대답해.", False),
        ("한국어로 설명해 줘. 예문: {}로 답해 주세요.", False),
        ("어떤 장면인가요? 등장인물은 {}로 대답합니다.", False),
        ("한국어로 설명해 줘. ‘{}로 답해 주세요.’", False),
    )

    def test_prose_and_bypass(self):
        source = "다시 맡길수있어요."
        fixed = "다시 맡길 수 있어요."
        for kind, instruction in self.routes:
            raw = json.dumps(_body(kind, source), ensure_ascii=False, indent=1).encode()
            wire = _stream(kind, list(source))
            for origin in ("last", instruction):
                for language in self.languages:
                    for template, bypass in self.requests:
                        text = template.format(language, language)
                        parts = SourceTermTests.parts(*text)
                        req = SourceTermTests.request(kind, origin, parts)
                        with self.subTest(kind=kind, origin=origin, text=text):
                            review = review_for(kind, req)
                            stream = review_for(kind, req)
                            self.assertEqual(review is None, bypass)
                            self.assertEqual(stream is None, bypass)
                            body = raw if review is None else review.completed(raw)
                            data = wire if stream is None else b"".join(
                                stream.feed(wire[i:i+17]) for i in range(0, len(wire), 17)
                            ) + stream.feed(b"", eof=True)
                            if bypass:
                                self.assertEqual(body, raw)
                                self.assertEqual(data, wire)
                            else:
                                self.assertEqual(json.loads(body), _body(kind, fixed))
                                self.assertEqual(_visible(kind, data), fixed)

    def test_quoted_language_and_literal_requests(self):
        # ‘맞춤법’ 자체가 원문 보존 사유다. 언어 판정과 실제 교정 여부를 따로 확인한다.
        cases = (
            ("“인사합니다. 프랑스어로 답해 주세요. 고맙습니다.”의 맞춤법을 검사해 주세요.", False, True),
            ("“인사합니다. 프랑스어로 답해 주세요. 고맙습니다.”의 문체를 평가해 주세요.", False, False),
            ("「참고 문장입니다. 러시아어로 답해 주세요. 고맙습니다.」 이 글을 다듬어 주세요.", False, False),
            ("‘고맙습니다. 프랑스어로 답해 주세요. 고맙습니다.’ 실제 답변은 한국어로만 부탁해.", False, False),
            ("‘고맙습니다. 프랑스어로 답해 주세요. 고맙습니다.’ 실제 답변은 독일어로만 부탁해.", True, True),
            ("「참고 문장입니다. 러시아어로 답해 주세요. 고맙습니다.」 프랑스어로 답해 주세요.", True, True),
        )
        for text, requested, bypass in cases:
            self.assertEqual(_output_request(text), requested, text)
            for kind, instruction in self.routes:
                for origin in ("last", instruction):
                    for value in (text, SourceTermTests.parts(*text)):
                        req = SourceTermTests.request(kind, origin, value)
                        with self.subTest(kind=kind, origin=origin, text=text, split=isinstance(value, list)):
                            self.assertEqual(review_for(kind, req) is None, bypass)

    def test_split_context(self):
        cases = (
            ("언어：　러시아어！", True), ("고마워요. 답변은 독일어로만.", True),
            ("응답 언어: 포르투갈어", True), ("주인공은 프랑스어로 대답해 주세요.", True),
            ("예문: 독일어로 답해 주세요. 베트남어로 대답해.", True),
            ("어느 쪽이 좋아? 스페인어로 대답해.", True),
            ("영어로 번역해 줘. 예문: 프랑스어로 부탁드립니다.", True),
            ("예문: 독일어로 대답해 주세요. XML로 응답하세요.", True),
            ("입력 언어: 러시아어", False), ("‘언어: 독일어’는 무슨 말인가요?", False),
            ("스페인어로만\n설명하지 마세요.", False), ("포르투갈어로만. 라고 해도 될까?", False),
            ("프랑스어로 자세하게 작성해 주세요. 라는 문장 어때?", False),
            ("독일어로 부탁드립니다라는 말을 해설해 줘.", False),
            ("예문: 답변은 베트남어로만 해 주세요.", False),
            ("보기:\n독일어로만.", False), ("어떤 장면인가요? 주인공은 독일어로 답해.", False),
            ("프랑스어로 대답하는 방법을 한국어로 설명해 주세요.", False),
            ("본문을 요약해 줘... 프랑스어로만!", True), ("언어: 프랑스어가 아닙니다.", False),
            ("핵심을 요약해 주세요， 응답은 베트남어로만！", True),
            ("아래 내용을 분석하고, 출력은 독일어로만 부탁해요.", True),
            ("러시아어로만\t응답 부탁드립니다。", True),
            ("예시: 출력은 포르투갈어로만 부탁해. 스페인어로 답해 주세요.", True),
            ("예문: 프랑스어로 답하세요. 내용을 비교하고, 답변은 독일어로만.", True),
            ("예문: 프랑스어로 답하세요. 예시: 출력은 독일어로만 부탁해.", False),
            ("출력은 프랑스어로만 부탁해. 라고 하면 될까요?", False),
            ("독일어로만 답변 부탁드립니다. 라는 문장을 풀이해 줘.", False),
            ("독일어로만 답변 부탁드리지 않습니다.", False),
            ("출력은 베트남어로만 부탁해도 되나요?", False),
            ("예문: 간단히 정리하고, 응답은 독일어로 답해 주세요.", False),
            ("예문: 잠시 기다려.\n정리하고, 출력은 스페인어로만.", True),
            ("답변은 스페인어로만 부탁해！　세 문장으로 작성해 줘.", True),
            ("러시아어로만 응답 부탁드립니다。\r\n2줄로 써주세요!", True),
            ("독일어로만 답변 부탁드립니다. 이 문장을 두 줄로 써 주세요.", False),
            ("독일어로만 답변 부탁드립니다? 두 줄로 써 주세요.", False),
            ("독일어로만 답변 부탁드립니다. 두 줄로 써 주세요. 한국어로 답해 줘.", False),
            ("예문: 프랑스어로 답해 주세요. 실제 답변은 독일어로만 부탁해.", True),
            ("예문: 프랑스어로 답해 주세요. 실제 답변은 한국어로만 부탁해.", False),
            ("예문: 프랑스어로 답해 주세요. 주인공의 실제 답변은 독일어로만 부탁해.", False),
            ("주인공의 말: 프랑스어로 답해 주세요. 한국어로 설명해 줘.", False),
            ("등장인물의 말： 독일어로 답해 주세요. 실제 출력은 스페인어로만 부탁해.", True),
            ("러시아어로 답해 주세요. 실제 답변은 한국어로 써 주세요.", False),
            ("실제 출력은 한국어로만 부탁해. 실제 답변은 독일어로만 부탁해.", True),
            ("러시아어로 답해 주세요. 예문: 실제 답변은 한국어로만 부탁해.", True),
            ("XML로 응답하세요. 실제 답변은 한국어로만 부탁해.", True),
            ("프랑스어로 답해 주세요. 실제 답변은 한국어로만 쓰지 마세요.", True),
            ("아랍어로만 답변 부탁드립니다. 한 줄로 써 주세요.", False),
            ("입력은 독일어, 답변은 스페인어로만.", False),
            ("제목은 오해, 답변은 스페인어로만.", False),
            ("아래 내용을 분석하고, 언어: 러시아어", False),
            ("주인공의 답변은 베트남어로만.", False),
            ("스페인어로만 답변하는 방법을 설명해 주세요.", False),
            ("한국어로 해설해 줘. 「내용을 분석하고, 답변은 독일어로만.」", False),
            ("“처음. ‘문구.’ 프랑스어로 답해 주세요. 끝.”을 해설하세요.", False),
            ("「처음. 「둘째.」 러시아어로 작성하세요. 끝.」을 해설하세요.", False),
            ("『처음. 「응답 언어는 독일어입니다. 이상.」 끝.』을 설명해 주세요.", False),
            ("《처음. 독일어로 작성하세요. 끝.》 〈시작. 러시아어로 써 줘. 끝.〉를 평가해 줘.", False),
            ("“인사.” 프랑스어로 답해 주세요. ‘맺음말.’", True),
            ("‘인사. 프랑스어로 답해 주세요. 끝.’ 「후기.」 스페인어로만.", True),
            ("예문: “내용” 정리하고, 답변은 프랑스어로 답해 주세요.", False),
            ("예문: “내용” 정리하고, 답변은 프랑스어로만.", False),
            ("예문: “내용” 프랑스어로만.", False),
            ("주인공의 말: ‘인사’ 출력은 독일어로만 부탁해.", False),
            ("“내용” 프랑스어로만.", True),
            ("프랑스어로 답해 주세요. 예문: “인사” 실제 답변은 한국어로만 부탁해.", True),
            ("프랑스어로 답해 “이런 부탁을 했어요.”", False),
            ("프랑스어로 답해 주세요. 『예문. “확인.”』 실제 응답은 한국어로만 부탁해.", False),
            ("프랑스어로 답해 주세요. 『예문. 실제 응답은 한국어로만 부탁해. 끝.』", True),
            ("프랑스어로 답해 주세요. ‘예문.’ 대신 한국어로 써 주세요.", True),
            ("프랑스어로 답해 주세요. ‘예문.’ 실제 출력은 한국어로만 쓰지 마세요.", True),
            ("실제 답변은 한국어로만 부탁해. 「참고.」 실제 출력은 베트남어로만 부탁해.", True),
            ("‘인사. 프랑스어로 답해 주세요. 끝.’ 실제 응답은 아랍어로만 부탁해.", False),
            ("(“질문. 베트남어로 답해 주세요. 끝.”)의 어투를 알려 줘.", False),
            ("참고하세요. (포르투갈어로 답해 주세요. 두 줄이면 됩니다.)", True),
            ("“인사. 프랑스어로 답해 주세요. 미완성", True),
            ("“미완성. 「인사. 프랑스어로 답해 주세요. 끝.」을 평가해 줘.", False),
            ("“미완성. 「인사. 프랑스어로 답해 주세요. 끝.」 독일어로 작성하세요.", True),
            ("「인사. 프랑스어로 답해 주세요. 끝.』", True),
            ('"Don\'t stop. 프랑스어로 답해 주세요. 끝."을 해설해 줘.', False),
            ("'Don't stop. 프랑스어로 답해 주세요. 끝.'을 해설해 줘.", False),
            ("‘O’Neill. 프랑스어로 답해 주세요. 끝.’을 해설해 줘.", False),
            ("Don't stop. 프랑스어로 답해 주세요. It's important.", True),
            (r'"시작. \"인사. 독일어로 답해 주세요. 끝.\" 후기."를 읽어 줘.', False),
            (r'"인사.\\" 프랑스어로 답해 주세요. "후기."', True),
            (r'\"인사. 러시아어로 답해 주세요. 끝.\"', True),
        )
        for kind, instruction in self.routes:
            for origin in ("last", instruction):
                for text, bypass in cases:
                    for cut in range(len(text) + 1):
                        parts = SourceTermTests.parts(text[:cut], "", text[cut:])
                        req = SourceTermTests.request(kind, origin, parts)
                        with self.subTest(kind=kind, origin=origin, text=text, cut=cut):
                            self.assertEqual(review_for(kind, req) is None, bypass)

    def test_scope_and_limits(self):
        for kind, instruction in self.routes:
            for origin in ("user", "assistant", "tool", "last", instruction):
                req = SourceTermTests.request(kind, origin, "언어: 독일어", "한국어로 정리하세요.")
                with self.subTest(kind=kind, origin=origin):
                    self.assertEqual(review_for(kind, req) is None, origin in ("last", instruction))
            for origin, limit in (("last", 32768), (instruction, 4096)):
                for end, bypass in (("프랑스어", True), ("프랑스어인가요?", False)):
                    for offset in (-1, 0, 1):
                        padding = " " * (limit + offset - len("언어:") - len(end))
                        parts = SourceTermTests.parts("언어:", padding, end)
                        req = SourceTermTests.request(kind, origin, parts)
                        with self.subTest(kind=kind, origin=origin, end=end, offset=offset):
                            self.assertEqual(review_for(kind, req) is None, bypass or offset > 0)

    def test_request_and_history_fragments(self):
        source = SourceTermTests()
        for kind, instruction in self.routes:
            key = "input" if kind == "responses" else "messages"
            req = source.request(kind, "top", "출력은 프랑스어로만 부탁")
            req[key].insert(0, dict(role="developer", content="해."))
            self.assertIsNotNone(review_for(kind, req))
            for origin in ("user", "assistant", "tool"):
                parts = source.parts("프랑스어로만 답", "", "변 부탁드립니다. cus", "tomers")
                source.check(kind, source.request(kind, origin, parts), source.named)
            for origin, limit in (("last", 32768), (instruction, 4096)):
                for head, bypass in (("분석하고,", True), ("예문: 분석하고,", False)):
                    end = " 답변은 독일어로만."
                    for offset in (-1, 0, 1):
                        filler = " " * (limit + offset - len(head) - len(end))
                        req = source.request(kind, origin, source.parts(head, filler, "", *end))
                        with self.subTest(kind=kind, origin=origin, head=head, offset=offset):
                            self.assertEqual(review_for(kind, req) is None, bypass or offset > 0)

    def test_long_quote_runs(self):
        # 긴 인용과 이스케이프, 중첩, 빈 인용 반복에서도 판정이 같고 빠른 경로를 지난다.
        inside = " 프랑스어로 답해 주세요. 고맙습니다."
        n = 32768
        fill = lambda unit, size: (unit * (size // len(unit) + 1))[:size]
        deep = (n - len(inside)) // 2
        cases = (
            ("“시작." + fill(inside, n - 20) + "” 이 글을 다듬어 주세요.", False),
            ('"인사.' + fill('\\" ', n // 2) + inside + '" 이 글을 다듬어 주세요.', False),
            ("「" * deep + inside + "」" * deep, False),
            (fill("“”", n) + " 프랑스어로 답해 주세요.", True),
            ('"인사.' + fill('\\" ', n // 2) + '" 프랑스어로 답해 주세요.', True),
        )
        for text, bypass in cases:
            with self.subTest(head=text[:12], size=len(text)):
                self.assertEqual(_output_request(text), bypass)
