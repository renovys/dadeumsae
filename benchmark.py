"""모델과 네트워크 없이 한국어 본문과 SSE 교정 시간을 잰다."""

from collections import Counter
from platform import python_version
from statistics import median, quantiles
from time import perf_counter_ns

from dadeumsae import proofread, review_for
from test_dadeumsae import SSE_DONE, SSE_STOP, contrast_examples, event, visible


def check_examples(verbs):
    forms = [("수있어요", " 수 있어요"), ("수도있겠네요", " 수도 있겠네요"),
             ("수없었는데", " 수 없었는데"), ("수밖에없었습니다", " 수밖에 없었습니다"),
             ("거에요", " 거예요")]
    fixed = preserved = total = 0
    for verb in verbs.split():
        for wrong, right in forms:
            src, dst = f"다시 {verb}{wrong}.", f"다시 {verb}{right}."
            fixed += proofread(src) == dst
            preserved += proofread(dst) == dst
            total += 1
    print(f"오류 교정 {fixed}/{total}, 정상 표기 보존 {preserved}/{total}")


def check_contrasts():
    total, matched, missed, changed = Counter(), Counter(), Counter(), Counter()
    for group, source, target in contrast_examples():
        total[group] += 1
        result = proofread(source)
        if result == target:
            matched[group] += 1
        elif result == source:
            missed[group] += 1
        else:
            changed[group] += 1
    for group, n in total.items():
        print(f"{group} 일치 {matched[group]}/{n}, 미교정 {missed[group]}, 변경 후 불일치 {changed[group]}")


def check_ambiguous_terms():
    # 단어로 붙여 쓴 명칭과 수량 표현을 문맥 없이 구별하기 어려워 변경 여부만 집계한다.
    terms = (
        "실수 말실수 유실수 입력실수 단순실수 계산실수 표기실수 정수 순허수 허수 홀수 세자리홀수 "
        "필수 반신불수 대수적실수 완전제곱수 유리수 개설수 분할수 선발수 영업일수 재직일수 결석일수 "
        "연체일수 근무일수 법정공휴일수 대출일수 출석일수 근로일수 수업일수 체류일수 일수 이철수 김철수 "
        "갈수 청결수 페트병수 방문자수 대출건수 사람수 건물수 식물수 동물수 선수 개월수 강수일수 월별일수 "
        "소요일수 고용일수 정상출근일수"
    ).split()
    for keep in (set(), set(terms)):
        changed = []
        for term in terms:
            text = term + "가 있습니다."
            if proofread(text, keep=keep) != text:
                changed.append(term)
        label = "용어 지정" if keep else "기본"
        print(f"모호한 표현({label}) 변경 {len(changed)}/{len(terms)}", *changed)


def measure_memory():
    """입력을 만든 뒤 교정 중 파이썬이 추가로 할당한 메모리의 최댓값을 잰다."""
    import tracemalloc

    request = {"messages": [{"role": "user", "content": "안내해 주세요."}]}
    wire = event("한" * 128).encode() * 2048 + (SSE_STOP + SSE_DONE).encode()
    for label, operation, source in (
        ("문자열", proofread, "한" * 262144),
        ("긴 속성", proofread, '<analysis title="' + "한>글" * 87381 + '"> 지금 맡길수있어요. </analysis >'),
        ("정상 SSE 묶음", review_for("chat", request).feed, wire),
        ("종료 구분자 없는 SSE", review_for("chat", request).feed, b"x" * (8 * 1024 * 1024)),
    ):
        tracemalloc.start()
        try:
            result = operation(source)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        assert result == source
        print(f"{label} 입력 길이 {len(source):,}, 최대 추가 할당 {peak:,}바이트")


def _paragraph():
    source = (
        "신청을 마치려면 본인 확인이 必要합니다. 예약 날짜는 다음 주까지 変更할수있읍니다. "
        "추가 비용은 없으며, 세금은 included되요. 확인 메일을 받지 못한 경우 다시 요청할수도있겠네요. "
        "문의할 때는 예약 번호를 알려 주세요.\n"
    ) * 4
    expected = (
        "신청을 마치려면 본인 확인이 필요합니다. 예약 날짜는 다음 주까지 변경할 수 있습니다. "
        "추가 비용은 없으며, 세금은 포함돼요. 확인 메일을 받지 못한 경우 다시 요청할 수도 있겠네요. "
        "문의할 때는 예약 번호를 알려 주세요.\n"
    ) * 4
    return source, expected


def measure():
    source, expected = _paragraph()
    request = {"messages": [{"role": "user", "content": "예약 절차를 알려 주세요."}]}
    chunks = [event(source[i : i + 4]).encode() for i in range(0, len(source), 4)]
    end = (SSE_STOP + SSE_DONE).encode()
    assert source != expected
    plain, stream, calls = [], [], []
    for run in range(220):
        start = perf_counter_ns()
        text = proofread(source)
        elapsed = perf_counter_ns() - start
        assert text == expected
        output, durations = [], []
        start = perf_counter_ns()
        reviewer = review_for("chat", request)
        for chunk in chunks:
            before = perf_counter_ns()
            piece = reviewer.feed(chunk)
            durations.append(perf_counter_ns() - before)
            output.append(piece)
        output.append(reviewer.feed(end, eof=True))
        total = perf_counter_ns() - start
        assert visible(b"".join(output)) == expected
        if run >= 20:
            plain.append(elapsed)
            stream.append(total)
            calls.extend(durations)

    print(f"Python {python_version()}, {len(source)}자, 답변당 본문 이벤트 {len(chunks)}개")
    # 연산과 별도로 본문 이벤트를 보내기 전에 몇 조각을 더 받았는지 센다.
    released = []
    for index, piece in enumerate(output):
        released.extend([index] * piece.count(b'"choices"'))
    assert len(released) == len(chunks) + 1
    waits = Counter(index - original for original, index in enumerate(released[:-1]))
    print("추가로 기다린 조각 수별 이벤트 개수", dict(sorted(waits.items())))
    for name, samples in (("문자열", plain), ("SSE 전체", stream), ("SSE 한 조각", calls)):
        p95 = quantiles(samples, n=100, method="inclusive")[94]
        print(f"{name} {len(samples)}회, 중앙값 {median(samples)/1000:.1f} µs, 95백분위 {p95/1000:.1f} µs")


if __name__ == "__main__":
    measure()
    print("기존 회귀 예문")
    check_examples("주문할 재조정할 연결할 뽑을 빌릴 건널 보낼 세울 나눌 고칠 지킬 가르칠 기다릴 모을 멈출 설명할 이용해볼 저장할 선택할 나갈")
    print("추가 예문")
    check_examples("점검할 고쳐볼 읽어줄 찾아낼 가질 맡길 사용할 데려올 계산할 뛰어갈 쌓을 만날 설치할 지울 진행할 펼칠 접을 남길 고쳐쓸 분류할")
    print("독립 합성 대조군")
    check_contrasts()
    check_ambiguous_terms()
