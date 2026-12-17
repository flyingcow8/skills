"""Validate an agent-authored review and compute its derived measurements."""
import math
import re

VERSION = "1.0"
MODES = ("current-session", "session-file", "multi-session")
STATES = ("pass", "fail", "not-run", "unknown")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, names, where, defaults=None):
    require(isinstance(obj, dict), f"{where} must be an object")
    keys = set(names.split())
    defaults = defaults or {}
    missing = keys - obj.keys()
    unknown = obj.keys() - keys - defaults.keys()
    require(not missing, f"{where} missing {sorted(missing)}")
    require(not unknown, f"{where} unknown fields {sorted(unknown)}")
    return {**defaults, **obj}


def string(value, where):
    require(isinstance(value, str) and value.strip(), f"{where} needs nonempty text")
    require(not any(ord(c) < 32 and c not in "\n\r\t" for c in value), f"{where} contains control characters")
    return value


def strings(values, where, required=False):
    require(isinstance(values, list) and (values or not required), f"invalid list at {where}")
    for value in values:
        string(value, where)


def identifier(value, where):
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}", string(value, where)),
            f"invalid identifier at {where}")


def index(rows, where):
    require(isinstance(rows, list), f"{where} must be an array")
    result = {}
    for i, row in enumerate(rows):
        require(isinstance(row, dict), f"{where}[{i}] must be an object")
        key = row.get("id")
        identifier(key, f"{where}[{i}].id")
        require(key not in result, f"duplicate {where} id {key}")
        result[key] = row
    return result


def validate_sources(rows, mode):
    sources = {}
    nfiles = 0
    for key, item in index(rows, "sources").items():
        src = fields(item, "id kind coverage scope", key,
                     dict(gaps=[], duplicate_of=None, total_lines=None, recognized_events=None))
        string(src["scope"], f"{key}.scope")
        strings(src["gaps"], f"{key}.gaps")
        require(src["kind"] in ("visible", "jsonl", "transcript"), f"{key} invalid kind")
        require(src["coverage"] in ("complete", "partial", "unavailable"), f"{key} invalid coverage")
        if src["kind"] == "visible":
            require(key == "C" and src["coverage"] == "partial", "visible context requires C with partial coverage")
        else:
            nfiles += 1
            require(key == f"S{nfiles}", f"expected S{nfiles} for historical source {key}")
        if src["coverage"] != "complete":
            require(src["gaps"], f"{key} describe evidence limitations in gaps")
        for name in ("total_lines", "recognized_events"):
            value = src[name]
            require(value is None or (type(value) is int and value >= 0), f"invalid {key}.{name}")
        if src["total_lines"] is not None and src["recognized_events"] is not None:
            require(src["recognized_events"] <= src["total_lines"], f"{key} event count exceeds lines")
        copy = src["duplicate_of"]
        if copy is not None:
            require(isinstance(copy, str) and copy in sources and not sources[copy]["duplicate_of"],
                    f"{key} duplicate_of must reference an earlier canonical source")
        sources[key] = src
    if mode == "current-session":
        require(list(sources) == ["C"], "current-session requires C only")
    elif mode == "session-file":
        require(list(sources) == ["S1"], "session-file requires S1 only")
    else:
        require(len(sources) >= 2, "multi-session requires at least two sources")
    return sources


def check_anchor(location, src):
    alias = src["id"]
    prefix = alias + ":"
    require(location.startswith(prefix) and location[len(prefix):].strip(), f"expected {prefix} anchor")
    anchor = location[len(prefix):]
    if src["kind"] == "jsonl":
        match = re.fullmatch(r"L([1-9][0-9]*)(?:[-–]L?([1-9][0-9]*))?", anchor)
        require(match, f"{alias} needs a line anchor (e.g. {alias}:L2-8)")
        first, last = int(match[1]), int(match[2] or match[1])
        require(first <= last and (src["total_lines"] is None or last <= src["total_lines"]),
                f"{alias} invalid line range")
    elif src["kind"] == "visible":
        require(not re.match(r"L[0-9]", anchor), "use observable C:turn or C:call anchors for visible context")


def derive(row):
    """The signed effect is classified by the raw pair, before display rounding."""
    if row["build"] == "fail":
        return "build-failure", None
    if row["correctness"] == "fail":
        return "correctness-failure", None
    if row["evidence"] == "planned" or row["build"] == "not-run":
        return "not-run", None
    if (row["evidence"] != "measured" or not row["comparable"]
            or row["correctness"] != "pass" or row["baseline"] is None or row["result"] is None):
        return "inconclusive", None
    a, b = row["baseline"], row["result"]
    numerator, denominator = (a, b) if row["metric"] == "latency" else (b, a)
    ratio = numerator / denominator
    require(math.isfinite(ratio) and ratio > 0, f"{row['id']} invalid ratio")
    outcome = "success" if numerator > denominator else "regression" if numerator < denominator else "unchanged"
    return outcome, ratio


def validate_experiment(item, sources):
    key = item["id"]
    row = fields(item, "id source locations case change correctness evidence comparable", key,
                 dict(hypothesis="unknown", build="unknown", limits=[], metric=None, unit=None,
                      baseline=None, result=None, run=None))
    source = string(row["source"], key + ".source")
    require(source in sources, f"{key} unknown source")
    src = sources[source]
    require(src["coverage"] != "unavailable" and not src["duplicate_of"] and src["recognized_events"] != 0,
            f"{key} cannot cite duplicate or unavailable source")
    strings(row["locations"], key + ".locations", True)
    for location in row["locations"]:
        check_anchor(location, src)
    for name in ("case", "change", "hypothesis"):
        string(row[name], f"{key}.{name}")
    strings(row["limits"], key + ".limits")
    require(row["build"] in STATES and row["correctness"] in STATES, f"{key} invalid state")
    require(row["evidence"] in ("measured", "reported", "planned"), f"{key} invalid evidence")
    require(type(row["comparable"]) is bool, f"{key} comparable must be boolean")
    if row["run"] is not None:
        identifier(row["run"], key + ".run")
    if row["metric"] is None:
        require(all(row[k] is None for k in ("unit", "baseline", "result")), f"{key} missing metric")
    else:
        require(row["metric"] in ("latency", "throughput"), f"{key} invalid metric")
        string(row["unit"], key + ".unit")
        if row["metric"] == "latency":
            require(row["unit"] in ("ns", "us", "µs", "μs", "ms", "s"), f"{key} invalid latency unit")
        for name in ("baseline", "result"):
            value = row[name]
            require(value is None or (type(value) in (int, float) and math.isfinite(value) and value > 0),
                    f"{key}.{name} needs a finite positive number or null")
    if row["evidence"] == "planned" or row["build"] in ("fail", "not-run"):
        require(row["result"] is None and row["correctness"] in ("unknown", "not-run"),
                f"{key} has results for an unexecuted variant")
    require(row["evidence"] != "planned" or row["build"] in ("unknown", "not-run"),
            f"{key} planned attempt cannot have a build result")
    row["outcome"], row["speedup"] = derive(row)
    return row


def validate_lesson(item, experiments):
    key = item["id"]
    lesson = fields(item, "id title category applicability trigger action mechanism experiment_ids "
                    "validation_steps rollback_condition confidence status rationale", key,
                    dict(counterexample_ids=[], tradeoffs=[]))
    for name in ("title", "trigger", "action", "mechanism", "rollback_condition", "rationale"):
        string(lesson[name], f"{key}.{name}")
    require(lesson["category"] in ("optimization", "failure", "debugging", "workflow"), f"{key} invalid category")
    scope = fields(lesson["applicability"], "operator hardware", key + ".applicability",
                   dict(shapes=[], constraints=[]))
    lesson["applicability"] = scope
    for name in ("operator", "hardware"):
        string(scope[name], f"{key}.applicability.{name}")
    for name in ("shapes", "constraints"):
        strings(scope[name], f"{key}.applicability.{name}")
    for name in ("validation_steps", "experiment_ids", "counterexample_ids", "tradeoffs"):
        strings(lesson[name], f"{key}.{name}", name in ("validation_steps", "experiment_ids"))
    ids = lesson["experiment_ids"]
    refs = ids + lesson["counterexample_ids"]
    require(len(set(refs)) == len(refs) and all(ref in experiments for ref in refs),
            f"{key} duplicate or unknown experiment reference")
    confidence, status = lesson["confidence"], lesson["status"]
    require(confidence in ("observed-once", "replicated", "contradicted", "hypothesis-only"),
            f"{key} invalid confidence")
    require(status in ("candidate", "needs-verification", "do-not-use-under-tested-conditions"),
            f"{key} invalid status")
    support = [experiments[ref] for ref in ids]
    if confidence in ("observed-once", "replicated"):
        require(all(row["speedup"] is not None for row in support),
                f"{key} observed results require valid measurements")
    if confidence == "replicated":
        runs = {row["run"] for row in support if row["run"]}
        require(len(runs) >= 2 and len({row["outcome"] for row in support}) == 1,
                f"{key} replicated requires distinct run IDs and consistent outcomes")
    if status == "candidate":
        require(confidence in ("observed-once", "replicated")
                and all(row["outcome"] == "success" for row in support),
                f"{key} candidate requires measured, correct improvements")
        scopes = {(row["case"], row["change"]) for row in support}
        for ref in lesson["counterexample_ids"]:
            other = experiments[ref]
            require((other["case"], other["change"]) not in scopes,
                    f"{key} resolve same-case counterevidence before proposing a draft")
    return lesson


def normalize(payload):
    data = fields(payload, "schema_version mode summary sources experiments experiences", "review",
                  dict(language="en", follow_up=[], synthesis=""))
    require(data["schema_version"] == VERSION, "unsupported schema_version")
    require(data["mode"] in MODES, "invalid mode")
    require(data["language"] in ("zh", "en"), "language must be zh or en")
    string(data["summary"], "summary")
    strings(data["follow_up"], "follow_up")
    require(isinstance(data["synthesis"], str), "invalid synthesis")
    if data["mode"] == "multi-session":
        string(data["synthesis"], "multi-session synthesis")
    sources = validate_sources(data["sources"], data["mode"])
    experiments = {key: validate_experiment(row, sources)
                   for key, row in index(data["experiments"], "experiments").items()}
    lessons = [validate_lesson(row, experiments) for row in index(data["experiences"], "experiences").values()]
    return dict(data, sources=list(sources.values()), experiments=list(experiments.values()), experiences=lessons)
