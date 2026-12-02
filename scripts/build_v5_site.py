#!/usr/bin/env python3
"""build_v5_site.py — v10 每日页：只留内容。

设计口径（2026-11-08，用户明确要求）：
- 顶部不要模式按钮 / 分钟数 / 分段导航 / 站点链接 / 提示文案；
- 新词与语法各自一个局部遮挡开关；
- 当天语法三题，洗牌后一次列出，支持错题重练；
- 新词分日语、中文与韩语读音两列，例句直接显示；
- 底部只有一个「完成」按钮，上报当天学习情况到 /api/progress。

构建期生成全部 HTML；前端 app.js 只负责遮挡 / 朗读 / 判分 / 完成上报。
其余页面（首页、资源页、真人听力页、资料库、复习集、五日单元）保持不变。
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
from pathlib import Path

import ko_pron
from daily_questions import build_daily_questions, vocabulary_display
from wago import build_wago_html

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "knowledge/seeds"
OUT = ROOT / "web"
DATA = OUT / "data"


def read(name):
    return [json.loads(x) for x in (SEED / name).read_text(encoding="utf-8").splitlines() if x.strip()]


def esc(s):
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


CSS = r"""
[hidden]{display:none!important}
:root{--bg:#fbfaf7;--surface:#fff;--ink:#1d1c1a;--muted:#6b6862;--line:#e4e0d8;
--accent:#963e31;--accent-ink:#fffaf6;--ok:#2e7d4f;--bad:#b3261e;--radius:14px;--max:760px}
@media (prefers-color-scheme:dark){:root{--bg:#171614;--surface:#201f1c;--ink:#efede7;
--muted:#a39e94;--line:#35322c;--accent:#ffb297;--accent-ink:#40241c;--ok:#6fbf8f;--bad:#f08a80}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);
font:16px/1.7 -apple-system,BlinkMacSystemFont,"Hiragino Sans","Noto Sans JP","PingFang SC",sans-serif}
a{color:var(--accent)}
.wrap{max-width:var(--max);margin:0 auto;padding:18px 14px 104px}
h1.lesson{font-size:17px;font-weight:650;margin:0 0 16px;color:var(--muted)}
h1.lesson b{color:var(--ink)}
section.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);
padding:16px;margin:14px 0}
h2{font-size:16px;margin:0 0 10px;display:flex;align-items:center;gap:8px}
h2 .count{font-size:12px;color:var(--muted);font-weight:400}
.btn{border:1px solid var(--line);background:var(--surface);color:var(--ink);border-radius:10px;
padding:9px 14px;font-size:15px;cursor:pointer}
.btn.primary{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.btn:disabled{opacity:.45;cursor:not-allowed}
.small{font-size:12px;color:var(--muted)}
.review-link{display:inline-block;margin-bottom:8px;color:var(--accent)}
.mask,.mask[data-role]{filter:blur(6px);color:transparent;user-select:none}
.mask.peek,.mask.peek[data-role]{filter:none;color:inherit}
.scope-fab{position:fixed;z-index:20;right:14px;bottom:calc(14px + env(safe-area-inset-bottom));
display:inline-flex;align-items:center;gap:7px;min-height:46px;padding:0 17px;border-radius:999px;
border:1px solid var(--line);background:var(--surface);color:var(--ink);font:inherit;font-size:14px;
box-shadow:0 6px 22px rgba(0,0,0,.2);cursor:grab;touch-action:none;user-select:none;
max-width:calc(100vw - 28px);-webkit-tap-highlight-color:transparent}
.scope-fab[hidden]{display:none}
.scope-fab.dragging{cursor:grabbing;box-shadow:0 10px 30px rgba(0,0,0,.26)}
.scope-fab .fab-scope{font-size:12px;color:var(--muted)}
.scope-fab .fab-mode{font-weight:600}
.scope-fab[data-mode="ja"] .fab-mode,.scope-fab[data-mode="zh"] .fab-mode{color:var(--accent)}
.scope-fab:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
@media print{.scope-fab{display:none}}
.show-all{float:right;margin:0 0 6px 10px;font:inherit;font-size:11px;padding:3px 10px;
border:1px solid var(--line);border-radius:999px;background:var(--surface);color:var(--muted);cursor:pointer}
.show-all:disabled{opacity:.75;cursor:default}
.item.co-show .mask,.gcard.co-show .mask{filter:none!important;color:inherit!important}
.item{border-top:1px dashed var(--line);padding:14px 0}
.item:first-of-type{border-top:0;padding-top:2px}
.jp{font-size:23px;font-weight:700;overflow-wrap:anywhere;line-height:1.4}
.vocab-pair{display:grid;grid-template-columns:minmax(0,2.2fr) minmax(0,2.8fr);
column-gap:clamp(12px,4vw,44px);align-items:start;text-align:left}
.vocab-pair .zh{margin-top:0;font-size:18px;font-weight:600}
.jp.small-jp{font-size:15px;font-weight:600}
.word-line{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
.ko-inline{color:var(--accent);letter-spacing:.02em;word-break:keep-all;overflow-wrap:normal}
.kana-line .ko-inline{font-size:.92em}
.jp .ko-inline{font-size:.6em;font-weight:400}
.ex .speak{margin:2px 0}
.kana-line{font-size:12px;color:var(--muted);letter-spacing:.04em;margin-bottom:1px}
.ko-read{font-size:14px;color:var(--accent);margin-top:2px;letter-spacing:.02em;overflow-wrap:anywhere}
.ko-read .lb{font-size:11px;color:var(--muted);letter-spacing:0;margin-right:6px;vertical-align:1px}
.zh{font-size:16px;margin-top:2px;overflow-wrap:anywhere}
.ko{font-size:12.5px;color:var(--muted);margin-top:2px}
.ex{margin-top:8px;padding-left:10px;border-left:2px solid var(--line)}
.ex-ja{font-size:15px;overflow-wrap:anywhere}
.ex-ko{font-size:13px;color:var(--accent);overflow-wrap:anywhere;margin-bottom:1px}
.ex-zh{font-size:14px;color:var(--muted);margin-top:1px;overflow-wrap:anywhere}
.speak{border:0;background:none;color:var(--accent);font-size:12px;cursor:pointer;padding:2px 0}
ruby rt{font-size:.55em;color:var(--muted);font-weight:400}
.rates{display:flex;gap:6px;margin-top:6px}
.rates button{font:inherit;font-size:11px;padding:3px 9px;border:1px solid var(--line);
border-radius:999px;background:var(--surface);color:var(--muted);cursor:pointer}
.rates button[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.pattern{font-size:21px;font-weight:700;overflow-wrap:anywhere}
.grammar-transfer{margin:0 0 5px;font-size:1.13rem;line-height:1.5;overflow-wrap:anywhere}
.grammar-example .ex-ja{font-weight:600}
.grammar-example .ko-cue{margin:0 0 3px}
.grammar-note{margin-top:10px}
.gcard .show-all{position:relative;z-index:1}
.grammar-trap{margin:12px 0 0;padding:10px 12px;border:1px solid var(--line);
border-radius:10px;background:var(--bg);overflow-wrap:anywhere}
.grammar-trap strong{display:block;font-size:13px;color:var(--bad);margin-bottom:6px}
.grammar-trap ul{list-style:none;margin:0;padding:0;display:grid;gap:9px}
.grammar-trap li{display:grid;gap:2px}
.trap-bad{font-size:14px;color:var(--bad);line-height:1.5}
.trap-good{font-size:14px;color:var(--ok);line-height:1.5}
.trap-why{font-size:13px;color:var(--muted);line-height:1.6}
.conn{font-size:13px;color:var(--muted);overflow-wrap:anywhere}
.ko-box{background:var(--bg);border:1px solid var(--line);padding:8px 10px;margin:8px 0;font-size:13px}
.gcard{border-top:1px dashed var(--line);padding:14px 0}
.listen-box{background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:12px;margin-bottom:14px}
audio{width:100%;margin:6px 0}
.passage{white-space:pre-line;padding:12px;background:var(--bg);border-radius:8px;margin-bottom:10px}
.q{border-top:1px dashed var(--line);padding:14px 0}
.q:first-child{border-top:0;padding-top:2px}
.q .prompt{font-size:15px;white-space:pre-line;overflow-wrap:anywhere}
.q .opts{display:grid;gap:6px;margin-top:8px}
.opt{display:flex;gap:8px;align-items:flex-start;border:1px solid var(--line);border-radius:8px;
padding:8px;cursor:pointer;font-size:15px}
.opt input{margin-top:5px;flex:none}
.opt.correct{border-color:var(--ok);background:rgba(46,125,79,.08)}
.opt.wrong{border-color:var(--bad)}
.fb{font-size:13px;margin-top:6px}.fb.ok{color:var(--ok)}.fb.bad{color:var(--bad)}
.q-actions{margin-top:12px;display:flex;gap:8px;flex-wrap:wrap}
.qscore{font-size:13px;color:var(--muted);margin-bottom:8px}
.foot{margin-top:18px;display:grid;gap:6px}
.foot .btn{min-height:44px;width:min(100%,280px)}
.foot .status{font-size:13px;color:var(--muted)}
.foot .status:empty{display:none}
details summary{cursor:pointer;color:var(--muted);font-size:13px}
.kstrip{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
.kchip{font-size:13px;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:4px 8px}
.resource-link{display:block;padding:8px 0}.week-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px}
.home-start{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.home-start .btn{text-decoration:none}
.home-stage{margin-top:16px}
.home-stage h2{margin-bottom:4px}
.home-weeks details{border-top:1px solid var(--line);padding:8px 0}
.home-weeks summary{padding:4px 0;font-size:14px}
.home-lessons{list-style:none;padding:0;margin:8px 0;display:grid;grid-template-columns:repeat(auto-fit,minmax(78px,1fr));gap:6px}
.home-lessons a{display:block;text-align:center;padding:5px;border:1px solid var(--line);border-radius:8px;text-decoration:none}
.home-resources{display:flex;gap:8px 18px;flex-wrap:wrap}
.listen-box .q:last-of-type{padding-bottom:8px}
.lesson-nav{display:flex;justify-content:space-between;gap:16px;margin-top:28px;font-size:14px}
@media(min-width:1024px){.wrap{max-width:820px}}
@media(max-width:480px){.jp{font-size:21px}.q .opt{font-size:14px}}
button:focus-visible,a:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
@media print{.foot,.scope-fab,.rates,.speak,.btn,.show-all{display:none!important}.mask{filter:none!important;color:inherit!important}}
"""


JS = r"""
(function(){
'use strict';
window.mountLesson=function(root, DAY, meta, signal){
if(signal)signal.addEventListener('abort',function(){
 if(PEEK)clearInterval(PEEK.timer);
 if(window.speechSynthesis)window.speechSynthesis.cancel();
},{once:true});
var STORE='nh80.c30.';
function on(target,type,listener){target.addEventListener(type,listener,signal?{signal}:undefined)}
function $(s,r){return (r||root).querySelector(s)}
function $$(s,r){return Array.prototype.slice.call((r||root).querySelectorAll(s))}
function fnv(t){var s=String(t==null?'':t).normalize('NFKC').replace(/\s+/g,'');
 var h=2166136261>>>0;for(const ch of s){h^=ch.codePointAt(0);h=Math.imul(h,16777619)>>>0}return h.toString(16)}
function reveal(el){el.classList.add('peek');setTimeout(function(){el.classList.remove('peek')},3000)}
function applyScope(sec,mode,save){
 if(!sec)return;
 if(PEEK){clearInterval(PEEK.timer);PEEK.box.classList.remove('co-show');
  PEEK.btn.disabled=false;PEEK.btn.textContent=PEEK.label;PEEK=null}
 $$('[data-role]',sec).forEach(function(el){
  var r=el.getAttribute('data-role');
  var hide=mode===r||(r==='note'&&mode!=='all');
  el.classList.toggle('mask',hide);if(!hide)el.classList.remove('peek');
  if(hide){el.setAttribute('tabindex','0');el.setAttribute('aria-label','内容已遮盖，点击临时查看')}
  else{el.removeAttribute('tabindex');el.removeAttribute('aria-label')}
 });
 $$('[data-show-all]',sec).forEach(function(b){b.hidden=(mode==='all')});
 if(save)window.NHLearning?.put('mask:'+sec.id,mode);
 fabLabel();
}
// 右下角悬浮按钮：整块遮盖，不做单项。三态循环，作用于视口中线所在的大区。
var SCOPES=['grammar'];
var SCOPE_NAME={grammar:'学习'};
var MODE_NAME={all:'显示',ja:'遮日语',zh:'遮中文'};
var SCOPE_NEXT={all:'ja',ja:'zh',zh:'all'};
var FAB=null, FAB_TICK=0;
function scopeMode(id){
 var saved=window.NHLearning?.get('mask:'+id)||'all';
 return MODE_NAME[saved]?saved:'all';
}
function activeScope(){
 var mid=(window.innerHeight||0)/2,best=null,gap=Infinity;
 // 滚到练习区时不显示，避免遮住看不见的区块。
 var q=document.getElementById('questions');
 if(q){var qr=q.getBoundingClientRect();if(qr.height&&qr.top<=mid&&qr.bottom>=mid)return null}
 SCOPES.forEach(function(id){
  var sec=document.getElementById(id);if(!sec)return;
  var r=sec.getBoundingClientRect();if(!r.height)return;
  var d=(r.top<=mid&&r.bottom>=mid)?0:Math.min(Math.abs(r.top-mid),Math.abs(r.bottom-mid));
  if(d<gap){gap=d;best=id}
 });
 return best;
}
function fabLabel(){
 if(!FAB)return;
 var id=activeScope();
 if(!id){FAB.hidden=true;return}
 var mode=scopeMode(id);
 FAB.hidden=false;
 FAB.setAttribute('data-mode',mode);
 FAB.querySelector('.fab-scope').textContent=SCOPE_NAME[id];
 FAB.querySelector('.fab-mode').textContent=MODE_NAME[mode];
 FAB.setAttribute('aria-label',SCOPE_NAME[id]+'当前'+MODE_NAME[mode]+'，按一下切换遮盖');
}
function cycleScope(){
 var id=activeScope();if(!id)return;
 applyScope(document.getElementById(id),SCOPE_NEXT[scopeMode(id)]||'all',true);
 window.NHResume?.record();
}
function mountFab(){
 FAB=document.getElementById('scopeFab');
 if(FAB){fabLabel();return}
 var fab=document.createElement('button');
 fab.type='button';fab.id='scopeFab';fab.className='scope-fab';
 fab.innerHTML='<span class="fab-scope"></span><span class="fab-mode"></span>';
 document.body.appendChild(fab);
 var drag=null;
 function place(left,top){
  var w=fab.offsetWidth||120,h=fab.offsetHeight||46;
  fab.style.left=Math.max(8,Math.min(left,(window.innerWidth||360)-w-8))+'px';
  fab.style.top=Math.max(8,Math.min(top,(window.innerHeight||640)-h-8))+'px';
  fab.style.right='auto';fab.style.bottom='auto';
 }
 fab.addEventListener('pointerdown',function(e){
  if(e.pointerType==='mouse'&&e.button!==0)return;
  var r=fab.getBoundingClientRect();
  drag={x:e.clientX,y:e.clientY,left:r.left,top:r.top,moved:false};
  fab.classList.add('dragging');
  try{fab.setPointerCapture(e.pointerId)}catch(err){}
 });
 fab.addEventListener('pointermove',function(e){
  if(!drag)return;
  var dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if(!drag.moved&&Math.abs(dx)+Math.abs(dy)<8)return;
  drag.moved=true;place(drag.left+dx,drag.top+dy);
 });
 fab.addEventListener('pointerup',function(){
  if(!drag)return;
  var moved=drag.moved;drag=null;fab.classList.remove('dragging');
  if(moved){
   var r=fab.getBoundingClientRect();
   try{localStorage.setItem(STORE+'fab',JSON.stringify({left:r.left,top:r.top}))}catch(e){}
  }else{cycleScope()}
 });
 fab.addEventListener('pointercancel',function(){drag=null;fab.classList.remove('dragging')});
 fab.addEventListener('keydown',function(e){
  if(e.key==='Enter'||e.key===' '){e.preventDefault();cycleScope()}
 });
 try{
  var pos=JSON.parse(localStorage.getItem(STORE+'fab')||'null');
  if(pos&&typeof pos.left==='number'&&typeof pos.top==='number')place(pos.left,pos.top);
 }catch(e){}
 FAB=fab;
 if(!window.__nhFabWatch){
  window.__nhFabWatch=1;
  window.addEventListener('scroll',function(){
   if(FAB_TICK)return;FAB_TICK=1;
   requestAnimationFrame(function(){FAB_TICK=0;fabLabel()});
  },{passive:true});
  window.addEventListener('resize',function(){fabLabel()});
 }
 fabLabel();
}
var PEEK=null;
function showAll(btn){
 var box=btn.closest('.item,.gcard');if(!box)return;
 if(PEEK){clearInterval(PEEK.timer);PEEK.btn.disabled=false;PEEK.btn.textContent=PEEK.label;PEEK.box.classList.remove('co-show')}
 var label=btn.textContent.trim()||'显示';
 box.classList.add('co-show');btn.disabled=true;
 var left=10;btn.textContent=left+'秒';
 var state={box:box,btn:btn,label:label,timer:null};
 state.timer=setInterval(function(){
  left--;btn.textContent=left+'秒';
  if(left<=0){clearInterval(state.timer);box.classList.remove('co-show');
   btn.disabled=false;btn.textContent=label;PEEK=null}
 },1000);
 PEEK=state;
}
var QUESTIONS=$$('.q'), RESULTS={}, RATINGS={}, RETRY=null, STARTED=Date.now();
var questionIndex=null;
function activeQuestions(){
 return RETRY?QUESTIONS.filter(function(q){return RETRY.ids.includes(q.dataset.qid)}):QUESTIONS;
}
function moveQuestion(delta){
 questionIndex=Math.max(0,Math.min(activeQuestions().length,questionIndex+delta));
 renderQuestions();
 rememberQuestion();
 var q=activeQuestions()[questionIndex];
 (q?$('.prompt',q):$('#qscore'))?.focus({preventScroll:true});
}
var TRANSCRIPT=$('#listenTranscript'), SEEN_TRANSCRIPT=false;
if(TRANSCRIPT)TRANSCRIPT.addEventListener('toggle',function(){if(TRANSCRIPT.open)SEEN_TRANSCRIPT=true});
function saveLocal(){
 var state={results:RESULTS,ratings:RATINGS,retry:RETRY};
 try{localStorage.setItem(STORE+'state.'+DAY,JSON.stringify(state))}catch(e){}
 window.NHLearning?.lesson(DAY,state);
}
function restore(){
 RESULTS={};RATINGS={};RETRY=null;
 try{
  var saved=JSON.parse(localStorage.getItem(STORE+'state.'+DAY)||'null');
  if(saved){
   RATINGS=saved.ratings||{};
   QUESTIONS.forEach(function(q){
    var id=q.dataset.qid, r=(saved.results||{})[id];
    if(r&&$$('.opt',q).some(function(opt){return $('span',opt).textContent===r.answer})){
     RESULTS[id]=Object.assign({},r,{correct:fnv(r.answer)===q.dataset.h});
    }
   });
   if(saved.retry&&Array.isArray(saved.retry.ids)&&saved.retry.ids.length&&
      saved.retry.ids.every(function(id){return RESULTS[id]&&!RESULTS[id].correct})){
    RETRY=saved.retry;
   }
  }
 }catch(e){}
 Object.keys(RATINGS).forEach(function(kid){$$('[data-rate][data-kid="'+kid+'"]').forEach(function(b){
  b.setAttribute('aria-pressed',String(b.getAttribute('data-rate')===RATINGS[kid]))})});
 renderQuestions();
}
function activeResults(){return RETRY?RETRY.results:RESULTS}
function wrongIds(){return Object.values(activeResults()).filter(function(r){return !r.correct})
 .map(function(r){return r.qid})}
function renderQuestion(q,r){
 q.toggleAttribute('data-done',!!r);
 $$('.opt',q).forEach(function(opt){
  var input=$('input',opt), selected=!!r&&$('span',opt).textContent===r.answer;
  input.disabled=!!r;
  input.checked=selected;
  opt.classList.toggle('correct',!!r&&opt.dataset.oh===q.dataset.h);
  opt.classList.toggle('wrong',selected&&!r.correct);
 });
 var fb=$('.fb',q);
 fb.hidden=!r;
 fb.classList.toggle('ok',!!r&&r.correct);
 fb.classList.toggle('bad',!!r&&!r.correct);
 fb.textContent=r?(r.correct?'答对了。':'答错了，正确项已标绿。'+(q.dataset.explanation?' '+q.dataset.explanation:'')):'';
}
function rememberQuestion(){
 var q=activeQuestions()[questionIndex];
 window.NHLearning?.put('lesson-pos:'+DAY,q?q.dataset.qid:'end');
}
function renderQuestions(){
 if(!QUESTIONS.length)return;
 var results=activeResults(), visible=activeQuestions();
 if(questionIndex===null||questionIndex>visible.length){
  questionIndex=visible.findIndex(function(q){return !results[q.dataset.qid]});
  if(questionIndex===-1)questionIndex=visible.length;
  var saved=window.NHLearning?.get('lesson-pos:'+DAY);
  var at=saved==='end'?visible.length:visible.findIndex(q=>q.dataset.qid===saved);
  if(at>=0&&at<=questionIndex)questionIndex=at;
 }
 var current=visible[questionIndex];
 QUESTIONS.forEach(function(q){q.hidden=q!==current});
 if(current){
  $('.q-number',current).textContent=(questionIndex+1)+' / '+visible.length+' · ';
  renderQuestion(current,results[current.dataset.qid]);
 }
 $('#questionSteps').hidden=!current;
 $('#practiceSummary').hidden=!!current;
 $('#prevQuestion').disabled=questionIndex===0;
 $('#nextQuestion').disabled=!current||!results[current.dataset.qid];
 $('#nextQuestion').textContent=questionIndex===visible.length-1?'查看结果':'下一题';
 updateScore();
}
function updateScore(){
 var el=$('#qscore'), button=$('#retryWrong');
 if(!el||!button)return;
 var wrong=wrongIds().length, done=Object.keys(activeResults()).length;
 var total=activeQuestions().length;
 $('#practiceProgress').max=total;$('#practiceProgress').value=done;
 el.textContent=(RETRY?'错题重练 · ':'')+'已答 '+done+' / '+total+'　答对 '+(done-wrong)
  +(RETRY&&done===total&&!wrong?' · 本轮错题已全部答对':'');
 button.disabled=!wrong||(!!RETRY&&done<total);
 button.textContent=wrong?'错题重练（'+wrong+'）':'错题重练';
 $('#showAllQuestions').hidden=!RETRY;
}
function startRetry(){
 var ids=wrongIds();if(!ids.length)return;
 RETRY={ids:ids,results:{}};questionIndex=0;
 STARTED=Date.now();
 QUESTIONS.forEach(function(q){
  if(!ids.includes(q.dataset.qid))return;
  var options=$$('.opt',q);
  // Rotate by a random nonzero offset so the previous correct position always changes.
  var shift=1+Math.floor(Math.random()*(options.length-1));
  var list=$('.opts',q);
  options.slice(shift).concat(options.slice(0,shift)).forEach(function(opt){list.appendChild(opt)});
 });
 saveLocal();renderQuestions();rememberQuestion();$('#qscore').focus();
}
var retryButton=$('#retryWrong'), allQuestionsButton=$('#showAllQuestions');
if(retryButton){
 retryButton.addEventListener('click',startRetry);
 $('#prevQuestion').addEventListener('click',function(){moveQuestion(-1)});
 $('#nextQuestion').addEventListener('click',function(){moveQuestion(1)});
 $('#backToQuestion').addEventListener('click',function(){moveQuestion(-1)});
}
if(allQuestionsButton)allQuestionsButton.addEventListener('click',function(){
 RETRY=null;questionIndex=null;saveLocal();renderQuestions();rememberQuestion();$('#qscore').focus();
});
on(root,'change',function(e){
 var input=e.target, lab=input.closest('.q .opt');
 if(!lab||!input.checked)return;
 var q=lab.closest('.q');if(q.hasAttribute('data-done'))return;
 var answer=$('span',lab).textContent, id=q.dataset.qid;
 var result={qid:id,answer:answer,correct:fnv(answer)===q.dataset.h,
  hinted:id.startsWith('L-')&&(SEEN_TRANSCRIPT||!!TRANSCRIPT?.open),revealed:false,seconds:Math.min(86400,Math.round((Date.now()-STARTED)/1000))};
 activeResults()[id]=result;
 saveLocal();renderQuestions();rememberQuestion();
 if(!RETRY)updateReviewLink();
});
function speak(text,btn){
 if(!window.speechSynthesis){if(btn)btn.textContent='此设备不支持朗读';return}
 var u=new SpeechSynthesisUtterance(text);u.lang='ja-JP';u.rate=.95;
 if(btn){var label=btn.textContent;u.onerror=function(){btn.textContent='朗读不可用'};
  u.onend=function(){btn.textContent=label}}
 window.speechSynthesis.cancel();window.speechSynthesis.speak(u);
}
on(root,'click',function(e){
 var sb=e.target.closest('[data-show-all]');
 if(sb){showAll(sb);return}
 var m=e.target.closest('.mask');if(m){reveal(m);return}
 var sp=e.target.closest('[data-speak]');
 if(sp){speak(sp.getAttribute('data-speak'),sp);return}
 var rt=e.target.closest('[data-rate]');
 if(rt){var kid=rt.getAttribute('data-kid'),v=rt.getAttribute('data-rate');RATINGS[kid]=v;
  $$('[data-rate][data-kid="'+kid+'"]').forEach(function(b){b.setAttribute('aria-pressed',String(b===rt))});
  saveLocal();return}
});
on(root,'keydown',function(e){
 if((e.key==='Enter'||e.key===' ')&&e.target.classList&&e.target.classList.contains('mask')){
  e.preventDefault();reveal(e.target)}
});
SCOPES.forEach(function(id){var s=$('#'+id);if(s)applyScope(s,scopeMode(id))});
mountFab();
restore();
function updateReviewLink(){
 var link=$('#dueReviewLink');
 if(!window.NHReview)return;
 try{
  NHReview.lesson(DAY,RESULTS);
  if(!link)return;
  var count=NHReview.due().length;
  link.textContent=count?'到期复习（'+count+'）':'到期复习';
 }catch(e){if(link)link.textContent='浏览器无法保存复习排期'}
}
updateReviewLink();
on(window,'nh80-learning-change',function(event){
 if(event.detail.type==='remote'&&event.detail.keys.includes('mask:grammar')){
  var sec=$('#grammar');if(sec)applyScope(sec,scopeMode('grammar'));
 }
 if(event.detail.type==='remote'&&event.detail.keys.some(function(key){return key.startsWith('lesson:'+DAY+':')||key==='lesson-pos:'+DAY})){
  questionIndex=null;restore();updateReviewLink();
 }
});
var f=$('#finish');
function finishLinks(){
 var status=$('#finishStatus');
 if(!status)return;
 var next=window.NHCourse?.next();
 status.textContent=QUESTIONS.length&&QUESTIONS.length===Object.keys(RESULTS).length
  ?'学习情况已保存。':'这一课已在其他设备完成。';
 if(next){
  var label='Day '+String(next).padStart(3,'0'),link=document.createElement('a');
  link.href='/day-'+label.slice(4)+'.html';link.textContent='开始下一课 · '+label;
  status.append(' ',link);
 }
}
if(f&&window.NHCourse?.done(DAY)){
 f.disabled=true;f.textContent='已完成';finishLinks();
}
// 云端同步可能晚于本页渲染：绑定/同步完成后把「已完成」补上，换设备不用重做一遍。
if(f&&!f.dataset.cloudWatch){
 f.dataset.cloudWatch='1';
 window.addEventListener('nh80-cloud-change',function(){
  if(window.NHCourse?.done(DAY)){
   f.disabled=true;f.textContent='已完成';finishLinks();
  }
 },{signal:signal});
}
if(f)f.addEventListener('click',function(){
 var qs=Object.values(RESULTS);
 if(qs.length!==QUESTIONS.length||!qs.length){$('#finishStatus').textContent='还有 '+(QUESTIONS.length-qs.length)+' 道单选题待作答。';return}
 var right=qs.filter(function(x){return x.correct}).length;
 var wrong=qs.filter(function(x){return !x.correct}).map(function(x){
  return {qid:x.qid,knowledge_ids:(meta.q_kids||{})[x.qid]||[]}});
 var payload={v:5,day:DAY,completed_at:new Date().toISOString(),
  grammar_ids:meta.grammar_ids||[],
  questions:qs,accuracy:qs.length?right/qs.length:0,self_rating:RATINGS,
  wrong_summary:wrong,
  review_summary:Object.keys(RATINGS).filter(function(k){return RATINGS[k]!=='good'}),
  note:''};
 document.documentElement.dataset.savingLesson='1';
 f.disabled=true;f.textContent='正在保存…';
 var status=$('#finishStatus');if(status)status.textContent='';
 fetch('/api/course-progress',{method:'POST',headers:{'content-type':'application/json'},
  body:JSON.stringify(payload)}).then(function(r){return r.json().then(function(d){
   if(!r.ok||d.ok!==true)throw new Error(d.reason||('HTTP '+r.status));return d})})
  .then(function(){saveLocal();try{localStorage.setItem('nh80.c30.completed.'+DAY,'1')}catch(e){}
   window.NHCourse?.finish(DAY);window.NHResume?.complete(DAY);
   f.textContent='已完成';finishLinks();})
  .catch(function(e){f.disabled=false;f.textContent='完成';
   if(status)status.textContent='云端暂不可用（'+e.message+'）；记录已留在本机。'})
  .finally(function(){delete document.documentElement.dataset.savingLesson});
});
};
if(!document.querySelector('.app-nav'))window.mountLesson(document,Number(document.body.dataset.day)||0,window.__PAGE__||{});
})();
"""


# ---------------------------------------------------------------------------
# 外部资源页（沿用 v7 已核实清单，保持不变）
# ---------------------------------------------------------------------------
def resource_sources():
    p = ROOT / "knowledge/resources_v7.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"sources": json.loads((ROOT / "knowledge/resources.json").read_text(encoding="utf-8"))["resources"],
            "stage_plan": [], "conclusion": {}}


def is_rss(x):
    return any(k in (x.get("url") or "") for k in ("anchor.fm", "feeds.redcircle", "/rss"))


def real_listen_links(day):
    data = resource_sources()
    by_id = {x["id"]: x for x in data["sources"]}
    stage = next((x for x in data.get("stage_plan", [])
                  if x["days"].split("-")[0].isdigit()
                  and int(x["days"].split("-")[0]) <= day <= int(x["days"].split("-")[1])), None)
    ids = (stage or {}).get("items", [])
    allowed = [by_id[i] for i in ids if i in by_id and by_id[i].get("embed") == "link"
               and by_id[i].get("type") in ("listening", "video", "mock")
               and by_id[i].get("free") is not False]
    chosen = [x for x in allowed if not is_rss(x)][:3]
    for x in allowed:
        if len(chosen) >= 3:
            break
        if x not in chosen:
            chosen.append(x)
    return " · ".join('<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>'
                      % (esc(x["url"]), esc(x["title"][:18])) for x in chosen[:3])


def src_meta(x):
    bits = []
    if x.get("level"):
        bits.append("级别 " + str(x["level"]))
    if x.get("speed"):
        bits.append(str(x["speed"]))
    if x.get("transcript") is True:
        bits.append("有脚本")
    if x.get("free") is False:
        bits.append("付费")
    if x.get("region_limit"):
        bits.append("地区限制")
    if x.get("requires_login"):
        bits.append("需登录")
    return " · ".join(bits)


def link_card(x):
    note = "（RSS 订阅，用播客 App 打开）" if is_rss(x) else ""
    return ('<section class="card"><h2><a href="%s" target="_blank" rel="noopener noreferrer">%s</a>%s</h2>'
            '<p class="small">%s</p><p>%s</p><p class="small">许可：%s</p></section>'
            % (esc(x["url"]), esc(x["title"]), note, esc(src_meta(x)),
               esc(x.get("usage") or ""), esc(x.get("license") or "")))


def audio_card(x):
    srcs = ''
    if x.get("mp3_url"):
        srcs += '<source src="%s" type="audio/mpeg">' % esc(x["mp3_url"])
    srcs += '<source src="%s" type="audio/ogg">' % esc(x.get("embed_url") or "")
    fallback = ('<a href="%s" target="_blank" rel="noopener noreferrer">打开来源文件页收听</a>'
                % esc(x.get("file_url") or x["url"]))
    return ('<section class="card"><h2>%s</h2>'
            '<audio controls preload="none" aria-label="%s">%s%s</audio>'
            '<p class="small">%s　·　已提供 mp3 / Ogg 双格式官方转码；若浏览器不支持，请%s。</p>'
            '<p class="small">许可：%s　·　署名：%s　·　'
            '<a href="%s" target="_blank" rel="noopener noreferrer">文件页</a>　·　'
            '<a href="%s" target="_blank" rel="noopener noreferrer">许可全文</a></p></section>'
            % (esc(x["title"]), esc(x["title"]), srcs, fallback,
               esc(src_meta(x)), fallback, esc(x.get("license") or ""),
               esc(x.get("attribution") or "见文件页"),
               esc(x.get("file_url") or x["url"]), esc(x.get("license_url") or x["url"])))


# ---------------------------------------------------------------------------
# 读音标注（v12，2026-11-12 按用户要求重排）
#
# 新词区两列：左列「平假读音 → 日语单词 → 韩语发音」，右列「中文」。
# 韩语发音是日语侧的读音提示，跟日语一起遮；中文侧只留释义，遮日语时照样看得见。
# 原则：同一条信息只出现一次。假名词不再加 ruby，也不再单列一行「假名」；
# 例句不再列「读音提示：词（词）」这种把词重复两遍的行，改成整句韩语读音（能整句解析时）。
# ---------------------------------------------------------------------------
def ko_inline(ko):
    """韩语发音内嵌在假名或单词旁边，沿用原来的强调色。"""
    if not ko:
        return ""
    return '<span class="ko-inline" data-role="ja" lang="ko">（%s）</span>' % esc(ko)


def speak_button(text, label="朗读"):
    return ('<button class="speak" type="button" data-speak="%s" aria-label="%s %s">%s</button>'
            % (esc(text), esc(label), esc(text), label))


def jp_word(surface, ko=""):
    """日语单词本体 + 行内韩语发音 + 朗读按钮（按钮在可遮挡元素之外）。"""
    return ('<div class="word-line"><div class="jp" data-role="ja">%s%s</div>%s</div>'
            % (esc(surface), ko_inline(ko), speak_button(surface)))


def kana_line(surface, kana, ko=""):
    """平假读音行：只在读音和词形不同（即含汉字）时才输出，韩语发音跟在括号里。"""
    if not kana or kana == surface:
        return ""
    return '<div class="kana-line" data-role="ja">%s%s</div>' % (esc(kana), ko_inline(ko))


def pattern_ko(g, reader):
    """句型读音。

    优先用种子里的 `pattern_kana`（含汉字日语句型的读音：〜方＝〜かた、〜に比べて＝〜にくらべて）；
    没有就退回 pattern 本身。两种情况都用 ReadingIndex 解析——解析不了的汉字（「形容词」「普通形」
    这类中文元语言，或 〜の方が 里读 ほう 的 方）返回 None，这一行就**不出现**，不硬转写。
    """
    if not isinstance(g, dict) or not reader:
        return ""
    src = (g.get("pattern_kana") or g.get("pattern") or "").strip()
    src = re.sub(r"（[^）]*）|\([^)]*\)", "", src).strip()
    if not src:
        return ""
    kana = reader.reading(src)
    return ko_pron.to_hangul(kana) if kana else ""


def ko_read_line(text, label="발음", role="ja"):
    """韩语发音行；text 已经是한글。伪造不出来就返回空串。

    role 默认 "ja"：韩语发音是日语读音的提示，遮日语时必须一起遮，否则等于泄题。
    """
    if not text:
        return ""
    lb = '<span class="lb">%s</span>' % label if label else ""
    return '<div class="ko-read" data-role="%s" lang="ko">%s%s</div>' % (role, lb, esc(text))


def ruby_text(ja, mapping):
    """给日文原文里出现的当天汉字词加 <ruby>；假名词不加（加了就是重复）。"""
    text = str(ja or "")
    if not mapping:
        return esc(text)
    out, i, last = [], 0, 0
    while i < len(text):
        hit = next((kv for kv in mapping if text.startswith(kv[0], i)), None)
        if hit:
            out.append(esc(text[last:i]))
            out.append("<ruby>%s<rt>%s</rt></ruby>" % (esc(hit[0]), esc(hit[1])))
            i += len(hit[0])
            last = i
        else:
            i += 1
    out.append(esc(text[last:]))
    return "".join(out)


def example_html(ex, mapping, ko="", *, korean_first=False):
    """例句：韩语读音 → 日语（含当天词的 ruby）→ 中文。"""
    if not ex or not ex.get("ja"):
        return ""
    ja = ex.get("ja", "")
    ko_html = ('<div class="ex-ko" data-role="ja" lang="ko">%s</div>' % esc(ko)) if ko else ""
    if korean_first:
        return ('<div class="ex grammar-example"><div class="ko-cue" data-role="zh" lang="ko">%s</div>'
                '<div class="ex-ja" data-role="ja" lang="ja">%s</div>%s%s</div>'
                % (esc(ex["ko"]), ruby_text(ja, mapping), ko_html, speak_button(ja)))
    return ('<div class="ex">%s'
            '<div class="ex-ja" data-role="ja" lang="ja">%s</div>'
            '%s'
            '<div class="ex-zh" data-role="zh">%s</div>'
            '</div>' % (ko_html, ruby_text(ja, mapping), speak_button(ja), esc(ex.get("zh") or ex.get("en") or "")))


def kana_map(day, vocab):
    """当天汉字词形 → 假名，用于例句里的 <ruby> 注音（假名词不进表，避免自己注自己）。"""
    out = {}
    for vid in day["new_vocab_ids"]:
        v = vocab[vid]
        surface = v.get("surface") or ""
        kana = v.get("kana") or ""
        if surface and kana and surface != kana and len(surface) >= 2:
            out[surface] = kana
    return sorted(out.items(), key=lambda kv: -len(kv[0]))


def rates_html(kid):
    return ('<div class="rates">' + "".join(
        '<button type="button" data-kid="%s" data-rate="%s" aria-pressed="false">%s</button>'
        % (esc(kid), code, label)
        for code, label in (("again", "忘了"), ("hard", "不熟"), ("good", "记得"))) + "</div>")


def build_review_html(day, vocab, grammar, kanji, reader):
    """旧版词卡复习的生成器；v21 起日课不再渲染，保留只为历史数据兼容。"""
    rows = []
    for kid in day.get("review_knowledge_ids") or []:
        if kid in vocab:
            v = vocab[kid]
            kana = v.get("kana", "")
            ko = ko_pron.pron(kana)
            kana_html = kana_line(v["surface"], kana, ko)
            rows.append((kid, kana_html, jp_word(v["surface"], "" if kana_html else ko), v["meaning_zh"]))
        elif kid in grammar:
            g = grammar[kid]
            rows.append((kid, "", jp_word(g["pattern"], pattern_ko(g, reader)), g["meaning_zh"]))
        elif kid in kanji:
            k = kanji[kid]
            reading = "、".join((k.get("onyomi") or []) + (k.get("kunyomi") or []))[:24]
            ko = kanji_ko_read(k)
            rows.append((kid, ('<div class="kana-line" data-role="ja">%s%s</div>'
                               % (esc(reading), ko_inline(ko)) if reading else ""),
                         jp_word(k["char"]), k["meaning_zh"]))
    if not rows:
        return '<p class="small">今天没有安排旧内容，直接看新词。</p>'
    return "".join(
        '<div class="item">%s%s<div class="zh" data-role="zh">%s</div>%s</div>'
        % (kana_html, word_html, esc(zh), rates_html(kid))
        for kid, kana_html, word_html, zh in rows)


def kanji_ko_read(item):
    """汉字条目：音读/训读的韩语读音（예: ジン、ニン → 진·닌）."""
    parts = []
    for field in ("onyomi", "kunyomi"):
        values = [ko_pron.pron(str(x).replace(".", "").replace("-", ""))
                  for x in (item.get(field) or [])[:3]]
        values = [x for x in values if x]
        if values:
            parts.append("·".join(values))
    return " / ".join(parts)


def build_vocab_html(day, vocab, kanji, reader):
    mapping = kana_map(day, vocab)
    core = set(day.get("core_vocab_ids") or [])
    out = []
    for vid in day["new_vocab_ids"]:
        v = vocab[vid]
        surface, kana = v["surface"], v.get("kana") or ""
        meaning, readings = vocabulary_display(v)
        ex = (v.get("examples") or [{}])[0]
        tag = "" if vid in core else '<span class="small"> · 选学</span>'
        ko = ko_pron.pron("／".join(readings))
        kana_html = kana_line(surface, "／".join(readings), ko)
        out.append(
            '<div class="item">'
            '<div class="vocab-pair"><div lang="ja">%s%s</div>'
            '<div><div class="zh" data-role="zh">%s%s</div></div></div>'
            '<button class="show-all" type="button" data-show-all aria-label="临时显示三种语言 10 秒" hidden>显示</button>'
            '%s</div>'
            % (kana_html, jp_word(surface, "" if kana_html else ko),
               esc(meaning), tag, example_html(ex, mapping, reader.hangul(ex.get("ja", "")))))
    character_rows = []
    for kid in day["new_kanji_ids"]:
        item = kanji[kid]
        readings = []
        for field, label in (("onyomi", "音读"), ("kunyomi", "训读")):
            values = item.get(field) or []
            if values:
                readings.append(label + " " + "、".join(values[:3]))
        ko_read = kanji_ko_read(item)
        rows = ('<div class="small" data-role="ja">%s</div>' % esc(" · ".join(readings))) if readings else ""
        if ko_read:
            rows += '<div class="small ko-read" data-role="ja" lang="ko">%s</div>' % esc(ko_read)
        if item.get("ko_hanja"):
            rows += '<div class="small" data-role="zh">韩语字音 %s</div>' % esc(item["ko_hanja"])
        character_rows.append('<li><strong lang="ja">%s</strong> <span data-role="zh">%s</span>%s</li>'
                              % (esc(item["char"]), esc(item["meaning_zh"]), rows))
    if character_rows:
        out.append('<details><summary>今日汉字 · %d 个</summary><ul>%s</ul></details>'
                   % (len(character_rows), "".join(character_rows)))
    return "".join(out)


def build_grammar_html(day, grammar, reader):
    out = ['<p class="small">先看韩语提示，试着说出日语。右下角可遮住日语。</p>']
    points = sorted(day["new_grammar_ids"], key=lambda gid: grammar[gid]["jlpt"] == "N2")
    previous = None
    for gid in points:
        g = grammar[gid]
        advanced = g["jlpt"] == "N2"
        if advanced != previous:
            label = "N2 进阶" if advanced else "基础与常用表达"
            out.append(f'<h3 class="lesson-subheading">{label}</h3>')
            previous = advanced
        pattern = g["pattern"]
        exs = "".join(example_html(e, [], reader.hangul(e["ja"]), korean_first=True)
                      for e in (g.get("examples") or [])[:3])
        note = g.get("ko_diff") or g.get("usage") or g["meaning_zh"]
        traps = [e for e in (g.get("common_errors") or []) if e.get("wrong") and e.get("fix")][:2]
        trap = ""
        if traps:
            trap = ('<div class="grammar-trap"><strong>易错易混点</strong><ul>%s</ul></div>'
                    % "".join(
                        '<li><span class="trap-bad" data-role="ja">✗ %s</span>'
                        '<span class="trap-good" data-role="ja">✓ %s</span>'
                        '<span class="trap-why" data-role="note">%s</span></li>'
                        % (esc(e.get("wrong")), esc(e.get("fix")), esc(e.get("why", "")))
                        for e in traps))
        out.append(
            f'<article class="gcard" id="grammar-{esc(gid)}">'
            '<h3 class="grammar-transfer ko-cue" data-role="zh" lang="ko">%s</h3>'
            '<button class="show-all" type="button" data-show-all aria-label="临时显示三种语言 10 秒" hidden>显示</button>'
            '<div class="pattern" data-role="ja" lang="ja">%s</div>'
            '%s%s<div class="grammar-note small" data-role="note">%s</div>'
            '<div class="conn" data-role="ja">%s</div>%s</article>'
            % (esc(g["ko_equiv"]), esc(pattern), ko_read_line(pattern_ko(g, reader)),
               exs, esc(note), esc(g.get("connection", "")), trap))
    return "".join(out)


# ---------------------------------------------------------------------------
# 一整块练习：以必做骨架为准，按知识点去重，补齐当天全部新词 + 新语法
# ---------------------------------------------------------------------------
def build_situation_html(scene):
    cards = []
    for index, ((ja, kana, ko, zh), note) in enumerate(zip(scene["items"], scene["notes"], strict=True)):
        if index % 5 == 0:
            cards.append(f'<h3 class="lesson-subheading">{esc(scene["groups"][index // 5])}</h3>')
        cards.append(
            '<article class="situation-item" id="scene-%d"><div class="situation-ko" lang="ko" data-role="zh">%s</div>'
            '<div class="situation-ja" lang="ja" data-role="ja">'
            '<div class="situation-line">%s</div><div class="kana-line">%s</div></div>'
            '%s<div class="small" data-role="zh">%s</div>'
            '<details class="usage-note" data-role="note"><summary>表达补充</summary><p>%s</p></details>'
            '<button class="btn scene-save" type="button" data-scene-save="%d:%d" aria-pressed="false">加入复习</button></article>'
            % (index + 1, esc(ko), esc(ja), esc(kana), speak_button(ja), esc(zh), esc(note), scene["day"], index + 1))
    return ('<p>%s</p><p class="small">%s</p>'
            '<p class="small">听读日语，再遮住日语，用韩语提示复述。最后换成自己的时间、地点或任务说一遍。</p>'
            % (esc(scene["goal"]), esc(scene["tip"]))) + "".join(cards)


def read_page_practice():
    path = ROOT / "knowledge/seeds/page-practice.tsv"
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        key, *items = line.split("\t")
        if key in result:
            raise ValueError(f"Repeated page practice key: {key}")
        questions = [item.split("｜") for item in items]
        if len(questions) < 2 or questions[0][0] != "读法":
            raise ValueError(f"Missing reading or usage practice: {key}")
        result[key] = questions
    return result


def read_live_response():
    rows = {}
    source = SEED / "live-response.tsv"
    for line in source.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        day, fields = line.split("\t")
        title, incoming, korean, task, answer, wrong1, wrong2, note = fields.split("｜")
        if not all((title, incoming, korean, task, answer, wrong1, wrong2, note)) or answer in incoming:
            raise ValueError(f"Incomplete or answer-revealing live response for Day {day}")
        rows.setdefault(int(day), []).append(
            (title, task, answer, wrong1, wrong2, note, incoming, korean))
    if set(rows) != set(range(1, 31)) or any(not 1 <= len(qs) <= 2 for qs in rows.values()):
        raise ValueError("Every course day requires one or two live response questions")
    return rows


def page_practice_html(key, questions, quick=False):
    import random

    items = []
    for number, (kind, prompt, answer, wrong1, wrong2, note, *audio) in enumerate(questions, 1):
        options = [answer, wrong1, wrong2]
        listening = ""
        feedback = esc(note)
        if audio:
            incoming, korean = audio
            listening = (
                f'<div class="response-audio">{speak_button(incoming, "播放对方来话")}'
                f'<details><summary>查看日语文字稿</summary><p lang="ja">{esc(incoming)}</p></details></div>')
            feedback = (f'<span class="response-meaning" lang="ko">{esc(korean)}</span>'
                        f'<span class="response-note">{esc(note)}</span>'
                        + speak_button(answer, "听回应示例"))
        if len(set(options)) != 3 or not all((kind, prompt, *options, note)) or answer in prompt:
            raise ValueError(f"Invalid practice question: {key}-{number}")
        random.Random(f"{key}-{number}").shuffle(options)
        buttons = "".join(
            f'<button class="btn opt" type="button" data-extra-answer="{str(choice == answer).lower()}" '
            f'lang="ja">{esc(choice)}</button>' for choice in options)
        items.append(
            f'<div class="extra-question" hidden data-extra-question="{key}:{number}"><p tabindex="-1" id="extra-{key}-{number}">'
            f'<strong>{esc(kind)}</strong> · {esc(prompt)}</p>{listening}'
            f'<div class="extra-options" role="group" aria-labelledby="extra-{key}-{number}">{buttons}</div>'
            f'<div class="fb" data-extra-feedback role="status" hidden><strong></strong>{feedback}</div>'
            '<button class="btn extra-redo" type="button" data-extra-redo hidden>重做这题</button></div>')
    return (f'<div class="extra-practice" data-extra-key="{key}"' + (' data-quick' if quick else '') + '>'
            '<p class="practice-position" data-extra-position aria-live="polite"></p>'
            + "".join(items) +
            '<div class="practice-step"><button type="button" class="btn" data-extra-prev>上一题</button>'
            '<button type="button" class="btn primary" data-extra-next>下一题</button>'
            '<button type="button" class="btn" data-extra-reset hidden>重练本节</button></div></div>')


def practice_link(path, count):
    return (f'<a class="btn primary practice-entry" href="{path}">开始练习'
            f'<span>{count} 题</span></a>')


def practice_heading(title, back, section="练习"):
    return (f'<p class="back-link"><a href="{back}">返回学习</a></p>'
            f'<h1 tabindex="-1">{esc(title)}<span>{esc(section)}</span></h1>')


def build_word_forms_html(days, practice, practice_pages):
    if [day["day"] for day in days] != list(range(1, 6)):
        raise ValueError("Word forms needs five ordered lessons")
    links, sections = [], []
    for day in days:
        n = day["day"]
        links.append(f'<a href="#forms-{n}">第 {n} 天 · {esc(day["title"])}</a>')
        cards = []
        for card in day["cards"]:
            rows = "".join(
                '<div class="form-example"><div class="ko-cue" lang="ko">%s</div>'
                '<div lang="ja"><strong>%s</strong>%s</div>%s</div>'
                % (esc(ko), esc(ja), kana_line(ja, kana), speak_button(ja.replace("／", "。")))
                for ja, kana, ko in card["items"])
            cards.append(
                '<article class="situation-item"><h3 class="ko-cue" lang="ko">%s</h3>'
                '%s<p class="small">%s。%s</p></article>'
                % (esc(card["ko"]), rows, esc(card["title"]), esc(card["note"])))
        checks = "".join('<details class="form-check"><summary><span lang="ko">%s</span></summary>'
                         '<p lang="ja">%s</p><p class="small">%s</p></details>'
                         % (esc(prompt), esc(answer), esc(note)) for prompt, answer, note in day["checks"])
        key = f"F{n:02}"
        path = f"practice-{key.lower()}.html"
        practice_pages[path] = app_page(day["title"], '<div class="practice-shell">'
            + practice_heading(day["title"], f"/word-forms.html#forms-{n}", "10 题快测")
            + page_practice_html(key, practice[key], quick=True)
            + '<details class="oral-practice"><summary>开口自测</summary>' + checks + '</details></div>')
        sections.append(
            f'<section class="card" id="forms-{n}"><h2>第 {n} 天 · {esc(day["title"])}</h2>'
            f'<p>{esc(day["goal"])}</p>' + "".join(cards)
            + f'<a class="btn primary practice-entry" href="/{path}">10 题快测</a></section>')
    sources = (
        '<section class="card"><h2>参考资料</h2><div class="home-resources">'
        '<a href="https://www.irodori.jpf.go.jp/assets/data/Grammar_all.pdf">JF《いろどり》语法总表</a>'
        '<a href="https://marugoto.jpf.go.jp/assets/docs/teacher/resource/intermediate1/intermediate1_teaching_topic.pdf">JF《まるごと》中级教学资料</a>'
        '<a href="https://krdict.korean.go.kr/eng/dicSearch/SearchView?ParaWordNo=72238">韩国国立国语院《韩国语基础词典》</a>'
        '<a href="https://www.kci.go.kr/kciportal/ci/sereArticleSearch/ciSereArtiView.kci?sereArticleSearchBean.artiId=ART002983687">韩日进行与结果状态对照研究</a>'
        '</div></section>')
    return ('<h1 tabindex="-1">常用词活用与近义辨析</h1>'
            '<p>先根据韩语回想日语，再核对活用和用法。</p>'
            '<nav class="form-index" aria-label="五天专题目录">' + "".join(links)
            + '</nav>' + "".join(sections) + sources)


def build_terms_html(groups, practice, practice_pages):
    english = dict(line.split("\t") for line in (SEED / "software-english.tsv").read_text().splitlines()
                   if line and not line.startswith("#"))
    links = []
    sections = []
    for number, group in enumerate(groups, 1):
        anchor = f"terms-{number}"
        links.append('<a href="#%s">%s</a>' % (anchor, esc(group["title"])))
        rows = []
        for (ja, kana, ko, zh), term in zip(group["items"], english[group["title"]].split("｜"), strict=True):
            borrowed = term.startswith("*")
            label = "含英文借词" if borrowed else "英文对应"
            rows.append(
                f'<div class="situation-item"><dt lang="ja"><strong>{esc(ja)}</strong>'
                f'<div class="kana-line" data-term-kana>{esc(kana)}</div></dt>'
                f'<dd><div lang="ko">{esc(ko)}</div><div class="small">{esc(zh)}</div>'
                f'<div class="term-english"><small>{label}</small> <span lang="en">{esc(term.removeprefix("*"))}</span></div></dd></div>')
        key = f"T{number:02}"
        path = f"practice-{key.lower()}.html"
        practice_pages[path] = app_page(group["title"], '<div class="practice-shell">'
            + practice_heading(group["title"], f"/software-terms.html#{anchor}")
            + page_practice_html(key, practice[key]) + '</div>')
        sections.append('<section class="card" id="%s"><h2>%s</h2><dl class="term-list">%s</dl>%s</section>'
                        % (anchor, esc(group["title"]), "".join(rows), practice_link(f"/{path}", len(practice[key]))))
    return ('<h1 tabindex="-1">软件现场词表</h1>'
            '<button class="btn" type="button" data-kana-toggle aria-pressed="false">隐藏假名</button>'
            '<nav class="home-resources term-nav" aria-label="技术分类">' + "".join(links) + '</nav>' + "".join(sections))


def grammar_focus_html(grammar, days):
    assigned = {kid: d["day"] for d in days for kid in d["new_grammar_ids"]}
    groups = []
    seen = set()
    for line in (SEED / "grammar-focus.tsv").read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        title, contrast, ids = line.split("\t")
        cards = []
        for number in ids.split(","):
            kid = "G" + number
            item = grammar[kid]
            if kid in seen or item["jlpt"] not in ("N3", "N2"):
                raise ValueError(f"Unexpected grammar focus item: {kid}")
            seen.add(kid)
            ex = item["examples"][0]
            link = f'<a class="small" href="/day-{assigned[kid]:03d}.html">回看 Day {assigned[kid]:02d}</a>' if kid in assigned else ''
            if not ex.get("ko"):
                raise ValueError(f"Missing Korean focus example: {kid}")
            cards.append(f'<article class="focus-grammar"><h3><span lang="ja">{esc(item["pattern"])}</span>'
                         f'<small>{item["jlpt"]}</small></h3><p lang="ko" class="ko-cue">{esc(item["ko_equiv"])}</p>'
                         f'<p>{esc(item["meaning_zh"])}</p><p class="focus-connection">{esc(item["connection"])}</p>'
                         f'<blockquote><p lang="ko">{esc(ex["ko"])}</p><p lang="ja">{esc(ex["ja"])}</p>'
                         f'<p class="small">{esc(ex.get("zh", ""))}</p>{speak_button(ex["ja"])}</blockquote>'
                         f'<p>{esc(item.get("ko_diff") or item["usage"])}</p>{link}</article>')
        groups.append((title, contrast, "".join(cards)))
    if len(seen) != 90:
        raise ValueError("Expected 90 N3/N2 focus cards")
    nav = "".join(f'<a href="#focus-{i}">{esc(title)}</a>' for i, (title, _, _) in enumerate(groups, 1))
    body = "".join(f'<details class="card focus-group" id="focus-{i}"><summary>{esc(title)}</summary>'
                   f'<p class="focus-contrast">{esc(contrast)}</p><div>{cards}</div></details>'
                   for i, (title, contrast, cards) in enumerate(groups, 1))
    return ('<h1 tabindex="-1">N3 / N2 重点语法</h1><p>90 条重点表达，按用途对照韩语、例句和易混用法。</p>'
            f'<nav class="form-index" aria-label="语法主题">{nav}</nav>{body}'
            '<p><a href="https://www.jlpt.jp/samples/sampleindex.html">JLPT 官方样题与练习册</a></p>')


def review_sources_html(practice, live, scenes):
    from quiz_v5 import fnv
    extras = {}
    for key, questions in {**practice, **{f"R{k:02}": v for k, v in live.items()}}.items():
        page = f"practice-{int(key[1:]):03}.html" if key[0] in "DR" else f"practice-{key.lower()}.html"
        for n, (kind, prompt, answer, *_) in enumerate(questions, 1):
            anchor = f"#extra-{key}-{n}"
            extras[f"{key}:{n}"] = [f"{page}{anchor}", kind + " · " + prompt, fnv(answer)]
    saved = {f"{d}:{i}": [f"day-{d:03}.html#scene-{i}", row[0]]
             for d, scene in scenes.items() for i, row in enumerate(scene["items"], 1)}
    data = json.dumps({"extras": extras, "sentences": saved}, ensure_ascii=False).replace("<", r"\u003c")
    return ('<section class="card"><h2>和语、专题错题与收藏</h2><div id="reviewCross"></div>'
            f'<script type="application/json" id="reviewSourceData">{data}</script></section>')


def build_questions_html(questions, start=1, explanations=None):
    rows = []
    for i, q in enumerate(questions, start):
        skills = q.get('knowledge_ids', [])
        explanation = q.get('explanation') or ((explanations or {}).get(skills[0], '') if skills else '')
        passage = ('<div class="passage" lang="ja">%s</div>' % esc(q["passage"])) if q.get("passage") else ""
        opts = "".join(
            '<label class="opt" data-oh="%s"><input type="radio" name="q%d"><span>%s</span></label>'
            % (esc(q["oh"][j]), i, esc(o)) for j, o in enumerate(q["options"]))
        rows.append('<div class="q" hidden data-qid="%s" data-h="%s" data-explanation="%s">%s<div class="prompt" tabindex="-1" id="prompt-%d"><span class="q-number">%d. </span>%s</div>'
                    '<div class="opts" role="group" aria-labelledby="prompt-%d">%s</div>'
                    '<div class="fb" role="status" hidden></div></div>'
                    % (esc(q["qid"]), esc(q["h"]), esc(explanation), passage, i, i, esc(q["prompt"]), i, opts))
    return "".join(rows)


def day_page(day, body, section, meta=None):
    n, title = day["day"], day["theme"]
    lesson_meta = ('<script type="application/json" id="lessonMeta">%s</script>'
                   % json.dumps(meta, ensure_ascii=False).replace("<", r"\u003c")) if meta else ""
    return app_page(f"Day {n:03d} · {title} | Nihongo 30",
                    '<div class="daily-%s %s">%s</div>' % (section, f"track-{1 + (n - 1) // 10}", body),
                    day=n, tail=lesson_meta)


def day_learning(day, content, count):
    n, title = day["day"], esc(day["theme"])
    target = "句" if n > 10 else "条"
    return day_page(day,
        f'<p class="back-link"><a href="/">课程目录</a> / {esc(day["phase"])}</p>'
        f'<h1 tabindex="-1" class="lesson"><b>Day {n:02d}</b> {title}</h1>'
        f'<section class="card lesson-content" id="grammar"><h2>{day["blocks"][0]["type"]}'
        f'<span class="count">{15 if n > 10 else len(day["new_grammar_ids"])} {target}</span></h2>{content}</section>'
        + '<nav class="lesson-practice-links" aria-label="本课练习">'
        + practice_link(f"/practice-{n:03d}.html", count)
        + f'<a class="btn" href="/practice-{n:03d}.html#live-response">练现场听答</a></nav>', "learn")


def day_practice(day, questions_html, page_meta, supplementary_html, live_html):
    n = day["day"]
    return day_page(day, '<div class="practice-shell">'
        + practice_heading(day["theme"], f"/day-{n:03d}.html", f"Day {n:02d} · 练习")
        + '<section class="card" id="questions">'
          '<div class="practice-meter"><div class="qscore" id="qscore" role="status" tabindex="-1"></div>'
          '<progress id="practiceProgress" aria-label="练习进度"></progress></div>'
        + questions_html
        + '<div class="practice-step" id="questionSteps">'
          '<button class="btn" id="prevQuestion" type="button">上一题</button>'
          '<button class="btn primary" id="nextQuestion" type="button">下一题</button></div>'
          '<div id="practiceSummary" hidden><button class="btn" id="backToQuestion" type="button">回看上一题</button>'
          '<div class="q-actions"><button class="btn" id="retryWrong" type="button" disabled>错题重练</button>'
          '<button class="btn" id="showAllQuestions" type="button" hidden>返回全部练习</button></div>'
          '<div class="foot"><button class="btn primary" id="finish" type="button">完成</button>'
          '<span class="status" id="finishStatus" role="status" aria-live="polite"></span></div></div></section>'
          '<section class="card response-practice" id="live-response" tabindex="-1">'
          '<h2>现场听答</h2><p class="small">听对方说完，先自己说一句，再选择回应。可用文字稿辅助。</p>'
          + live_html + '</section>'
          '<details class="oral-practice" id="extra-drills"><summary>读法与用法补充题</summary>' + supplementary_html + '</details></div>',
        "practice", page_meta)


# ---------------------------------------------------------------------------
# 其它页面壳（复习集 / 五日单元）沿用共享 study.js
# ---------------------------------------------------------------------------
def study_page(title, body, day=0, unit=None):
    import study_ui
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="color-scheme" content="light dark"><title>' + esc(title) +
            ' · Nihongo 30</title><link rel="stylesheet" href="assets/app.css"></head>'
            '<body data-day="' + str(day) + '"><div class="wrap" style="max-width:920px"><main>'
            '<h1>' + esc(title) + '</h1>' + body + '</main></div>'
            '<script>window.__UNIT__=' + json.dumps(unit, ensure_ascii=False) +
            ';window.__PRACTICE__=' + json.dumps(unit["questions"] if unit else [], ensure_ascii=False) +
            '</script><script src="assets/review_schedule.js"></script><script src="assets/study.js"></script></body></html>')


APP_HEAD = (
    '<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">'
    '<meta name="theme-color" content="#101827" media="(prefers-color-scheme: dark)">'
    '<meta name="nh80-version" content="__APP_RELEASE__">'
    '<link rel="manifest" href="/app.webmanifest"><link rel="icon" href="/assets/icon-192.png">'
    '<link rel="apple-touch-icon" href="/assets/icon-180.png">'
    '<meta name="apple-mobile-web-app-capable" content="yes">'
)
APP_NAV = (
    '<nav class="app-nav" aria-label="应用导航">'
    '<a data-tab="course" href="/">课程</a><a data-tab="wago" href="/wago.html">和语</a><a data-tab="review" href="/review.html">复习</a><a data-tab="terms" href="/software-terms.html">软件词表</a></nav>'
    '<div id="appStatus" class="app-status" role="status"></div>'
    '<details class="account-panel"><summary>多端同步</summary>'
    '<p id="accountStatus" role="status">正在检查同步状态…</p>'
    '<p class="account-hint">在手机和电脑用同一同步书签，作答、错题、复习和续学位置会自动同步。'
    '新设备打开一次同步链接就绑定，之后不用再设置。</p>'
    '<button class="btn" type="button" id="accountCopyKey" hidden>复制短同步码</button>'
    '<button class="btn" type="button" id="accountCopyLink" hidden>复制首页同步书签</button>'
    '<form id="accountLogin"><label for="loginCode">同步码</label>'
    '<input id="loginCode" name="loginCode" type="password" required minlength="22" maxlength="64" autocapitalize="none" spellcheck="false" autocomplete="off">'
    '<button class="btn" type="submit">绑定设备</button></form>'
    '<button class="btn" type="button" id="accountCreate">创建同步账号</button>'
    '<textarea id="accountCopy" rows="3" readonly hidden aria-label="同步码或书签链接"></textarea>'
    '<button class="btn" type="button" id="accountLogout" hidden>退出登录</button>'
    '</details>'
)
APP_SCRIPTS = ''.join('<script defer src="/assets/%s.js"></script>' % name for name in
                      ('course_progress', 'learning_sync', 'review_schedule', 'app', 'course_sync', 'course_version', 'course_app'))


def app_page(title, body, *, day=0, tail=""):
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<meta name="color-scheme" content="light dark">'
            '<title>' + esc(title) + '</title><link rel="stylesheet" href="/assets/app.css">'
            + APP_HEAD + f'</head><body data-day="{day}">' + APP_NAV + '<div class="wrap"><main>'
            + body + '</main></div>' + tail + APP_SCRIPTS + '</body></html>')


FLASH_BODY = """
<div class="flash">
  <h1 tabindex="-1">背单词</h1>
  <p class="flash-status" id="flashStatus" role="status">正在加载词卡…</p>
  <a class="btn" id="flashEmpty" href="/" hidden>返回课程</a>
  <button class="btn" id="flashRetry" type="button" hidden>重新加载</button>
  <div id="flashDeck" hidden>
    <div class="flash-paper">
      <p class="flash-word" id="flashWord" lang="ja"></p>
      <div class="flash-answer" id="flashAnswer" hidden>
        <p class="flash-kana" id="flashKana" lang="ja"></p>
        <p id="flashMeaning"></p><p class="flash-ko" id="flashKo" lang="ko"></p>
        <button class="btn" id="flashSpeak" type="button">朗读</button>
      </div>
    </div>
    <button class="btn primary flash-flip" id="flashFlip" type="button">翻看答案</button>
    <div class="flash-controls" id="flashActions" hidden>
      <button class="btn" id="flashAgain" type="button">忘了</button>
      <button class="btn primary" id="flashKnow" type="button">记得</button>
    </div>
  </div>
  <button class="btn primary" id="flashRestart" type="button" hidden>随机再背一轮</button>
</div>
"""


def main(daily_by_day=None):
    import study_ui
    from quiz_v5 import public_question
    from course_30 import questions, read as read_course_data, situations

    scenes = situations()
    page_practice = read_page_practice()
    live_response = read_live_response()
    cur = json.loads((ROOT / "curriculum/curriculum.json").read_text(encoding="utf-8"))
    vocab = {x["id"]: x for x in read("vocabulary.jsonl")}
    grammar = {x["id"]: x for x in read("grammar.jsonl")}
    materials = {x["id"]: x for x in read("materials.jsonl")}
    supplement_path = ROOT / "knowledge/ko_reading_supplement.json"
    supplement = (json.loads(supplement_path.read_text(encoding="utf-8")).get("entries", [])
                  if supplement_path.exists() else [])
    reader = ko_pron.ReadingIndex(vocab.values(), supplement)
    audio_manifest_path = OUT / "audio/manifest.json"
    audio_manifest = json.loads(audio_manifest_path.read_text()) if audio_manifest_path.exists() else {"items": {}}

    if not OUT.is_dir():
        OUT.mkdir(parents=True)
    if not DATA.is_dir():
        DATA.mkdir(parents=True)
    if not (OUT / "assets").is_dir():
        (OUT / "assets").mkdir(parents=True)
    (DATA / "answer-key.json").unlink(missing_ok=True)
    for directory, pattern in ((OUT, "day-???.html"), (OUT, "unit-???.html"), (DATA, "day-???.json")):
        for path in directory.glob(pattern):
            suffix = path.stem[4:] if path.stem.startswith("day-") else path.stem[5:]
            if suffix.isdigit() and int(suffix) > len(cur["days"]):
                path.unlink()
    (OUT / "404.html").write_text(
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" '
        'content="width=device-width,initial-scale=1"><title>页面未找到</title>'
        '<h1>页面未找到</h1><a href="/">返回课程目录</a></html>', encoding="utf-8")
    app_css = (ROOT / "scripts/course_app.css").read_text(encoding="utf-8")
    (OUT / "assets/app.css").write_text(CSS + study_ui.CSS + app_css, encoding="utf-8")
    app_sources = {}
    for name in ("course_app", "course_progress", "learning_sync", "course_sync", "course_version", "wago"):
        source = (ROOT / ("scripts/" + name + ".js")).read_text(encoding="utf-8")
        app_sources[name] = source
        (OUT / ("assets/" + name + ".js")).write_text(source, encoding="utf-8")
    for name, path in {"wago_review.mjs": "scripts/wago_review.mjs",
                       "fsrs.mjs": "scripts/vendor/ts-fsrs/index.mjs",
                       "fsrs-LICENSE.txt": "scripts/vendor/ts-fsrs/LICENSE"}.items():
        asset = (ROOT / path).read_text(encoding="utf-8")
        app_sources[name] = asset
        (OUT / "assets" / name).write_text(asset, encoding="utf-8")
    for size in (180, 192, 512):
        name = "icon-%d.png" % size
        icon = (ROOT / "assets" / name).read_bytes()
        if struct.unpack(">II", icon[16:24]) != (size, size):
            raise ValueError("Unexpected app icon size: " + name)
        (OUT / "assets" / name).write_bytes(icon)
    manifest = {
        "id": "/", "name": "Nihongo 30", "short_name": "Nihongo",
        "lang": "zh-CN", "start_url": "/", "scope": "/", "display": "standalone",
        "background_color": "#ffffff", "theme_color": "#ffffff",
        "icons": [{"src": "/assets/icon-%d.png" % size, "sizes": "%dx%d" % (size, size),
                   "type": "image/png"} for size in (192, 512)],
    }
    (OUT / "app.webmanifest").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    (OUT / "assets/app.js").write_text(JS, encoding="utf-8")
    (OUT / "assets/study.js").write_text(study_ui.JS, encoding="utf-8")
    schedule_js = (ROOT / "scripts/review_schedule.js").read_text(encoding="utf-8")
    (OUT / "assets/review_schedule.js").write_text(schedule_js, encoding="utf-8")

    if daily_by_day is None:
        daily_by_day = {d["day"]: questions(d, grammar, scenes.get(d["day"])) for d in cur["days"]}
    review_questions = {}
    for lesson_questions in daily_by_day.values():
        for q in lesson_questions:
            for kid in q["knowledge_ids"]:
                review_questions.setdefault(kid, []).append(public_question(q))

    catalog = []
    for day in cur["days"]:
        for kid in day["new_grammar_ids"]:
            g = grammar[kid]
            catalog.append({"kid": kid, "front": g["pattern"], "back": g["meaning_zh"],
                            "kana": g.get("connection", ""), "example": g["examples"][0]["ja"], "kind": "grammar", "day": day["day"]})
    for entry in catalog:
        entry["review_questions"] = review_questions.get(entry["kid"], [])
    (DATA / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
    review_body = (
        '<h1 tabindex="-1">语法复习集</h1>'
        '<section class="card" id="reviewOverview"><h2>到期复习</h2>'
        '<p id="dueReviewCount" role="status"></p>'
        '<a class="btn primary" href="/review-practice.html">开始到期复习</a></section>'
        '<section class="card"><h2>回看错题与自评</h2><div id="personalReview"></div></section>'
        + review_sources_html(page_practice, live_response, scenes))
    review_practice = {
        "review-practice.html": '<div class="practice-shell">' + practice_heading("到期复习", "/review.html")
            + '<section class="card" id="scheduledReview"><p role="status">正在加载语法卡…</p></section></div>',
        "review-mistakes.html": '<div class="practice-shell">' + practice_heading("近期错题", "/review.html")
            + '<section class="card" id="wrongDeck"><p role="status">正在加载错题…</p></section></div>',
    }
    for name, body in {"review.html": review_body, **review_practice}.items():
        (OUT / name).write_text(app_page("语法复习集 · Nihongo 30", body), encoding="utf-8")
    for old in (OUT / "flashcards.html", OUT / "optional-vocab.html", *OUT.glob("unit-???.html")):
        old.unlink(missing_ok=True)
    (DATA / "flashcards.json").unlink(missing_ok=True)
    (OUT / "assets" / "flashcards.js").unlink(missing_ok=True)
    totals = []
    lesson_revision = hashlib.sha256()
    for d in cur["days"]:
        n = d["day"]
        lesson_questions = daily_by_day[n]
        totals.append(len(lesson_questions))
        page_meta = {
            "day": n, "grammar_ids": d["new_grammar_ids"],
            "q_kids": {q["qid"]: q["knowledge_ids"] for q in lesson_questions},
            "total": len(lesson_questions),
        }
        explanations = {gid: grammar[gid].get("ko_diff") or grammar[gid].get("usage", "")
                        for gid in d["new_grammar_ids"]}
        scene = scenes.get(n)
        content = build_situation_html(scene) if scene else build_grammar_html(d, grammar, reader)
        practice_key = f"D{n:02}"
        page = day_learning(d, content, page_meta["total"])
        practice_page = day_practice(d, build_questions_html(lesson_questions, explanations=explanations),
                                     page_meta, page_practice_html(practice_key, page_practice[practice_key]),
                                     page_practice_html(f"R{n:02}", live_response[n]))
        (OUT / f"day-{n:03d}.html").write_text(page, encoding="utf-8")
        (OUT / f"practice-{n:03d}.html").write_text(practice_page, encoding="utf-8")
        lesson_revision.update((page + practice_page).encode())
        (DATA / ("day-%03d.json" % n)).write_text(json.dumps({
            "day": n, "phase": d["phase"], "theme": d["theme"], "can_do": d["can_do"],
            "minutes": d["minutes"], "blocks": d["blocks"], "listening": bool(d.get("listening")),
            "grammar": [{**{key: value for key, value in grammar[g].items() if key != "practice"},
                         "ko_pron": pattern_ko(grammar[g], reader)}
                        for g in d["new_grammar_ids"]],
            "questions": [public_question(q) for q in lesson_questions],
            "sentences": scene["items"] if scene else [],
        }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    (OUT / "n3-mock.html").write_text(app_page("N3 自测入口",
        '<h1 tabindex="-1">N3 自测</h1>'
        '<p>使用官方样题，答后对照答案。</p><a href="/resources.html">打开官方听力、阅读与样题</a>'),
        encoding="utf-8")
    (OUT / "manifest.webmanifest").write_text(json.dumps({
        "name": "Nihongo 30", "short_name": "Nihongo", "start_url": "/", "display": "standalone",
        "background_color": "#ffffff", "theme_color": "#ffffff",
        "icons": [{"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml"}]},
        ensure_ascii=False), encoding="utf-8")

    n2_body = grammar_focus_html(grammar, cur["days"])
    (OUT / "n2.html").write_text(app_page("N3 / N2 重点语法", n2_body), encoding="utf-8")

    start_link = ('<nav class="home-start" aria-label="学习入口">'
                  '<a id="resume" class="btn primary" href="/day-001.html">继续</a></nav>')
    links = '<div class="course-tracks">'
    for label, start, end in (("10 天语法速查", 1, 10), ("生活与社交", 11, 20), ("商务与软件现场", 21, 30)):
        lessons = "".join('<li><a href="day-%03d.html">Day %02d · %s</a></li>'
                          % (d["day"], d["day"], esc(d["theme"])) for d in cur["days"][start - 1:end])
        links += ('<section class="card home-stage"><div class="home-weeks">'
                  '<details data-start="%d" data-end="%d" open><summary>%s</summary>'
                  '<ul class="home-lessons">%s</ul></details></div></section>'
                  % (start, end, label, lessons))
    links += "</div>"
    wago_words = read_course_data("wago.json")
    links += ('<section class="card"><h2>专题与复习</h2><nav class="module-links" aria-label="专题与复习">'
              f'<a href="wago.html">和语高强度速背 <small>{len(wago_words)} 词</small></a>'
              '<a href="wago-review.html">和语每日复习 <small>50 题</small></a>'
              '<a href="n2.html">N3 / N2 重点语法 <small>90 条</small></a>'
              '<a href="word-forms.html">常用词活用与近义辨析 <small>5 天</small></a>'
              '<a href="software-terms.html">软件日语词表</a>'
              '<a href="review.html">语法复习与错题</a></nav></section>')
    links += ('<section class="card"><h2>学习资源</h2><nav class="home-resources" aria-label="学习资源">'
              '<a href="resources.html">官方学习资源</a><a href="listening.html">真人听力</a>'
              '<a href="library.html">听读资料</a><a href="resources.html#japan-life">生活与就业指南</a></nav></section>')
    home = ('<header class="course-cover"><div><h1 tabindex="-1">日语三十课</h1>'
            '<p>从韩语出发，练到日本生活、社交与软件现场。</p>'
            + start_link + '</div></header>'
            '<h2 class="course-directory-title">课程目录</h2>' + links + '<details class="progress-transfer"><summary>安装到主屏幕</summary>'
            '<p>iPhone 在 Safari 分享菜单中选择「添加到主屏幕」，开启「作为网页 App 打开」。'
            '安装后，在新应用中用同一把同步密钥绑定即可。</p></details>')
    (OUT / "index.html").write_text(app_page("Nihongo 30", home), encoding="utf-8")

    rdata = resource_sources()
    sources = rdata["sources"]
    inline = [x for x in sources if x.get("embed") == "inline"]
    links2 = [x for x in sources if x.get("embed") == "link" and x.get("free") is not False]
    rejected = [x for x in sources if x.get("embed") == "none"]
    honesty = ('<p class="small"><strong>使用边界：</strong>独立听力资源包含 45 篇原创文本的合成语音（见 '
               '<a href="audio/NOTICE.txt">音频署名</a>）。下面这些真人材料<strong>不托管在本站</strong>：'
               '除明确开放许可、可在本页直接播放的 Commons 音频外，其余一律跳转到官方原站收听，'
               '不复制、不下载、不热链第三方音频。免费不等于可以任意转载。</p>')
    lhtml = ('<h1>真人听力 · 免费资源</h1>' + honesty +
             '<p><a href="/">返回课程</a> · <a href="resources.html">全部 N3 资源</a></p>'
             '<h2>可在本页播放（开放许可）</h2>' + "".join(audio_card(x) for x in inline))
    for st in rdata.get("stage_plan", []):
        lhtml += '<h2>Day %s · 建议组合</h2><p class="small">%s</p>' % (
            esc(st.get("days", "")), esc(st.get("note") or ""))
        for sid in st.get("items", []):
            x = next((y for y in sources if y["id"] == sid), None)
            if not x or x.get("embed") == "none":
                continue
            tag = "本页可播" if x.get("embed") == "inline" else "跳转原站"
            lhtml += ('<section class="card"><h2><a href="%s" target="_blank" rel="noopener noreferrer">%s</a>'
                      ' <span class="small">［%s］</span></h2><p class="small">%s</p><p>%s</p></section>'
                      % (esc(x["url"]), esc(x["title"]), tag, esc(src_meta(x)),
                         esc(x.get("usage") or "")))
    lhtml += ('<details><summary>未采用的源与原因（%d）</summary><ul>' % len(rejected)
              + "".join('<li><a href="%s" target="_blank" rel="noopener noreferrer">%s</a> — %s</li>'
                        % (esc(x["url"]), esc(x["title"]),
                           esc((x.get("risk") or x.get("license") or "许可待核实")[:160]))
                        for x in rejected) + '</ul></details>')
    (OUT / "listening.html").write_text(app_page("真人听力", lhtml), encoding="utf-8")

    japan_life = ('<section class="card" id="japan-life" tabindex="-1"><h2>赴日生活与工作</h2>'
                  '<p>练办事时的问答，请用实际城市、日期和材料替换题目里的信息。'
                  '手续和工作条件以受理机关、雇主或管理方的最新答复为准。</p>'
                  '<div class="home-resources"><a href="https://www.irodori.jpf.go.jp/en/about.html">国际交流基金《いろどり》</a>'
                  '<a href="https://www.moj.go.jp/isa/support/portal/daily.html">出入国在留管理厅生活与就业指南（日、韩、中）</a></div></section>')
    rhtml = ('<h1>N3 学习资源</h1>' + honesty +
             '<p><a href="review.html">错题与个人复习集</a> · '
             '<a href="listening.html">真人听力与可播放的开放音频</a> · '
             '<a href="audio/NOTICE.txt">完整音频署名与许可声明</a></p>'
             '<h2>官方样题与免费真人听力（跳转原站）</h2>'
             + "".join(link_card(x) for x in links2)
             + '<details><summary>未采用：付费 / 地区限制 / 许可不明（%d）</summary><ul>' % len(rejected)
             + "".join('<li><a href="%s" target="_blank" rel="noopener noreferrer">%s</a> — %s</li>'
                       % (esc(x["url"]), esc(x["title"]),
                          esc((x.get("risk") or x.get("license") or "许可待核实")[:160]))
                       for x in rejected) + '</ul></details>'
             + '<h2>本地内容与署名</h2><p class="small">词汇等资源来自 OpenJLPT（CC BY-SA 4.0）；'
               '韩语词典字段来自韩国国立国语院 한국어기초사전（CC BY-SA 2.0 KR）；'
               '汉字韩语字音补充来自 KANJIDIC2（CC BY-SA 4.0）与 Unicode Unihan。'
               '原创文本合成音频：Kokoro-82M（Apache-2.0）+ UniDic 3.1.0。</p>')
    rhtml += japan_life
    (OUT / "resources.html").write_text(app_page("官方学习资源", rhtml), encoding="utf-8")

    library = '<h1>原创听读资料</h1><p class="small">按级别选一篇。先理解大意，再看译文。</p>'
    for level in ("N5", "N4", "N3", "N2"):
        library += '<h2>' + level + '</h2>'
        for m in materials.values():
            if m.get("level") != level or m.get("license") != "original" or not m.get("text_ja"):
                continue
            a = audio_manifest.get("items", {}).get(m["id"])
            audio_html = ('<audio controls preload="none" src="%s" aria-label="%s"></audio>'
                          '<p class="small">合成语音 · %s 秒</p>'
                          % (esc(a["url"]), esc(m["title"]), round(a["duration_sec"], 1))) if a else ''
            library += ('<details><summary>%s · %s</summary>%s<p lang="ja" class="passage">%s</p>'
                        '<button class="btn" data-speak="%s">设备朗读</button>'
                        '<details><summary>中文参考</summary><p>%s</p></details></details>'
                        % (esc(m["id"]), esc(m["title"]), audio_html, esc(m["text_ja"]),
                           esc(m["audio_text"]),
                           esc(m.get("text_zh") or "请先独立理解，再交会话答疑。")))
    (OUT / "library.html").write_text(app_page("原创听读资料", library), encoding="utf-8")

    practice_pages = {}
    terms_body = build_terms_html(read_course_data("software_terms.json"), page_practice, practice_pages)
    (OUT / "software-terms.html").write_text(app_page("软件现场词表", terms_body), encoding="utf-8")
    forms_body = build_word_forms_html(read_course_data("word_forms.json"), page_practice, practice_pages)
    (OUT / "word-forms.html").write_text(app_page("常用词活用与近义辨析", forms_body), encoding="utf-8")
    wago_sources = [(SEED / name).read_text(encoding="utf-8")
                    for name in ("wago-practice.tsv", "wago-homophones.tsv", "wago-related.tsv", "wago-usage.tsv")]
    wago_body = build_wago_html(wago_words, read_course_data("wago-lexicon.json"), *wago_sources)
    (OUT / "wago.html").write_text(app_page("和语高强度速背", wago_body), encoding="utf-8")
    wago_daily = ('<div class="wago" data-wago data-wago-daily><p class="back-link"><a href="/wago.html">和语词表</a></p>'
                  '<h1 tabindex="-1">和语每日复习</h1><p>每天 50 道常规题，另加至多 15 道到期错词题。</p>'
                  '<div data-wago-view role="status">正在打开今日队列…</div></div>')
    (OUT / "wago-review.html").write_text(app_page("和语每日复习", wago_daily), encoding="utf-8")
    for path, page in practice_pages.items():
        (OUT / path).write_text(page, encoding="utf-8")
    worker = (ROOT / "scripts/course_sw.js").read_text(encoding="utf-8")
    revision = hashlib.sha256((CSS + JS + study_ui.CSS + study_ui.JS + schedule_js
                               + app_css + "".join(app_sources.values()) + home + APP_HEAD + APP_NAV
                               + lhtml + rhtml + library + n2_body + "".join(practice_pages.values()) + review_body + "".join(review_practice.values()) + terms_body + forms_body + wago_body + wago_daily + worker + lesson_revision.hexdigest()).encode()).hexdigest()[:12]
    for page in [OUT / name for name in ("index.html", "review.html", *review_practice, "software-terms.html", "word-forms.html", "wago.html", "wago-review.html", "resources.html", "listening.html", "library.html", "n2.html")] + list(OUT.glob("day-*.html")) + list(OUT.glob("practice-*.html")):
        page.write_text(page.read_text(encoding="utf-8").replace("__APP_RELEASE__", revision), encoding="utf-8")
    (OUT / "sw.js").write_text(worker.replace("__REVISION__", revision), encoding="utf-8")
    (OUT / "version.json").write_text(json.dumps({"version": revision}), encoding="utf-8")
    print(json.dumps({"days": len(cur["days"]), "html": len(list(OUT.glob("day-*.html"))),
                      "questions_min": min(totals), "questions_max": max(totals)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
