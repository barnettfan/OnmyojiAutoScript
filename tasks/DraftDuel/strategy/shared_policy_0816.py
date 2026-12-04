"""`live-816-gen3@0.0.816` 协同对弈策略快照。

数据由用户提供的“协同对弈_0.0.816_gen3_选卡与上阵策略分享包”整理。
这是选卡和上阵评分的首要依据；旧图鉴和本地战绩仅在这份快照没有覆盖
某张新卡时才作为回退信息。
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import re
from typing import Iterable


VERSION = 'live-816-gen3@0.0.816'


@dataclass(frozen=True)
class CardPolicy:
    score: float
    tier: str
    soul: str


# name | model score | tier | best official-template soul
# Keep this source snapshot in the repository: the runtime must not depend on a
# user's Download directory.
_CARD_ROWS = """
歌留多|1.803|T0|海月火玉
流光追月神|0.986|T0|镜姬
化鲸|0.854|T0|镜姬
蚀月吸血姬|0.801|T0|贝吹坊
神无月|0.801|T0|招财猫
不见岳|0.788|T0|招财猫
鬼童丸|0.749|T0|雪幽魂
山风|0.742|T0|伤魂鸟
福悦座敷童子|0.697|T0|招财猫
薰|0.670|T0|地藏像
思金神|0.667|T0|镜姬
麓铭大岳丸|0.611|T0|网切
青行灯|0.587|T0|遗念火
聆海金鱼姬|0.549|T0|珍珠
因幡辉夜姬|0.548|T0|被服
泷|0.545|T0|木魅
天井下|0.536|T0|地藏像
匣中少女|0.534|T0|蚌精
灼华桃花妖|0.533|T0|珍珠
龙吟铃鹿御前|0.531|T0|针女
追月神|0.497|T0|薙魂
铃彦姬|0.487|T0|日女巳时
云间不见岳|0.483|T0|木魅
神启荒|0.474|T1|日女巳时
鲸汐千姬|0.473|T1|钓瓶火
惠比寿|0.464|T1|三味
大岳丸|0.458|T1|雪幽魂
辉夜姬|0.424|T1|木魅
天火命铃彦姬|0.409|T1|木魅
晨晖惠比寿|0.408|T1|应声虫
大夜摩天阎魔|0.403|T1|遗念火
祸津神|0.390|T1|遗念火
茨木童子|0.386|T1|轮入道
鬼金羊|0.384|T1|火灵
心狩鬼女红叶|0.381|T1|狰
市加美|0.370|T1|蚌精
纺愿缘结神|0.358|T1|招财猫
夏目&猫老师|0.353|T1|地藏像
阿修罗|0.352|T1|伤魂鸟
时曜泷夜叉姬|0.336|T1|隐念
修罗鬼童丸|0.334|T1|招财猫
鬼切|0.325|T1|伤魂鸟
千姬|0.319|T1|镇墓兽
孔雀明王|0.318|T1|共潜
骁浪荒川之主|0.317|T1|破势
初音未来|0.300|T1|火灵
萤草|0.299|T1|狰
椒图|0.298|T1|镜姬
桃花妖|0.293|T1|地藏像
遥念烟烟罗|0.289|T1|钟灵
梦引蝴蝶精|0.285|T1|珍珠
天剑韧心鬼切|0.284|T1|青女房
葛叶|0.279|T1|伤魂鸟
浮世青行灯|0.270|T1|恶楼
夜溟彼岸花|0.263|T1|针女
龙珏|0.255|T1|三味
李小狼|0.254|T1|三味
渺念萤草|0.250|T1|狂骨
久次良|0.248|T1|招财猫
不知火|0.246|T2|幽谷响
黑童子|0.245|T2|针女
鬼王酒吞童子|0.240|T2|镇墓兽
猫川|0.231|T2|狂骨
神堕八岐大蛇|0.228|T2|伤魂鸟
兵俑|0.225|T2|贝吹坊
神酿星熊童子|0.216|T2|镜姬
季|0.213|T2|钟灵
寻森小鹿男|0.209|T2|招财猫
封阳君|0.204|T2|镜姬
言灵|0.194|T2|涂佛
缘结神|0.193|T2|火灵
清姬|0.189|T2|雪幽魂
饭笥|0.184|T2|雪幽魂
鲤鱼精|0.182|T2|火灵
灵海蝶|0.178|T2|火灵
玉藻前|0.176|T2|伤魂鸟
木之本樱|0.169|T2|雪幽魂
绘世花鸟卷|0.167|T2|镜姬
童女|0.165|T2|珍珠
大天狗|0.163|T2|日女巳时
梦寻山兔|0.163|T2|招财猫
御怨般若|0.162|T2|镇墓兽
食灵|0.159|T2|涂佛
心友犬神|0.148|T2|雪幽魂
食发鬼|0.145|T2|魅妖
花鸟卷|0.142|T2|针女
一目连|0.142|T2|木魅
炼狱茨木童子|0.139|T2|狂骨
樱花妖|0.137|T2|火灵
初翎山风|0.130|T2|破势
梦山白藏主|0.128|T2|镜姬
虫师|0.119|T2|珍珠
夜刀神|0.118|T2|遗念火
妖刀姬·绯夜猎刃|0.116|T2|狰
蜜桃&芥子|0.097|T2|火灵
雪御前|0.089|T2|隐念
缚骨清姬|0.080|T2|蝠翼
镰鼬|0.070|T2|遗念火
日和坊|0.069|T2|火灵
八岐大蛇|0.067|T2|伤魂鸟
晴思日和坊|0.061|T2|珍珠
般若|0.057|T2|魅妖
神乐&定春|0.044|T2|木魅
荒骷髅|0.043|T2|木魅
雪童子|0.042|T2|雪幽魂
慧明灯|0.039|T2|钓瓶火
巡音流歌|0.037|T2|遗念火
嘴平伊之助|0.032|T2|针女
紧那罗|0.030|T2|招财猫
入内雀|0.028|T2|招财猫
镜音铃·连|0.023|T2|木魅
苍风一目连|0.022|T2|破势
姑获鸟|0.010|T2|日女巳时
天照|0.010|T2|网切
海忍|0.008|T2|招财猫
本真三尾狐|-0.004|T2|网切
纸舞|-0.010|T2|火灵
灶门祢豆子|-0.011|T2|魅妖
白藏主|-0.011|T2|被服
平将门|-0.012|T3|网切
空相面灵气|-0.012|T3|招财猫
百目鬼|-0.013|T3|雪幽魂
帝释天|-0.016|T3|招财猫
小鹿男|-0.020|T3|招财猫
闻人翊悬|-0.022|T3|伤魂鸟
朽木露琪亚|-0.029|T3|雪幽魂
络新妇|-0.031|T3|火灵
山兔|-0.035|T3|木魅
酒吞童子|-0.037|T3|地藏像
铃鹿御前|-0.040|T3|针女
待宵姑获鸟|-0.045|T3|破势
饴细工|-0.050|T3|招财猫
犬神|-0.055|T3|狰
卑弥呼|-0.056|T3|火灵
烟烟罗|-0.058|T3|针女
食梦貘|-0.060|T3|地藏像
月读|-0.063|T3|日女巳时
座敷童子|-0.064|T3|蚌精
泷夜叉姬|-0.067|T3|日女巳时
吸血姬|-0.070|T3|伤魂鸟
彼岸花|-0.073|T3|伤魂鸟
鬼使白|-0.085|T3|魅妖
雪女|-0.087|T3|魅妖
蝴蝶精|-0.093|T3|珍珠
雨女|-0.095|T3|木魅
寻香行|-0.097|T3|贝吹坊
小袖之手|-0.098|T3|招财猫
御馔津|-0.100|T3|破势
赤影妖刀姬|-0.100|T3|网切
鬼女红叶|-0.103|T3|心眼
数珠|-0.104|T3|遗念火
管狐|-0.108|T3|网切
坂田银时|-0.110|T3|青女房
巫蛊师|-0.111|T3|破势
妙主九命猫|-0.112|T3|木魅
荒|-0.118|T3|伤魂鸟
伊邪那美|-0.123|T3|钓瓶火
蝉冰雪女|-0.125|T3|招财猫
独眼小僧|-0.132|T3|木魅
我妻善逸|-0.135|T3|贝吹坊
影鳄|-0.137|T3|木魅
两面佛|-0.138|T3|招财猫
禅心云外镜|-0.140|T3|遗念火
灶门炭治郎|-0.143|T3|针女
星熊童子|-0.147|T3|火灵
鸦天狗|-0.153|T3|伤魂鸟
古笼火|-0.159|T3|木魅
白童子|-0.160|T3|招财猫
蟹姬|-0.161|T3|伤魂鸟
迦楼罗|-0.162|T3|雪幽魂
入殓师|-0.171|T3|针女
一反木绵|-0.172|T3|针女
杀生丸|-0.174|T3|青女房
童男|-0.174|T3|镜姬
跳跳妹妹|-0.174|T3|针女
山童|-0.175|T3|魅妖
丑时之女|-0.187|T3|木魅
粉婆婆|-0.190|T3|兵主部
稻荷神御馔津|-0.190|T4|魅妖
青坊主|-0.200|T4|伤魂鸟
卖药郎|-0.203|T4|伤魂鸟
孟婆|-0.207|T4|火灵
川猿|-0.209|T4|火灵
青蛙瓷器|-0.210|T4|镇墓兽
瑶音紧那罗|-0.215|T4|狰
盗人神|-0.222|T4|火之车
首无|-0.223|T4|伤魂鸟
判官|-0.228|T4|网切
云外镜|-0.228|T4|招财猫
烬天玉藻前|-0.232|T4|网切
傀儡师|-0.233|T4|破势
武士之灵|-0.239|T4|破势
荒川之主|-0.239|T4|网切
小松丸|-0.242|T4|火灵
须佐之男|-0.251|T4|狰
海坊主|-0.264|T4|雪幽魂
三尾狐|-0.270|T4|伤魂鸟
鬼使黑|-0.278|T4|破势
天逆每|-0.294|T4|木魅
妖琴师|-0.300|T4|招财猫
犬夜叉|-0.302|T4|伤魂鸟
风狸|-0.302|T4|伤魂鸟
书翁|-0.303|T4|招财猫
跳跳哥哥|-0.313|T4|木魅
九命猫|-0.317|T4|伤魂鸟
阎魔|-0.319|T4|招财猫
河童|-0.319|T4|破势
黑崎一护|-0.330|T4|破势
觉|-0.330|T4|破势
铁鼠|-0.332|T4|破势
阿香|-0.341|T4|木魅
鸩|-0.355|T4|狰
垢尝|-0.357|T4|三味
面灵气|-0.358|T4|伤魂鸟
夜叉|-0.359|T4|网切
狸猫|-0.361|T4|木魅
以津真天|-0.362|T4|伤魂鸟
万年竹|-0.365|T4|招财猫
少羽大天狗|-0.369|T4|针女
弈|-0.373|T4|针女
二口女|-0.380|T4|针女
骨女|-0.401|T4|伤魂鸟
人面树|-0.419|T4|伤魂鸟
桔梗|-0.424|T4|青女房
金鱼姬|-0.428|T4|涂佛
妖狐|-0.460|T4|伤魂鸟
跳跳弟弟|-0.462|T4|薙魂
鬼灯|-0.465|T4|招财猫
猫掌柜|-0.470|T4|针女
妖刀姬|-0.479|T4|伤魂鸟
白狼|-0.496|T4|破势
兔丸|-0.505|T4|招财猫
申屠子夜|-0.540|T4|伤魂鸟
於菊虫|-0.555|T4|针女
蝎女|-0.586|T4|伤魂鸟
奴良陆生|-0.590|T4|狰
饿鬼|-0.657|T4|针女
凤凰火|-0.720|T4|招财猫
"""

# The exported material uses several display names that differ from this
# repository's OCR/catalogue names.
NAME_ALIASES = {
    '萤草': '莹草', '夏目&猫老师': '夏目猫老师', '蜜桃&芥子': '蜜桃芥子',
    '晴思日和坊': '情思日和坊', '神乐&定春': '神乐定春', '镜音铃·连': '镜音铃连',
    '晨晖惠比寿': '晨辉惠比寿', '弈': '奕',
}


def canonical_name(name: str) -> str:
    return NAME_ALIASES.get(name, name)


def _read_cards() -> dict[str, CardPolicy]:
    result = {}
    for row in _CARD_ROWS.splitlines():
        if not row.strip():
            continue
        name, score, tier, soul = row.split('|')
        result[canonical_name(name)] = CardPolicy(float(score), tier, soul)
    return result


CARDS = _read_cards()

# 04_机制标签与御魂分类表.json.  These sets are deliberately independent of
# the older catalogue role text, which is not always current for 0.0.816.
FIRE_PROVIDERS = frozenset(map(canonical_name, (
    '座敷童子', '青行灯', '惠比寿', '古笼火', '辉夜姬', '追月神', '薰', '天井下',
    '千姬', '因幡辉夜姬', '流光追月神', '鲸汐千姬', '福悦座敷童子', '晨晖惠比寿',
    '鬼金羊', '云间不见岳', '神无月', '思金神',
)))
PURE_FIRE = frozenset(map(canonical_name, (
    '座敷童子', '辉夜姬', '追月神', '薰', '天井下', '千姬', '因幡辉夜姬',
    '流光追月神', '福悦座敷童子', '神无月', '思金神',
)))
REALM_USERS = frozenset(map(canonical_name, (
    '辉夜姬', '帝释天', '绘世花鸟卷', '因幡辉夜姬', '月读', '鲸汐千姬', '祸津神',
)))
FIRE_REALM_USERS = frozenset(map(canonical_name, ('辉夜姬', '因幡辉夜姬', '鲸汐千姬')))
SUMMON_SLOT_USERS = frozenset(map(canonical_name, ('跳跳妹妹', '丑时之女', '惠比寿', '千姬', '猫川', '雪御前')))
TEMPO_USERS = frozenset(map(canonical_name, (
    '孟婆', '食发鬼', '山兔', '妖琴师', '两面佛', '小鹿男', '镰鼬', '兔丸', '追月神',
    '数珠', '蜜桃&芥子', '面灵气', '天井下', '稻荷神御馔津', '久次良', '鬼王酒吞童子',
    '聆海金鱼姬', '缘结神', '帝释天', '空相面灵气', '梦寻山兔', '流光追月神',
    '寻森小鹿男', '纺愿缘结神', '初音未来', '福悦座敷童子', '晨晖惠比寿', '卑弥呼',
    '灼华桃花妖',
)))
PROTECTION_USERS = frozenset(map(canonical_name, (
    '桃花妖', '鲤鱼精', '童男', '童女', '椒图', '萤草', '蝴蝶精', '樱花妖', '惠比寿',
    '一目连', '花鸟卷', '匣中少女', '日和坊', '薰', '虫师', '蜜桃&芥子', '白藏主',
    '苍风一目连', '鬼王酒吞童子', '聆海金鱼姬', '缘结神', '入内雀', '绘世花鸟卷',
    '饴细工', '不见岳', '灵海蝶', '禅心云外镜', '纺愿缘结神', '渺念萤草', '泷',
    '晨晖惠比寿', '祸津神', '夏目&猫老师', '晴思日和坊', '云间不见岳', '梦引蝴蝶精',
    '梦山白藏主', '灼华桃花妖',
)))

# 02_功能闭环与翻牌针对手册.md: Top 25 positive pair effects and
# Top 15 negative/overlapping pair effects.  Values are scaled by pair_score.
POSITIVE_PAIRS = {
    frozenset(pair): value for pair, value in (
        (('福悦座敷童子', '云间不见岳'), .3639), (('椒图', '歌留多'), .3505),
        (('化鲸', '不见岳'), .3018), (('骁浪荒川之主', '蚀月吸血姬'), .2745),
        (('龙吟铃鹿御前', '思金神'), .2728), (('茨木童子', '神无月'), .2541),
        (('心狩鬼女红叶', '歌留多'), .2520), (('浮世青行灯', '思金神'), .2262),
        (('骁浪荒川之主', '慧明灯'), .2220), (('炼狱茨木童子', '思金神'), .2166),
        (('青行灯', '龙珏'), .2162), (('饭笥', '灼华桃花妖'), .2159),
        (('追月神', '天火命铃彦姬'), .2154), (('流光追月神', '天火命铃彦姬'), .2152),
        (('辉夜姬', '夏目猫老师'), .2146), (('梦引蝴蝶精', '思金神'), .2131),
        (('茨木童子', '薰'), .2131), (('晨辉惠比寿', '时曜泷夜叉姬'), .2128),
        (('薰', '时曜泷夜叉姬'), .2091), (('座敷童子', '歌留多'), .2087),
        (('化鲸', '修罗鬼童丸'), .2065), (('聆海金鱼姬', '鬼金羊'), .2053),
        (('山风', '神无月'), .2045), (('夜溟彼岸花', '思金神'), .2006),
        (('匣中少女', '天火命铃彦姬'), .1988),
    )
}
NEGATIVE_PAIRS = {
    frozenset(pair): value for pair, value in (
        (('流光追月神', '鲸汐千姬'), -.2760), (('骁浪荒川之主', '神无月'), -.2432),
        (('因幡辉夜姬', '鬼金羊'), -.2373), (('追月神', '薰'), -.2339),
        (('追月神', '因幡辉夜姬'), -.2222), (('辉夜姬', '薰'), -.2170),
        (('薰', '铃彦姬'), -.2096), (('莹草', '匣中少女'), -.2042),
        (('不见岳', '流光追月神'), -.2026), (('茨木童子', '葛叶'), -.2006),
        (('千姬', '猫川'), -.1996), (('龙吟铃鹿御前', '灼华桃花妖'), -.1951),
        (('不见岳', '妖刀姬·绯夜猎刃'), -.1951), (('匣中少女', '灼华桃花妖'), -.1949),
        (('辉夜姬', '神无月'), -.1923),
    )
}


def card(name: str) -> CardPolicy | None:
    return CARDS.get(canonical_name(name))


def tier(name: str) -> str | None:
    row = card(name)
    return row.tier if row else None


def base_score(name: str) -> float | None:
    row = card(name)
    return row.score if row else None


def preferred_soul(name: str) -> str | None:
    row = card(name)
    return row.soul if row else None


def role_tags(name: str) -> set[str]:
    """Return only the role tags explicitly backed by the shared package."""
    name = canonical_name(name)
    tags = set()
    if name in FIRE_PROVIDERS:
        tags.add('fire')
    if name in TEMPO_USERS:
        tags.add('tempo')
    if name in PROTECTION_USERS:
        tags.add('sustain')
    return tags


def hard_conflict(names: Iterable[str]) -> str | None:
    names = tuple(map(canonical_name, names))
    if len(SUMMON_SLOT_USERS.intersection(names)) > 1:
        return '召唤物占格冲突'
    if len(FIRE_REALM_USERS.intersection(names)) > 1:
        return '双火幻境互顶'
    return None


def composition_counts(names: Iterable[str]) -> Counter:
    names = tuple(map(canonical_name, names))
    return Counter(
        fire=sum(name in FIRE_PROVIDERS for name in names),
        pure_fire=sum(name in PURE_FIRE for name in names),
        protection=sum(name in PROTECTION_USERS for name in names),
        tempo=sum(name in TEMPO_USERS for name in names),
        summon=sum(name in SUMMON_SLOT_USERS for name in names),
        realm=sum(name in REALM_USERS for name in names),
        fire_realm=sum(name in FIRE_REALM_USERS for name in names),
    )


def pair_score(names: Iterable[str]) -> float:
    names = frozenset(map(canonical_name, names))
    # The report's fitted pair weights are deliberately lower than absolute
    # card values, but remain stronger than the retired hand-maintained pairs.
    return 35.0 * sum(value for pair, value in {**POSITIVE_PAIRS, **NEGATIVE_PAIRS}.items()
                      if pair <= names)


def composition_score(names: Iterable[str]) -> float:
    """Report-backed soft limits, excluding the two hard conflicts above."""
    counts = composition_counts(names)
    score = 0.0
    # The six-person optimum is 1--2 fire, 2--3 damage cores, 1--2 protect,
    # and 1--2 tempo.  Damage-core counting still comes from the local card
    # catalogue because the shared package only publishes a structured list
    # for the other three role groups.
    if counts['pure_fire'] >= 3:
        # The source's measured replacement penalty is -12pp for a third
        # pure-fire slot.  Scale subsequent redundant slots the same way.
        score -= 12.0 * (counts['pure_fire'] - 2)
    if counts['realm'] >= 2:
        score -= 8.0 * (counts['realm'] - 1)
    if counts['protection'] >= 4:
        score -= 14.0 * (counts['protection'] - 3)
    return score


def template_score(name: str, soul: str | None) -> float:
    """Prefer the source's best official template without rejecting a card."""
    wanted = preferred_soul(name)
    if not wanted or not soul:
        return 0.0
    compact = re.sub(r'[·・\s]', '', soul)
    wanted_compact = re.sub(r'[·・\s]', '', wanted)
    return 8.0 if compact == wanted_compact else -3.0
