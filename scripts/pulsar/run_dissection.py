#!/usr/bin/env python3
"""Generate create-only dissections for the existing audited publication workflow.

Pick a perception paper from the atlas, fetch its full text, classify its zone,
then generate and verify it with DeepSeek Flash.
The existing GitHub workflow synchronizes generated metadata and runs the full
handbook audit before publishing. This script performs no git or network writes.

Usage:
    DEEPSEEK_API_KEY=... python3 scripts/pulsar/run_dissection.py            # place + emit paths
    DEEPSEEK_API_KEY=... python3 scripts/pulsar/run_dissection.py --dry      # /tmp preview, no placement
"""
from __future__ import annotations
import argparse
import datetime
import json
import subprocess
import re
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import write_dissection as wd
from _config import get_env
from _mdx_safe import safe_markdown

REPO = Path(__file__).resolve().parent.parent.parent
ATLAS = REPO / "reports" / "atlas" / "atlas.jsonl"

# Permitted zones; only existing indexed directories are offered to the model.
ZONES = [
    "foundations/feed-forward-3d", "foundations/3dgs-family", "foundations/nerf-family",
    "foundations/depth-foundation", "foundations/classical-slam", "foundations/pose-tracking",
    "foundations/semantic-3d", "foundations/world-model", "foundations/vlm-spatial-reasoning",
    "foundations/spatial-math",
    "embodiments/aerial/active-tracking", "embodiments/aerial/obstacle-avoidance",
    "embodiments/aerial/long-range-slam", "embodiments/aerial/on-board-mapping",
    "embodiments/aerial/event-camera", "embodiments/aerial/planning",
    "embodiments/aerial/swarm", "embodiments/aerial/vio",
]


# The id a pipeline-written dissection is ABOUT lives in the trailing source
# marker. Any other arxiv link in the file is a citation of some *other* paper.
_SOURCE_RE = re.compile(r"<!--\s*source:\s*https?://arxiv\.org/abs/(\d{4}\.\d{4,5})")
_ANY_ABS_RE = re.compile(r"abs/(\d{4}\.\d{4,5})")


def covered_ids() -> set[str]:
    """arXiv ids already dissected (from each file's `<!-- source: .../abs/<id> -->`).

    Read the marker, and only fall back to "first arxiv link in the file" for the
    hand-written legacy dissections that predate it. The fallback used to be the
    only rule, which made the dedup key a different string form from the thing it
    keys on: `re.search` returns the first link ANYWHERE, and in a dissection that
    opens with a related-work link that is a citation, not the subject. Measured
    2026-09-16 over 84 files — vggt_cvpr2025_dissection.md resolved to 2308.04079
    (3DGS, cited on line 43) instead of its own 2503.11651 on line 49, and
    ekf_from_scratch_dissection.md to OpenVINS's 1910.00298. Two ids were both
    wrongly marked done and wrongly left undone. Live impact today is zero (none
    of the 42 fallback ids are in the atlas, and the top pick is unchanged either
    way), but the marker is the canonical key and the moment a generated article
    cites a paper in §7 the old rule would re-dissect it under a fresh zone.
    """
    out = set()
    for f in REPO.glob("**/*_dissection.md"):
        text = f.read_text(encoding="utf-8", errors="ignore")
        m = _SOURCE_RE.search(text) or _ANY_ABS_RE.search(text)
        if m:
            out.add(m.group(1))
    return out


def covered_repr(ids: set[str]) -> dict:
    """Representation-axis histogram of already-dissected papers (for diversity)."""
    counts: dict[str, int] = {}
    if not ATLAS.exists():
        return counts
    for line in ATLAS.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("id") in ids:
            rep = r.get("axes", {}).get("representation")
            if rep and rep != "n/a":
                counts[rep] = counts.get(rep, 0) + 1
    return counts


def available_zones() -> list[str]:
    root = REPO.resolve()
    return [zone for zone in ZONES
            if (root / zone).is_dir()
            and (root / zone / 'README.md').is_file()
            and (root / zone).resolve().is_relative_to(root)
            and (root / zone / 'README.md').resolve().is_relative_to(root)]


def classify_zone(title: str, axes: dict, api_key: str) -> str:
    zones = available_zones()
    if not zones:
        raise ValueError('No permitted indexed destination is available')
    prompt = (
        "从下面固定列表里选**一个**最贴切的目录给这篇 spatial-AI 论文归档，只输出目录字符串本身:\n"
        + "\n".join(zones)
        + f"\n\n论文标题: {title}\nontology: {json.dumps(axes, ensure_ascii=False)}\n只输出一个目录路径。"
    )
    # The shared Flash client reserves a separate reasoning budget.
    ans = wd.call_qwen("你是 Spatial-Handbook 的归档分类器，只输出一个目录路径。", prompt,
                       api_key, max_tokens=40).strip().strip("`").strip()
    if ans in zones:
        return ans
    raise ValueError('Classifier did not select a permitted indexed destination')


def draft_issue(source):
    result = subprocess.run(
        ['node', str(Path(__file__).with_name('check_site_mdx.mjs')), '--draft'],
        input=source, encoding='utf-8', stdout=subprocess.PIPE, timeout=30)
    if result.returncode == 2:
        issue = json.loads(result.stdout)
        if isinstance(issue, dict) and all(type(issue.get(k)) is int and issue[k] >= 0 for k in ('line','column')):
            return issue
        raise ValueError('invalid draft compiler response')
    result.check_returncode()
    return None


def write_one(cand: dict, api_key: str, dry: bool, *, skipped: dict | None = None) -> str | None:
    """Generate one guarded + fact-checked dissection; place it. Return rel path or None."""
    aid, axes, title0 = cand["id"], cand["axes"], cand["title"]
    print(f"  candidate: {cand['rating']} {title0[:58]} ({aid})", file=sys.stderr)
    try:
        # One fetch, two views. `fetch_fulltext` cuts the bibliography BEFORE
        # applying the cap, so verify_text[:FULLTEXT_CAP] is byte-identical to what
        # `fetch_fulltext(aid)` returns — the writer's input is unchanged by taking
        # the wide fetch first, and we don't hit arxiv twice.
        #
        # The two gates below are then given `verify_text`, never `text`. A verifier
        # holding less of the paper than the writer reports every correctly-copied
        # fact from the tail as a fabrication; that is exactly what stalled this
        # pipeline (see write_dissection.factcheck).
        fulltext = wd.fetch_fulltext(aid, cap=wd.VERIFY_CAP)
    # urllib documents URLError (including HTTPError) for unavailable sources;
    # opening/reading can also raise TimeoutError directly. Other errors are
    # extraction/programming failures and must propagate, not skip a candidate.
    except (urllib.error.URLError, TimeoutError, wd.UnverifiedSource) as e:
        if skipped is not None:
            skipped[aid] = "unavailable"
        reason = f"http_{e.code}" if isinstance(e, urllib.error.HTTPError) else type(e).__name__
        print(f"  skip {aid}: full text fetch failed ({reason})", file=sys.stderr)
        return None
    title, verify_text = fulltext
    text = verify_text[:wd.FULLTEXT_CAP]
    zone = classify_zone(title0, axes, api_key)
    if zone not in available_zones():
        raise ValueError('Invalid or unindexed destination: ' + zone)
    today = datetime.date.today().isoformat()
    user = (f"arXiv id: {aid}\nTitle: {title}\nontology 5-axis: {json.dumps(axes, ensure_ascii=False)}\n"
            f"今天日期: {today}\n\n论文全文（已截断）:\n{text}")

    feedback = ''
    # generate → structural guard → fact-check; rejected facts inform the retry.
    for attempt in range(3):
        md = wd.call_qwen(wd.TEMPLATE + (
            "\n排版：行内公式用同一行成对的 $，多行公式用独占一行的 $$ 开闭。"
            "不要使用 $$公式$$，也不要在列表、引用或表格里写独立数学块。"
            "§1.1 必须有系统对比表，表头为 | 模块 | 输入 | 输出 | 训练与推理差异 |。"
            "若原文没有训练阶段或未说明某项，请写不适用或未报告，不能编造。"
            "表格内不要换行或插入未转义的竖线。代码用反引号，普通金额的美元符号写作 US＄。"
        ), user + feedback, api_key)
        md = re.sub(r"^```markdown\s*|\s*```$", "", md.strip()).replace("<module>", zone.split("/")[-1])
        md = safe_markdown(md)
        full = wd.ontology_header(axes) + md + f"\n\n<!-- source: https://arxiv.org/abs/{aid} -->\n"
        full = safe_markdown(full)
        missing = wd.structural_guard(full)
        if missing:
            print(f"  attempt {attempt+1}: guard missing {missing}; regen", file=sys.stderr)
            feedback = '\n\n上次草稿缺少这些结构，重写时必须补齐：' + json.dumps(missing, ensure_ascii=False)
            continue
        # Use the publication compiler inside the original three attempts.
        if get_env('PULSAR_MDX_PREFIX', required=False):
            issue = draft_issue(full)
            if issue:
                print(f"  attempt {attempt+1}: MDX syntax at {issue['line']}:{issue['column']}; regen", file=sys.stderr)
                lines = full.splitlines()
                n = issue['line']
                context = lines[n-1][:400] if 1 <= n <= len(lines) else ''
                feedback = ('\n\n上次草稿 MDX 编译失败。重写时将复杂公式写为独立的数学块，'
                            '表格和列表中改用行内代码表达集合或带大括号的公式。'
                            '以下是上次的出错行，仅供排版纠错，所有事实必须重新核对原文：' + json.dumps(context, ensure_ascii=False))
                continue
        # Mechanical anti-fabrication gate.
        ng = wd.numeric_grounding_issues(full, verify_text)
        if ng:
            print(f"  attempt {attempt+1}: {len(ng)} ungrounded numbers/URLs (e.g. {ng[:2]}); regen", file=sys.stderr)
            feedback = '\n\n上次草稿未通过来源核对。请根据原文修正，不要重复这些错误：' + json.dumps(ng[:10], ensure_ascii=False)
            continue
        ok, issues = wd.factcheck(full, verify_text, api_key)
        if not ok:
            print(f"  attempt {attempt+1}: factcheck flagged {issues[:2]}; regen", file=sys.stderr)
            feedback = '\n\n上次草稿有以下具体事实错误。请回到原文修正，保持所有质量门槛：' + json.dumps(issues[:10], ensure_ascii=False)
            continue
        # passed all gates
        if dry:
            Path("/tmp/dry_dissection.md").write_text(full)
            print(f"  DRY ok · {zone} · guard+factcheck PASS", file=sys.stderr)
            return f"{zone}/(dry)"
        slug = re.sub(r"[^a-z0-9]+", "_", title0.lower()).strip("_")[:50]
        rel = f"{zone}/{slug}_dissection.md"
        try:
            with (REPO / rel).open('x', encoding='utf-8') as output:
                output.write(full)
        except FileExistsError:
            if skipped is not None:
                skipped[aid] = "existing"
            print(f'  skip {aid}: destination exists; preserving {rel}', file=sys.stderr)
            return None
        print(f"  placed {rel}", file=sys.stderr)
        return rel
    if skipped is not None:
        skipped[aid] = "rejected"
    print(f"  skip {aid}: failed guard/factcheck after retries", file=sys.stderr)
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--count", type=int, default=1, help="dissections to write this run")
    args = ap.parse_args()
    api_key = ""  # Legacy parameter. Only the shared Flash client loads credentials.

    placed = []
    skipped = {}
    dry_ok = False
    done_ids = covered_ids()
    for _ in range(args.count):
        cand = wd.pick_candidate(ATLAS, done_ids, covered_repr(done_ids))
        if not cand:
            print("NO_CANDIDATE (pool exhausted)", file=sys.stderr)
            break
        done_ids.add(cand["id"])          # don't re-pick within this run
        try:
            rel = write_one(cand, api_key, args.dry, skipped=skipped)
        except wd._llm.LLMError as exc:
            # write_one creates a file only after every content gate passes.
            # Retain earlier successes, leave the unfinished ID eligible, and
            # stop spending on this batch. All other provider errors propagate.
            if not placed or str(exc) != "deepseek: timeout_exhausted":
                raise
            skipped[cand["id"]] = "writer_timeout"
            print(f"::warning::Flash timeout on {cand['id']}. Retaining {len(placed)} verified draft(s).",
                  file=sys.stderr)
            break
        if rel and not args.dry:
            placed.append(rel)
        if args.dry:
            dry_ok = bool(rel)
            break
    for p in placed:
        print(f"path={p}")
    unavailable = list(skipped.values()).count("unavailable")
    rejected = list(skipped.values()).count("rejected")
    if placed or dry_ok:
        status = "ready_to_publish" if placed else "dry_run"
    elif unavailable:
        status = "source_blocked"
    elif rejected:
        status = "quality_rejected"
    else:
        status = "destination_exists" if skipped else "no_candidate"
    print(f"status={status} placed={len(placed)} unavailable={unavailable} rejected={rejected} "
          f"skipped={json.dumps(skipped, sort_keys=True)}", file=sys.stderr)
    # A mixed batch can still send independently verified papers to the audit.
    return int(not (placed or dry_ok) and bool(skipped))


if __name__ == "__main__":
    sys.exit(main())
