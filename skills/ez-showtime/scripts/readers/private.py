"""What in a text is private by its shape or by the words around it: numbers, accounts, addresses, codes, names."""
import functools
import re
import unicodedata

MASK = "•"

SENSITIVE = re.compile(r"(姓名|客戶|顧客|聯絡人|收件|寄件|員工|會員|學生|病患|病歷|家長|電話|手機|地址|住址|聯絡方式|信箱|郵件|身分證|身份證|護照|統編|統一編號|出生|帳號|帳戶|卡號|密碼|生日|薪資|薪水|月薪|底薪|年薪|薪酬|工資|獎金"
                       r"|負責人|申請人|業務員|經手人|承辦人|窗口|戶名)(?!人?數)|^(業務|行動)$"
                       r"|(?<![a-z])(?<!number of )(e-?mail|customer|client|contact|employee|member|patient|phone|mobile|tel|address|passport|account"
                       r"|password|birthday|birth ?date|date of birth|full ?name|ssn|iban|salary|wage)(e?s)?(?![a-z])(?![ _-]*count)", re.I)
PRIVATE = re.compile(r"""[\w.+-]+@[\w-]+\.[\w.-]+ | (?<!\d)09\d\d(?:GAP|/)?\d{3}(?:GAP|/)?\d{3}(?!\d) | (?<![\d.-])(\(0\d{1,2}\)[ ]?|0\d{1,2}GAP)\d{3,4}GAP?\d{3,4}(?!\d)
    | \+\d[\d() -]{6,16}\d | (?<![A-Za-z0-9])[A-Za-z][1289]\d{8}(?!\d) | (?P<bare>(?<![A-Za-z\d.,])0[2-8]\d{7,8}(?![\d.]))
    | (?P<card>(?<![\d.])(\d{13,19}|\d{4}(?P<four>[- ])\d{4}(?P=four)\d{4}(?P=four)\d{1,7}|\d{4}(?P<six>[- ])\d{6}(?P=six)\d{5})(?![\d.]))"""
                     .replace("GAP", r"[-.\u2010-\u2015 ]"), re.X)


def readable(text):
    """The text with its full-width letters, digits and signs as plain ones."""
    return text if text.isascii() else unicodedata.normalize("NFKC", text)


BESIDE = re.compile(r"(名稱|姓|名|人|者|聯絡|通訊|公司|住家|家用|戶籍|緊急|行動|市內|字號|號碼|編號|代號|name|person|number|no|id|code|[\W_])*", re.I)
SAID = re.compile(rf"(?:{SENSITIVE.pattern})[^\s:：,，;；]{{0,8}}\s*[:：]\s*(?P<told>[^,，;；]+?)(?=\s+[^\s:：]{{1,8}}[:：]|\s*[,，;；]|\s*$)"
                  r"|(?:薪|工資|獎金)[^\s\d]{0,3}\s*(?P<pay>\d[\d,]{2,})", re.I)


def folded(header):
    """A header without the blanks inside Chinese words and without its colon."""
    return re.sub(r"(?<![!-~])\s+|\s+(?![!-~])", "", readable(header)).rstrip(":").strip()


@functools.lru_cache(None)
def sensitive(header):
    return bool(SENSITIVE.search(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", folded(header))))


@functools.lru_cache(None)
def is_label(value):
    """Is this whole text the header of personal data, and nothing more?"""
    return isinstance(value, str) and len(value) < 30 and sensitive(value) and bool(BESIDE.fullmatch(SENSITIVE.sub("", folded(value))))


def is_card(text):
    digits = [int(ch) for ch in reversed(text) if ch.isdigit()]
    return sum(d if n % 2 == 0 else sum(divmod(2 * d, 10)) for n, d in enumerate(digits)) % 10 == 0


def shaped(plain):
    """(start, end, whether it is a bare row of digits) of everything that is private by its shape or by the label before it."""
    for found in PRIVATE.finditer(plain):
        if not found["card"] or is_card(found["card"]):
            yield *found.span(), bool(found["bare"])
    for found in SAID.finditer(plain):
        yield *found.span("told" if found["told"] else "pay"), False


def private_in(text, typed=True):
    """Does the text hold something private? A bare row of digits is a landline only when it was typed as text."""
    return any(typed or not bare for *_, bare in shaped(readable(text))) or any(True for _ in giving_away(text, long=False))


def mask_private(text):
    plain = readable(text)
    spans = [*((a, b) for a, b, _ in shaped(plain)), *giving_away(plain, long=False)]
    if not spans:
        return text
    out = [*plain]
    for a, b in spans:
        out[a:b] = MASK * (b - a)
    return "".join(out)


SURNAMES = "陳林黃張李王吳劉蔡楊許鄭謝洪郭邱曾廖賴徐周葉蘇莊呂江何蕭羅高潘簡朱鍾彭游詹胡施沈余盧梁趙顏柯翁魏孫戴范方宋鄧杜傅侯曹薛丁卓馬董唐藍石蔣古紀姚連歐程湯姜田康鄒白尤巫韓龔嚴袁金童陸夏柳邵"
FAMILY = rf"(?:歐陽|司馬|上官|諸葛|司徒|夏侯|皇甫|張簡|范姜|[{SURNAMES}])"
LATIN_NAME = r"(?-i:[A-Z][a-z]+(?:\s[A-Z][a-z]+)?)"
COUNTED = r"(?!\d+\s*(?:[個位分秒次年月日天週人元塊種步歲杯碼家間]|%))"
PLACE = r"(?:\d+|[一二三四五六七八九十百]+)"
SECRET = re.compile(rf"(?:帳號|帳戶|戶頭|密碼|驗證碼|認證碼|卡號|護照|車牌|車號|身分證|統編|統一編號|分機|安全碼|[三四五]碼)(?:[^，。！？!?a-z\d]{{0,8}}?{COUNTED}(?P<code>[a-z\d].*)"
                    r"|(?:號碼|字號|號)?\s*(?:就是|是|叫做|叫|為|設成|改成|[:：=])了?\s*(?P<told>\S.*))"
                    r"|(?<![a-z])(?:password|passcode|pw|passport|(?-i:PIN)|user\s?name|login|account)(?:\s(?:number|code|id))?(?:\s*(?:\b(?:is|was)\b|['’]s\b|[:=])\s*(?P<said>\S.*)|\s+(?P<token>(?=\S*[\d_])\S.*))"
                    r"|(?:微信|(?<![a-z])(?-i:LINE|Line(?=\s*(?:ID|是|[:：]))|IG|Instagram|Telegram|WeChat)(?![a-z]))(?:\s*(?:帳號|號|ID|搜尋))*(?:\s*(?:是|叫|為|[:：=]|is\b)\s*(?P<user>[\w.@-].*)|\s*(?P<nick>(?=[\w.@-]*[a-z])(?=[\w.@-]*[\d_.])[\w.@-]+))", re.I | re.A)
TELLING = re.compile(rf"(?P<lane>[\u4e00-\u9fff]{{1,6}}[路街道](?:\s*{PLACE}\s*段)?\s*{PLACE}\s*巷(?:\s*{PLACE}\s*弄)?(?!\s*[\d一二三四五六七八九十弄]))"
                     rf"|(?P<place>[\u4e00-\u9fff]{{1,6}}[路街道巷弄](?:\s*{PLACE}\s*[段巷弄])*\s*{PLACE}(?:\s*[-之]\s*{PLACE})?\s*號(?!出口|公車|月台|線|店)(?:\s*{PLACE}\s*樓)?)"
                     r"|(?P<street>\b\d+[A-Z]?\s+(?-i:(?:[A-Z][a-z]+\s+){1,3}(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Drive|Dr|Boulevard|Blvd))\b)"
                     r"|(?P<house>\bNo\.?\s*\d+,.{0,60}?(?-i:Road|Rd|Street|St|Avenue|Ave|Lane)\b)|(?P<spoken>[零〇一二三四五六七八九](?:[\s、，,.-]{0,2}[零〇一二三四五六七八九]){6,})"
                     r"|(?<![\d.])(?!(?:19|20)\d\d(?P<sep>[-/.]?)(?:0?[1-9]|1[0-2])(?P=sep)(?:0?[1-9]|[12]\d|3[01])(?!\d))(?!\d{1,3}(?:,\d{3})+(?!\d))(?!(?:19|20)\d\d\s+(?:19|20)\d\d(?!\d))"
                     r"(?P<number>\+?\d(?:[\s,.()-]{0,2}\d){5,}(?!\d|\s*(?:元|塊|人|公|%))|0\d{3,})"
                     r"|生日\D{0,3}(?P<birth>(?:\d+\s*[/.年月日-]?\s*){2,3})"
                     rf"|我是(?!高中)(?P<self>{FAMILY}[\u4e00-\u9fff]{{1,2}})(?=$|[，,。.！!、\s])|(?:我|名字|本名|[，,、]\s?)叫(?P<called>{FAMILY}[\u4e00-\u9fff]{{2}})"
                     rf"|(?:我叫|我的名字是|本名|my name is|I['’]m|I am|this is)\s?(?P<name>[\u4e00-\u9fff]{{2,4}}(?=$|[，,。.！!、\s])|{LATIN_NAME})", re.I | re.A)

ANNOUNCING = re.compile(r"(?:是|叫|為|碼|號|戶|[:：=]|LINE|IG|ID|\bis|\bwas|password|account)\s*$", re.I)


def flat(text):
    """Full-width digits and letters as the usual ones, character by character."""
    return "".join(plain if len(plain := unicodedata.normalize("NFKC", one)) == 1 else one for one in text)


def giving_away(said, patterns=(SECRET, TELLING), long=True):
    """(start, end) of everything in a text that tells a code, a number, an address or a name, also over a blank inside a Chinese word. Any `long` row of digits counts, unless the text comes from a table."""
    plain = flat(said)
    blanks = {n for found in re.finditer(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", plain) for n in range(*found.span())}
    whole = [n for n in range(len(plain)) if n not in blanks]
    for places in [range(len(plain))] + [whole] * bool(blanks):
        text = "".join(plain[n] for n in places)
        for pattern in patterns:
            for found in pattern.finditer(text):
                name = next(name for name in pattern.groupindex if name != "sep" and found[name])
                if long or name not in ("number", "spoken"):
                    a, b = found.span(name)
                    yield places[a], places[b - 1] + 1


def masked_words(lines):
    """What the subtitles may tell; a text that runs over into the next one is looked at as a whole."""
    out = []
    for said in lines:
        out.append([*said])
        for a, b in [*((a, b) for a, b, _ in shaped(flat(said))), *giving_away(said)]:
            out[-1][a:b] = MASK * (b - a)
    for i, (said, after) in enumerate(zip(lines, lines[1:])):
        edge = len(said) + 1
        for a, b in giving_away(f"{said} {after}", (SECRET, TELLING) if ANNOUNCING.search(said) else (TELLING,)):
            if a <= edge < b:
                out[i][a:] = MASK * (len(said) - a)
                out[i + 1][:b - edge] = MASK * (b - edge)
    return ["".join(one) for one in out]
