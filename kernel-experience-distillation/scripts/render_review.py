"""Deterministic Markdown views of a normalized kernel review."""
from html import escape
import re


_ZH = {
    "visible": "当前上下文", "transcript": "会话文本", "jsonl": "JSONL",
    "complete": "完整", "partial": "部分", "unavailable": "无法读取",
    "pass": "通过", "fail": "失败", "unknown": "未知", "not-run": "未运行",
    "measured": "实测", "reported": "转述", "planned": "计划",
    "latency": "延迟", "throughput": "吞吐量", "success": "提升",
    "regression": "退化", "unchanged": "持平", "inconclusive": "证据不足",
    "correctness-failure": "正确性失败", "build-failure": "构建失败",
    "candidate": "候选", "needs-verification": "待验证",
    "do-not-use-under-tested-conditions": "测试条件下禁用",
    "observed-once": "单次观测", "replicated": "重复验证",
    "contradicted": "有反证", "hypothesis-only": "仅有假设",
    "optimization": "优化", "failure": "失败", "workflow": "流程", "debugging": "调试",
}


def _text(value):
    """Keep each submitted value in a single Markdown cell or paragraph."""
    if value is None:
        return "—"
    s = escape(" ".join(str(value).split()), quote=False)
    s = re.sub(r"([\\`*_[\]|~])", r"\\\1", s)
    return re.sub(r"^([#=+-]|\d+[.)] )", r"\\\1", s) or "—"


def _join(items):
    return " · ".join(map(_text, items)) or "—"


def _language(data):
    def translate(zh, en):
        return zh if data["language"] == "zh" else en
    return translate


def eligible_lessons(data):
    """Keep only scoped proposals supported by successful measurements."""
    successes = {
        e["id"] for e in data["experiments"]
        if e["evidence"] == "measured" and e["correctness"] == "pass"
        and e["comparable"] and e["outcome"] == "success" and e["speedup"] is not None
    }
    return [
        item for item in data["experiences"]
        if item["status"] == "candidate" and item["confidence"] in {"observed-once", "replicated"}
        and item["experiment_ids"] and set(item["experiment_ids"]) <= successes
    ]


def _lesson(data, item, draft=False):
    t = _language(data)
    a = item["applicability"]
    scope = _join([a["operator"], a["hardware"], *a["shapes"], *a["constraints"]])
    lines = [f"{'##' if draft else '###'} {_text(item['id'])} · {_text(item['title'])}", ""]
    if not draft:
        lines.extend([" · ".join(t(_ZH.get(v, v), v) for v in (
            item["category"], item["confidence"], item["status"])), ""])

    def field(label, value):
        lines.append(f"- **{label}** {value}")

    field(t("适用范围", "Scope"), scope)
    field(t("触发条件", "Trigger"), _text(item["trigger"]))
    field(t("建议尝试" if draft else "实验策略", "Trial" if draft else "Strategy"), _text(item["action"]))
    if not draft:
        field(t("作用机制", "Mechanism"), _text(item["mechanism"]))
        field(t("判断依据", "Assessment"), _text(item["rationale"]))
    field(t("相关实验", "Experiments"), _join(item["experiment_ids"]))
    if item["counterexample_ids"]:
        cases = {e["id"]: e["case"] for e in data["experiments"]}
        field(t("反例与边界", "Counterexamples and limits"),
              _join(f"{eid} ({cases[eid]})" for eid in item["counterexample_ids"]))
    if item["tradeoffs"]:
        field(t("代价", "Trade-offs"), _join(item["tradeoffs"]))
    field(t("验证步骤", "Validation"), _join(item["validation_steps"]))
    field(t("回退条件", "Rollback"), _text(item["rollback_condition"]))
    return lines + [""]


def render_report(data):
    t = _language(data)

    def label(value):
        return t(_ZH.get(value, value), value) if value else "—"

    lines = [
        t("# Kernel 优化复盘", "# Kernel optimization review"), "",
        _text(data["summary"]), "",
        f"{_text(data['mode'])} · {_text(data['run_id'])} · v{_text(data['schema_version'])}", "",
        t("## 证据范围与实验", "## Coverage and experiments"), "",
        t("来源和实验编号仅在本报告内有效。C 表示可见上下文，S 编号对应所选历史来源。",
          "Source and experiment IDs are local to this review. C marks visible context and S IDs identify selected historical sources."), "",
    ]
    for src in data["sources"]:
        lines.extend([f"### {_text(src['id'])} · {label(src['kind'])} · {label(src['coverage'])}", "",
                      _text(src["scope"]), ""])
        for key, title in (("total_lines", t("总行数", "Total lines")),
                           ("recognized_events", t("已识别事件", "Recognized events")),
                           ("duplicate_of", t("重复来源", "Duplicate of"))):
            if src[key] is not None:
                lines.append(f"- **{title}** {_text(src[key])}")
        if src["gaps"]:
            lines.append(f"- **{t('证据缺口', 'Gaps')}** {_join(src['gaps'])}")
        if lines[-1]:
            lines.append("")
        rows = [e for e in data["experiments"] if e["source"] == src["id"]]
        if not rows:
            lines.extend([t("无单独列出的实验。", "No separate experiments listed."), ""])
            continue
        lines.extend([t("| ID | 场景 | 假设与改动 | 构建 / 正确性 | 指标与基线 → 结果 | 加速比 | 结论 | 证据 |",
                        "| ID | Case | Hypothesis and change | Build / correctness | Metric and baseline → result | Speedup | Outcome | Evidence |"),
                      "|---|---|---|---|---|---|---|---|"])
        for e in rows:
            metric = (f"{label(e['metric'])} {_text(e['baseline'])} → {_text(e['result'])} {_text(e['unit'])}"
                      if e["metric"] else "—")
            ratio = f"{e['speedup']:.6g}×" if e["speedup"] is not None else "—"
            anchor = f"{label(e['evidence'])} · {_join(e['locations'])}"
            if e["run"]:
                anchor += f" · {_text(e['run'])}"
            change = (_text(e["change"]) if e["hypothesis"] == "unknown"
                      else _join([e["hypothesis"], e["change"]]))
            cells = [_text(e["id"]), _text(e["case"]), change,
                     f"{label(e['build'])} / {label(e['correctness'])}", metric, ratio, label(e["outcome"]), anchor]
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
        for e in rows:
            limits = list(e["limits"])
            if not e["comparable"]:
                limits.insert(0, t("不可直接比较", "Incomparable measurements"))
            if limits:
                lines.append(f"- **{_text(e['id'])}** {_join(limits)}")
        if lines[-1]:
            lines.append("")
    if data["mode"] == "multi-session":
        lines.extend([t("## 跨会话分析", "## Cross-session synthesis"), "", _text(data["synthesis"]), ""])
    lines.extend([t("## 经验与适用边界", "## Lessons and applicability"), ""])
    for item in data["experiences"]:
        lines.extend(_lesson(data, item))
    if not data["experiences"]:
        lines.extend([t("暂无可提炼的经验。", "No lessons identified."), ""])
    if data["follow_up"]:
        lines.extend([t("## 待验证事项", "## Follow-up"), ""])
        lines.extend(f"- {_text(step)}" for step in data["follow_up"])
    return "\n".join(lines).rstrip() + "\n"


def render_candidate(data):
    t = _language(data)
    selected = eligible_lessons(data)
    if not selected:
        return t("# 暂无候选 Skill\n\n暂无满足正确性和性能证据要求的策略。请先核查复盘报告中的限制。\n",
                 "# No eligible draft\n\nNo strategy met the correctness and performance evidence criteria. Review the limitations in the report first.\n")
    lines = [
        "---", "name: review-kernel-optimizations",
        t("description: 草稿。复查 GPU Kernel 优化时，在已测试范围内选择候选策略并验证正确性和性能。",
          "description: Draft for reviewing GPU kernel optimizations within tested conditions and validating correctness and performance."),
        "---", "", t("# Kernel 优化候选策略（待审核）", "# Kernel optimization proposals (draft for review)"), "",
        t("仅在下列条件下试验。逐个场景验证正确性，再与同配置的基线配对测试。若结果错误或收益不稳定，请回退。",
          "Test within the stated scope. Check correctness for every case, then run paired benchmarks against a matched baseline. Roll back on incorrect results or unstable gains."), "",
        f"**{t('复盘编号', 'Review ID')}** {_text(data['run_id'])}", "",
    ]
    for item in selected:
        lines.extend(_lesson(data, item, draft=True))
    return "\n".join(lines).rstrip() + "\n"
