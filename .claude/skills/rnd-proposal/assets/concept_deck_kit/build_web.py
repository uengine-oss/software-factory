# -*- coding: utf-8 -*-
"""개념 설명편(애니메이션) + 제안서 도해(2부) → 단일 HTML 덱"""
import os, re, base64
import concepts_a as A, concepts_b as B

CONCEPTS = [A.c0, A.c1, A.c2, A.c3, A.c4, A.c5, B.c6, B.c7, B.c8, B.c9, B.c10, B.c11]

DIA = "../../build/dia"
# 2부 — 제안서에 실린 도해 (파일, 제목)
REPORT = [
    ("fig1",  "개발 대상 시스템 전체 개념도"),
    ("fig2",  "상세 시스템 아키텍처 · 수행기관 분담"),
    ("fig3a", "지식 구축 파이프라인"),
    ("fig3",  "행정 지식지도(RKG) 3계층 모델"),
    ("fig3c", "설계된 RKG 스키마 (사전 시연 실측)"),
    ("fig3b", "RAG 세 경로와 하이브리드 라우팅"),
    ("fig5",  "MCP 도구 정의와 권한 게이트"),
    ("fig4",  "정산 검토 BPMN 프로세스"),
    ("fig4b", "설치된 프로세스 정의 (실제 렌더)"),
    ("fig6",  "정산 검토 화면과 판단근거 패널"),
    ("fig7",  "온프레미스 LLMOps 배치 구조"),
    ("fig8",  "기보유 자산 → 신규 개발 → 산출물"),
    ("fig9",  "As-Is 대비 To-Be"),
]

CSS = r"""
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%;background:#070E17;color:#D7E6F2;
  font-family:'Apple SD Gothic Neo','Pretendard','Noto Sans KR',sans-serif;overflow:hidden}
#stage{position:fixed;inset:0;display:flex;align-items:center;justify-content:center;background:#070E17}
.slide{position:absolute;width:100vw;height:56.25vw;max-height:100vh;max-width:177.78vh;
  opacity:0;pointer-events:none;transition:opacity .45s ease}
.slide.active{opacity:1;pointer-events:auto}
.slide svg{width:100%;height:100%;display:block}
.slide.report{background:#fff;display:flex;align-items:center;justify-content:center;padding:2.2vh 2.2vw}
.slide.report img{max-width:100%;max-height:100%;object-fit:contain}
[data-from]{transition:opacity .55s ease}
[data-from].off{opacity:0}
#bar{position:fixed;left:0;right:0;bottom:0;height:3px;background:#12233A;z-index:40}
#bar>i{display:block;height:100%;background:linear-gradient(90deg,#6FD4DC,#45B088);width:0;transition:width .35s}
#hud{position:fixed;top:0;left:0;right:0;height:44px;display:flex;align-items:center;gap:14px;
  padding:0 18px;background:linear-gradient(#070E17ee,#070E1700);z-index:40;
  opacity:0;transition:opacity .3s;font-size:12.5px}
body.ui #hud,body.ui #nav,body.ui #hint{opacity:1}
#hud b{font-weight:700;color:#6FD4DC;letter-spacing:.4px}
#hud .sp{flex:1}
#hud .t{color:#7C97AE}
#nav{position:fixed;bottom:16px;right:18px;display:flex;gap:8px;z-index:40;opacity:0;transition:opacity .3s}
.btn{background:#12233A;border:1px solid #24405C;color:#B9D2E4;border-radius:8px;
  padding:7px 13px;font-size:12.5px;cursor:pointer;font-family:inherit}
.btn:hover{background:#1B3350;color:#fff}
.btn.on{background:#164A4E;border-color:#2E7E84;color:#8FE8EF}
#toc{position:fixed;inset:0;background:#070E17f2;z-index:60;display:none;overflow:auto;padding:56px 40px}
#toc.show{display:block}
#toc h3{font-size:13px;color:#6FD4DC;letter-spacing:2px;margin:22px 0 12px}
#toc .g{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}
#toc a{display:block;padding:11px 13px;background:#0E1B2A;border:1px solid #1E3752;border-radius:9px;
  color:#B9D2E4;text-decoration:none;font-size:12.5px;line-height:1.45}
#toc a:hover{border-color:#6FD4DC;color:#fff}
#toc a i{display:block;font-style:normal;color:#5F7C93;font-size:11px;margin-bottom:3px}
#hint{position:fixed;bottom:16px;left:18px;color:#3E5972;font-size:11.5px;z-index:40;opacity:0;transition:opacity .3s;pointer-events:none}
body.rec #hud,body.rec #nav,body.rec #hint,body.rec #bar{display:none!important}
body.light #hud{background:linear-gradient(#ffffffee,#ffffff00)}
body.light #hud b{color:#1B3A5C}
body.light #hud .t,body.light #pos{color:#66788A}
body.light #hint{color:#A8B6C2}
body.light #bar{background:#DCE3EC}
body.rec{cursor:none}
"""

JS = r"""
const slides=[...document.querySelectorAll('.slide')];
let cur=0, st=1, audioOn=false, player=null;
const bar=document.querySelector('#bar>i');
function stagesOf(i){return +(slides[i].dataset.stages||1)}
function apply(){
  const s=slides[cur];
  s.querySelectorAll('[data-from]').forEach(el=>{
    const f=+el.dataset.from, t=el.dataset.to?+el.dataset.to:999;
    el.classList.toggle('off', !(st>=f && st<=t));
  });
  s.dataset.stage=st;
  slides.forEach((x,i)=>x.classList.toggle('active',i===cur));
  document.body.classList.toggle('light', s.classList.contains('report'));
  document.getElementById('pos').textContent=(cur+1)+' / '+slides.length;
  document.getElementById('ttl').textContent=s.dataset.title||'';
  document.getElementById('stg').textContent=stagesOf(cur)>1?('· 단계 '+st+'/'+stagesOf(cur)):'';
  bar.style.width=((cur+(st/stagesOf(cur)))/slides.length*100)+'%';
  if(audioOn) play();
}
function play(){
  if(player){player.pause();player=null}
  player=new Audio('audio/'+slides[cur].id+'_'+st+'.mp3'); player.play().catch(()=>{});
}
function goto(i,s){cur=Math.max(0,Math.min(slides.length-1,i)); st=s||1; apply()}
function next(){ if(st<stagesOf(cur)) st++; else if(cur<slides.length-1){cur++;st=1} else return; apply() }
function prev(){ if(st>1) st--; else if(cur>0){cur--; st=stagesOf(cur)} else return; apply() }
addEventListener('keydown',e=>{
  if(e.key==='ArrowRight'||e.key===' '||e.key==='PageDown'){e.preventDefault();next()}
  else if(e.key==='ArrowLeft'||e.key==='PageUp'){e.preventDefault();prev()}
  else if(e.key==='ArrowDown'){e.preventDefault();goto(cur+1,1)}
  else if(e.key==='ArrowUp'){e.preventDefault();goto(cur-1,1)}
  else if(e.key==='Home')goto(0,1); else if(e.key==='End')goto(slides.length-1,1);
  else if(e.key==='t'||e.key==='Escape')document.getElementById('toc').classList.toggle('show');
  else if(e.key==='a')toggleAudio();
});
addEventListener('click',e=>{ if(e.target.closest('#toc,#nav,#hud'))return;
  (e.clientX < innerWidth*0.28) ? prev() : next(); });
function toggleAudio(){ audioOn=!audioOn;
  document.getElementById('ab').classList.toggle('on',audioOn);
  if(audioOn) play(); else if(player){player.pause();player=null} }
if(location.hash.indexOf('rec')>=0)document.body.classList.add('rec');
const _m=location.hash.match(/s=(\d+)/); if(_m){cur=Math.max(0,Math.min(slides.length-1,+_m[1]));}
document.body.classList.add('ui');
let hideT; addEventListener('mousemove',()=>{
  document.body.classList.add('ui');
  clearTimeout(hideT); hideT=setTimeout(()=>document.body.classList.remove('ui'),2600)});
window.deck={goto,next,prev,apply,
  set stage(v){st=v;apply()}, get stage(){return st},
  get index(){return cur}, get count(){return slides.length},
  stagesOf, ids:slides.map(s=>s.id),
  meta:slides.map((s,i)=>({id:s.id,title:s.dataset.title,stages:stagesOf(i),kind:s.dataset.kind}))};
apply();
"""


def build():
    secs, toc_c, toc_r = [], [], []
    for i, f in enumerate(CONCEPTS):
        html = f()
        secs.append(html)
        m = re.search(r'id="(.*?)".*?data-title="(.*?)"', html)
        title = m.group(2)
        toc_c.append(f'<a href="#" onclick="deck.goto({i},1);document.getElementById(\'toc\')'
                     f'.classList.remove(\'show\');return false"><i>{i+1:02d}</i>{title or "표지"}</a>')
    n = len(CONCEPTS)
    for j, (fid, title) in enumerate(REPORT):
        p = os.path.join(DIA, fid + ".png")
        if not os.path.exists(p):
            print(f"  ! 없음: {p}"); continue
        b64 = base64.b64encode(open(p, "rb").read()).decode()
        secs.append(f'<section class="slide report" id="r{j+1:02d}" data-stages="1" data-kind="report" '
                    f'data-title="{title}"><img src="data:image/png;base64,{b64}" alt="{title}"></section>')
        toc_r.append(f'<a href="#" onclick="deck.goto({n+len(toc_r)},1);document.getElementById(\'toc\')'
                     f'.classList.remove(\'show\');return false"><i>{j+1:02d}</i>{title}</a>')

    html = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI 기반 지능형 조직 운영 플랫폼 — 행정 AI 아키텍처 개념 설명</title>
<style>{CSS}</style></head><body>
<div id="hud"><b>AI 기반 지능형 조직 운영 플랫폼</b><span class="t">행정 AI 아키텍처 개념 설명 · 지정공모 (1-2-5)</span>
<span class="sp"></span><span class="t" id="ttl"></span><span class="t" id="stg"></span><span id="pos"></span></div>
<div id="stage">{''.join(secs)}</div>
<div id="bar"><i></i></div>
<div id="nav">
  <button class="btn" onclick="prev()">◀</button>
  <button class="btn" onclick="next()">▶</button>
  <button class="btn" id="ab" onclick="toggleAudio()">🔊 해설</button>
  <button class="btn" onclick="document.getElementById('toc').classList.toggle('show')">목차</button>
</div>
<div id="hint">← → 이동 · 클릭 이동 · T 목차 · A 해설음성</div>
<div id="toc">
  <h3>1부 · 개념 설명 (애니메이션)</h3><div class="g">{''.join(toc_c)}</div>
  <h3>2부 · 제안서 도해</h3><div class="g">{''.join(toc_r)}</div>
  <p style="margin-top:26px;color:#3E5972;font-size:11.5px">ESC 또는 T 로 닫기</p>
</div>
<script>{JS}</script></body></html>"""
    open("deck.html", "w", encoding="utf-8").write(html)
    print(f"deck.html  ({len(html)/1024:.0f} KB)  concept={len(CONCEPTS)}  report={len(toc_r)}  total={len(secs)}")


if __name__ == "__main__":
    build()
