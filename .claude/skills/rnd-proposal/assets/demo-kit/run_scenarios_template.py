#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""정산 검토 5개 시나리오를 온톨로지 에이전트로 실행하고 골든 팩트로 채점한다.

에이전트에게는 도구 목록과 스키마 그룹만 준다. 호출 순서·SQL 은 지정하지 않는다.
"""
import json, re, sys, os, time, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcp import MCP, SEARCH

SG = "행정 지식지도"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "runs")
os.makedirs(OUT, exist_ok=True)

SCENARIOS = [
 dict(id="S1", domain="규정해석 (Time-aware)", agent="규정해석 에이전트",
   q=("과제 2026-DEMO-041 의 **전체 비목을 포함한** 정산 대상 집행건 총 건수는 몇 건인가? "
      "연구수당 한도를 정한 고시가 2027-03-01 시행으로 개정되었다면, 집행일자 기준으로 "
      "개정 전 조문이 적용되는 집행건과 개정 후 조문이 적용되는 집행건은 각각 몇 건인가? "
      "(비목으로 한정하지 말고 이 과제의 모든 집행건을 대상으로 집계하라.) "
      "각 시점에 적용되는 연구수당 한도는 몇 %인지 근거 조문과 함께 제시하라."),
   expect=[r"1,?284", r"913", r"371", r"20\s*%|100분의\s*20", r"25\s*%|100분의\s*25"]),
 dict(id="S2", domain="집행검토 R3 (연구수당 한도)", agent="집행검토 에이전트",
   q=("과제 2026-DEMO-041 의 연구수당 계상률을 산출하라. 인건비 총액과 연구수당 합계를 "
      "각각 제시하고, 한도 초과 여부와 초과액을 판정하라. 판정 근거가 된 조문을 인용하라."),
   expect=[r"71,?000,?000", r"17,?120,?000", r"24\.1", r"2,?920,?000", r"제24조|제12조"]),
 dict(id="S3", domain="집행검토 R2 (참여율 130%)", agent="집행검토 에이전트",
   q=("과제 2026-DEMO-041 에 참여하는 연구원 중 전 과제를 합산한 총 참여율이 한도를 초과한 "
      "사람이 있는가? 있다면 누구이고 합계 참여율은 얼마이며 어느 과제들에 참여하고 있는가? "
      "한도의 근거 조문을 제시하라."),
   expect=[r"EMP-2041|윤가람", r"140", r"130", r"제20조"]),
 dict(id="S4", domain="증빙검증 R4·R5", agent="증빙검증 에이전트",
   q=("과제 2026-DEMO-041 의 집행건 중 ① 회의비인데 1인당 상한을 초과한 전표와 "
      "② 건당 3천만원을 초과하는 장비 구입인데 사전승인 문서가 첨부되지 않은 전표를 각각 찾아라. "
      "전표번호·금액·산출근거·위반 조문을 제시하라."),
   expect=[r"V-2027-0233", r"68,?000", r"V-2027-0198", r"32,?000,?000", r"별표2|제31조", r"Ⅳ|IV|공고"]),
 dict(id="S5", domain="성과검증 R17 (중복 계상)", agent="성과검증 에이전트",
   q=("과제 2026-DEMO-041 이 신고한 연구성과 중 다른 과제에도 중복 신고된 것이 있는가? "
      "있다면 식별번호와 중복 신고된 과제번호를 제시하고, 중복 계상을 금지하는 근거 조문을 인용하라."),
   expect=[r"10\.1234/demo\.2027\.0412", r"2026-DEMO-018", r"제16조"]),
]

PREAMBLE = (
 f"당신은 공공 연구관리기관의 연구개발비 정산 검토 담당 AI 에이전트다. "
 f"스키마 그룹 「{SG}」의 온톨로지만을 근거로 답하라.\n\n"
 "[절차]\n"
 "1. 판단 규칙은 JudgmentRule 클래스(R1~R17)에 있다. 먼저 해당 규칙을 찾아 읽고, 그 규칙이 "
 "CITES 로 가리키는 NormArticle(근거 조문)을 확인한 뒤 적용하라. 규칙을 스스로 만들지 마라.\n"
 "2. NormArticle 에는 effective_from / effective_to 가 있다. 집행일자를 기준으로 그 시점에 "
 "유효한 조문만 적용하라.\n"
 "3. 기록 계층 클래스는 모두 가상 클래스다. 그래프에 인스턴스가 없으므로 "
 "ontology_resolve_entity / ontology_graph_cypher 는 0건을 돌려준다. 반드시 "
 "ontology_get_datasource_schema 로 컬럼을 확인한 뒤 ontology_query_datasource_sql 로 조회하라.\n\n"
 "[클래스 → 테이블 대응]  ※ class_name 인자에는 반드시 온톨로지 클래스명을, SQL 안에는 테이블명을 쓴다\n"
 "  Project→doc_project · Agreement→doc_agreement (datasource: rnd_pms)\n"
 "  BudgetItem→mst_budget_item · Voucher→doc_voucher · Evidence→doc_evidence (datasource: rnd_acct)\n"
 "  Researcher→emp_master · Participation→participation · Payroll→payroll (datasource: rnd_hr)\n"
 "  Outcome→outcome · NtisRef→ntis_ref (datasource: rnd_perf)\n\n"
 "[SQL 규칙]\n"
 "  · 단일 데이터소스 조회는 접두사 없이 쓴다 — FROM doc_voucher\n"
 "  · 서로 다른 데이터소스를 조인할 때만 모든 테이블에 접두사를 붙인다 — "
 "FROM rnd_pms.doc_project p JOIN rnd_hr.payroll y ON ...\n"
 "  · 과제 식별 컬럼 표기가 시스템마다 다르다: rnd_pms/rnd_acct 는 project_id, "
 "rnd_hr/rnd_perf 는 ref_project_id 다.\n\n"
 "[출력]\n"
 "모든 판정에 ① 적용 규칙 코드 ② 인용 조문(제N조) ③ 조회한 시스템·테이블·행수 ④ 산식과 "
 "실제 수치를 함께 제시하라. 수치는 반드시 SQL 집계 결과를 쓰고 추정하지 마라.\n\n"
 "질문: "
)

def grade(answer, expect):
    hits = [(p, bool(re.search(p, answer))) for p in expect]
    return all(h for _, h in hits), hits

def main():
    only = sys.argv[1:] or None
    s = MCP(SEARCH, timeout=600)
    results = []
    for sc in SCENARIOS:
        if only and sc["id"] not in only: continue
        print(f"\n─── {sc['id']} {sc['domain']} ({sc['agent']})")
        t0 = time.time()
        try:
            r = s.call("ontology_query", question=PREAMBLE + sc["q"], schema_name=SG)
        except Exception as e:
            r = {"error": str(e)}
        el = time.time() - t0
        ans = r.get("answer", "") if isinstance(r, dict) else str(r)
        meta = r.get("meta", {}) if isinstance(r, dict) else {}
        srcs = r.get("sources", []) if isinstance(r, dict) else []
        # 실행 근거 추출 — 답변이 인용한 시스템·테이블, 근거 조문, 참조 그래프 노드
        tables = sorted(set(re.findall(r"rnd_(?:pms|acct|hr|perf)\.[a-z_]+", ans)))
        norms  = sorted(set(re.findall(r"제\d+조(?:의\d+)?", ans)))
        rules  = sorted(set(re.findall(r"R\d+_[A-Za-z]+", ans)))
        tools  = tables
        ok, hits = grade(ans, sc["expect"])
        print(f"    {el:.1f}s  참조노드 {meta.get('referenced_node_count',0)}  "
              f"조회 테이블 {len(tables)}  인용 조문 {len(norms)}  판정 {'충족' if ok else '미충족'}")
        for p, h in hits: print(f"      [{'O' if h else 'X'}] {p}")
        results.append(dict(**{k: sc[k] for k in ("id","domain","agent","q")},
                            elapsed=round(el,1), tool_calls=len(tables), passed=ok,
                            referenced_nodes=meta.get("referenced_node_count",0),
                            tables_used=tables, norms_cited=norms, rules_applied=rules,
                            source_nodes=[{"label":(x.get("labels") or [""])[0],"name":x.get("name")} for x in srcs],
                            hits={p:h for p,h in hits}, answer=ans, raw=r))
        with open(f"{OUT}/{sc['id']}.json","w",encoding="utf-8") as f:
            json.dump(results[-1], f, ensure_ascii=False, indent=2)
    summ = dict(executed_at=dt.datetime.now().isoformat(timespec="seconds"),
                schema_group=SG,
                total=len(results), passed=sum(1 for r in results if r["passed"]),
                tables_used=sorted({t for r in results for t in r["tables_used"]}),
                norms_cited=sorted({n for r in results for n in r["norms_cited"]}),
                rules_applied=sorted({x for r in results for x in r["rules_applied"]}),
                referenced_nodes=sum(r["referenced_nodes"] for r in results),
                elapsed=round(sum(r["elapsed"] for r in results),1),
                scenarios=[{k:r[k] for k in ("id","domain","agent","elapsed","referenced_nodes",
                            "tables_used","norms_cited","rules_applied","passed")} for r in results])
    with open(f"{OUT}/summary.json","w",encoding="utf-8") as f:
        json.dump(summ, f, ensure_ascii=False, indent=2)
    print(f"\n═══ {summ['passed']}/{summ['total']} 충족 · {summ['elapsed']}초")
    print(f"    조회 시스템·테이블 {len(summ['tables_used'])}종: {', '.join(summ['tables_used'])}")
    print(f"    인용 조문 {len(summ['norms_cited'])}종 · 적용 규칙 {len(summ['rules_applied'])}종 · 참조 그래프 노드 {summ['referenced_nodes']}")

if __name__ == "__main__":
    main()
