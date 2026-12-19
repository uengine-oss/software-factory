#!/usr/bin/env node
// 전 과정 통합 데모 — 지식 구축(빌드타임①) → MCP 연결·프로세스 정의(빌드타임②) → 에이전트 실행(런타임).
// 모든 화면은 실제 실행에서 캡처한 원본이며, 구간 표지 슬라이드만 별도로 그린다.
// playwright 가 설치된 폴더에서 실행한다 (npm i playwright). DEMO_ROOT = 시연 폴더(기본: 현재 폴더).
import { chromium } from 'playwright';
import fs from 'node:fs'; import path from 'node:path';
const ROOT=process.env.DEMO_ROOT||process.cwd();
const BRAND=process.env.DEMO_BRAND||'우리 플랫폼 · 시연 업무';
const STACK=process.env.DEMO_STACK||'제품 · 데이터베이스 구성';
const A=path.join(ROOT,'video-full','assets'); const OUT=path.join(ROOT,'video-full');
const raw=path.join(OUT,'raw'); fs.mkdirSync(raw,{recursive:true});
const FAST=!!process.env.FAST;
const dur=Object.fromEntries(JSON.parse(fs.readFileSync(path.join(OUT,'narration','durations.json'),'utf8')).map(d=>[d.scene,d.duration]));
const b=await chromium.launch({headless:true});
const c=await b.newContext({viewport:{width:1920,height:1080},locale:'ko-KR',recordVideo:{dir:raw,size:{width:1920,height:1080}}});
const p=await c.newPage();
const t0=Date.now(); const T=[]; let sAt=t0, cur=0;
const now=()=>(Date.now()-t0)/1000;
const mark=s=>{cur=s;sAt=Date.now();T.push({scene:s,start_sec:Number(now().toFixed(2))});console.log(`scene ${s} t=${now().toFixed(1)}s`);};
async function hold(x=1.2){const need=(dur[cur]||6)+x;const el=(Date.now()-sAt)/1000;const r=need-el;if(r>0)await p.waitForTimeout(FAST?Math.min(r*1000,500):r*1000);}
const b64=f=>fs.readFileSync(path.join(A,f)).toString('base64');
const CH = {1:'빌드타임 ① 지식 구축', 2:'빌드타임 ② 지식 → 에이전트 연결', 3:'런타임 — 에이전트 실행'};
async function shot(file,title,sub,chapter,pan=false){
  // pan: true = 세로 스크롤, 'x' = 세로 꽉 채우고 가로 스크롤(가로로 긴 도면용)
  await p.setContent(`<!doctype html><html><head><meta charset="utf-8"><style>
  *{box-sizing:border-box;margin:0}body{background:#0b1018;font-family:"NanumGothic","Apple SD Gothic Neo",sans-serif;overflow:hidden}
  .bar{height:70px;background:#141d2b;color:#eef3f9;display:flex;align-items:center;gap:18px;padding:0 26px;border-bottom:1px solid #26344a}
  .ch{font-size:13px;font-weight:800;letter-spacing:.05em;color:#0b1018;background:#7fb2e5;border-radius:20px;padding:5px 14px;white-space:nowrap}
  .ch.c2{background:#b3a4de}.ch.c3{background:#e0b062}
  .tt{font-family:"NanumMyeongjoExtraBold","Nanum Myeongjo",serif;font-size:23px;white-space:nowrap}
  .sb{font-size:14px;color:#9fc0dd;margin-left:auto;text-align:right}
  .vp{height:1010px;overflow:hidden;position:relative;background:#0b1018}
  img{width:1920px;display:block;position:absolute;left:0;top:0}
  </style></head><body>
  <div class="bar"><span class="ch c${chapter}">${CH[chapter]}</span><span class="tt">${title}</span><span class="sb">${sub}</span></div>
  <div class="vp"><img id="i" src="data:image/png;base64,${b64(file)}"></div></body></html>`);
  await p.waitForTimeout(650);
  if(pan==='x'){
    // 세로를 뷰포트에 꽉 채운 뒤 좌→우로 훑는다. 가로로 긴 BPMN 도면의 글씨를 읽을 수 있게 한다.
    const w = await p.evaluate(()=>{const i=document.getElementById('i');
      const w=1010/i.naturalHeight*i.naturalWidth; i.style.width=w+'px'; i.style.top='0px'; return w;});
    const over=Math.max(0,w-1920);
    if(over>4){
      const steps=FAST?2:34, total=(dur[cur]||8)*1000*0.80;
      await p.waitForTimeout(FAST?50:900);
      for(let i=1;i<=steps;i++){ await p.evaluate(x=>{document.getElementById('i').style.left=`-${x}px`;}, Math.round(over*i/steps));
        await p.waitForTimeout(FAST?30:total/steps); }
    }
  } else if(pan){
    const nat = await p.evaluate(()=>{const i=document.getElementById('i');return i.naturalHeight/i.naturalWidth*1920;});
    const over = Math.max(0, nat-1010);
    if(over>4){
      const steps=FAST?2:16, total=(dur[cur]||8)*1000*0.68;
      for(let i=1;i<=steps;i++){ await p.evaluate(y=>{document.getElementById('i').style.top=`-${y}px`;}, Math.round(over*i/steps));
        await p.waitForTimeout(FAST?50:total/steps); }
    }
  }
}
async function slide(title,body,flow=''){
  await p.setContent(`<!doctype html><html><head><meta charset="utf-8"><style>
  *{box-sizing:border-box;margin:0}body{background:#0e1420;color:#eef3f9;font-family:"NanumGothic","Apple SD Gothic Neo",sans-serif}
  .s{height:1080px;padding:70px 90px;position:relative;background:radial-gradient(circle at 88% 4%,#28405f 0,transparent 34%),radial-gradient(circle at 5% 96%,#3c3560 0,transparent 30%),linear-gradient(135deg,#0e1420,#131c2c)}
  .br{color:#9fc4e8;font-weight:800;letter-spacing:.07em;font-size:21px}.br:before{content:'●';color:#7fb2e5;margin-right:12px}
  h1{font-family:"NanumMyeongjoExtraBold","Nanum Myeongjo",serif;font-size:48px;line-height:1.25;margin:32px 0 22px;white-space:pre-line;letter-spacing:-.03em}
  .b{font-size:23px;line-height:1.72;color:#b9c8d8;white-space:pre-line;max-width:1620px}
  .f{display:flex;gap:10px;align-items:center;margin-top:36px;flex-wrap:wrap}
  .n{padding:13px 18px;border:1px solid #46688f;background:#18263c;border-radius:13px;font-size:17px;font-weight:700}
  .n.k{border-color:#6fa8dc;background:#152a41}.n.a{border-color:#8d7bc0;background:#241f3a}.n.h{border-color:#d7a94e;background:#31280f}
  .ar{font-size:22px;color:#6f9ccc}
  .ft{position:absolute;left:90px;right:90px;bottom:42px;display:flex;justify-content:space-between;color:#748ea6;font-size:16px}
  </style></head><body><div class="s"><div class="br">${BRAND}</div>
  <h1>${title}</h1><div class="b">${body}</div><div class="f">${flow}</div>
  <div class="ft"><span>실제 실행 기록 — 재연 아님</span><span>${STACK}</span></div></div></body></html>`);
  await p.waitForTimeout(650);
}

mark(1); await slide('지식을 짓는 일부터 에이전트가 일하는 순간까지',
 '빌드타임 두 단계와 런타임 한 단계를 하나로 이어서 봅니다.\n① 온톨로지 구축 → ② 지식을 MCP 로 에이전트에 연결하고 프로세스를 정의 → ③ 에이전트가 실제 업무를 처리',
 '<div class="n k">① 지식 구축</div><div class="ar">→</div><div class="n a">② MCP 연결 · 프로세스 정의</div><div class="ar">→</div><div class="n h">③ 런타임 실행</div>'); await hold();

mark(2); await shot('s01.png','이기종 4개 시스템','rnd_pms · rnd_acct (PostgreSQL) / rnd_hr · rnd_perf (MySQL)',1); await hold();
mark(3); await shot('s02.png','구축 마법사 ① 소스','데이터소스 선택 — 스키마·테이블 수가 그대로 노출된다',1); await hold();
mark(4); await shot('s03.png','구축 마법사 ③ 의도','구축 의도 + Golden Question 3종 — 이 질문이 설계를 지배한다',1); await hold();
mark(5); await shot('s04.png','구축 에이전트 실행','카탈로그 탐색 → 클래스 판정 → 페더레이션 뷰 → 바인딩 → 관계 → behavior',1); await hold();
mark(6); await shot('s05.png','구축 결과','12 virtual 클래스 · 관계 14 · 판정 뷰 1 · behavior 3 · 그래프 복제 0건',1,true); await hold();
mark(7); await shot('s06.png','Golden Question 자가 검증','3/3 — 답변마다 근거 조문과 데이터 출처 · 한계도 스스로 적는다',1); await hold();
mark(8); await shot('s07.png','완성된 「행정 지식지도」 스키마','규범 10 · 판단 11 · 기록 12 — 라이브 온톨로지에서 추출',1,true); await hold();

mark(9);  await shot('s08.png','온톨로지 → 표준 MCP 서버로 노출','업무 플랫폼에 온톨로지 검색 MCP 등록 — 공통 도구 계층',2); await hold();
mark(10); await shot('s09.png','조직도에 에이전트 배치','연구지원팀 — 에이전트 5종을 사람 조직과 나란히, 각자에 MCP 도구 바인딩',2,true); await hold();
mark(11); await shot('s10.png','BPMN 2.0 프로세스 정의','위 레인 = 사람 · 아래 레인 = AI 에이전트 · 배타 게이트웨이로 승인/반려 분기',2,'x'); await hold();

mark(12); await shot('s11.png','① 적용 규정 확정 (시점 기준)','집행일자별 유효 조문 확정 · 개정 전·후 분리',3); await hold();
mark(13); await shot('s12.png','② 집행 검토','R1~R10 대조 · 계상률·참여율 산출 · 적용 규칙과 출처 동반',3); await hold();
mark(14); await shot('s13.png','③ 증빙·성과 검증','회의비 1인 상한 · 장비 사전승인 누락 · 성과 중복 계상',3); await hold();
mark(15); await shot('s14.png','④ 교차 검증 (독립 재판정)','원 조문·원 데이터로 다시 확인 — 이 활동에서만 도구 33회 호출',3); await hold();
mark(16); await shot('s15.png','⑤ 담당자 승인 후 결과서·공문','승인 전까지 실행되지 않는다 · 전체 도구 호출 62회 · 오류 0건',3); await hold();
mark(17); await shot('s16.png','완성된 지식지도에 직접 질의','R3 → CITES → 조문 3건(유효기간) · 집행건 1,284 = 913 / 371',3,true); await hold();

mark(18); await slide('확인된 것과 아직 없는 것',
 '확인된 것 — Golden Question 이 설계를 지배하는 지식 구축, 표준 MCP 를 통한 지식·에이전트 연결,\nBPMN 위의 다중 에이전트 협업과 교차 검증, 사람의 승인 게이트, 집행일자 기준 시점 판정.\n\n아직 없는 것 — HWP 문서 파싱, 레거시 코드 기반 의미 복원·리니지, 기간계 쓰기와 보상 트랜잭션,\nDMN 결정론적 검증기, 폐쇄망 경량 sLLM. 이것이 본 과제의 개발 대상입니다.',
 '<div class="n k">지식 구축 ✓</div><div class="ar">+</div><div class="n a">MCP 연결 ✓</div><div class="ar">+</div><div class="n h">런타임 실행 ✓</div><div class="ar">→</div><div class="n">HWP · 리니지 · 쓰기 · DMN · sLLM — 개발 대상</div>');
await hold(2.2);

fs.writeFileSync(path.join(OUT,'scenes-timing.json'), JSON.stringify(T,null,2));
await c.close(); await b.close();
const w=fs.readdirSync(raw).filter(f=>f.endsWith('.webm')).map(f=>path.join(raw,f)).sort((a,b)=>fs.statSync(b).mtimeMs-fs.statSync(a).mtimeMs)[0];
if(w){fs.renameSync(w,path.join(raw,'demo-raw.webm'));console.log('video ->',path.join(raw,'demo-raw.webm'));}
console.log('done');
