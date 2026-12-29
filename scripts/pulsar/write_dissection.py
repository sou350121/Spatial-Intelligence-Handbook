#!/usr/bin/env python3
"""Generate full-text-grounded handbook drafts with structural and factual gates.

Division of labour (per Pulsar principle + operator directive): a cheap model
RUNS the generation (at scale, in CI) — DeepSeek deepseek-flash since
2026-09-10, qwen before that and still the fallback; Opus/a human VERIFIES
quality in periodic reviews. The daily workflow uses a second LLM fact-check and
the repository audit before publishing. It is full-text grounded (abstract-only
dissections are shallow slop) and template-driven (the 14-item AGENTS.md spec is
the prompt), with mechanical guards so structurally-incomplete drafts never ship.

Usage:
    DEEPSEEK_API_KEY=... python3 scripts/pulsar/write_dissection.py \
        --id 2607.09503 --axes-from-atlas --out /tmp/d.md
"""
from __future__ import annotations
import argparse
import hashlib
from html import unescape
from html.parser import HTMLParser
import json
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import _llm
from _mdx_safe import safe_markdown
from _config import LLM_MODEL, get_env

# Generation now runs on DeepSeek (see _llm.py); GEN_MODEL/GEN_MAX_TOKENS are
# the qwen-fallback knobs and the value of --model.
GEN_MODEL = LLM_MODEL
GEN_MAX_TOKENS = 8000
# Chars of trimmed full text fed to the WRITER. Was 30000 from 2026-07-18, when a
# qwen context window was the binding constraint. Measured 2026-09-15 on
# arXiv 2608.22896 (SuperMap, trimmed body 38881 chars): a 30000 cap cut the paper
# off mid-§V-C, so §V-D (change-detection Table IV), §V-E (ablation Table V) and
# §V-H (Runtime and Memory) were invisible. The draft then honestly wrote
# 「论文未报告（截断）」 across §4 and §5 — not a fabrication, but an article missing
# exactly the ablations and latency numbers a dissection exists to carry, and a
# fact-checker holding the whole paper correctly called those disclaimers wrong.
# DeepSeek has room for a larger view. October recovery aligns both views at
# 200k characters: a 90k writer view still omitted the results of long theses
# that the verifier could see, repeatedly producing false "not reported" claims.
FULLTEXT_CAP = 200000
# Chars fed to the VERIFICATION side (mechanical grounding gate + LLM fact-check).
# INVARIANT: VERIFY_CAP >= FULLTEXT_CAP. A verifier that sees less of the paper
# than the writer did cannot distinguish "the writer invented this" from "I was
# handed a shorter copy", and it always resolves that ambiguity as fabrication.
VERIFY_CAP = 200000

_TEMPLATE_FALLBACK = """你是 Spatial Intelligence Handbook 的深度解析（dissection）撰写者。把一篇 paper 写成
**"可面试复述、可工程落地、可快速定位"** 的结构化中文笔记 —— 不是流水摘要。旗舰参考范式是
crossing/slam-vio-migration/vggt_vs_drone_vio.md。

# 硬性结构（缺项会被机械 guard 拒绝，不得省略）

1. 开头元信息块：
   # 中文标题 (English Title)
   > **发布时间**：<年份/日期>
   > **论文 / 模型名**：<原始英文拼写>
   > **核心定位**：一句话——它解决什么痛点 / 比谁强什么
   紧接 1-2 句导语（先写痛点与结论）。

2. **X-Ray 开场**（2-3 句，非专家读完能复述核心）：解决什么问题 / 提出了什么 / 对 spatial AI 研究者意味着什么。

3. **## 📍 研究全景时间线**：ASCII 时间轴，标出本文在演进中的位置 + 本文局限。

4. **## 1 · 核心架构 / 方法总览**
   - ### 1.1 一张"系统/组件对比"表格（模块 / 输入输出 / 训练-推理差异）
   - ### 1.2 关键机制：明确标 **⚡ Eureka Moment：<THE 关键洞见一句话>**
   - ### 1.3 信息流 ASCII 图 / 架构图

5. **## 2 · 数学核心**
   - 先给 📌 **Napkin Formula**：一行公式/直觉句抓住本质
   - 再：目标 → 公式 → 变量说明 → 直觉

6. **## 3 · 带数字走一遍**：一个小的玩具例子 / 数值推导（可低维）。

7. **## 4 · 工程视角**：延迟 / 步数 / 内存 / 吞吐 / 部署约束的 trade-off。

8. **## 5 · 数据与评测**：数据组成 + 评测设置（讲条件，不只给结论）。

9. **## 6 · 能力与失败模式**：能做/不能做讲具体；**必须有 ### 隐含假设 (Hidden Assumptions) 子节**。

10. **## 7 · 与相关工作对比**：对比表 + 结尾 **1 条面试 Tip**（被问到怎么答）。

11. **## 8 · GitHub-validated pitfalls (atlas 联动, <今天日期>)**：若论文有官方 repo 且已发布社区 issue，则据此写实地失败；否则**诚实注明** repo early-release / 暂无 issue 流,并由 §6 失败模式 + 方法约束**推导** 2-3 条 pitfall。（这段是 foundations atlas-bearing zone 的硬性要求。）

12. 文末：
    ---
    [← Back to <module> README](./README.md)
    > **Status**：v0.1 · 基于 arXiv 全文 · 未在真机复现的数字标 `UNVERIFIED`

# 铁律（违反=草稿被机械 gate 拒绝重写）

**反捏造是第一原则。** 审计发现:模型能忠实描述"论文是什么/怎么做",但一到"在什么数据集上、比 baseline 好多少、跑多快"就倾向填空造数。以下三个高发区绝对禁止编造:

1. **§4 工程视角**:论文若**没给** latency / VRAM / FPS / 吞吐 / 硬件型号,就**写「论文未报告」**,或标 `UNVERIFIED` 明示是你的估算——**绝不凭空写一个数字塞进表格**。宁可这格空着写「未报告」。
2. **§5 数据与评测**:数据集名 / benchmark 名 / 指标数字**必须逐字来自全文**。**严禁**把论文真实用的数据集(如 N3V / Technicolor / KITTI)替换成你以为常见的别的名字。写之前在全文里搜一下这个名字确实存在。
3. **§8 GitHub pitfalls**:**除非全文里出现了 github.com 链接**,否则**绝不写任何 repo URL / commit hash / issue 编号**。没有 repo 就写「官方 repo 未在论文中给出,以下 pitfall 由 §6 失败模式推导(未经 issue 验证)」。**严禁编造 issue #N 及其标题、日期、引文**。

其他:
- **对比数字 / SOTA 提升幅度**(如"超越 X +Y%"、"APE 0.12m")只写全文明确出现的真值;不确定就写方向不写数字,或标 UNVERIFIED。
- §3 玩具例子的演示数字可以自造(它明确是示范),但要写清是玩具设定。
- 表格优先;术语中英一致;全中文正文,专名保留英文(VGGT / SfM / 3DGS)。
- 输出**纯 markdown 正文**,不要 ```markdown 围栏包整篇,不要解释性前言/后语。
"""

# The dissection-writing skill, optimized by SkillOpt (microsoft/SkillOpt): qwen
# both writes AND optimizes the prompt against a grounding+structure+depth reward
# (VLA-Handbook quality bar) behind a held-out validation gate. On the held-out
# test set this raised grounding 0.875→1.00 (fabricated numbers/article 0.38→0.00)
# and the strict pass-rate 0.62→0.88 vs the hand-written fallback. Regenerable by
# re-running the SkillOpt loop; edit the .md, not the code.
_SKILL_FILE = Path(__file__).parent / "dissection_skill.txt"
TEMPLATE = _SKILL_FILE.read_text(encoding="utf-8") if _SKILL_FILE.exists() else _TEMPLATE_FALLBACK


def call_qwen(system: str, user: str, api_key: str, model=GEN_MODEL,
              max_tokens=GEN_MAX_TOKENS, require_json: str | None = None) -> str:
    """Dissection generation / fact-check / zone classification.

    DeepSeek primary, qwen fallback (see _llm.py). Signature preserved for
    run_dissection.py and audit_dissections.py, which both call this as
    `wd.call_qwen(...)`, including with small `max_tokens` (40 / 800 / 1500).
    `model` and `max_tokens` apply to the qwen fallback only — DeepSeek treats
    max_tokens as a reasoning budget, so _llm gives it the full floor instead
    (a max_tokens=40 DeepSeek call returns nothing but truncation).
    """
    return _llm.chat([{"role": "system", "content": system},
                      {"role": "user", "content": user}],
                     temperature=0.4, max_tokens=max_tokens, timeout=300,
                     require_json=require_json, qwen_key=api_key,
                     qwen_model=model, label="dissection")


class UnverifiedSource(ValueError):
    """An official response did not establish usable full text for this paper."""


def _check_source(response, section: str, arxiv_id: str) -> None:
    # Bare IDs may resolve to the current version. Pinned versions must match.
    suffix = "" if "v" in arxiv_id else r"(?:v\d+)?"
    expected = re.escape(f"https://arxiv.org/{section}/{arxiv_id}") + suffix
    if response.status != 200 or not re.fullmatch(expected, response.geturl()):
        raise UnverifiedSource("unexpected arXiv destination or HTTP status")


def _pdf_fulltext(arxiv_id: str) -> tuple[str, str]:
    """Official PDF fallback for papers for which arXiv has no HTML rendition."""
    url = f"https://arxiv.org/pdf/{arxiv_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 PulsarSpatial/1.0"})
    limit = 25_000_000
    with urllib.request.urlopen(req, timeout=40) as response:
        _check_source(response, "pdf", arxiv_id)
        data = response.read(limit + 1)
    if len(data) > limit or not data.startswith(b"%PDF-"):
        raise UnverifiedSource("Official full text is not a bounded PDF")
    with tempfile.TemporaryDirectory(prefix="pulsar-spatial-pdf-") as temp:
        paper = Path(temp) / "paper.pdf"
        paper.write_bytes(data)
        result = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(paper), "-"],
            capture_output=True, check=True, timeout=30,
        )
    body = result.stdout.decode("utf-8", "strict")
    # Match the actual first-page arXiv stamp, not a cited paper in references.
    stamps = re.findall(r"arXiv:\s*(\d{4}\.\d{4,5}(?:v\d+)?)", body.split("\f", 1)[0])
    requested = re.sub(r"v\d+$", "", arxiv_id)
    if any(re.sub(r"v\d+$", "", x) != requested or
           ("v" in arxiv_id and x != arxiv_id) for x in stamps):
        raise UnverifiedSource("Official PDF paper identity does not match")
    title = arxiv_id
    if not stamps:
        # Some official PDFs have no arXiv stamp. Bind the first-page title to
        # the official abstract page's exact id and PDF link instead.
        class Meta(HTMLParser):
            def __init__(self):
                super().__init__()
                self.fields = {}
            def handle_starttag(self, tag, attrs):
                values = dict(attrs)
                if tag == "meta" and values.get("name", "").startswith("citation_"):
                    self.fields.setdefault(values["name"], []).append(values.get("content", ""))
        req = urllib.request.Request(f"https://arxiv.org/abs/{arxiv_id}",
                                     headers={"User-Agent": "Mozilla/5.0 PulsarSpatial/1.0"})
        with urllib.request.urlopen(req, timeout=40) as response:
            _check_source(response, "abs", arxiv_id)
            metadata = response.read(1_000_001)
        parser = Meta()
        parser.feed(metadata.decode("utf-8", "strict"))
        fields = parser.fields
        titles = fields.get("citation_title", [])
        normalize = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
        if (len(metadata) > 1_000_000 or fields.get("citation_arxiv_id") != [requested]
                or fields.get("citation_pdf_url") != [f"https://arxiv.org/pdf/{requested}"]
                or len(titles) != 1 or len(normalize(titles[0])) < 20
                or normalize(titles[0]) not in normalize(body.split("\f", 1)[0][:5000])):
            raise UnverifiedSource("Official PDF title/metadata identity does not match")
        title = titles[0]
    if len(re.sub(r"\s+", "", body)) < 3000 or "\x00" in body:
        raise UnverifiedSource("Official PDF has insufficient readable full text")
    print(f"fulltext source=arxiv-pdf id={arxiv_id} bytes={len(data)} "
          f"sha256={hashlib.sha256(data).hexdigest()}", file=sys.stderr)
    # The title is present in the paper text. Do not guess one from layout lines.
    return title, body


MAX_HTML_BYTES = 25_000_000


def _html_fulltext(document: str, arxiv_id: str) -> tuple[str, str]:
    title_match = re.search(r"<title\b[^>]*>(.*?)</title>", document, re.I | re.S)
    article = re.search(r'<article\b[^>]*\bltx_document\b[^>]*>(.*?)</article>', document, re.I | re.S)
    if not title_match or not article:
        raise UnverifiedSource("arXiv HTML has no complete paper")
    # Only use the arXiv header. A cited paper in the body cannot establish identity.
    header = document[:article.start()]
    refs = re.findall(r"""href\s*=\s*["'](?:https://arxiv\.org)?/(?:abs|pdf)/(\d{4}\.\d{4,5}(?:v\d+)?)["']""",
                      header, re.I)
    expected = re.escape(arxiv_id) + ("" if "v" in arxiv_id else r"(?:v\d+)?")
    if not refs or any(not re.fullmatch(expected, ref) for ref in refs) or len(set(refs)) != 1:
        raise UnverifiedSource("arXiv HTML paper identity does not match")
    title = " ".join(unescape(title_match[1]).split())
    body = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", article[1], flags=re.I | re.S)
    body = unescape(re.sub(r"<[^>]+>", " ", body))
    if not title or len(re.sub(r"\s+", "", body)) < 3000 or "\x00" in body:
        raise UnverifiedSource("arXiv HTML has insufficient readable full text")
    return title, body


def fetch_fulltext(arxiv_id: str, cap: int = FULLTEXT_CAP) -> tuple[str, str]:
    """arxiv HTML -> (title, trimmed plain text). Cuts references/appendix.
    `cap` can be raised for auditing (so results tables past 30k are visible)."""
    if not re.fullmatch(r"\d{4}\.\d{4,5}(?:v\d+)?", arxiv_id):
        raise ValueError("Invalid arXiv paper id")
    url = f"https://arxiv.org/html/{arxiv_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 PulsarSpatial/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=40) as response:
            _check_source(response, "html", arxiv_id)
            raw = response.read(MAX_HTML_BYTES + 1)
    except urllib.error.HTTPError as error:
        if error.code not in (404, 410):
            raise
        title, body = _pdf_fulltext(arxiv_id)
    else:
        if len(raw) > MAX_HTML_BYTES:
            raise UnverifiedSource("arXiv HTML exceeds byte limit")
        title, body = _html_fulltext(raw.decode("utf-8", "strict"), arxiv_id)
        print(f"fulltext source=arxiv-html id={arxiv_id} bytes={len(raw)} "
              f"sha256={hashlib.sha256(raw).hexdigest()}", file=sys.stderr)
    body = re.sub(r"\s+", " ", body).strip()
    # cut at bibliography if present
    for marker in ("References References", " References ", " Bibliography "):
        idx = body.rfind(marker)
        if idx > len(body) * 0.4:
            body = body[:idx]
            break
    return title, body[:cap]


def ontology_header(axes: dict) -> str:
    return (
        "<!-- ontology-5axis\n"
        f"problem: {axes.get('problem','n/a')}\n"
        f"representation: {axes.get('representation','n/a')}\n"
        f"sensor: {axes.get('sensor','n/a')}\n"
        f"paradigm: {axes.get('paradigm','n/a')}\n"
        f"time: {axes.get('time','n/a')}\n"
        "ref: ../../cheat-sheet/ontology.md §5\n"
        "-->\n\n"
    )


# 14-item structural guard: qwen drafts that miss required sections never ship.
GUARD_CHECKS = [
    ("meta block", r"> \*\*发布时间\*\*"),
    ("X-Ray opening", r"X-Ray"),
    ("研究全景时间线", r"研究全景时间线"),
    ("架构/信息流图", r"信息流|架构图|```"),
    ("系统对比表", r"\|.*模块.*\||\|.*Method.*\|"),
    ("Eureka Moment", r"Eureka\s*Moment|关键洞见|核心洞见"),
    ("Napkin Formula", r"Napkin Formula"),
    ("数学核心", r"##\s*2\s*·\s*数学核心|数学核心"),
    ("玩具例子", r"带数字走一遍|玩具例子"),
    ("工程视角", r"工程视角"),
    ("隐含假设", r"隐含假设|Hidden Assumptions"),
    ("面试 Tip", r"面试\s*Tip"),
    ("atlas 联动", r"atlas 联动|GitHub-validated"),
    ("back-link", r"\[← Back to"),
    ("ontology header", r"ontology-5axis"),
]


def structural_guard(md: str) -> list[str]:
    """Return the list of required sections MISSING from the draft (empty = pass)."""
    return [name for name, pat in GUARD_CHECKS if not re.search(pat, md)]


# Sections where numbers are claims about the paper (must be grounded), vs the toy
# example (§3) where invented demonstration numbers are legitimate.
_TOY_MARKERS = ("走一遍", "玩具", "toy", "napkin", "示范", "示範")
_NUM_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:dB|GB|MB|ms|fps|FPS|Hz|%)|\d+\.\d{2,}")
_GH_RE = re.compile(r"github\.com/[\w.\-]+/[\w.\-]+")
# Links to our own sibling handbooks are internal cross-references. They can never
# appear in the paper being audited, so "not in source" is guaranteed and carries
# zero signal. Measured 2026-09-04: only 3 of 82 dissections carry such a link and
# all 3 were reported as fabrications — the better-cross-referenced the article,
# the more likely it was falsely accused.
_GH_SELF_RE = re.compile(r"github\.com/sou350121/", re.I)


def _norm_num(tok: str) -> str:
    return re.sub(r"[^\d.]", "", tok).rstrip(".")


def numeric_grounding_issues(draft: str, source: str) -> list[str]:
    """Mechanical anti-fabrication gate. qwen is faithful on mechanism but invents
    benchmark/engineering numbers and GitHub repos, presenting them as from tables.
    A string-match check can't be fooled the way qwen-judging-qwen was: every
    non-toy, non-UNVERIFIED number and every GitHub URL must literally appear in the
    source text. Returns the list of ungrounded claims (empty = pass).
    """
    src_digits = re.sub(r"[^\d.]", " ", source)
    issues: list[str] = []
    # Only enforce grounding in the benchmark/engineering zones where auditors found
    # fabrication (§4 eng, §5 data, §6 capabilities, §7 comparison). §1-3 (overview/
    # math/toy) legitimately carry derivation constants; §8 URLs are checked separately.
    hot_headers = ("工程", "数据与评测", "數據與評測", "能力与失败", "能力與失敗",
                   "相关工作", "相關工作", "对比", "對比")
    in_hot = in_code = False
    for line in draft.splitlines():
        if line.startswith("## "):
            in_hot = any(h in line for h in hot_headers)
        if line.strip().startswith("```"):
            in_code = not in_code
        if in_code:
            continue
        exempt = ("UNVERIFIED" in line or "论文未报告" in line or "未报告" in line)
        # §8 cross-reference URLs are checked on every line (they live outside the
        # hot zones), but they must honour the same code-fence and UNVERIFIED
        # exemptions as the numbers. The previous version ran this as a separate
        # `for url in _GH_RE.findall(draft)` pass AFTER this loop, which bypassed
        # both guards plus the self-repo skip — 6 of 6 of its findings in the
        # 2026-08-24 audit were false positives.
        if not exempt:
            for url in _GH_RE.findall(line):
                if _GH_SELF_RE.search(url):
                    continue
                if url in source:
                    continue
                # `source` is truncated at the fetch cap, so a genuine URL that
                # appears late in the paper reads as "missing" — that is exactly
                # what happened to aether_dissection.md, whose OpenRobotLab URL
                # IS in the paper HTML but past the cap (and which 301-redirects
                # to InternRobotics, so the article was simply more current than
                # the PDF). Require the repo NAME to be absent as well: an
                # invented repo will not share its name with the paper's own
                # project. This deliberately trades some sensitivity (a wrong ORG
                # on a right project slips through) for usability — a gate whose
                # findings are mostly false gets ignored, which is worse. The
                # qwen cite-or-NOTFOUND arm still covers claim-level fabrication.
                repo = url.rsplit("/", 1)[-1]
                if repo and repo.lower() not in source.lower():
                    issues.append(f"GitHub repo not in source: {url}")
        if not in_hot or exempt:
            continue
        for tok in _NUM_RE.findall(line):
            v = _norm_num(tok)
            if len(v) < 3:            # skip tiny values (0, 1, 24…) — too common to be meaningful
                continue
            if v not in src_digits and v.rstrip("0").rstrip(".") not in src_digits:
                issues.append(f"number not in source: {tok.strip()}  ({line.strip()[:70]})")
    return issues


FACTCHECK_SYS = """你是严格的事实核查员。给你一篇论文全文和一篇据其撰写的中文 dissection 草稿。
审计经验表明草稿最爱在三处造假,请**重点核这三处**:
1. **数据集 / benchmark 名字**:草稿 §5 写的每个数据集名,在全文里搜得到吗?(常见造假:把真实的 N3V/Technicolor 换成不存在的 Dynamic Replica 之类。)
2. **对比数字 / SOTA 值**:草稿写的"baseline 是 X"、"超越 +Y%"、"APE <值>m"、"F-score <值>%"这类,和全文 Table 里的真值一致吗?
3. **GitHub repo / issue**:草稿 §8 若写了 repo URL 或 issue 编号,全文里真有这个链接吗?(全文没有=编造。)

玩具例子(§3)里明确的示范数字、标了 UNVERIFIED 的估算、一般性方法描述**不算**问题。

**关于截断（最重要的一条）**:给你的"全文"可能在中途被截断(例如止于 §IV)。
草稿引用了你手上文本里**根本不存在的章节 / 表格 / 图**(Table II、§V-D、Fig. 3 …),
那是**你看不到**,不是草稿编造——**一律不要报告**。
只有当对应段落**在你手上的文本里看得到**、且草稿与它**直接矛盾**时才算问题。
宁可漏报,也**绝不**把"我没搜到"当成"论文没有"。

严格 JSON 输出:
{"verdict": "pass" | "revise",
 "issues": ["<草稿写X → 全文实为Y 或 全文查无>", ...]}
只要存在**会误导读者的**具体事实错误(编造的数据集名/对比数字/repo/层号)就 revise。"""


def factcheck(draft: str, fulltext: str, api_key: str) -> tuple[bool, list[str]]:
    """The LLM re-reads the paper and the draft; flags hallucinated facts. Ample quota
    makes this second pass cheap — it is the automated stand-in for per-article human
    verification, so daily auto-commit doesn't ship fabricated numbers.

    `fulltext` MUST be at least everything the writer saw. It used to be sliced to
    `[:24000]` here while the writer got FULLTEXT_CAP=30000, and that 6000-char gap
    is what stalled the pipeline. Measured 2026-09-15, arXiv 2608.22896: every
    evaluation fact in the paper (ScanNet, Table II, Table III, 55.48%, i9-14900H,
    RTX 4090, GroundingDINO, SAM2, Fig. 3) sits at offset 25286-30000 — visible to
    the writer, invisible here. The draft copied all of them verbatim and correctly;
    this pass reported 13 fabrications, 13 of 13 false, in its own words
    「全文查无 ScanNet」 and 「该数字校验提示是建立在编造表格之上的二次编造」.
    Re-run against the whole 38881-char paper, the same draft came back with those
    numbers explicitly certified as matching. The gate was not crying wolf about
    fabrication; it was being shown a paper with its results section cut off.
    """
    user = (f"论文全文（可能被截断）:\n{fulltext[:VERIFY_CAP]}\n\n"
            f"=== dissection 草稿 ===\n{draft}")
    try:
        raw = call_qwen(FACTCHECK_SYS, user, api_key, max_tokens=800,
                        require_json="object")
        obj = _llm.salvage_json(raw, expect='object')
        if not isinstance(obj, dict) or obj.get('verdict') not in {'pass', 'revise'}:
            raise ValueError('Invalid fact-check verdict')
        if not isinstance(obj.get('issues'), list) or any(not isinstance(i, str) for i in obj['issues']):
            raise ValueError('Invalid fact-check issues')
        if obj['verdict'] == 'pass' and obj['issues']:
            raise ValueError('Contradictory fact-check verdict')
        return obj.get("verdict") == "pass", obj.get("issues", [])
    except Exception as e:
        raise _llm.LLMError('Fact-check unavailable or invalid; refusing publication') from e


def pick_candidate(atlas_path: Path, covered_ids: set[str],
                   repr_counts: dict | None = None) -> dict | None:
    """Top perception ⚡/🔧 paper from the atlas not already dissected.

    Respects the trilogy boundary: excludes VLA/action-policy papers (those belong
    in VLA-Handbook). Dedup is by **arXiv id** (the canonical key) — fuzzy title-slug
    matching once let the same paper (2607.09503) get dissected twice under two
    different title slugs. Ranks ⚡ first, with a mild representation-axis diversity
    penalty so a "cross-embodiment" handbook doesn't grind only 3DGS/SLAM papers.
    """
    perc_para = {"geometric", "learned", "hybrid", "generative", "3R-SLAM-hybrid"}
    perc_prob = {"VO", "VIO", "VSLAM", "SfM", "reconstruction", "depth", "pose",
                 "tracking", "mapping", "occupancy"}
    kws = ("gaussian", "splatting", "3dgs", "vggt", "slam", "depth", "nerf",
           "reconstruction", "sfm", "vio", "feed-forward", "pointmap", "radar", "lidar")
    repr_counts = repr_counts or {}
    cands = []
    for line in atlas_path.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("id") in covered_ids:            # dedup by canonical arXiv id
            continue
        # https://arxiv.org/abs/2603.29383v2 — withdrawn by the author on
        # 2026-07-21. Preserve the historical atlas row, never substitute v1.
        if r.get("id") == "2603.29383":
            continue
        ax = r.get("axes", {})
        if ax.get("paradigm") in ("VLA", "world-model-as-policy"):
            continue
        if ax.get("problem") in ("VLA", "spatial-reasoning"):
            continue
        if ax.get("paradigm") not in perc_para and ax.get("problem") not in perc_prob:
            continue
        t = r["title"].lower()
        score = (3.0 if r["rating"] == "⚡" else 2.0 if r["rating"] == "🔧" else 0.0)
        score += 0.5 * sum(1 for k in kws if k in t)          # perception relevance (down-weighted)
        score -= 0.4 * repr_counts.get(ax.get("representation"), 0)  # diversity: spread across representations
        cands.append((score, r))
    if not cands:
        return None
    cands.sort(key=lambda x: x[0], reverse=True)
    return cands[0][1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--axes-from-atlas", action="store_true")
    ap.add_argument("--model", default=GEN_MODEL)
    args = ap.parse_args()

    axes = {}
    if args.axes_from_atlas:
        atlas = Path(__file__).resolve().parent.parent.parent / "reports" / "atlas" / "atlas.jsonl"
        for line in atlas.read_text().splitlines():
            if line.strip() and json.loads(line).get("id") == args.id:
                axes = json.loads(line)["axes"]
                break

    print(f"  fetching full text for {args.id}...", file=sys.stderr)
    title, text = fetch_fulltext(args.id)
    print(f"  title: {title[:70]}\n  full text: {len(text)} chars", file=sys.stderr)

    user = (
        f"arXiv id: {args.id}\nTitle: {title}\nontology 5-axis: {json.dumps(axes, ensure_ascii=False)}\n\n"
        f"论文全文（已截断）:\n{text}"
    )
    print(f"  generating dissection via {args.model}...", file=sys.stderr)
    md = call_qwen(TEMPLATE, user, get_env("DASHSCOPE_API_KEY", required=False),
                   model=args.model)
    md = re.sub(r"^```markdown\s*|\s*```$", "", md.strip())

    out = ontology_header(axes) + md + f"\n\n<!-- source: https://arxiv.org/abs/{args.id} -->\n"
    out = safe_markdown(out)
    Path(args.out).write_text(out, encoding="utf-8")
    print(f"  wrote {args.out} ({len(out)} chars)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
