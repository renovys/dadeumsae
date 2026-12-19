# 다듬새 · Dadeumsae

**다듬새는 로컬 LLM이 쓴 한국어 답변을 화면에 보여 주기 전에 다듬는 파이썬 모듈입니다.** Qwen 시리즈 같은 모델을 로컬에서 쓸 때 한국어 문장에 다른 언어의 단어가 불쑥 섞이거나 조사와 띄어쓰기가 어색하다면, 답변을 다시 생성하지 않고도 다음과 같이 고칠 수 있습니다.

| 모델이 쓴 문장 | 다듬새를 거친 문장 |
| --- | --- |
| 일정은 変更할수있읍니다. | 일정은 변경할 수 있습니다. |
| 세금은 included되요. | 세금은 포함돼요. |
| 그럴거에요. | 그럴 거예요. |
| 그럴수 밖에 없죠. | 그럴 수밖에 없죠. |
| 맡길수 있겠습니다. | 맡길 수 있겠습니다. |
| 움직일수있을거에요. | 움직일 수 있을 거예요. |

단어가 중간에 끊기면 다음 조각을 기다릴 수 있습니다. [측정 조건과 결과](RESULTS.md)에 모델 생성과 조각 대기를 제외한 교정 시간과 큰 입력의 메모리 사용량을 정리했습니다.

다듬새는 파이썬 표준 라이브러리만 사용합니다. 다른 모델이나 외부 API를 호출하지 않고 입력을 디스크에 저장하지 않습니다. 로컬 챗봇이나 모델 서버의 응답 처리 단계에 붙이거나, 일반 문자열을 교정하는 함수로 쓸 수 있습니다.

## 어떤 문장을 고칠 수 있나요?

문장 전체가 일치할 필요는 없습니다. 예를 들어 `예약할수있어요`와 `처리할수있어요`는 앞말이 모두 `할`로 끝나므로 같은 규칙으로 띄어 씁니다. 목록에 없는 앞말도 두 음절 이상이고 ㄹ 받침으로 끝나면 뒤따르는 서술어나 ‘거예요’까지 확인합니다. `맡길수있어요`는 `맡길 수 있어요`로 고치고 `갈수 대책`, `출석일수가 있습니다`, `김철수가 왔다`는 유지합니다.

짧은 앞말이나 뜻이 여러 가지인 표현은 놓칠 수 있습니다. 예를 들어 `살수있어요`와 `꺼낼것입니다`는 그대로 둡니다. 가뭄을 뜻하는 ‘갈수’처럼 문맥에 따라 잘못 띄어 쓸 수 있는 용어는 `keep`에 지정하세요.

외국어 혼입은 사전과 문맥 규칙에 등록한 386개 표기를 조사나 어미와 함께 살핍니다. 위 표는 교정 예시입니다. 어색한 번역투를 통째로 다시 쓰거나 사전에 없는 외국어를 번역하지는 않습니다.

현재 저장소에서 추가 동사 20개에 다섯 가지 표현을 붙인 오류 100개를 모두 고쳤고 정상 표기 100개를 유지했습니다. 구현 전에 따로 정한 합성 표본에서도 오류 240개를 고치고 정상 표기와 보호 대상 300개를 유지했습니다. 실제 모델 답변의 개선율은 확인하지 않았습니다.

## 설치

위 예문을 모두 실행하려면 현재 저장소를 내려받아 루트에서 `python -m pip install .`을 실행하세요. 파이썬 3.8 이상에서는 [dadeumsae.py](dadeumsae.py) 한 파일만 프로젝트에 복사해도 됩니다.

파이썬 3.9 이상에서 기존 배포판 v0.1.2를 설치하려면 다음 명령을 사용하세요. 이 버전에는 새 동사에 대한 규칙이 포함되지 않습니다.

```sh
python -m pip install https://github.com/renovys/dadeumsae/archive/refs/tags/v0.1.2.zip
```

## 문자열 교정

완성된 답변은 `proofread`에 넘기면 됩니다.

```python
from dadeumsae import proofread

assert proofread("일정은 変更할수있읍니다.") == "일정은 변경할 수 있습니다."
assert proofread("승인이 必要합니다.") == "승인이 필요합니다."
assert proofread("일정을 変更할수밖에 없읍니다.") == "일정을 변경할 수밖에 없습니다."
assert proofread("일정을 変更할수있읍니다.") == "일정을 변경할 수 있습니다."
assert proofread("처리할수도있겠네요.") == "처리할 수도 있겠네요."
assert proofread("그럴수 밖에 없죠.") == "그럴 수밖에 없죠."
assert proofread("그럴거에요.") == "그럴 거예요."
assert proofread("세금은 included되요.") == "세금은 포함돼요."
assert proofread("people을 확인하세요.", keep={"people"}) == "people을 확인하세요."
assert proofread("맡길수 있겠습니다.") == "맡길 수 있겠습니다."
assert proofread("갈수가 있습니다.", keep={"갈수"}) == "갈수가 있습니다."
```

외국어는 사전에 등록된 단어 중 뒤에 붙은 조사나 어미로 쓰임을 판단할 수 있는 경우에만 바꿉니다. 원문을 유지해야 하는 외국어 이름과 ‘수’나 ‘거’로 끝나는 한글 명사는 `keep`에 대소문자를 구분해 지정하세요. 한글 명사는 조사 없이 앞말 전체를 적습니다.

## 실시간으로 들어오는 답변

답변마다 `Prose`를 하나씩 만듭니다. 단어가 중간에 끊기면 다음 조각이 올 때까지 일부를 보류합니다. 정상적으로 생성이 끝나면 `flush(check=True)`를 한 번 호출해 남은 글을 받아야 합니다.

```python
from dadeumsae import Prose

editor = Prose()
answer = "".join(editor.feed(chunk) for chunk in ["처리할", "수도있", "겠네요"])
assert answer + editor.flush(check=True) == "처리할 수도 있겠네요"
```

## 모델 서버 연동

Chat Completions에는 `"chat"`, Messages에는 `"messages"`, Responses에는 `"responses"`를 사용합니다. 응답마다 원래 요청을 `review_for`에 넘기세요. 반환값이 `None`이면 원문을 내보냅니다.

아래 예시는 Chat Completions 응답을 처리합니다. 일반 응답에는 압축하지 않은 정상 JSON 본문을 바이트로 넘기고, 교정으로 본문 크기가 달라지면 HTTP의 `Content-Length`를 다시 계산하세요.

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

스트리밍 예시는 이벤트마다 `data:` 줄이 하나인 UTF-8 SSE를 받습니다. 정상 종료일 때만 `eof=True`를 사용합니다. 연결이 끊기면 `interrupted()`로 이미 완성된 이벤트를 내보낸 뒤 오류를 전달합니다. 교정 과정에서 연속한 이벤트 사이에 글자가 옮겨 갈 수 있습니다. 토큰 사용량은 모델이 처음 생성한 응답 기준입니다.

Responses에서는 같은 본문이 여러 이벤트에 다시 실릴 수 있습니다. 앞서 보낸 교정은 원문과 출력 위치가 같고, 명시된 응답 ID와 메시지 ID가 서로 맞는 사본에만 반영합니다. ID를 생략하면 같은 위치의 메시지를 구별하지 못할 수 있습니다. 인용에 문자 범위가 있으면 교정한 본문에 맞춰 옮기고, 단독 `index`는 그대로 둡니다.

거절이나 도구 호출 정보가 뒤늦게 도착하거나 인용 범위가 잘못됐으면 해당 사본을 원문으로 유지합니다. 이미 전송한 글은 회수할 수 없어 그 사본과 앞서 표시한 글이 다를 수 있습니다. 둘이 반드시 같아야 하면 스트리밍 교정을 끄고 완성된 응답을 한 번만 처리하세요.

## 교정을 건너뛰는 경우

`review_for`는 마지막 사용자 발화에 한글이 있거나 한국어를 명시한 요청을 대상으로 합니다. 번역이나 원문 복사, 구조화된 출력, 다른 언어로 답하라는 지시, 여러 답변 후보, 토큰별 확률 요청, 답변을 미리 채운 요청 등은 감지하면 건너뜁니다. 원문에 등장한 외국어 단어는 제한된 범위에서 보호합니다.

추론 필드와 도구 인자는 교정하지 않습니다. 본문에서 `<think>`, `<thinking>`, `<analysis>`, `<reasoning>`, `<code>`, `<pre>`가 중첩되면 가장 바깥 태그가 닫힌 뒤 교정을 재개합니다. `<script>`와 `<style>`에서는 같은 이름의 첫 종료 태그까지 원문을 유지합니다.

속성값은 따옴표로 감싸는 편이 안전합니다. 예를 들어 `<think title="a > b">맡길수있어요.</think >맡길수있어요.`에서는 뒤쪽 문장만 ‘맡길 수 있어요.’로 바뀝니다. 닫히지 않은 태그나 인용문 때문에 뒤의 본문까지 그대로 남을 수 있습니다. 코드 블록, 식별자, URL도 문맥을 보고 보호하므로 예외가 있습니다. 정확한 원문이나 글자 위치가 필요한 작업은 애플리케이션에서 교정을 꺼 두세요.

## 지원 범위와 검증

다듬새는 PreonStar Korean Filter에서 한국어 교정 기능을 분리해 시작했습니다. 특정 추론 서버에 의존하지 않습니다. 반복 감지와 생성 중단은 다듬새의 기능에 포함되지 않습니다. 공개 인터페이스는 `proofread`, `Prose`, `ProseReview`, `review_for`입니다.

저장소 루트에서 `make test` 또는 `python3 -B -m unittest test_dadeumsae`로 [검증 항목과 한계](RESULTS.md)를 확인할 수 있습니다. 테스트에 모델이나 네트워크 연결은 필요하지 않습니다. [MIT 라이선스](LICENSE)를 따릅니다.
