#!/usr/bin/env python3
"""약속 검사 — 자료가 schema/ 의 꼴과 맞는지, 서로 가리키는 것이 어긋나지 않는지 본다(표준 라이브러리만).

    python3 templates/company/contracts/check.py                      examples/ 를 모두 본다
    python3 templates/company/contracts/check.py <파일.json|.jsonl>…   그 파일만 본다

자료 맨 위 "v" 가 어느 꼴인지 말한다("growth-report/1" → schema/growth-report.schema.json). 방문 기록 한 줄만 짧게 "v": 1 로 적는다. 끝 코드: 0 맞음 · 1 틀림 · 2 인자.
JSON Schema 가운데 이 폴더가 쓰는 낱말만 안다. 모르는 낱말을 스키마에 쓰면 틀림으로 알린다(조용히 넘어가지 않게).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = os.path.join(HERE, "schema")
KNOWN = {"$schema", "$id", "$ref", "$defs", "title", "description", "type", "const", "enum", "pattern", "minLength", "maxLength", "minimum", "maximum",
         "required", "properties", "additionalProperties", "items", "minItems", "maxItems", "oneOf"}
TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def is_type(value, name):
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, TYPES[name])


def problems(value, schema, root=None, at=""):
    """틀린 곳을 사람이 읽을 글로 — ["자리: 이유", …]. 값 자체는 싣지 않는다(무엇이 들었을지 모르므로)."""
    root = root or schema
    strange = set(schema) - KNOWN
    if strange:
        return ["%s: 검사기가 모르는 스키마 낱말 %s" % (at or "맨 위", ", ".join(sorted(strange)))]
    if "$ref" in schema:
        node = root
        for part in schema["$ref"].lstrip("#/").split("/"):
            node = node[part]
        return problems(value, node, root, at)
    where, out = at or "맨 위", []
    if "oneOf" in schema:
        tries = [problems(value, s, root, at) for s in schema["oneOf"]]
        if sum(not t for t in tries) != 1:
            return ["%s: 맞는 꼴이 하나가 아님" % where] + min(tries, key=len)
    types = schema.get("type")
    if types and not any(is_type(value, t) for t in ([types] if isinstance(types, str) else types)):
        return ["%s: %s 이어야 함" % (where, types if isinstance(types, str) else " 또는 ".join(types))]
    if "const" in schema and value != schema["const"]:
        out.append("%s: %s 이어야 함" % (where, schema["const"]))
    if "enum" in schema and value not in schema["enum"]:
        out.append("%s: 정해진 값이 아님" % where)
    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            out.append("%s: 꼴이 다름(%s)" % (where, schema["pattern"]))
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", 10 ** 9):
            out.append("%s: 길이가 맞지 않음" % where)
    if is_type(value, "number") and not schema.get("minimum", value) <= value <= schema.get("maximum", value):
        out.append("%s: 범위를 벗어남" % where)
    if isinstance(value, dict):
        props = schema.get("properties", {})
        out += ["%s: 「%s」이 없음" % (where, k) for k in schema.get("required", []) if k not in value]
        for k, v in value.items():
            here = "%s.%s" % (at, k) if at else k
            if k in props:
                out += problems(v, props[k], root, here)
            elif schema.get("additionalProperties", True) is False:
                out.append("%s: 약속에 없는 이름" % here)
            elif isinstance(schema.get("additionalProperties"), dict):
                out += problems(v, schema["additionalProperties"], root, here)
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", 10 ** 9):
            out.append("%s: 개수가 맞지 않음" % where)
        for i, v in enumerate(value):
            out += problems(v, schema.get("items", {}), root, "%s[%d]" % (at, i))
    return out


def load_schema(version):
    version = "growth-event/1" if type(version) is int and version == 1 else version
    m = re.fullmatch(r"([a-z-]+)/(\d+)", version if isinstance(version, str) else "")
    path = os.path.join(SCHEMA, (m.group(1) if m else "") + ".schema.json")
    if not m or not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def check(value):
    """자료 하나의 꼴 → 틀린 곳. "v" 를 모르면 그것도 틀린 것이다."""
    schema = load_schema(value.get("v") if isinstance(value, dict) else None)
    return problems(value, schema) if schema else ["맨 위: 「v」가 없거나 모르는 약속"]


def proposal_problems(proposal, report):
    """초안이 보고서에 있는 것만 말하는지 — 꼴 검사로는 볼 수 없는 것."""
    out, by_id = [], {f["id"]: f for f in report["findings"]}
    if proposal["source"] != report["source"]:
        out.append("source: 보고서는 %s 기록인데 초안은 %s 로 적음" % (report["source"], proposal["source"]))
    for e in proposal["evidence"]:
        f = by_id.get(e["finding"])
        if e["report"] != report["id"] or not f:
            out.append("evidence: %s 의 %s 를 찾을 수 없음" % (e["report"], e["finding"]))
            continue
        for name, number in e["numbers"].items():
            if f["numbers"].get(name) != number:
                out.append("evidence: %s 의 %s 가 보고서의 숫자와 다름" % (e["finding"], name))
        if proposal["basis"] == "apply" and f["verdict"] != "higher":
            out.append("basis: %s 는 B 가 더 낫다고 정해지지 않아 「적용」의 근거로 쓸 수 없음 — 「더 알아보기」로 적음" % e["finding"])
    return out


def read(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    return [json.loads(x) for x in text.splitlines() if x.strip()] if path.endswith(".jsonl") else [json.loads(text)]


def main(argv):
    folder = os.path.join(HERE, "examples")
    paths = argv or [os.path.join(folder, n) for n in sorted(os.listdir(folder)) if n.endswith((".json", ".jsonl"))]
    bad = 0
    for p in paths:
        try:
            found = ["%d째 · %s" % (i, x) for i, v in enumerate(read(p), 1) for x in check(v)]
        except (OSError, ValueError) as e:
            found = ["읽을 수 없음(%s)" % type(e).__name__]
        print("%s %s" % ("틀림" if found else "맞음", os.path.basename(p)))
        for x in found:
            print("   " + x)
        bad += bool(found)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
