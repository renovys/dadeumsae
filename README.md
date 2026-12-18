# 다듬새 · Dadeumsae

**다듬새는 로컬 LLM이 쓴 한국어 답변을 화면에 보여 주기 전에 다듬는 파이썬 모듈입니다.** Qwen 시리즈 같은 모델을 로컬에서 쓸 때 한국어 문장에 다른 언어의 단어가 불쑥 섞이거나 조사와 띄어쓰기가 어색하다면, 답변을 다시 생성하지 않고도 다음과 같이 고칠 수 있습니다.

| 모델이 쓴 문장 | 다듬새를 거친 문장 |
| --- | --- |
| 일정은 変更할수있읍니다. | 일정은 변경할 수 있습니다. |
| 세금은 included되요. | 세금은 포함돼요. |
| 그럴거에요. | 그럴 거예요. |
| 그럴수 밖에 없죠. | 그럴 수밖에 없죠. |

**맥북 M5에서 508자 답변을 한 번에 교정하는 데 중앙값 0.169ms가 걸렸습니다.** 네 글자씩 스트리밍할 때는 한 조각의 처리 시간이 중앙값 0.0047ms로, 연산 자체의 지연은 체감하기 어려운 수준입니다. 단어가 중간에 끊기면 다음 조각을 기다릴 수 있습니다. [측정 조건과 결과](RESULTS.md)에 모델 생성과 조각 대기를 제외한 수치를 정리했습니다.

다듬새는 파이썬 표준 라이브러리만 사용합니다. 다른 모델이나 외부 API를 호출하지 않고 입력을 디스크에 저장하지 않습니다. 로컬 챗봇이나 모델 서버의 응답 처리 단계에 붙이거나, 일반 문자열을 교정하는 함수로 쓸 수 있습니다.

## 어떤 문장을 고칠 수 있나요?

문장 전체가 일치할 필요는 없습니다. 예를 들어 `예약할수있어요`와 `처리할수있어요`는 앞말이 모두 `할`로 끝나므로 같은 규칙으로 띄어 씁니다. `갈수 대책`처럼 ‘갈수’가 명사로 쓰이는 경우에는 원문을 유지합니다. `맡길수있어요`처럼 앞말을 인식하지 못하면 오류를 놓칠 수 있습니다.

외국어 혼입은 사전과 문맥 규칙에 등록한 386개 표기를 조사나 어미와 함께 살핍니다. 위 표는 교정 예시입니다. 어색한 번역투를 통째로 다시 쓰거나 사전에 없는 외국어를 번역하지는 않습니다.

새 동사 20개에 다섯 가지 표현을 붙인 예문에서 오류 100개 중 55개를 고쳤고 정상 표기 100개를 모두 유지했습니다. 별도로 보관한 Qwen 답변 99개는 모두 원문과 같았습니다. 이 표본에서는 Qwen 답변의 교정 효과를 확인하지 못했습니다.

## 설치

파이썬 3.9 이상에서 다음 명령으로 v0.1.2을 설치할 수 있습니다.

```sh
python -m pip install https://github.com/renovys/dadeumsae/archive/refs/tags/v0.1.2.zip
```

저장소를 내려받았다면 루트에서 `python -m pip install .`을 실행하세요. 파이썬 3.8 이상에서는 [dadeumsae.py](dadeumsae.py) 한 파일만 프로젝트에 복사해도 됩니다.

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
```

사전에 등록된 단어 중 뒤에 붙은 조사나 어미로 쓰임을 판단할 수 있는 경우에만 바꿉니다. 원문을 유지해야 하는 제품명이나 전문 용어는 `keep`에 대소문자를 구분해 지정하세요.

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

## 교정을 건너뛰는 경우

`review_for`는 마지막 사용자 발화에 한글이 있거나 한국어를 명시한 요청을 대상으로 합니다. 번역이나 원문 복사, 구조화된 출력, 다른 언어로 답하라는 지시, 여러 답변 후보, 토큰별 확률 요청, 답변을 미리 채운 요청 등은 감지하면 건너뜁니다. 원문에 등장한 외국어 단어는 제한된 범위에서 보호합니다.

추론 내용과 도구 인자는 교정하지 않습니다. 코드, 인용문, 식별자, URL은 문맥을 보고 구별하므로 예외가 있습니다. 원문이나 글자 위치를 정확히 보존해야 하는 작업은 애플리케이션에서 교정을 꺼 두세요.

## 지원 범위와 검증

다듬새는 PreonStar Korean Filter에서 한국어 교정 기능을 분리해 시작했습니다. 특정 추론 서버에 의존하지 않습니다. 반복 감지와 생성 중단은 다듬새의 기능에 포함되지 않습니다. 공개 인터페이스는 `proofread`, `Prose`, `ProseReview`, `review_for`입니다.

저장소 루트에서 `make test` 또는 `python3 -B -m unittest test_dadeumsae`로 [검증 항목과 한계](RESULTS.md)를 확인할 수 있습니다. 테스트에 모델이나 네트워크 연결은 필요하지 않습니다. [MIT 라이선스](LICENSE)를 따릅니다.
