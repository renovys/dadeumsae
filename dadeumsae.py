"""Review Korean prose in memory, with no network calls or draft files."""

from __future__ import annotations

import hashlib
import json
import re
from decimal import Decimal, InvalidOperation, localcontext
from itertools import chain
from math import isfinite
from sys import float_info


# Only map known words with matching Korean particles or endings.
# Keep standalone text, identifiers and case-sensitive names intact.
_NOUN = {
    "时间": "시간",
    "時間": "시간",
    "日期": "날짜",
    "期间": "기간",
    "期間": "기간",
    "位置": "위치",
    "地点": "지점",
    "地點": "지점",
    "場所": "장소",
    "場所名": "장소명",
    "情况": "상황",
    "情況": "상황",
    "状況": "상황",
    "条件": "조건",
    "條件": "조건",
    "原因": "원인",
    "结果": "결과",
    "結果": "결과",
    "理由": "이유",
    "问题": "문제",
    "問題": "문제",
    "方法": "방법",
    "方式": "방식",
    "过程": "과정",
    "過程": "과정",
    "内容": "내용",
    "內容": "내용",
    "部分": "부분",
    "名称": "명칭",
    "名稱": "명칭",
    "信息": "정보",
    "情報": "정보",
    "资料": "자료",
    "資料": "자료",
    "数据": "데이터",
    "意味": "의미",
    "目的": "목적",
    "关系": "관계",
    "關係": "관계",
    "区别": "차이",
    "费用": "비용",
    "費用": "비용",
    "价格": "가격",
    "價格": "가격",
    "金额": "금액",
    "数量": "수량",
    "數量": "수량",
    "标准": "기준",
    "基準": "기준",
    "制度": "제도",
    "体系": "체계",
    "行為": "행위",
    "行为": "행위",
    "用户": "사용자",
    "使用者": "사용자",
    "乘客": "승객",
    "人数": "인원",
    "人數": "인원",
    "人员": "인원",
    "文末": "문장 끝",
    "末尾": "끝부분",
    "低温": "저온",
    "低溫": "저온",
    "温度": "온도",
    "指令": "지시",
    "命令": "명령",
    "方向": "방향",
    "程度": "정도",
    "状态": "상태",
    "狀態": "상태",
    "效果": "효과",
    "异常": "이상",
    "信息量": "정보량",
    "范围": "범위",
    "範圍": "범위",
    "对象": "대상",
    "對象": "대상",
    "顺序": "순서",
    "順序": "순서",
    "可能性": "가능성",
    "建议": "제안",
    "優先順位": "우선순위",
    "無料": "무료",
    "免费": "무료",
    "person": "사람",
    "people": "사람들",
    "situation": "상황",
    "situations": "상황들",
    "visitors": "방문자들",
    "passengers": "승객들",
    "participants": "참여자들",
    "employees": "직원들",
    "customers": "고객들",
    "users": "사용자들",
    "residents": "주민들",
    "requirements": "요건",
    "conditions": "조건",
    "reasons": "이유",
    "results": "결과",
    "advantages": "장점",
    "disadvantages": "단점",
    "differences": "차이",
    "expenses": "비용",
    "evidence": "근거",
    "importance": "중요성",
    "possibility": "가능성",
    "пользователь": "사용자",
    "satisfaction": "만족도",
    "instructions": "지시 사항",
    "visitor": "방문자",
    "participant": "참여자",
    "survey": "설문 조사",
    "instruction": "지시",
    "税金": "세금",
    "稅金": "세금",
    "機会": "기회",
    "机会": "기회",
    "変化": "변화",
    "变化": "변화",
    "變化": "변화",
    "天気": "날씨",
    "天氣": "날씨",
    "天气": "날씨",
    "数値": "수치",
    "數值": "수치",
    "説明文": "설명문",
    "人間": "인간",
    "時間帯": "시간대",
    "記録": "기록",
    "記錄": "기록",
    "機能": "기능",
    "功能": "기능",
    "數字": "숫자",
    "数字": "숫자",
    "品質": "품질",
    "價值": "가치",
    "価値": "가치",
    "人口": "인구",
    "名簿": "명부",
    "數據": "데이터",
    "灯光": "불빛",
    "所属机构": "소속 기관",
    "所在单位": "소속 기관",
    "保護者": "보호자",
    "空缺": "빈자리",
    "消息": "메시지",
    "以往": "이전",
    "说法": "설명",
    "新要求": "새 요구 사항",
    "料金": "요금",
    "費目": "비용 항목",
    "費用項目": "비용 항목",
    "割引": "할인",
    "割引率": "할인율",
    "手数料": "수수료",
    "手续费": "수수료",
    "面试": "면접",
    "面接": "면접",
    "申請書": "신청서",
    "締切": "마감",
    "期限": "기한",
    "日程": "일정",
    "利用者": "이용자",
    "対象者": "대상자",
    "商品名": "상품명",
    "住所": "주소",
    "連絡先": "연락처",
    "手続き": "절차",
    "申し込み": "신청",
    "割り当て": "할당",
    "お知らせ": "안내",
    "注意事項": "주의 사항",
    "影響": "영향",
    "開放時間": "개방 시간",
    "名义": "명의",
    "形式": "형식",
    "種類": "종류",
    "資料名": "자료명",
    "条件文": "조건문",
    "incentive": "유인책",
    "incentives": "유인책",
    "restrictions": "제한 사항",
    "discounts": "할인",
    "eligibility": "자격 요건",
    "comparison": "비교",
    "evaluation": "평가",
    "quantity": "수량",
}
# Require matching verb endings and preserve the surrounding negation.
_DO = {
    "必要": "필요",
    "需要": "필요",
    "可能": "가능",
    "不可能": "불가능",
    "重要": "중요",
    "重要的": "중요",
    "安全": "안전",
    "危險": "위험",
    "危険": "위험",
    "相同": "동일",
    "类似": "유사",
    "无关": "무관",
    "無關": "무관",
    "明确": "명확",
    "明確": "명확",
    "有限": "유한",
    "有利": "유리",
    "有效": "유효",
    "無效": "무효",
    "相当": "상당",
    "相當": "상당",
    "简单": "간단",
    "簡單": "간단",
    "注意": "주의",
    "necessary": "필요",
    "possible": "가능",
    "impossible": "불가능",
    "important": "중요",
    "similar": "유사",
    "different": "상이",
    "strong": "강",
    "weak": "약",
    "appropriate": "적절",
    "available": "이용 가능",
    "unrelated": "무관",
    "sufficient": "충분",
    "needed": "필요",
    "generalize": "일반화",
    "claim": "주장",
    "purchase": "구매",
    "measuring": "측정",
    "depend": "의존",
    "express": "표현",
    "applicable": "해당",
    "emphasize": "강조",
    "分开": "분리",
    "採信": "채택",
    "采信": "채택",
    "互換": "호환",
    "無効": "무효",
    "无效": "무효",
    "不必要": "불필요",
}
_PASSIVE = {
    "included": "포함",
    "excluded": "제외",
    "confirmed": "확정",
    "approved": "승인",
    "rejected": "거절",
    "canceled": "취소",
    "cancelled": "취소",
    "postponed": "연기",
    "delayed": "지연",
    "changed": "변경",
    "updated": "갱신",
    "added": "추가",
    "removed": "제거",
    "deleted": "삭제",
    "completed": "완료",
    "applied": "적용",
    "limited": "제한",
    "separated": "분리",
    "connected": "연결",
    "provided": "제공",
    "mentioned": "언급",
    "reported": "보고",
    "measured": "측정",
    "selected": "선정",
    "stored": "저장",
    "saved": "저장",
    "embedded": "포함",
    "verified": "검증",
    "recorded": "기록",
    "registered": "등록",
    "replaced": "교체",
    "processed": "처리",
    "determined": "결정",
    "Determined": "결정",
    "contained": "포함",
    "configured": "설정",
    "attached": "첨부",
    "generated": "생성",
    "published": "공개",
    "calculated": "계산",
    "proven": "입증",
    "classified": "분류",
    "reserved": "예약",
    "assigned": "배정",
    "distributed": "배포",
    "announced": "발표",
}
_COMMON = {
    "確認": "확인",
    "确认": "확인",
    "決定": "결정",
    "决定": "결정",
    "确定": "확정",
    "確定": "확정",
    "取消": "취소",
    "变更": "변경",
    "変更": "변경",
    "變更": "변경",
    "提供": "제공",
    "包含": "포함",
    "适用": "적용",
    "適用": "적용",
    "追加": "추가",
    "使用": "사용",
    "保管": "보관",
    "保存": "저장",
    "处理": "처리",
    "處理": "처리",
    "發生": "발생",
    "发生": "발생",
    "発生": "발생",
    "增加": "증가",
    "减少": "감소",
    "減少": "감소",
    "进行": "진행",
    "進行": "진행",
    "完成": "완료",
    "比较": "비교",
    "比較": "비교",
    "说明": "설명",
    "説明": "설명",
    "說明": "설명",
    "分析": "분석",
    "利用": "이용",
    "管理": "관리",
    "检查": "검사",
    "禁止": "금지",
    "允许": "허용",
    "要求": "요구",
    "限制": "제한",
    "影响": "영향",
    "區分": "구분",
    "区分": "구분",
    "缺失": "누락",
    "发送": "발송",
    "解決": "해결",
    "検査": "검사",
    "解决": "해결",
    "数据传输": "데이터 전송",
    "共同参与": "공동 참여",
    "占用": "점유",
    "保護": "보호",
    "増加": "증가",
    "練習": "연습",
    "修正": "수정",
    "改善": "개선",
    "保留": "보류",
    "公開": "공개",
    "登錄": "등록",
    "登録": "등록",
    "承認": "승인",
    "延期": "연기",
    "発表": "발표",
    "發表": "발표",
    "申請": "신청",
    "予約": "예약",
    "预约": "예약",
    "受理": "접수",
    "受付": "접수",
    "連絡": "연락",
    "移動": "이동",
    "移动": "이동",
    "返金": "환불",
    "退款": "환불",
    "更新": "갱신",
    "分離": "분리",
    "作成": "작성",
    "選択": "선택",
    "選擇": "선택",
    "选择": "선택",
    "調整": "조정",
}
_FOREIGN = re.compile(r"([A-Za-z]+|[㐀-䶿一-鿿豈-﫿ぁ-ヿ]+|[А-яЁё]+)([가-힣]+(?: 밖에는?)?(?: 없[가-힣]*)?)")
_ENDING = r"(?:는|던|니|니까|니깐|여|여서|면서|며|면|고|고자|기|려면|려고|기에|도록|므로|거나|지만|는데|지|다|려|겠|시는|셔야|세요|시기|신|실|셨|셨습니다|시고|자|되|게|였습니다|였다|였다면|더라도|기만|는지|기보다|셔도)?"
_DO_END = re.compile(
    r"(?:하"
    + _ENDING
    + r"|한|할|함|합니다|합니까|해|해야|해도|해요|해서|했다|했으며|했습니다|했던|했다고|했을|했다면|해집니다|해졌습니다)"
)
_PASSIVE_END = re.compile(
    r"(?:되"
    + _ENDING
    + r"|되어|되어서|되어야|되어도|되었던|된|될|됨|됩니다|됩니까|돼|돼도|돼요|돼서|돼야|됐다|됐어요|됐는데|됐지만|됐으며|됐습니다|됐다고|됐을|됐다면|되었[가-힣]{1,5})"
)
_JOSA = {"은": "는", "이": "가", "을": "를", "과": "와", "으로": "로"}
_PAIRS = {p: (k, v) for k, v in _JOSA.items() for p in (k, v)}
_PARTICLE = re.compile(r"(은|는|이|가|을|를|과|와|으로|로)(도|만|부터|서|써|는|의|까지|라도|서도)?")
_FIXED = re.compile(
    r"(?:에(?:서|게|게서)?|의|부터|까지|만|도|보다|처럼|마다|조차|밖에|인지|인데|이며|이고|이므로|이라서|입니다|이었다|이다|일|인)(?:는|도|만|가|를|서|의|까지)?"
)
# Source terms take priority over the dictionary.
_SPECIAL = {"矛盾", "ventilated", "specific", "practical", "concrete", "发放", "名", "如下", "保管"}
# Allow only narrow connective patterns next to Korean words.
_LINK = {
    "互相": "서로",
    "各自": "각자",
    "时间和": "시간과",
    "時間和": "시간과",
    "新增": "추가",
    "当日": "당일",
    "當日": "당일",
    "當天": "당일",
    "何时": "언제",
    "以後": "이후",
}
_TERMS = _NOUN.keys() | _DO.keys() | _PASSIVE.keys() | _COMMON.keys() | _SPECIAL | _LINK.keys()
_WORD_START = frozenset(k[0] for k in _TERMS)
_PREFIXES = {k[:n] for k in _TERMS for n in range(1, len(k) + 1)}
_SPELL = {
    "됬": "됐",
    "됀": "된",
    "됄": "될",
    "됍": "됩",
    "됏": "됐",
    "왠만": "웬만",
    "웬지": "왠지",
    "되요": "돼요",
    "되서": "돼서",
    "되었읍": "되었습",
    "있읍": "있습",
    "없읍": "없습",
    "아니예요": "아니에요",
    "뵙겠읍": "뵙겠습",
}
_SPELL_START = frozenset(w[0] for w in _SPELL)
_SPELL_PREFIX = {w[:n] for w in _SPELL for n in range(1, len(w))}
_SPELL_WORDS = tuple(_SPELL)
_POLITE = ("습니다", "입니다", "합니다", "됩니다", "했습니다", "있습니다", "없습니다")
_UNAMBIGUOUS = re.compile(
    r"(?:니다|니까|어요|을|으면|지만|는|는데|다|고|던|음|어|었|은|을까요|을까|을지|습니다|었어요|네요|더라도|하[가-힣]*|합[가-힣]*|해[가-힣]*|한[가-힣]*|할[가-힣]*|도|요|서|만|했[가-힣]*)?"
)
_SU_END = (
    r"(?:었)?(?:[습읍]니[다까]|습니다만|어(?:요|서|도|야만?)?|는(?:데요?|지[는를요]?|가요?)?|"
    r"다(?:면|고요?|는)?|고|게|거나|음|기(?:에|도)?|지(?:요|만)?|도록|으(?:니(?:까)?|나|면|며|므로)|"
    r"을(?:까요?|지(?:라도|도|는|를)?|거[에예]요)?|나요?|네요|겠(?:어요|네요|나요|죠|군요|습니[다까])|"
    r"죠|잖아요|던|던데요?|더라도|으세요|으신(?:가요|지)|으십니[다까]|으실(?:까요|지))"
)
_SU_PARTS = ("수", "수도", "수는", "수가")
_POSSIBLE = re.compile(r"수(도|는|가)? ?([있없]" + _SU_END + r")")
# '수밖에'는 부정 서술어가 붙은 짧은 형태만 교정한다. 긍정 '있다'는 예외다.
_SU_ONLY = re.compile(r"수 ?(밖에는?) ?(없" + _SU_END + r")")
_GEO = re.compile(r"거(?:에요|예요)")
_MODIFIERS = (
    "할", "될", "볼", "쓸", "갈", "올", "줄", "둘", "받을", "먹을",
    "읽을", "얻을", "있을", "없을", "만들", "바꿀", "찾을", "알", "보낼", "고를",
    "지킬", "말할", "들을", "앉을", "그럴", "이럴", "놓을", "마실", "풀", "지낼",
    "나올", "다닐", "고칠", "나눌", "걸을", "옮길", "도울", "넣을", "배울",
    "뽑을", "빌릴", "건널", "세울", "가르칠", "기다릴", "모을", "멈출",
)
# 앞말이 관형형과 같은 받침이어도 인명, 지명, 명사와 겹치면 보류한다.
_AMBIGUOUS = (
    "철", "필", "별", "홀", "반신불", "유실", "표기실", "업무실", "분할", "역할", "관할",
    "서울", "독일", "내일", "오늘", "영업일", "근무일", "휴일",
)
_KOREAN_WORD = re.compile(r"(?<!\w)[가-힣]+\Z")


def _modifier(left, ch, keep):
    stem = left.rstrip(" ")
    if not stem or not "가" <= stem[-1] <= "힣" or (ord(stem[-1]) - ord("가")) % 28 != 8:
        return False
    # 앞에 숫자나 다른 언어가 붙은 식별자는 건드리지 않는다.
    hit = _KOREAN_WORD.search(stem)
    if not hit or stem.endswith(_AMBIGUOUS):
        return False
    # '갈수' 같은 전문 용어를 명시하면 뒤에 조사나 서술어가 와도 나누지 않는다.
    if keep and not left.endswith(" ") and hit[0] + ch in keep:
        return False
    if ch == "거" and stem.endswith("열"):
        return False
    # 받침 뒤의 높임형은 '으실'이다. '입력실수'의 '실'을 높임으로 읽지 않는다.
    if stem.endswith("실") and len(hit[0]) >= 2 and (ord(stem[-2]) - ord("가")) % 28:
        return False
    if stem.endswith(_MODIFIERS):
        return True
    # 새 앞말은 두 음절 이상, '거'는 소유를 뜻할 수 있어 붙인 경우만 본다.
    return len(hit[0]) >= 2 and (ch != "거" or not left.endswith(" "))


_VENT = re.compile(
    r"(?:통풍이|환기가|배수가|방음이|단열이|방수가|밀폐가|보온이|순환이|흡수가) (?:아주 |매우 |더 )?잘 ?$"
)
_CONNECT = {"하": "되", "한": "된", "할": "될", "했": "됐", "합": "됩", "해": "돼", "함": "됨"}
_END = frozenset(" \t\r\n.,!?。！？…，、:;*~")
_OPEN = {
    '"': '"',
    "'": "'",
    "“": "”",
    "‘": "’",
    "「": "」",
    "『": "』",
    "《": "》",
    "〈": "〉",
    "(": ")",
    "（": "）",
    "[": "]",
    "{": "}",
    "【": "】",
    "$": "$",
}
_LOG_LINE = re.compile(
    r"(?:^|\n) {0,3}(?:\[?(?:\d{4}[-/]\d\d[-/]\d\d[T ])?\d\d:\d\d:\d\d(?:[.,]\d+)?(?:Z|[+-]\d\d:?\d\d)?\]? +)?"
    r"\[?(?:TRACE|DEBUG|INFO|NOTICE|WARN(?:ING)?|ERROR|FATAL|CRITICAL)\]?:?$"
)
_PAIRED = frozenset("“‘「『《〈")
_PAIRED_END = frozenset(_OPEN[ch] for ch in _PAIRED)
_QUOTE_END = _PAIRED_END | frozenset("'\"$")
_SYMBOL_WRAPPERS = frozenset("([（{【$")
_BRACKET_END = frozenset(_OPEN.values()) - _QUOTE_END
_RAW_TAGS = {"script", "style"}
_LITERAL_TAGS = {"code", "pre", "think", "thinking", "analysis", "reasoning"} | _RAW_TAGS
_TAG_NAMES = {p + name for name in _LITERAL_TAGS for p in ("<", "</")}
_TAG_PREFIXES = {s[:n] for s in _TAG_NAMES | {"<!--"} for n in range(1, len(s) + 1)}
_URI_SCHEME = re.compile(r"\b(?:mailto|tel|urn|data|file)\Z", re.I)
_WEB_ORIGIN = re.compile(r"https?://[a-z0-9]+(?:[.-][a-z0-9]+)*(?::[0-9]{1,5})?", re.ASCII | re.I)
_URL_PUNCT = ".,!?。！？…，、:;"
_URL_QUOTE_END = "요죠다까가.!?。！？…"
_URL_QUOTE_SUFFIX = frozenset(("라고", "이라고", "라며", "이라며", "라는", "이라는", "은", "는", "을", "를"))
_URL_QUOTE_PREFIX = {s[:i] for s in _URL_QUOTE_SUFFIX for i in range(1, len(s) + 1)}
_PREVIOUS_ENGLISH = re.compile(r"[a-zA-Z]{2,} +$")


def _particle(base, suffix):
    """Choose a particle for a converted noun, including the ㄹ exception for 로."""
    if suffix in ("이에요", "이예요", "예요", "에요"):
        return "이에요" if (ord(base[-1]) - ord("가")) % 28 else "예요"
    if _FIXED.fullmatch(suffix):
        return suffix
    pair = _PARTICLE.fullmatch(suffix)
    if pair:
        ending, rest = pair.groups("")
        final = (ord(base[-1]) - ord("가")) % 28
        use_final = bool(final) and not (final == 8 and ending in ("으로", "로"))
        return _PAIRS[ending][0 if use_final else 1] + rest
    return None


def _mixed(left, word, keep):
    if word in _LINK and word not in keep and left and "가" <= left[-1] <= "힣":
        return " " + _LINK[word]
    hit = _FOREIGN.fullmatch(word)
    if not hit:
        return word
    term, suffix = hit.groups()
    if term in keep or (left and left[-1].isalnum() and not "가" <= left[-1] <= "힣"):
        return word
    # Leave unknown endings, names and other languages alone.
    base = None
    if term.isascii() and _PREVIOUS_ENGLISH.search(left):
        return word
    if term == "ventilated" and suffix == "한":
        return "통풍이 잘되는"
    if term in ("specific", "concrete", "practical") and suffix == "한":
        return "실용적인" if term == "practical" else "구체적인"
    if term == "名" and left.endswith(("기관", "업체", "상품", "제품", "회사", "도시", "학교")):
        particle = _particle("명", suffix)
        if particle:
            return "명" + particle
    if term == "如下" and suffix == "입니다" and re.search(r"(?:은|는|면|과) ?$", left):
        return "다음과 같습니다" if left.endswith(" ") else " 다음과 같습니다"
    # 한 어절에 혼입과 표기 오류가 함께 있어도 두 부분을 각각 확인한다.
    # 어미가 맞지 않으면 아래에서 어절 전체를 원문으로 돌려보낸다.
    extra = ""
    if suffix.startswith(("할수", "될수", "할거", "될거")):
        rest = _native(suffix[0], suffix[1:])
        if rest.startswith(" "):
            suffix, extra = suffix[0], rest
    elif suffix.startswith(("됬", "됀", "됄", "됍", "되요", "되서")):
        suffix = _native("", suffix)
    if (
        term == "发放"
        and re.search(r"(?:표|증|서|권)(?:을|를|이|가) ?$", left)
        and (_DO_END.fullmatch(suffix) or _PASSIVE_END.fullmatch(suffix))
    ):
        base = "발급"
    elif term == "矛盾" and _DO_END.fullmatch(suffix) and suffix[0] in _CONNECT:
        base = "모순"
        suffix = _CONNECT[suffix[0]] + suffix[1:]
    elif _PASSIVE_END.fullmatch(suffix):
        base = _PASSIVE.get(term) or _COMMON.get(term)
    elif _DO_END.fullmatch(suffix):
        base = _DO.get(term) or _COMMON.get(term)
    if not base:
        if extra:
            return word
        base = _NOUN.get(term) or _COMMON.get(term)
        if not base:
            return word
        suffix = _particle(base, suffix)
        if not suffix:
            return word
    suffix += extra
    if left.rstrip().endswith(base):
        return word
    if term == "有限" and left.endswith(" 유"):
        return "한" + suffix
    if left[-1:] in ("불", "미", "비", "무", "재") and (len(left) == 1 or not left[-2].isalnum()):
        return base + suffix
    gap = " " if left and ("가" <= left[-1] <= "힣" or left[-1] in "\"'”’）)]』」") else ""
    return gap + base + suffix


def _spelled(word):
    for wrong, right in _SPELL.items():
        if word.startswith(wrong) and _UNAMBIGUOUS.fullmatch(word[len(wrong) :]):
            return right + word[len(wrong) :]
    return word


def _native(left, word):
    """Apply local spelling and agreement rules. Leave facts and negation alone."""
    if word[0] in _CONNECT and left.endswith(("잘", "잘 ")) and _VENT.search(left):
        if re.fullmatch(r"(?:하(?:는|고|도록|지|면|니까|여|며)|한|할|합니다|해요|함|했다|했습니다)", word):
            return _CONNECT[word[0]] + word[1:]
    if word[0] == "수":
        gap = "" if left.endswith(" ") else " "
        m = _POSSIBLE.fullmatch(word) or _SU_ONLY.fullmatch(word)
        if m:
            # '출석일수가 있다'처럼 조사가 붙은 일수와 관형형을 구분하기 어렵다.
            if (
                left.endswith("일") and len(left) >= 3 and "가" <= left[-3] <= "힣"
                and m[1] and (m[1] in ("가", "는") or word.startswith("수" + m[1] + " "))
            ):
                return word
            predicate = m[2].replace("읍", "습")
            if predicate.endswith(("을거에요", "을거예요")):
                predicate = predicate[:-3] + " 거예요"
            return gap + "수" + (m[1] or "") + " " + predicate
        # 서술어를 확인하지 못한 경우에는 기존의 좁은 규칙만 적용한다.
        if left.endswith(_MODIFIERS) and not left.endswith("갈"):
            if word in _SU_PARTS or word.startswith("수 밖에"):
                return gap + word
    if word[0] == "거" and _GEO.fullmatch(word):
        return ("" if left.endswith(" ") else " ") + "거예요"
    if (word == "다" and left.endswith(_POLITE)) or (word in _POLITE and left.endswith(word)):
        return ""
    return _spelled(word)


_LEFT_CONTEXT = 48
_LEFT_TAIL = slice(-_LEFT_CONTEXT, None)
_LIST_PREFIX = re.compile(r" {0,3}(?:(?:[-+*]|[0-9]{1,9}[.)]) {1,4})+")
_PRICE_START = re.compile(r"(?:^|\s)(?:US)?\$\Z")
_PRICE = re.compile(
    r"\$(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]{1,2})?"
    r"(?:입니다|예요|이에요|에|에서|부터|까지|씩|짜리|로|으로)[.,!?。！？]?\Z"
)
_MATH_SIGNS = frozenset("+-*/^_=<>\\×÷−±≤≥≠")


class _DollarSpan:
    """첫 $부터 바로 보내고, 다음 글자로 수식의 폭과 가격 후보를 정한다."""

    __slots__ = ("mode", "escaped")

    def __init__(self):
        self.mode = "start"
        self.escaped = False

    def protected(self, ch, left, *, quoted=False):
        if self.mode == "done":
            return False
        if self.mode == "start":
            if ch == "$":
                self.mode = "display"
                return True
            self.mode = "inline"
            if "0" <= ch <= "9":
                if quoted:
                    self.mode = "quoted_number"
                elif _PRICE_START.search(left):
                    self.mode = "amount"
            elif quoted and not ((ch.isascii() and ch.isalpha()) or ch in "\\({["):
                # 인용 안의 단독 기호와 $”$ 같은 표기는 인용 처리기에 맡긴다.
                return False
        if ch == "\n" and self.mode not in ("display", "closing"):
            return False
        if self.mode == "quoted_number":
            # $20/월, $20 + 세금처럼 가격에도 쓰이는 기호는 등호나 명령까지 더 본다.
            if (ch.isascii() and ch.isalnum()) or ch in "., \t+-*/×÷−±":
                return True
            if ch not in _MATH_SIGNS:
                return False
            self.mode = "inline"
        if self.mode == "amount" and ch.isspace():
            # 첫 공백에서만 기존 48자 문맥을 본다. 숫자만으로 가격을 단정하지 않는다.
            self.mode = "inline"
            if _PRICE.search(left):
                if left.endswith((".", "!", "?", "。", "！", "？")):
                    return False
                self.mode = "price"
        if self.mode == "price":
            if ch.isspace():
                return True
            if ch not in _MATH_SIGNS:
                return False
            self.mode = "inline"
        if ch == "$" and not self.escaped:
            self.mode = "closing" if self.mode == "display" else "done"
        elif self.mode == "closing":
            # $$ 안의 단일 $나 줄을 사이에 둔 두 $는 닫는 기호가 아니다.
            self.mode = "display"
        elif ch == "\\" and self.mode == "amount":
            self.mode = "inline"
        self.escaped = ch == "\\" and not self.escaped
        return True


class _CodeSpans:
    """코드 구분자와 첫 줄 속성의 상태만 기억하고 본문은 모으지 않는다."""

    __slots__ = (
        "fence", "width", "mark", "run", "escaped", "indent", "list_width",
        "block", "first_line", "closing", "attr",
    )

    def __init__(self):
        self.fence = self.mark = self.attr = ""
        self.width = self.run = self.indent = self.list_width = 0
        self.escaped = self.block = self.first_line = self.closing = False

    def _info_value(self, ch):
        # 목록 첫 줄에서 속성값에 속한 물결표는 구분자로 세지 않는다.
        if self.attr in ("'", '"'):
            if ch == self.attr and not self.escaped:
                self.attr = ""
            self.escaped = ch == "\\" and not self.escaped
            return True
        if self.attr == "~":
            if ch not in " \t}":
                return True
            self.attr = ""
        elif ch == "=":
            self.attr = "="
        elif self.attr == "=" and ch not in " \t":
            # x=1~~~처럼 값 뒤에서 끝나는 인라인과 구분한다.
            self.attr = ch if ch in "'\"~" else ""
        return self.attr == "~"

    def protected(self, ch, left):
        if self.run and ch != self.mark:
            if not self.fence:
                self.block = self.run >= 3 and (self.indent <= 3 or self.list_width > 0)
                if self.mark == "`" or self.block:
                    self.fence, self.width = self.mark, self.run
                    self.first_line = self.mark == "`" or self.list_width > 0
            elif self.mark == self.fence:
                if self.block and 0 <= self.indent <= 3 and self.run >= self.width:
                    self.closing = True
                elif (not self.block or self.first_line) and self.run == self.width:
                    if self.mark == "~":
                        self.closing = True
                    else:
                        self.fence = ""
            self.run = 0
            self.indent = 4
        if self.closing and ch not in " \t\r":
            # 목록 첫 줄의 물결표는 같은 줄에 본문이 이어질 때만 닫고, 이후 줄은 줄바꿈에서만 닫는다.
            if (ch == "\n") != self.first_line:
                self.fence = ""
            self.closing = False
        if self.first_line and self.fence == "~" and ch != "\n" and self._info_value(ch):
            return True
        if self.escaped:
            self.escaped = False
            if ch == "$":
                return True
        elif ch in "`~":
            if not self.run and not self.fence:
                self.list_width = 0
                if left.endswith(" "):
                    # 줄 시작이 앞 문맥 밖이면 문장 끝의 표식을 목록으로 해석하지 않는다.
                    prefix = left.rpartition("\n")[2]
                    if len(prefix) < _LEFT_CONTEXT and _LIST_PREFIX.fullmatch(prefix):
                        self.list_width = len(prefix)
            self.mark = ch
            self.run += 1
            return True
        elif ch == "\\" and not self.fence:
            self.escaped = True
        if ch == "\n":
            # 목록 표식까지 공백으로 채운 위치가 0이다. 그보다 앞선 구분자는 닫지 않는다.
            self.indent = -self.list_width if self.fence else 0
            self.first_line = False
            self.attr = ""
        elif self.indent < 4:
            self.indent = self.indent + 1 if ch == " " else 4
        return bool(self.fence)


class _PairedQuotes:
    """여닫는 기호가 다른 인용만 중첩한다. 본문은 모으지 않는다."""

    def __init__(self, stack, ch, left=""):
        # 괄호의 첫 글자가 단독 부호라면 다음 닫는 괄호는 바깥쪽에서 처리한다.
        self.wrapper = _OPEN[left[-1]] if stack and left[-1:] in _SYMBOL_WRAPPERS else ""
        self.stack = stack
        self.base = len(stack)
        self.stack.append(_OPEN[ch])
        self.extra = {}
        self.done = self.escaped = False
        self.literal = ""
        self.dollar = None
        self.deferred = None
        self.spans = _CodeSpans()
        self.spans.indent = 4

    def _mark(self, ch):
        if ch in _PAIRED:
            end = _OPEN[ch]
            if len(self.stack) < 12:
                self.stack.append(end)
            else:
                # 바깥쪽 순서는 유지하고 초과분만 여섯 종류별로 센다.
                self.extra[end] = self.extra.get(end, 0) + 1
        elif self.extra:
            if ch in self.extra:
                self.extra[ch] -= 1
                if not self.extra[ch]:
                    del self.extra[ch]
        elif ch == self.stack[-1]:
            self.stack.pop()
            self.done = len(self.stack) == self.base

    def protected(self, ch, left):
        if self.wrapper:
            end, self.wrapper = self.wrapper, ""
            if ch == end:
                self.stack.pop()
                self.done = True
                return False
        if self.deferred:
            # 이미 보낸 문자 하나의 역할만 다음 글자에서 확정한다.
            mark, end = self.deferred
            self.deferred = None
            if ch == end:
                if mark in _PAIRED and end in _PAIRED_END:
                    # 첫 세 글자가 “‘”이면 ‘를 보인 것인지, “‘”’로 ”를 보인 것인지 살핀다.
                    if not self.extra and len(self.stack) == self.base + 1:
                        self.deferred = ch, _OPEN[mark]
                    else:
                        self._mark(ch)
                return True
            if end or not (ch.isascii() and ch.isalnum()):
                self._mark(mark)
                if self.done:
                    return False
        if self.dollar:
            if self.dollar.protected(ch, left, quoted=True):
                return True
            # 수식 바로 뒤의 닫는 인용은 $”$처럼 기호 하나를 감싼 예시가 아니다.
            closed = self.dollar.mode == "done"
            self.dollar = None
            if closed and ch in _PAIRED_END:
                self._mark(ch)
                return True
        if self.literal:
            if self.escaped:
                self.escaped = False
            elif ch == self.literal:
                self.literal = ""
            elif ch == "\\":
                self.escaped = True
            return True
        escaped = self.spans.escaped
        if self.spans.protected(ch, left) or escaped:
            return True
        if ch == "$":
            self.dollar = _DollarSpan()
        elif ch in "\"'":
            if not (left[-1:].isascii() and left[-1:].isalnum()):
                self.literal = ch
        elif ch in _PAIRED or ch in _PAIRED_END:
            prev = left[-1:]
            if ch == "’" and prev.isascii() and prev.isalnum():
                # it’s와 ‘API’처럼 영문 다음에 오는 두 용법을 구분한다.
                self.deferred = ch, ""
            elif prev == ">" and left.lower().endswith(("<code>", "<pre>")):
                self.deferred = ch, "<"
            elif prev in _SYMBOL_WRAPPERS or (ch in _PAIRED and prev in _PAIRED and prev != ch):
                # ‘“’나 (”)처럼 부호 하나를 보여 줄 때는 새 인용을 열거나 닫지 않는다.
                self.deferred = ch, _OPEN[prev]
            else:
                self._mark(ch)
        return True


class _LiteralTags:
    """태그 이름만 잠시 모으고 속성과 원문은 도착하는 대로 내보낸다."""

    _SYMBOL = re.compile(r"[>\n.!?。！？][ \t]*(?:기호|부호|(?:특수)?문자|(?:큰|작은)?따옴표)[ \t]*\Z")
    _EXPLANATION = re.compile(r"""["'][은는을를][ \t]+[가-힣][가-힣 \t]*\Z""")
    _BEFORE_CLOSE = re.compile(r"[가-힣][다요죠까][.!?。！？]\s*\Z")

    def __init__(self):
        self.prefix = "<"
        self.tag = self.attr = self.quote = self.raw = ""
        self.escaped = self.done = False
        self.after_symbol = self.symbol_quote = False
        self.uncertain = ""
        self.symbol_depth = 0
        self.check_space = False
        self.quote_open_escaped = False
        self.dashes = -1
        self.paired = None
        self.stack = []
        self.extra = {}
        self.spans = _CodeSpans()

    def _finish(self):
        name, self.tag = self.tag, ""
        if name.startswith("/"):
            name = name[1:]
            if self.raw:
                self.raw = ""
            elif self.extra:
                if name in self.extra:
                    self.extra[name] -= 1
                    if not self.extra[name]:
                        del self.extra[name]
            elif self.stack and self.stack[-1] == name:
                if self.uncertain and len(self.stack) == self.symbol_depth:
                    self.check_space = True
                else:
                    self.stack.pop()
        elif self.attr != "slash":
            if name in _RAW_TAGS:
                self.raw = name
            elif len(self.stack) < 12:
                self.stack.append(name)
            else:
                # 깊은 중첩은 이름별 개수만 센다. 바깥 태그를 먼저 닫지 않는다.
                self.extra[name] = self.extra.get(name, 0) + 1
        self.done = not (self.stack or self.raw)

    def _attribute(self, ch):
        if ch == ">":
            self._finish()
        elif ch.isspace():
            if self.attr == "value":
                self.attr = "key"
        elif self.tag.startswith("/") or self.attr == "slash":
            # 닫는 이름이나 자기 닫힘 표시 뒤에는 공백만 허용한다.
            return False
        elif self.attr == "value":
            # 따옴표 없는 속성값 끝의 /는 경로에 속할 수 있다.
            return True
        elif ch in "'\"":
            self.quote, self.attr = ch, "key"
        elif self.attr == "equals":
            self.attr = "value"
        elif ch == "/":
            self.attr = "slash"
        elif self.attr == "start" and not (ch.isalpha() or ch in "_:@"):
            # x<code && y>0 같은 비교식은 태그로 해석하지 않는다.
            return False
        else:
            self.attr = "equals" if ch == "=" else "key"
        return True

    def protected(self, ch, left):
        if self.check_space:
            # 글자는 이미 내보냈다. 종료 태그에 조사나 따옴표가 붙으면 예시로 본다.
            self.check_space = False
            if ch.isspace() or (ch == "<" and len(self.stack) > 1):
                self.uncertain = ""
                self.stack.pop()
                if not self.stack:
                    return False
            else:
                self.quote, self.uncertain = self.uncertain, ""
        if self.paired:
            consumed = self.paired.protected(ch, left)
            if self.paired.done:
                self.paired = None
            if consumed:
                return True
        if self.dashes >= 0:
            if ch == ">" and self.dashes == 2:
                self.dashes = -1
                self.done = not self.stack
            else:
                self.dashes = min(2, self.dashes + 1) if ch == "-" else 0
            return True
        if self.symbol_quote and not ("가" <= ch <= "힣" or ch in " \t"):
            # 기호 설명에 이어진 인용, 속성과 코드도 기존 구분자로 읽는다. 종료 여부는 따로 확인한다.
            self.symbol_quote = False
            sentence = ch in ".!?。！？" and left[-1] in "다요죠까"
            if (sentence or ch in "<\"'`" or ch in _PAIRED) and self._EXPLANATION.search(left):
                self.uncertain, self.quote = self.quote, ""
                self.symbol_depth = len(self.stack)
        if self.quote:
            if self.escaped:
                self.escaped = False
                if (ch == self.quote and self.quote_open_escaped
                        and self._BEFORE_CLOSE.search(left[:-1])):
                    self.quote = ""
                    self.quote_open_escaped = False
            elif ch == self.quote:
                self.quote = ""
                self.quote_open_escaped = False
            elif not self.tag and ch == "\\":
                self.escaped = True
            return True
        if self.prefix:
            if self.prefix in _TAG_NAMES and (ch.isspace() or ch in "/>"):
                # 같은 깊이의 종료 태그 앞에 완결된 문장이 없으면 원래 인용을 유지한다.
                if (self.uncertain and not self.raw and not self.extra and len(self.stack) == self.symbol_depth
                        and self.prefix == "</" + self.stack[-1]
                        and not self._BEFORE_CLOSE.search(left[:-len(self.prefix)])):
                    self.quote, self.uncertain, self.prefix = self.uncertain, "", ""
                    return True
                self.tag, self.prefix = self.prefix[1:], ""
                self.attr = "start"
            else:
                prefix = self.prefix + ch.lower()
                if prefix in _TAG_PREFIXES and (not self.raw or ("</" + self.raw).startswith(prefix)):
                    if prefix == "<!--":
                        self.dashes, self.prefix = 0, ""
                    else:
                        self.prefix = prefix
                    return True
                self.prefix = ""
        if self.tag:
            if self._attribute(ch):
                return True
            self.tag = ""
        if not (self.stack or self.raw):
            return False
        # script와 style은 본문에 따옴표, 주석, 같은 시작 태그가 있어도 첫 종료 태그로 끝난다.
        if not self.raw:
            escaped = self.spans.escaped
            if self.spans.protected(ch, left):
                return True
            if ch == "\\" and not left.endswith("\\"):
                # 첫 역슬래시에서 앞말을 확인하고 홀짝은 코드 구분자의 상태를 쓴다.
                self.after_symbol = bool(self._SYMBOL.search(left))
            elif ch in _PAIRED:
                self.paired = _PairedQuotes([], ch)
            elif ch in "\"'" and not (ch == "'" and left[-1:].isascii() and left[-1:].isalnum()):
                self.quote = _OPEN[ch]
                self.quote_open_escaped = escaped and self.after_symbol
                self.symbol_quote = escaped and self.after_symbol and not (self.extra or self.uncertain)
        if ch == "<":
            self.prefix = "<"
        return True


class Prose:
    """Hold short candidate words and up to 48 characters of left context."""

    def __init__(self, keep=(), *, record=False):
        self.keep = keep
        self.edits = [] if record else None
        self.source_hash = hashlib.sha256() if record else None
        self.seen = self.start = 0
        self.skip = False
        self.left = ""
        self.pending = ""
        self.brackets = []
        self.dollar = None
        self.paired = None
        self.extra_depth = 0
        self.tags = None
        self.quote_escape = False
        self.spans = _CodeSpans()
        self.literal = False
        self.line_start = True
        self.indent = 0
        self.protect_token = False
        self.web_url = ""

    def _emit(self, text):
        self.left = (self.left + text)[_LEFT_TAIL]
        return text

    def flush(self, *, check=False):
        if not self.pending:
            return ""
        word, self.pending = self.pending, ""
        tail = word[-1] if word[-1] in ".: " or (self.web_url and word[-1] in _URL_PUNCT) else ""
        if tail:
            if tail != " ":
                self.protect_token = True
            word = word[:-1]
        if check and (self.edits is None or len(self.edits) < 128):
            old = word
            if word[0] in _WORD_START:
                word = _mixed(self.left, word, self.keep)
            else:
                word = _native(self.left, word)
            if self.edits is not None and word != old:
                self.edits.append((self.start, old, word))
        return self._emit(word + tail)

    def _open(self, ch):
        if ch == "$":
            self.dollar = _DollarSpan()
        elif ch in _PAIRED:
            self.paired = _PairedQuotes(self.brackets, ch, self.left)
        else:
            self.brackets.append(_OPEN[ch])

    def _url_char(self, ch, pos):
        """주소 안에서 열린 기호 하나만 첫 공백에서 해제할 수 있다."""
        prev = self.left[-1]
        if self.web_url != "path":
            if self.web_url == "quote_boundary":
                # 부호와 조사 후보는 바로 보낸다. 이미 보낸 앞 문맥에서만 어절 끝을 확인한다.
                before, _, suffix = self.left.rpartition("'")
                if suffix + ch in _URL_QUOTE_PREFIX:
                    return True
                self.web_url = ""
                boundary = ch.isspace() or ch in _URL_PUNCT
                if suffix:
                    closed = suffix in _URL_QUOTE_SUFFIX and boundary
                else:
                    closed = before[-1] in _URL_QUOTE_END and (boundary or ch in _OPEN or ch in "`<")
                if not closed:
                    self._open("'")
                elif not suffix and ch.isspace() and ch != "\n":
                    # 종결 어미와 조사가 겹치므로 처음 정한 범위 안의 다음 부호도 확인한다.
                    self.web_url = "late_quote"
                return False
            if self.web_url == "late_quote":
                if self.seen + pos > self.url_quote_limit:
                    self.web_url = ""
                elif ch == "'" and ("가" <= prev <= "힣" or prev in ".!?。！？…"):
                    self.web_url = "quote_boundary"
                    return True
                elif ch in _OPEN or ch in "<\\`\n":
                    self.web_url = ""
                return False
            # 숫자 바로 뒤에서 연산이 이어지면 원래의 수식 보호를 다시 적용한다.
            if self.web_url == "amount" and not ch.isspace():
                self.web_url = "$"
                if ch in "+-*/^=×÷−±≤≥≠":
                    self._open("$")
            # 다음 교정 후보 바로 뒤에 닫는 기호가 붙으면 원문을 유지한다.
            if ch == self.web_url and (prev in _URL_PUNCT or (not prev.isascii() and prev.isalnum())):
                self.web_url = ""
                return True
            if self.web_url == "'" and prev in _URL_PUNCT and ch.isspace() and ch != "\n":
                # 내보낸 문장은 유지하고 다음 48자 안에서 닫는 부호만 확인한다.
                self.web_url = "late_quote"
                self.url_quote_limit = self.seen + pos + _LEFT_CONTEXT
            elif ch in _OPEN or ch in "<\\`\n" or self.dollar or prev in _URL_PUNCT:
                self.web_url = ""
            return False
        if ch.isspace():
            self.web_url = ""
            if prev not in "('$":
                if self.dollar:
                    self.dollar = None
                    self.web_url = "amount"
                elif self.brackets:
                    self.web_url = self.brackets.pop()
                if ch == "\n":
                    self.web_url = ""
        elif self.brackets or self.dollar:
            # 기호 뒤가 모호하면 원래의 인용·괄호·수식 보호를 그대로 이어 간다.
            if (
                ch.isascii() and (ch.isdigit() if self.dollar else ch.isalnum())
                or prev not in "('$" and ch in _URL_PUNCT
            ):
                # 첫 숫자는 수식 구분자 길이를 정할 때도 필요하다.
                return prev != "$"
            self.web_url = ""
        elif ch in _OPEN or ch in "<\\`":
            if not ((ch in "($" and prev.isascii() and prev.isalnum()) or (ch == "'" and prev == "=")):
                self.web_url = ""
        else:
            return True
        return False

    def _protected(self, ch, pos):
        """Carry quotation, code and word boundaries across chunks."""
        if self.web_url and self._url_char(ch, pos):
            return True
        if self.dollar:
            if self.dollar.protected(ch, self.left):
                return True
            self.dollar = None
        if self.paired:
            consumed = self.paired.protected(ch, self.left)
            if self.paired.done:
                self.paired = None
            if consumed:
                return True
        if self.tags is not None:
            if self.tags.protected(ch, self.left):
                if self.tags.done:
                    self.tags = None
                    self.protect_token = False
                return True
            self.tags = None
        code = (
            self.spans.fence or ch == "\n" or not (self.brackets or self.literal)
        ) and self.spans.protected(ch, self.left)
        if self.quote_escape:
            self.quote_escape = False
            if ch != "\n":
                return True
        if ch == "\n":
            self.literal = self.protect_token = False
            self.line_start = True
            self.indent = 0
            return True
        if ch.isspace():
            self.protect_token = False
            if (
                not (code or self.brackets or self.literal)
                and (self.left[-1:].isupper() or self.left.endswith(("]", ":")))
                and _LOG_LINE.search(self.left)
            ):
                self.literal = True
            if self.line_start:
                self.indent += 4 if ch == "\t" else 1
            return True
        if self.line_start:
            self.line_start = False
            self.literal = self.indent >= 4 or ch in ">|"
        if self.literal or code:
            return True
        if self.brackets:
            closing = self.brackets[-1]
            if self.extra_depth and closing not in _QUOTE_END and ch in _BRACKET_END:
                self.extra_depth -= 1
            elif ch == closing:
                self.brackets.pop()
            elif closing in _QUOTE_END:
                self.quote_escape = ch == "\\"
            elif (
                ch in _OPEN
                and (ch not in "'\"$" or (ch == '"' and closing in "}]"))
            ):
                # 깊은 JSON은 괄호 수만 센다. 따옴표 안의 괄호를 무시할 자리는 남긴다.
                if len(self.brackets) < 11 or _OPEN[ch] in _QUOTE_END:
                    self._open(ch)
                else:
                    self.extra_depth += 1
            return True
        if ch in _OPEN and not (ch == "'" and self.left[-1:].isascii() and self.left[-1:].isalnum()):
            self._open(ch)
            return True
        if ch == "<":
            self.tags = _LiteralTags()
        if self.protect_token and ch in "/?#" and "://" in self.left:
            # 주소 앞 경계가 48자 문맥 밖이면 식별자의 일부일 수도 있다.
            origin = self.left.rsplit(None, 1)[-1]
            if len(origin) < _LEFT_CONTEXT and _WEB_ORIGIN.fullmatch(origin):
                self.web_url = "path"
        if (
            ch in "/\\@#=_<>%"
            or (ch in ".-" and self.left[-1:].isalnum())
            or (ch == ":" and (self.left.endswith(":") or _URI_SCHEME.search(self.left)))
        ):
            self.protect_token = True
        return self.protect_token

    def feed(self, text):
        # 글자별 임시 목록이 긴 답변 전체 길이만큼 커지지 않게 한다.
        if len(text) > 8192:
            return "".join(self.feed(text[i : i + 8192]) for i in range(0, len(text), 8192))
        if self.source_hash is not None:
            self.source_hash.update(text.encode("utf-8", "surrogatepass"))
        out = []
        for pos, ch in enumerate(text):
            if self.pending:
                punctuation = _URL_PUNCT if self.web_url and self.web_url != "late_quote" else ".:"
                if self.pending[-1] in punctuation:
                    # 확장자, 도메인, 이름 공간의 구분 기호를 문장 끝과 구분한다.
                    quoted = ch == "'" and self.web_url == "late_quote" and self.seen + pos <= self.url_quote_limit
                    out.append(self.flush(check=not (ch.isalnum() or ch in "_-/:" or ch == self.web_url or quoted)))
                elif ch in punctuation:
                    self.pending += ch
                    continue
                elif not ch.isalnum():
                    if ch == " " and len(self.pending) < 23 and (
                        self.pending in _SU_PARTS
                        or self.pending.endswith(("수밖에", "수 밖에", "수밖에는", "수 밖에는", "할수", "될수"))
                    ):
                        # '갈수 대책'과 '갈 수 있다'를 구분하려면 서술어까지 확인한다.
                        self._protected(ch, pos)
                        self.pending += ch
                        continue
                    out.append(self.flush(check=ch in _END))
            if self.pending and self.pending[-1] == " ":
                if self.pending.endswith(("밖에 ", "밖에는 ")):
                    if ch != "없":
                        out.append(self.flush(check=True))
                elif not (
                    (ch == "밖" and self.pending.endswith("수 "))
                    or (ch in "있없" and self.pending[0] == "수" and not self.left.endswith(" "))
                ):
                    out.append(self.flush(check=True))
            # 여기까지 후보가 유지됐다면 구분자 처리가 끝났고 현재 글자는 문자나 숫자다.
            if self.pending:
                self.pending += ch
                if len(self.pending) >= 24:
                    out.append(self.flush())
                    self.protect_token = True
                elif (
                    self.pending[0] in _WORD_START
                    and not "가" <= ch <= "힣"
                    and self.pending not in _PREFIXES
                    or self.pending[0] in _SPELL_START
                    and self.pending not in _SPELL_PREFIX
                    and not self.pending.startswith(_SPELL_WORDS)
                    and not self.left.endswith(_POLITE)
                ):
                    out.append(self.flush())
                continue
            if self._protected(ch, pos):
                out.append(self._emit(ch))
                continue
            left = self.left
            if (
                (ch in _WORD_START and not (left[-1:].isascii() and left[-1:].isalnum()))
                or (ch in _SPELL_START and (ch in "됬됀됄됍됏되있없" or not left[-1:].isalnum()))
                or (ch in "수거" and _modifier(left, ch, self.keep))
                or (ch in "다습입합됩했있없" and left.endswith(_POLITE))
                or (ch in _CONNECT and left.endswith(("잘", "잘 ")) and _VENT.search(left))
            ):
                self.pending = ch
                self.start = self.seen + pos
            else:
                out.append(self._emit(ch))
        self.seen += len(text)
        return "".join(out)


def proofread(text, keep=()):
    """Review a complete Korean text, excluding any words in keep."""
    editor = Prose(keep)
    return editor.feed(text) + editor.flush(check=True)


_TEXT_META = frozenset({
    "tool_calls", "function_call", "tool_call_id", "refusal", "annotations", "logprobs", "citations",
})


def _blocked(*objects, allow_annotations=False):
    for obj in objects:
        if not isinstance(obj, dict):
            continue
        if obj.get("role", "assistant") != "assistant":
            return True
        if not _TEXT_META.isdisjoint(obj) and any(
            obj.get(key) for key in _TEXT_META if not allow_annotations or key != "annotations"
        ):
            return True
    return False


def _edit_part(part, keep, part_type="output_text"):
    if (
        isinstance(part, dict)
        and part.get("type") == part_type
        and isinstance(part.get("text"), str)
        and not _failed(part) and not _blocked(part)
    ):
        new = proofread(part["text"], keep)
        if new != part["text"]:
            part["text"] = new
            return True
    return False


def _edit_items(items, keep):
    changed = False
    for item in items or ():
        if (item.get("type") == "message" and item.get("role") == "assistant"
                and not _failed(item) and not _blocked(item)):
            for part in item.get("content", []):
                changed |= _edit_part(part, keep)
    return changed


def _unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("JSON 객체에 같은 키가 여러 개 있습니다.")
    return obj


def _json_int(token):
    if token == "-0":
        raise ValueError("정수로 변환하면 0의 부호가 사라집니다.")
    return int(token)


def _json_float(token):
    if "." in token and "e" not in token and "E" not in token:
        # 지수 없는 짧은 소수는 십진수로 왕복할 수 있는 자릿수 안에 있다.
        if len(token) <= float_info.dig + 1:
            return float(token)
        # binary64의 최단 표기는 유효 숫자 최대 17자리와 소수점이면 충분하다.
        if len(token) > 18:
            token = token.rstrip("0")
            if len(token.strip("-0.")) > 18:
                raise ValueError("JSON 숫자의 유효 자릿수가 너무 많습니다.")
    number = float(token)
    if not isfinite(number):
        raise ValueError("유한한 JSON 숫자로 쓸 수 없습니다.")
    # 직렬화할 표기가 달라질 때만 십진값을 대조한다. 1.50과 1.5는 같은 값이다.
    emitted = repr(number)
    if token != emitted:
        with localcontext():
            if Decimal(token) != Decimal(emitted):
                raise ValueError("JSON을 다시 쓰면 숫자가 달라집니다.")
    return number


def _decoder(parse_int):
    return json.JSONDecoder(object_pairs_hook=_unique_object, parse_int=parse_int,
                            parse_float=_json_float, parse_constant=_json_float)


_DECODER = _decoder(int)
_SIGNED_ZERO_DECODER = _decoder(_json_int)
_JSON_DEPTH = 256


def _check_depth(value, remaining):
    if isinstance(value, dict):
        value = value.values()
    elif not isinstance(value, list):
        return
    if not remaining:
        raise ValueError("JSON 중첩 한도를 넘었습니다.")
    for child in value:
        _check_depth(child, remaining - 1)


def _load(raw):
    text = raw if isinstance(raw, str) else raw.decode()
    decoder = _SIGNED_ZERO_DECODER if "-0" in text else _DECODER
    obj = decoder.decode(text)
    # 디코더보다 인코더의 재귀 한도가 낮을 수 있다. 보류할 글자를 옮기기 전에 확인한다.
    if len(text) > 2 * _JSON_DEPTH and text.count("[") + text.count("{") > _JSON_DEPTH:
        _check_depth(obj, _JSON_DEPTH)
    return obj


def _dump(obj):
    try:
        return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    except UnicodeEncodeError:
        return json.dumps(obj, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode()


_PARSE_ERRORS = (AttributeError, TypeError, ValueError, KeyError, RecursionError, IndexError, InvalidOperation)
# 구분자의 끝만 쓴다. 첫 CR까지 찾을 필요가 없어 LF부터 검색해도 원래 바이트가 남는다.
_EVENT_END = re.compile(rb"\n\r?\n")
_FAILURES = ("error", "failed", "cancelled", "canceled")
_FAILURE_TYPES = frozenset(_FAILURES + tuple("response." + name for name in _FAILURES))
# data 줄과 오류 신호를 한 번에 찾는다. data 줄에만 첫 번째 그룹이 있다.
_SSE_FIELD = re.compile(
    rb"(?m)^(?:data:[ \t]*([^\r\n]*)|event:[ \t]*(?:response\.)?(?:error|failed|cancelled|canceled)[ \t]*\r?$)"
)


def _failed(obj, partial=False):
    # 응답과 본문을 담은 객체의 직접 신호만 본다. 미완료 사본에는 이미 보낸 교정을 반영한다.
    if "status" in obj:
        status = obj["status"]
        if status in _FAILURES or (status == "incomplete" and not partial):
            return True
    kind = obj.get("type")
    return obj.get("error") is not None or (isinstance(kind, str) and kind in _FAILURE_TYPES)


def _identifier(obj, field, known):
    # 누락은 허용하지만 잘못된 값과 명시한 두 ID의 충돌은 구별한다.
    if field not in obj or known is False:
        return known
    value = obj[field]
    if not isinstance(value, str) or not value.strip():
        return False
    # 큰 이벤트에 실린 식별자 전체를 응답이 끝날 때까지 보관하지 않는다.
    if len(value) > 256:
        value = hashlib.sha256(value.encode("utf-8", "surrogatepass")).digest()
    return value if known is None or known == value else False


def _valid_annotation(note, length):
    if not isinstance(note, dict):
        return False
    if "start_index" not in note and "end_index" not in note:
        # 파일 번호 등의 단일 index는 문자 위치로 해석하지 않는다.
        return "index" in note
    a, b = note.get("start_index"), note.get("end_index")
    return type(a) is int and type(b) is int and 0 <= a <= b <= length


def _valid_notes(part, length):
    notes = part.get("annotations") or []
    return isinstance(notes, list) and all(_valid_annotation(n, length) for n in notes)


class ProseReview:
    """Edit the visible text in one response. Forward unmodified frames byte for byte."""

    def __init__(self, kind, keep=()):
        if kind not in ("chat", "messages", "responses"):
            raise ValueError("Expected chat, messages or responses")
        self.kind = kind
        self.keep = keep
        self.editor = Prose(keep)
        self.parts = {}
        self.active = None
        self.buf = bytearray()
        # Responses can repeat the complete answer in a final event.
        self.limit = 2 * 1024 * 1024 if kind == "responses" else 65536
        self.held = []
        self.ready = []
        self.size = self.signals = 0
        self.disabled = False
        self.fallbacks = 0
        self._held_origin = None
        self._response_id = None
        self._blocked_stream = False
        if kind == "responses":
            self._item_ids = {}
            self._blocked_items = set()
            self._copies = {}
            self._streamed = False
            self._explicit_first = False
            self._first_nonmessage = False
        else:
            self._foreign = self._untracked = False

    def completed(self, raw):
        """Review one non-streaming JSON response encoded as bytes."""
        try:
            obj = _load(raw)
            if _failed(obj) or _blocked(obj):
                return raw
            changed = False
            if self.kind == "chat":
                (choice,) = obj["choices"]
                msg = choice["message"]
                text = msg.get("content")
                index = choice.get("index", 0)
                if (
                    type(index) is int and index == 0
                    and choice.get("finish_reason") == "stop"
                    and not _failed(choice) and not _failed(msg)
                    and not _blocked(choice, msg)
                    and isinstance(text, str)
                ):
                    msg["content"] = proofread(text, self.keep)
                    changed = text != msg["content"]
            elif self.kind == "messages" and obj.get("stop_reason") == "end_turn":
                for part in obj.get("content", []):
                    changed |= _edit_part(part, self.keep, "text")
            elif self.kind == "responses" and obj.get("status") == "completed":
                changed = _edit_items(obj.get("output"), self.keep)
            if changed:
                return _dump(obj)
        except _PARSE_ERRORS:
            pass
        return raw

    def interrupted(self):
        """On read failure, return complete held events without inventing a successful end."""
        self.disabled = True
        self.buf.clear()
        return self._flush()

    def _indices(self, frame):
        i, j = frame.get("output_index"), frame.get("content_index", frame.get("index", 0))
        if ("output_index" in frame and (type(i) is not int or i < 0)) or type(j) is not int or j < 0:
            raise ValueError("Invalid output index")
        if self.kind == "responses" and not self._first_nonmessage:
            # 첫 메시지의 위치를 일부 이벤트에서만 생략해도 같은 보호 상태를 사용한다.
            if i is None and 0 in self._item_ids:
                i = 0
            elif i == 0 and None in self._item_ids:
                self._explicit_first = True
                i = None
        return i, j

    @staticmethod
    def _message_id(frame, item):
        identity = _identifier(frame, "item_id", None)
        identity = _identifier(item, "id", identity)
        identity = _identifier(item, "item_id", identity)
        # 보호 신호의 ID가 본문에만 있어도 원래 메시지와 대조한다.
        if (identity is None and item.get("type") == "message" and isinstance(item.get("content"), list)
                and (_blocked(frame, item) or _failed(item, frame.get("type") == "response.incomplete"))):
            for part in item["content"]:
                if isinstance(part, dict) and "item_id" in part:
                    identity = _identifier(part, "item_id", identity)
                    if identity is False:
                        # 본문 ID가 잘못됐거나 서로 다르면 위치만 보호한다.
                        return None
        return identity

    def _item_id(self, i, frame, item=None, part=None, *, bind=False):
        """누락은 None, 충돌이나 보호 대상은 False로 구분한다."""
        # 보호된 메시지의 ID도 기억해야 순서가 바뀐 사본에서 다른 위치에 재사용되지 않는다.
        if i in self._blocked_items:
            return False
        if i in self._item_ids:
            known = self._item_ids[i]
            # 같은 위치에서 검증한 문자열과 일치하거나 빠졌으면 다시 등록하지 않는다.
            if item is None and part is None and (
                "item_id" not in frame or (known is not None and frame["item_id"] == known)
            ):
                return known
        elif len(self._item_ids) >= 16:
            return False
        else:
            known = None
        if item is None:
            identity = _identifier(frame, "item_id", known)
        else:
            identity = self._message_id(frame, item)
            if identity is None:
                identity = known
            elif known is not None and identity != known:
                return False
        identity = self._part_id(i, part, identity)
        if bind and identity is not False:
            self._item_ids[i] = identity
        return identity

    def _part_id(self, i, part, identity):
        if part is not None:
            identity = _identifier(part, "item_id", identity)
        if identity is not None and self._item_ids.get(i) is None and identity in self._item_ids.values():
            return False
        return identity

    def _protect_part(self, key):
        if key not in self.parts and len(self.parts) < 16:
            self.parts[key] = Prose(self.keep, record=self.kind == "responses")
        if key in self.parts:
            self.parts[key].skip = True
        elif self.kind == "messages":
            # 등록하지 못한 보호 위치를 구분할 수 없으므로 기존 블록만 계속 처리한다.
            self._untracked = True

    def _matches_unindexed(self, frame, item):
        # 위치가 빠져도 같은 ID의 역할이나 유형 변경은 기존 메시지에 적용한다.
        known = self._item_ids.get(None)
        return known is not None and None not in self._blocked_items and self._message_id(frame, item) == known

    def _start_item(self, i, item, frame):
        if i is None and item.get("type") != "message" and not self._matches_unindexed(frame, item):
            return
        if self._item_id(i, frame, item, bind=True) is False:
            return
        if i == 0 and item.get("type") != "message":
            self._first_nonmessage = True
        if item.get("type") != "message" or _failed(item) or _blocked(frame, item):
            self._blocked_items.add(i)
            return
        for j, part in enumerate(item.get("content") or ()):
            if part.get("type") != "output_text" or _blocked(part) or part.get("text") or _failed(part):
                # 다른 메시지로 확인될 때만 건너뛴다. 잘못된 ID는 현재 위치를 계속 보호한다.
                if ("item_id" not in part or self._item_id(i, frame, part=part, bind=True) is not False
                        or _identifier(part, "item_id", None) is False):
                    self._protect_part((i, j))

    def _switch(self, key):
        if self.active == key:
            return b""
        if self.held:
            self.fallbacks += 1
        before = self._flush()
        self.active = key
        if key not in self.parts and len(self.parts) < 16:
            self.parts[key] = Prose(self.keep, record=self.kind == "responses")
        self.editor = self.parts.get(key)
        if self.editor is None:
            self.fallbacks += 1
        return before

    @staticmethod
    def _within_edit(old, new, offset, end):
        # 공백만 바뀌면 인용한 글자의 순번으로 경계를 옮긴다. 새로 넣은 공백은
        # 양 끝에서 제외한다. 원어가 통째로 바뀐 경우에만 교정어 전체를 가리킨다.
        original = old.replace(" ", "").replace("읍", "습").replace("거에요", "거예요")
        if original != new.replace(" ", ""):
            return len(new) if end else len(new) - len(new.lstrip(" "))
        count = offset - old.count(" ", 0, offset)
        positions = [i for i, ch in enumerate(new) if ch != " "]
        if end:
            return positions[count - 1] + 1 if count else 0
        return positions[count] if count < len(positions) else len(new)

    @staticmethod
    def _annotation(annotation, edits):
        if not isinstance(annotation, dict):
            return False
        changed = False
        start_index, end_index = annotation.get("start_index"), annotation.get("end_index")
        for name in ("start_index", "end_index"):
            n = annotation.get(name)
            if type(n) is not int:
                continue
            end = name == "end_index"
            shift = 0
            for start, old, new in edits:
                if n < start or (end and n == start):
                    break
                if n < start + len(old):
                    shift += start - n + ProseReview._within_edit(old, new, n - start, end)
                    break
                shift += len(new) - len(old)
            if shift:
                annotation[name] = n + shift
                changed = True
        if changed and type(start_index) is int and type(end_index) is int and start_index <= end_index:
            if start_index == end_index or annotation["end_index"] < annotation["start_index"]:
                annotation["end_index"] = annotation["start_index"]
        return changed

    @staticmethod
    def _same_text(editor, text):
        # 교정 위치 바깥의 글자까지 모두 일치해야 한다.
        return (
            isinstance(text, str) and len(text) == editor.seen
            and hashlib.sha256(text.encode("utf-8", "surrogatepass")).digest() == editor.source_hash.digest()
        )

    def _finish_text(self, frame, key):
        if key != self.active or not self.held or self._item_id(key[0], frame) is False:
            return False
        if _blocked(frame, allow_annotations=True) or not isinstance(frame.get("text"), str):
            return False
        if not _valid_notes(frame, self.editor.seen):
            return False
        # 위치와 ID가 전혀 없는 단일 스트림은 기존처럼 done을 단어 경계로만 쓴다.
        # 사본 자체에는 이 경우에도 원문이 일치해야 교정을 적용한다.
        bare = (key == (None, 0) and not self._explicit_first and "content_index" not in frame and "index" not in frame
                and "item_id" not in frame and self._item_ids.get(None) is None and len(self.parts) == 1)
        return bare or self._same_text(self.editor, frame["text"])

    def _replay(self, part, key, frame, identity):
        """같은 원문의 같은 조각에 이미 내보낸 교정만 반영한다."""
        i = key[0]
        editor = self.parts.get(key)
        if editor and editor.skip:
            return False
        text = part.get("text")
        if (part.get("type") == "refusal" or _blocked(part, allow_annotations=self._streamed)
                or (part is not frame and _blocked(frame))
                or _failed(part, frame["type"] == "response.incomplete")):
            self._item_ids[i] = identity
            self._protect_part(key)
            return False
        if not self._streamed:
            if not isinstance(text, str) or (len(self.parts) >= 16 and not editor):
                return False
            # 완료 응답이 처음 온 사본이어도 재전송에서 ID와 원문을 대조한다.
            if key not in self._copies and len(self._copies) >= 16:
                return False
            digest = hashlib.sha256(text.encode("utf-8", "surrogatepass")).digest()
            if self._copies.setdefault(key, digest) != digest:
                return False
            self._item_ids[i] = identity
            if frame["type"] == "response.incomplete":
                return False
            return _edit_part(part, self.keep, "response.output_text.done" if part is frame else "output_text")
        if not editor or not self._same_text(editor, text):
            return False
        # 하나라도 잘못된 구간이면 본문과 인용 전체를 함께 유지한다.
        if not _valid_notes(part, len(text)):
            return False
        self._item_ids[i] = identity
        if not editor.edits:
            return False
        out = []
        pos = 0
        for start, old, new in editor.edits:
            if not text.startswith(old, start):
                return False
            out.extend((text[pos:start], new))
            pos = start + len(old)
        out.append(text[pos:])
        part["text"] = "".join(out)
        for annotation in part.get("annotations") or ():
            self._annotation(annotation, editor.edits)
        return True

    def _holding_item(self, i):
        # 메시지의 ID는 그 안의 모든 본문 위치에 공통이다.
        return bool(self.held) and self.active[0] == i

    def _snapshot(self, frame):
        """사본을 고쳤는지와 보류한 원문을 복원할지를 따로 반환한다."""
        kind = frame.get("type")
        if kind in ("response.output_text.done", "response.content_part.done"):
            key = self._indices(frame)
            part = frame["part"] if kind == "response.content_part.done" else frame
            identity = self._item_id(key[0], frame, part=part if part is not frame else None)
            if identity is False:
                return False, self._holding_item(key[0])
            if part is not frame and part.get("type") not in ("output_text", "refusal"):
                return False, False
            return self._replay(part, key, frame, identity), False
        starting = kind in ("response.created", "response.in_progress")
        if kind == "response.output_item.done":
            items = [(self._indices(frame)[0], frame["item"])]
        elif starting or kind in ("response.completed", "response.incomplete"):
            response = frame["response"]
            status = kind.split(".")[1]
            if not starting and response.get("status", status) != status:
                return False, False
            items = enumerate(response.get("output") or ())
        else:
            return False, False
        changed = restore = False
        unindexed = kind != "response.output_item.done" and None in self._item_ids
        for i, item in items:
            message = item.get("type") == "message"
            if unindexed and ((message and item.get("role") == "assistant") or self._matches_unindexed(frame, item)):
                if i not in self._item_ids and (i == 0 or not self._explicit_first):
                    i = None
                unindexed = False
            elif unindexed and i == 0 and i not in self._item_ids and self._item_id(None, frame, item) is False:
                # 위치를 생략한 본문 앞에 다른 ID의 항목이 끼어도 위치 0을 선점하지 않는다.
                continue
            if starting or not message:
                # 시작 사본도 완료 사본과 같은 위치에서 메시지와 본문의 보호 상태를 기록한다.
                if not starting and self._holding_item(i) and self._item_id(i, frame, item) is False:
                    restore = True
                else:
                    self._start_item(i, item, frame)
                continue
            identity = self._item_id(i, frame, item)
            if identity is False:
                restore |= self._holding_item(i)
                continue
            if _failed(item, kind == "response.incomplete") or _blocked(frame, item):
                self._item_ids[i] = identity
                self._blocked_items.add(i)
                continue
            if item.get("role") != "assistant":
                continue
            for j, part in enumerate(item.get("content", [])):
                if part.get("type") in ("output_text", "refusal"):
                    part_id = self._part_id(i, part, identity) if "item_id" in part else identity
                    if part_id is False:
                        restore |= (i, j) == self.active
                        continue
                    changed |= self._replay(part, (i, j), frame, part_id)
                    identity = self._item_ids.get(i) or identity
        return changed, restore

    def _flush(self, check=False, *, restore=False):
        if not self.held:
            return b""
        result = "".join(self.ready) + self.editor.flush(check=check)
        if self._held_origin is not None and (
            restore or self.editor.skip or self.disabled
            or (self.kind == "responses" and self.active[0] in self._blocked_items)
        ):
            # 앞선 이벤트와 글자를 주고받지 않은 묶음만 원문과 수정 이력을 함께 복원한다.
            left, first = self._held_origin
            if self.editor.edits is not None:
                del self.editor.edits[first:]
            result = "".join(e[3][e[4]] for e in self.held)
            self.editor.left = (left + result)[_LEFT_TAIL]
        return self._render(result)

    def _render(self, result, *, continuing=False):
        events, self.held = self.held, []
        origin, self._held_origin = self._held_origin, None
        self.ready = []
        self.size = self.signals = 0
        if result == "".join(e[3][e[4]] for e in events):
            if continuing and origin is not None:
                # 앞 조각이 원문 그대로 나갔으므로 다음 조각만 되돌려도 글자가 겹치지 않는다.
                self._held_origin = (origin[0] + result)[_LEFT_TAIL], origin[1]
            return b"".join(e[0] for e in events)
        # Keep the original order, identifiers and metadata. Only redistribute text.
        out = []
        offset = 0
        for i, (raw, begin, frame, owner, key, end) in enumerate(events):
            stop = offset + len(owner[key]) if i + 1 < len(events) else len(result)
            piece = result[offset:stop]
            offset = stop
            if piece == owner[key]:
                out.append(raw)
            else:
                owner[key] = piece
                out.append(begin + _dump(frame) + end)
        return b"".join(out)

    def _between(self, raw):
        # 단어 중간에 들어온 연결 유지 신호와 비본문 이벤트의 바이트와 순서를 유지한다.
        if not self.held:
            return raw
        if self.signals >= 8 or self.size + len(raw) >= 65536:
            self.fallbacks += 1
            return self._flush() + raw
        self.signals += 1
        wire, begin, frame, owner, key, end = self.held[-1]
        self.held[-1] = (wire + raw, begin, frame, owner, key, end + raw)
        self.size += len(raw)
        return b""

    def _bind_response(self, frame, response=None, field="response_id"):
        identity = _identifier(frame, field, self._response_id)
        if isinstance(response, dict):
            identity = _identifier(response, "id", identity)
        if identity is False:
            return False
        self._response_id = identity
        return True

    def _response_event(self, frame, raw, hit):
        kind = frame.get("type")
        if kind in (
            "response.reasoning_text.delta", "response.reasoning_summary_text.delta",
            "response.function_call_arguments.delta",
        ):
            return self._between(raw)
        response = frame["response"] if kind in (
            "response.created", "response.in_progress", "response.completed", "response.incomplete"
        ) else frame.get("response")
        if not self._bind_response(frame, response):
            return self._flush(restore=True) + raw
        if kind in ("response.created", "response.in_progress"):
            if _blocked(frame, frame["response"]):
                self.disabled = True
            else:
                self._snapshot(frame)
            return self._flush() + raw

        if kind == "response.output_item.added":
            self._start_item(self._indices(frame)[0], frame["item"], frame)
            return self._flush() + raw

        if kind in ("response.refusal.delta", "response.refusal.done"):
            key = self._indices(frame)
            if self._item_id(key[0], frame, bind=True) is False:
                return self._flush(restore=self._holding_item(key[0])) + raw
            return self._skip_part(frame, raw)

        if kind == "response.content_part.added":
            i = self._indices(frame)[0]
            part = frame["part"]
            if self._item_id(i, frame, part=part, bind=True) is False:
                return self._flush() + raw
            if part.get("type") != "output_text" or _failed(part) or _blocked(frame, part) or part.get("text"):
                return self._skip_part(frame, raw)
            return self._flush() + raw

        if kind == "response.output_text.annotation.added":
            key = self._indices(frame)
            editor = self.parts.get(key)
            note = frame.get("annotation")
            identity = self._item_id(key[0], frame)
            if identity is False or _blocked(frame) or (editor and editor.skip):
                return self._between(raw)
            if not editor or not _valid_annotation(note, editor.seen):
                # 구간 끝이 아직 오지 않은 인용은 앞으로 보낼 교정과 맞출 수 없다.
                if (isinstance(note, dict) and type(note.get("end_index")) is int
                        and note["end_index"] > (editor.seen if editor else 0)):
                    self._item_ids[key[0]] = identity
                    self._protect_part(key)
                    return self._flush() + raw
                return self._between(raw)
            self._item_ids[key[0]] = identity
            overlap = editor.pending and note.get("end_index", 0) > editor.start
            if self._annotation(note, editor.edits):
                if key == self.active:
                    self._held_origin = None
                raw = raw[: hit.start(1)] + _dump(frame) + raw[hit.end(1) :]
            if overlap:
                return self._flush() + raw
            return self._between(raw)

        before = b""
        restore = False
        if kind == "response.output_text.done":
            key = self._indices(frame)
            if self._finish_text(frame, key):
                before = self._flush(check=True)
            elif key == self.active:
                restore = True
        elif kind in ("response.completed", "response.incomplete"):
            if _blocked(frame, frame["response"]):
                # 같은 응답의 사본이 뒤늦게 재전송돼도 보호를 풀지 않는다.
                self.disabled = True
                return self._flush() + raw
        try:
            changed, conflict = self._snapshot(frame)
            restore |= conflict
            if changed:
                raw = raw[: hit.start(1)] + _dump(frame) + raw[hit.end(1) :]
        except _PARSE_ERRORS:
            restore = True
        return before + self._flush(restore=restore) + raw

    def _end_stream(self, raw):
        # 본문 종료 없이 도착한 전송 종료 신호는 보류한 단어를 확정하지 않는다.
        before = self._flush(restore=True)
        self._response_id = self.active = None
        self._foreign = self._blocked_stream = self._untracked = False
        self.parts.clear()
        self.editor = Prose(self.keep)
        return before + raw

    def _message_event(self, frame, kind, raw, hit):
        # 본문 외의 블록은 현재 단어를 끊지 않고, 해당 위치에만 보호 상태를 남긴다.
        if kind in ("content_block_start", "content_block_delta", "content_block_stop"):
            key = self._indices(frame)
            if kind == "content_block_stop":
                self.parts.pop(key, None)
                if key != self.active:
                    return self._between(raw)
                blocked = _blocked(frame) or frame.get("stop_reason") not in (None, "end_turn")
                before = self._flush(check=not blocked, restore=blocked)
                self.active = None
                return before + raw
            if kind == "content_block_start":
                part = frame["content_block"]
                blocked = part.get("type") != "text" or part.get("text") or _failed(part) or _blocked(frame, part)
            else:
                delta = frame["delta"]
                typ = delta.get("type")
                blocked = (typ in ("citations_delta", "input_json_delta") or _blocked(frame, delta)
                           or (typ == "text_delta" and _failed(delta)))
                if not blocked and typ == "text_delta":
                    editor = self.parts.get(key)
                    if (editor.skip if editor else self._untracked):
                        return self._between(raw)
                    if isinstance(delta.get("text"), str):
                        return self._text_event(frame, raw, hit, delta, "text", key)
                    blocked = True
            if blocked:
                self._protect_part(key)
                if key == self.active:
                    return self._flush() + raw
            return self._between(raw)

        message = frame["message"] if kind == "message_start" else frame.get("delta") or {}
        if ((kind == "message_delta" and _failed(message)) or _blocked(frame, message)
                or message.get("stop_reason", frame.get("stop_reason")) not in (None, "end_turn")):
            self._blocked_stream = True
            return self._flush(restore=True) + raw
        if kind == "message_start":
            for index, part in enumerate(message.get("content") or ()):
                if part.get("type") != "text" or part.get("text") or _failed(part) or _blocked(part):
                    self._protect_part((None, index))
            if self.editor and self.editor.skip:
                return self._flush() + raw
        return self._between(raw)

    def _event(self, raw):
        if self._blocked_stream and self.kind == "responses":
            # 실패 뒤에도 이벤트 경계를 유지해 읽기 중단 시 불완전한 조각을 버린다.
            return raw
        failed = False
        hit = _SSE_FIELD.search(raw)
        while hit and hit.lastindex is None:
            failed = True
            hit = _SSE_FIELD.search(raw, hit.end())
        if not hit:
            return self._between(raw)
        # CRLF 구분자보다 더 남았으면 data 뒤에도 event 필드가 올 수 있다.
        if len(raw) - hit.end() > 4:
            for other in _SSE_FIELD.finditer(raw, hit.end()):
                if other.lastindex:
                    raise ValueError("Multiple SSE data lines")
                failed = True
        payload = hit[1]
        if payload.strip() == b"[DONE]":
            if self.kind != "responses":
                return self._end_stream(raw)
            return self._flush() + raw
        frame = _load(payload)
        del payload
        kind = frame.get("type")
        partial = self.kind == "responses" and kind == "response.incomplete"
        failed = failed or _failed(frame, partial)
        if self.kind == "responses":
            try:
                response = frame.get("response")
                if failed or (response is not None and isinstance(response, dict) and _failed(response, partial)):
                    if self._bind_response(frame, response):
                        self._blocked_stream = True
                    return self._flush(restore=True) + raw
                if kind == "ping":
                    return self._between(raw)
                if kind != "response.output_text.delta":
                    return self._response_event(frame, raw, hit)
                if ("response_id" in frame or response is not None) and not self._bind_response(frame, response):
                    return self._flush(restore=True) + raw
                if frame.get("delta") != "":
                    self._streamed = True
                indices = self._indices(frame)
                if self._item_id(indices[0], frame, bind=True) is False:
                    return self._flush(restore=True) + raw
            except _PARSE_ERRORS:
                return self._flush(restore=True) + raw
            return self._text_event(frame, raw, hit, frame, "delta", indices, blocked=_blocked(frame))

        if kind == "ping" and not failed:
            return self._between(raw)
        if self.kind == "messages" and kind == "message_stop":
            # 표준 종료는 ID가 없다. 명시한 ID가 충돌하면 원래 응답의 보호 상태를 유지한다.
            if self._bind_response(frame, frame.get("message"), "message_id"):
                return self._end_stream(raw)
            self._foreign = True
            return self._flush(restore=True) + raw
        if self._blocked_stream:
            if self.kind == "messages" and self._response_id is None:
                # 보호 신호 뒤에 처음 나온 ID도 종료를 대조할 때 필요하다.
                message = frame.get("message") if kind == "message_start" else None
                self._bind_response(frame, message, "message_id")
            return raw
        field = "id" if self.kind == "chat" else "message_id"
        start = self.kind == "messages" and kind == "message_start"
        if field in frame or (start and "id" in frame["message"]):
            identity = self._response_id
            if identity is None or frame.get(field, identity) != identity:
                identity = _identifier(frame, field, identity)
            if start:
                identity = _identifier(frame["message"], "id", identity)
            # 충돌 뒤 ID가 생략된 이벤트도 원래 응답에 이어 붙이지 않는다.
            self._foreign = identity is False
            if not self._foreign:
                self._response_id = identity
        if self._foreign:
            return self._flush(restore=True) + raw
        if failed or (start and _failed(frame["message"])):
            self._blocked_stream = True
            return self._flush(restore=True) + raw
        if self.kind == "messages":
            return self._message_event(frame, kind, raw, hit)
        if not frame.get("choices"):
            if _blocked(frame):
                self._blocked_stream = True
                return self._flush(restore=True) + raw
            return self._between(raw)
        (item,) = frame["choices"]
        index = item.get("index", 0)
        if type(index) is not int or index != 0:
            raise ValueError("Unexpected choice index")
        delta = item.get("delta") or {}
        finish = item.get("finish_reason")
        content = delta.get("content")
        blocked = (finish not in (None, "stop") or (content is not None and not isinstance(content, str))
                   or _failed(item) or _failed(delta) or _blocked(frame, delta, item)
                   or (isinstance(item.get("message"), dict) and _failed(item["message"])))
        return self._text_event(frame, raw, hit, delta, "content", None, finish, blocked)

    def _text_event(self, frame, raw, hit, owner, key, indices, finish=None, blocked=False):
        text = owner.get(key)
        if (text == "" or (key == "content" and text is None)) and not finish and not blocked:
            return self._between(raw)
        if blocked or (isinstance(text, str) and text):
            before = b""
            if self.kind != "chat":
                before = self._switch(indices)
                if not self.editor:
                    return before + raw
            if blocked or self.editor.skip:
                self.editor.skip = True
                if isinstance(text, str):
                    self.editor.seen += len(text)
                return before + self._flush() + raw
            if not self.held:
                left = self.editor.left
                first = len(self.editor.edits) if self.editor.edits is not None else 0
            value = self.editor.feed(text)
            if not self.held:
                if not self.editor.pending and value == text:
                    return before + raw
                self._held_origin = left, first
            # If a new candidate starts in this delta, the previous word is complete.
            # Release it now so a chain of candidates cannot exhaust the queue.
            if self.held and 0 < len(self.editor.pending) <= len(text):
                ready = "".join(self.ready) + value
                cut = sum(len(e[3][e[4]]) for e in self.held)
                before += self._render(ready[:cut], continuing=True)
                value = ready[cut:]
            self.held.append((raw, raw[: hit.start(1)], frame, owner, key, raw[hit.end(1) :]))
            self.ready.append(value)
            self.signals = 0
            self.size += len(raw)
            if finish or not self.editor.pending:
                return before + self._flush(check=finish == "stop")
            if self.size >= 65536 or len(self.held) >= 32:
                self.fallbacks += 1
                return before + self._flush()
            return before
        return self._flush(check=finish == "stop") + raw

    def _skip_part(self, frame, raw):
        before = self._switch(self._indices(frame))
        if self.editor:
            self.editor.skip = True
        return before + self._flush() + raw

    def feed(self, data, *, eof=False):
        """Handle UTF-8 SSE with one data line per frame. Pass unexpected data through."""
        if self.disabled:
            return data
        # 호출 한 번에 거대한 이벤트나 여러 이벤트가 와도 전부 복제하지 않는다.
        if len(data) > 65536:
            if not self.buf and len(data) > self.limit and not _EVENT_END.search(data, 0, self.limit):
                self.disabled = True
                return self._flush() + data
            pieces = []
            for offset in range(0, len(data), 65536):
                if self.disabled:
                    pieces.append(memoryview(data)[offset:])
                    break
                end = offset + 65536
                pieces.append(self.feed(data[offset:end], eof=eof and end >= len(data)))
            return b"".join(pieces)
        # Only a separator straddling chunks can start before the new data.
        start = max(0, len(self.buf) - 3)
        if self.buf:
            self.buf.extend(data)
            packet = self.buf
        else:
            packet = data
        pos = 0
        out = []
        for cut in _EVENT_END.finditer(packet, start):
            end = cut.end()
            if end - pos > self.limit:
                self.disabled = True
                break
            try:
                out.append(self._event(bytes(packet[pos:end])))
            except _PARSE_ERRORS:
                self.disabled = True
                break
            pos = end
            if self.disabled:
                break
        if len(packet) - pos > self.limit:
            self.disabled = True
        if self.disabled or eof:
            # 전송의 끝만으로 본문이 정상적으로 끝났다고 가정하지 않는다.
            out.append(self._flush(restore=self.kind != "responses"))
            out.append(bytes(packet[pos:]))
            self.buf = bytearray()
        elif pos == len(packet):
            if self.buf:
                self.buf = bytearray()
        elif pos or packet is not self.buf:
            self.buf = bytearray(packet[pos:])
        return b"".join(out)


_SOURCE_WORD = re.compile(r"[A-Za-z]{2,32}|[㐀-䶿一-鿿豈-﫿ぁ-ヿ]{1,16}|[А-яЁё]{2,24}")

# 각 선택지가 한글로 시작하면 정규식 엔진이 첫 글자 집합으로 후보를 거를 수 있다.
# 공통 뒷부분은 컴파일할 때 한 번만 각 앞말에 붙인다.
_EXACT = re.compile(
    r"번역|직역|의역|병기|필사|그대로|복사|맞춤법|띄어쓰기|철자|오탈자|반복해|"
    r"뜻(?:이|을|은)\s*(?:뭐|무엇|알려|궁금|설명|풀이)|옮겨\s*적|원본을?\s*재현|정확히\s*(?:출력|옮겨|베껴)|"
    r"글자\s*수|"
    + "|".join(
        word + suffix
        for words, suffix in (
            ("어휘 단어 표현 용어 외래어 영단어", r"(?:의|가|을|를)?\s*(?:설명|뜻|의미|풀이|예시|예문|알려)"),
            ("무슨 어떤 같은 다른", r"\s*뜻"),
            ("바꾸 고치 수정하 변경하", r"지\s*(?:마|말)"),
            (r"제시한 보여\s*준 적힌 쓰인", r"\s*대로\s*(?:적|쓰|옮|출력)"),
        )
        for word in words.split()
    )
)

_DATA_FORMAT = r"(?:jsonl?|csv|xml|yaml)"
# 영문 지시는 단어 경계에서만, ‘CSV로만’ 등은 앞말과 붙어도 찾는다.
# 첫 글자 검사도 같은 re.I를 써서 유니코드 대소문자 대응을 유지한다.
_NON_PROSE = re.compile(
    r"(?=[a-z])(?:"
    rf"\b(?:(?:{_DATA_FORMAT}|english) only|only (?:valid )?{_DATA_FORMAT}|"
    r"(?:reply|respond|answer|write|output)\s+(?:only\s+)?in\s+(?!korean\b)[a-z]+|"
    rf"(?:return|output|generate|respond|reply|write)\s+(?:(?:in|as)\s+)?(?:valid\s+)?{_DATA_FORMAT}|"
    r"verbatim|transcribe|translate|translation|repeat exactly|copy exactly|as-is)\b|"
    rf"{_DATA_FORMAT}\s*(?:(?:(?:형식|형태)\s*)?(?:으로|로|을|를)\s*"
    r"(?:답해|응답해|작성해|출력해|반환해|보여|줘|주세요)|(?:형식으로|으로|로)?만))|"
    r"코드\s*(?:형식으로|으로|로)?만|원문|영어로|영문으로|일본어로|중국어로|한자로",
    re.I,
)

# 방법을 묻는 ‘응답하는 법’과 구분하도록 명령형 어미나 출력 형식의 명시적 지정을 확인한다.
_FORMAT_NAME = re.compile(rf"(?=[a-z]){_DATA_FORMAT}", re.I)
_OUTPUT_REQUEST = re.compile(
    rf"(?=[a-z])(?<![a-z0-9_]){_DATA_FORMAT}\s*(?:(?:형식|형태)\s*)?(?:으로|로|을|를)\s*"
    r"(?:(?:답변?|응답|작성|출력|반환)(?:하세요|하십시오)|답변해\s*(?:줘|주세요))\b|"
    r"\b(?:응답|답변|출력|결과)(?:(?:\s*(?:형식|형태))?(?:은|는|이|가)\s*"
    rf"{_DATA_FORMAT}\s*(?:(?:형식|형태)\s*)?(?:이어야|여야)\s*(?:합니다|한다|해요)|"
    rf"\s*(?:형식|형태)(?:은|는|이|가)\s*{_DATA_FORMAT}\s*입니다)\b|"
    # 영문은 문장이나 줄의 처음에서만 찾는다. 줄바꿈마다 남은 빈 줄 전체를 다시 읽지 않는다.
    r"(?:^|[.!?。！？:;\r\n])(?![\r\n])[^\S\r\n]*(?:please\s+)?"
    r"(?:(?:respond|reply|answer)\s+with|(?:return|format|output|write)\s+"
    r"(?:(?:the|your)\s+)?(?:results?|response|answer|output)\s+(?:as|in))"
    rf"\s+(?:valid\s+)?{_DATA_FORMAT}(?=[^\S\r\n]*(?:[.!。！,;\r\n]|\Z))",
    re.I,
)

# ‘한 단어로’, ‘구어로’ 등과 구분하고 언어명 뒤에 출력 명령이 있는지 확인한다.
_LANGUAGE_NAME = re.compile(r"프랑스어|스페인어|독일어|포르투갈어|러시아어|베트남어")
_LANGUAGE_SUBJECT = r"답변|응답|출력"
# 각 표지를 리터럴로 시작해 긴 입력에서 첫 글자로 후보를 거를 수 있게 한다.
_LANGUAGE_EXAMPLE = "|".join(
    label + r"\s*[:：]" for label in (r"예(?:문|시)?", "보기", r"등장인물의\s*말", r"주인공의\s*말")
)
_LANGUAGE_START = re.compile(rf"{_LANGUAGE_NAME.pattern}|{_LANGUAGE_SUBJECT}|{_LANGUAGE_EXAMPLE}")
_LANGUAGE_PREFIX = rf"(?:(?:실제\s+)?(?:{_LANGUAGE_SUBJECT})은\s*)?(?:{_LANGUAGE_NAME.pattern})\s*로"
_LANGUAGE_ACTION = r"(?:답변?|대답|응답|작성|출력|설명)"
# 쉼표 앞에는 요청의 어미가, 뒤에는 출력 주어가 있어야 한다. 예문과 자료의 표지는 넘지 않는다.
_LANGUAGE_CLAUSE = re.compile(
    r"[^:：,，.!?。！？]*(?:하고|해\s*(?:줘요?|주세요|주십시오)|하세요|하십시오)\s*[,，]\s*"
    rf"(?=(?:{_LANGUAGE_SUBJECT})은)"
)
_LANGUAGE_STATEMENT = rf"(?:{_LANGUAGE_SUBJECT})\s*언어(?:는|가)\s*(?:{_LANGUAGE_NAME.pattern})\s*입니다"
_LANGUAGE_REQUEST = re.compile(
    # 예문은 표지에 이어진 출력 언어까지만 소비한다. 뒤의 별도 지시는 계속 찾는다.
    rf"\b(?:(?P<example>(?:{_LANGUAGE_EXAMPLE})\s*"
    rf"(?:{_LANGUAGE_PREFIX}|{_LANGUAGE_STATEMENT}|{_LANGUAGE_CLAUSE.pattern}{_LANGUAGE_PREFIX})?)|"
    rf"(?:{_LANGUAGE_PREFIX}(?:\s*만)?\s*(?!\s)"
    rf"(?:{_LANGUAGE_ACTION}?(?:하세요|하십시오)|부탁드립니다|자세하게\s*작성해\s*주세요|"
    # ‘답해’처럼 서술일 수도 있는 짧은 끝맺음은 지시의 맨 끝에서만 인정한다.
    rf"(?:{_LANGUAGE_ACTION}?해|써)(?:\s*(?:줘요?|주세요|주십시오)|(?P<plain>[.!。！]?\s*\Z)))|"
    rf"{_LANGUAGE_STATEMENT})"
    # 인용 부호나 ‘라고’, ‘라는’으로 이어지는 예문은 명령으로 보지 않는다.
    r"(?=[^\S\r\n]*(?:[.!。！](?=\s|\Z)|[\r\n]|\Z)(?!\s*라(?:고|는)\b)))"
)
# ‘입력 언어: 독일어’나 ‘프랑스어로만\n쓰지 마세요’와 구분해 마지막 독립 문장만 허용한다.
_LANGUAGE_BRIEF = re.compile(
    rf"\s*(?:{_LANGUAGE_PREFIX}\s*만|"
    rf"(?:(?:{_LANGUAGE_SUBJECT})\s*)?언어\s*[:：]\s*(?:{_LANGUAGE_NAME.pattern}))"
)
_LANGUAGE_PLEASE = re.compile(
    rf"\s*{_LANGUAGE_PREFIX}(?:\s*만)?\s*(?:(?:{_LANGUAGE_SUBJECT})\s*)?부탁(?:해요?|드립니다)\s*"
)
_LANGUAGE_QUOTE_RUN = {
    mark: re.compile(re.escape(mark) + "+") for mark in sorted(_PAIRED | _PAIRED_END)
}
_LANGUAGE_EMPTY_RUN = {
    opening: re.compile("(?:" + re.escape(opening + closing) + ")+") for opening, closing in
    (("“", "”"), ("‘", "’"), ("「", "」"), ("『", "』"), ("《", "》"), ("〈", "〉"))
}
_LANGUAGE_MARK = re.compile("[" + "".join(_PAIRED | _PAIRED_END) + "'\"]")
_LANGUAGE_UNESCAPED = re.compile(r"(?<!\\)(?:\\\\)*([" + "".join(_PAIRED | _PAIRED_END) + "'\"])")
_LANGUAGE_UNESCAPED_ODD = re.compile(r"(?<!\\)[" + "".join(_PAIRED | _PAIRED_END) + "'\"]")
_LANGUAGE_LABEL = re.compile(rf"\b(?:{_LANGUAGE_EXAMPLE})\s*\Z")
_LANGUAGE_SPEAKER = re.compile(r"\b(?:등장인물|주인공)(?:은|이)\s*\Z")
_LANGUAGE_LENGTH = re.compile(
    r"\s*(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|[1-9][0-9]?)\s*(?:줄로|문장으로|문단으로)"
    r"\s*(?:써|작성해)\s*(?:줘요?|주세요|주십시오)"
)
# 같은 발화의 마지막 언어 지시가 실제 출력을 한국어로 명시한 경우만 앞의 외국어 지시보다 우선한다.
_LANGUAGE_KOREAN = re.compile(
    rf"(?:^|[.!?。！？])\s*실제\s+(?:{_LANGUAGE_SUBJECT})은\s*한국어\s*로(?:\s*만)?"
    r"(?:\s*(?:부탁(?:해요?|드립니다)|(?:답변?해|작성해|써)\s*(?:줘요?|주세요|주십시오)))?"
    rf"(?:[.!。！]{_LANGUAGE_LENGTH.pattern})?[.!。！]?\s*\Z"
)


def _language_ranges(text):
    """닫힌 인용 바깥의 구간을 넘긴다. 닫히지 않은 부분의 지시는 계속 검사한다."""
    if "\\" not in text and "'" not in text and '"' not in text:
        if not any(mark in text for mark in _PAIRED_END):
            yield 0, len(text)
            return
        present = [mark for mark in sorted(_PAIRED) if mark in text]
        if len(present) == 1 and present[0] != "‘":
            opening_mark = present[0]
            closing_mark = _OPEN[opening_mark]
            others = (sorted(_PAIRED | _PAIRED_END))
            if not any(mark in text for mark in others if mark not in (opening_mark, closing_mark)):
                opens = text.count(opening_mark)
                closes = text.count(closing_mark)
                if opens == closes and text.rfind(opening_mark) < text.find(closing_mark):
                    first = text.find(opening_mark)
                    after = text.rfind(closing_mark) + 1
                    if first:
                        yield 0, first
                    yield after, len(text)
                    return
    stack = []
    closed = []
    start = 0

    def process(pos, ch):
        nonlocal start
        closing = stack and _OPEN[text[stack[-1]]] == ch
        if ch in "'’" and pos and text[pos - 1].isascii() and text[pos - 1].isalnum():
            # don't, O’Neill, users'의 아포스트로피로 인용 범위를 만들지 않는다.
            if not closing:
                return None
            if pos + 1 < len(text) and text[pos + 1].isascii() and text[pos + 1].isalnum():
                return None
        if closing:
            opening = stack.pop()
            # 바깥 인용이 닫히기 전까지 완성된 안쪽 인용은 남긴다. 각 구간은 한 번만 합친다.
            if stack:
                while closed and closed[-1][0] > opening:
                    closed.pop()
                closed.append((opening, pos + 1))
            else:
                closed.clear()
                gap = (start, opening) if start < opening else None
                start = pos + 1
                return gap
        elif ch in _PAIRED or ch in "'\"":
            stack.append(pos)
        return None

    escaped = "\\" in text
    direct = False
    if escaped:
        quote_count = sum(text.count(mark) for mark in _PAIRED | _PAIRED_END | {"'", '"'})
        direct = quote_count > 1024
    direct_pattern = _LANGUAGE_UNESCAPED_ODD if "\\\\" not in text else _LANGUAGE_UNESCAPED
    pos = 0
    while True:
        pattern = direct_pattern if direct else _LANGUAGE_MARK
        mark = pattern.search(text, pos)
        if not mark:
            break
        pos = mark.start(1) if direct and pattern.groups else mark.start()
        ch = text[pos]
        if escaped and not direct:
            before = pos
            while before and text[before - 1] == "\\":
                before -= 1
            if (pos - before) % 2:
                pos += 1
                continue
        if ch in _PAIRED:
            if pos + 1 < len(text) and text[pos + 1] == _OPEN[ch]:
                end = _LANGUAGE_EMPTY_RUN[ch].match(text, pos).end()
                if stack:
                    while closed and closed[-1][0] > pos:
                        closed.pop()
                    closed.append((pos, end))
                else:
                    closed.clear()
                    if start < pos:
                        yield start, pos
                    start = end
            else:
                end = _LANGUAGE_QUOTE_RUN[ch].match(text, pos).end()
                stack.extend(range(pos, end))
            pos = end
        elif ch in _PAIRED_END:
            end = _LANGUAGE_QUOTE_RUN[ch].match(text, pos).end()
            if ch == "’":
                for pos in range(pos, end):
                    gap = process(pos, ch)
                    if gap:
                        yield gap
            else:
                count = end - pos
                matching = 0
                index = len(stack) - 1
                while matching < count and index >= 0 and _OPEN[text[stack[index]]] == ch:
                    matching += 1
                    index -= 1
                if matching:
                    opening = stack[-matching]
                    del stack[-matching:]
                    close_end = pos + matching
                    if stack:
                        while closed and closed[-1][0] > opening:
                            closed.pop()
                        closed.append((opening, close_end))
                    else:
                        closed.clear()
                        if start < opening:
                            yield start, opening
                        start = close_end
            pos = end
        else:
            gap = process(pos, ch)
            if gap:
                yield gap
            pos += 1
    for opening, after in closed:
        if start < opening:
            yield start, opening
        start = after
    # 빈 구간이라도 마지막 지시를 판정할 끝 위치를 알린다.
    yield start, len(text)


def _brief_language_request(text, after_quote):
    # 긴 글을 문장마다 복제하지 않고 검사할 범위의 끝만 옮긴다.
    end = len(text.rstrip())
    if end and text[end - 1] in ".!。！":
        end -= 1
        if end and text[end - 1].isspace():
            end = len(text[:end].rstrip())
    # 길이만 정하는 마지막 문장이면 바로 앞의 부탁도 확인한다. 교정 요청이나 인용은 넘지 않는다.
    if text.endswith(("줘", "줘요", "주세요", "주십시오"), 0, end) and "부탁" in text:
        stop = max(text.rfind(mark, 0, end) for mark in ".!?。！？")
        if stop < 0 or text[stop] in "?？" or not _LANGUAGE_LENGTH.fullmatch(text, stop + 1, end):
            return False
        end = stop
        pattern = _LANGUAGE_PLEASE
    elif text.endswith(("만", "어"), 0, end):
        pattern = _LANGUAGE_BRIEF
    elif text.endswith(("부탁해", "부탁해요", "부탁드립니다"), 0, end):
        pattern = _LANGUAGE_PLEASE
    else:
        return False
    start = max(text.rfind(mark, 0, end) for mark in ".!?。！？") + 1
    if "," in text or "，" in text:
        clause = _LANGUAGE_CLAUSE.match(text, start, end)
        if clause:
            start = clause.end()
    # 쉼표 앞의 예문 표지를 먼저 확인한 다음, 인용 뒤에 붙은 독립적인 부탁만 읽는다.
    return pattern.fullmatch(text, max(start, after_quote), end) is not None


def _output_request(text):
    # 형식명이나 언어명이 있는 경우에만 해당 지시의 문맥을 검사한다.
    if _FORMAT_NAME.search(text) and _OUTPUT_REQUEST.search(text):
        return True
    if "어" not in text or not _LANGUAGE_NAME.search(text):
        return False
    # 인용 사이의 명령은 한 번만 확인하고, 마지막 인용 뒤의 명시적 한국어 지시를 우선한다.
    actions = "해" in text or "써" in text or "세요" in text or "시오" in text or "니다" in text
    korean = "실제" in text and "한국어" in text
    command = False
    skip = before_quote = 0
    for start, end in _language_ranges(text):
        if end == len(text):
            # ‘예문: “자료” 프랑스어로만.’에서 낱말 인용은 예문의 끝이 아니다.
            boundary = start
            if before_quote and _LANGUAGE_LABEL.search(text, 0, before_quote):
                if not any(text.find(c, before_quote, start) >= 0 for c in ".!?。！？"):
                    boundary = 0
            if korean and _LANGUAGE_KOREAN.search(text[boundary:]):
                return False
            if command:
                return True
            if "만" in text or ":" in text or "：" in text or "부탁" in text:
                if _brief_language_request(text, boundary):
                    return True
        else:
            before_quote = end
        if not actions or command:
            continue
        # 후보의 시작 위치만 제한한다. 인용 직전의 ‘답해’를 발화 끝으로 간주하지 않는다.
        for word in _LANGUAGE_START.finditer(text, start, end):
            if word.start() < skip:
                continue
            hit = _LANGUAGE_REQUEST.match(text, word.start())
            if not hit:
                continue
            if hit.lastgroup == "example":
                skip = hit.end()
                continue
            if hit.lastgroup == "plain" and _LANGUAGE_SPEAKER.search(text, max(start, skip), hit.start()):
                continue
            if not korean:
                return True
            command = True
            break
    return command


def _plain_history(obj):
    if obj.get("status", "completed") != "completed" or obj.get("error") is not None:
        return False
    # 역할이 없는 짧은 본문 조각은 실제로 들어온 키만 확인한다.
    # 빈 annotations가 있어도 부가 정보 전체를 다시 조회하지 않는다.
    if type(obj) is not dict or "role" in obj or len(obj) > len(_TEXT_META):
        return not _blocked(obj)
    for key in obj:
        if key in _TEXT_META and obj[key]:
            return False
    return True


def _remember_source(content, terms, remaining, *, scope="history", depth=0):
    """연속된 조각과 조각별 원어를 보존하고, 지시 판정에 쓰는 본문만 돌려준다."""
    strict = scope in ("instructions", "user")
    if isinstance(content, str):
        if strict and len(content) > remaining:
            return -1, ""
        text = content[:remaining]
        terms.update(_SOURCE_WORD.findall(text))
        return remaining - len(text), text if strict and not depth else ""
    if not isinstance(content, list):
        return remaining, ""
    prompt = [] if strict and not depth else None
    parts = []

    def finish():
        if parts:
            text = "".join(parts)
            if len(parts) > 1:
                terms.update(_SOURCE_WORD.findall(text))
            if prompt is not None:
                prompt.append(text)
            parts.clear()

    for part in content:
        typ = part.get("type") if isinstance(part, dict) else None
        if typ in ("text", "input_text") or (
            typ == "output_text" and scope == "response_history" and _plain_history(part)
        ):
            text = part.get("text")
        else:
            text = part
        if isinstance(text, str):
            if scope == "results" or not text:
                continue
            if len(text) > remaining:
                if strict:
                    return -1, ""
                text = text[:remaining]
            remaining -= len(text)
            terms.update(_SOURCE_WORD.findall(text))
            parts.append(text)
        else:
            finish()
            # 도구 결과는 각각 별개다. 마지막 발화의 본문을 먼저 센 뒤 남은 범위에서만 읽는다.
            if typ == "tool_result" and scope != "user":
                if depth >= 16:
                    return -1, ""
                remaining, _ = _remember_source(
                    part.get("content"), terms, remaining, scope="instructions" if strict else "history",
                    depth=depth + 1,
                )
                if remaining < 0:
                    return -1, ""
        if not remaining and not strict:
            break
    finish()
    return remaining, "".join(prompt) if prompt is not None else ""


def _protect_instructions(contents, terms):
    messages = []
    remaining = 4096
    for content in contents:
        remaining, text = _remember_source(content, terms, remaining, scope="instructions")
        if remaining < 0:
            return False
        if text:
            # 앞 지시의 마침표 유무와 관계없이 새 지시의 첫 문장을 판정한다.
            if _output_request(text):
                return False
            messages.append(text)
    if not messages:
        return True
    text = " ".join(messages)
    return not (_NON_PROSE.search(text) or _EXACT.search(text))


def review_for(kind, request, *, keep=()):
    """Return a per-request reviewer for Korean prose, or None for a bypass.

    Call only for user-facing prose. The request alone cannot identify
    every translation, literal, structured or mixed-language task.
    """
    if kind not in ("chat", "messages", "responses"):
        raise ValueError("Expected chat, messages or responses")
    if (
        not isinstance(request, dict)
        or request.get("n", 1) != 1
        or request.get("korean_filter") is False
        or request.get("korean_prose") is False
        or str(request.get("response_language", "ko")).lower() != "ko"
        or request.get("response_format") not in (None, {}, {"type": "text"})
        or any(
            request.get(k)
            for k in (
                "logit_bias",
                "logprobs",
                "top_logprobs",
                "grammar",
                "json_schema",
                "json_mode",
                "guided_json",
                "guided_grammar",
                "structured_outputs",
                "output_format",
                "output_config",
                "include",
                "echo",
                "continue_final_message",
            )
        )
        or request.get("add_generation_prompt") is False
        or (kind == "responses" and request.get("text") not in (None, {}, {"format": {"type": "text"}}))
    ):
        return None
    messages = request.get("input" if kind == "responses" else "messages")
    if kind == "responses" and isinstance(messages, str):
        messages = [{"role": "user", "content": messages}]
    if not isinstance(messages, list):
        return None
    if messages and isinstance(messages[-1], dict) and messages[-1].get("role") == "assistant":
        return None
    instructions = request.get("instructions" if kind == "responses" else "system")
    terms = set(keep)
    directives = (msg.get("content") for msg in messages
                  if isinstance(msg, dict) and msg.get("role") in ("system", "developer"))
    if not _protect_instructions(chain((instructions,), directives), terms):
        return None
    # Examine the most recent user turn first. Tool output cannot by itself
    # select a language. Include only a bounded sample of source terms.
    remaining = 32768

    for i in range(len(messages) - 1, -1, -1):
        msg = messages[i]
        if (not isinstance(msg, dict) or msg.get("role") != "user"
                or msg.get("type") == "function_call_output"):
            continue
        texts = msg.get("content")
        if not isinstance(texts, (str, list)):
            return None
        remaining, turn = _remember_source(texts, terms, remaining, scope="user")
        if remaining < 0:
            return None
        if not turn or turn.isspace():
            continue
        if _NON_PROSE.search(turn) or _EXACT.search(turn) or _output_request(turn):
            return None
        if "response_language" not in request and not re.search("[가-힣]", turn):
            return None
        break
    else:
        return None
    for j in range(len(messages) - 1, max(-1, i - 5), -1):
        if not remaining:
            break
        msg = messages[j]
        if not isinstance(msg, dict):
            continue
        if msg.get("type") == "function_call_output":
            remaining, _ = _remember_source(msg.get("output"), terms, remaining)
        elif msg.get("role") in ("user", "tool", "assistant"):
            if j >= i and msg.get("role") == "user":
                if isinstance(msg.get("content"), list):
                    remaining, _ = _remember_source(msg["content"], terms, remaining, scope="results")
            elif (kind == "responses" and j < i and msg.get("role") == "assistant"
                  and msg.get("type") == "message" and _plain_history(msg)):
                # 이전 답변의 본문만 원어로 읽는다. 중첩된 도구 결과에는 이 범위를 넘기지 않는다.
                remaining, _ = _remember_source(msg.get("content"), terms, remaining, scope="response_history")
            else:
                remaining, _ = _remember_source(msg.get("content"), terms, remaining)
        if remaining < 0:
            return None
    return ProseReview(kind, terms)
