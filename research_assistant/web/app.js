
'use strict';
const $=s=>document.querySelector(s);
const $$=s=>[...document.querySelectorAll(s)];
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icons={
 phone:'M7 2h10q2 0 2 2v16q0 2-2 2H7q-2 0-2-2V4q0-2 2-2M10 5h4m-3 14h2',
 photo:'M4 3h16q2 0 2 2v14q0 2-2 2H4q-2 0-2-2V5q0-2 2-2M2 17l6-6 5 5 4-4 5 5M15 8a1.5 1.5 0 1 0 .01 0',

 home:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 chat:'M21 12a9 9 0 0 1-9 9 10 10 0 0 1-4-.9L3 21l1-5a9 9 0 1 1 17-4ZM8 10h8M8 14h5',
 lab:'M9 3h6M10 3v7L4 19q-1 2 1.5 2h13q2.5 0 1.5-2l-6-9V3M7 15h10',
 code:'m7 6-6 6 6 6m10-12 6 6-6 6M14 4l-4 16',
 news:'M5 5H2v14q0 2 2 2h15q2 0 2-2V3H6v16q0 2-2 2M10 7h7M10 11h7m-7 4h4',
 docs:'M6 2h8l5 5v13q0 2-2 2H6q-2 0-2-2V4q0-2 2-2Zm7 1v5h5M8 12h7m-7 4h5',
 papers:'M3 4q5-2 9 1 4-3 9-1v15q-5-2-9 1-4-3-9-1ZM12 5v15',
 memory:'M12 3a9 3.6 0 1 0 .01 0M3 6.5v11c0 5 18 5 18 0v-11M3 12c0 5 18 5 18 0',
 clock:'M12 3a9 9 0 1 0 .001 0M12 7v5l3 2',
 menu:'M3 5h18M3 12h18M3 19h18',
 add:'M5 12h14M12 5v14',
 next:'m9 6 6 6-6 6',
 down:'m6 9 6 6 6-6',
 close:'m6 6 12 12M6 18 18 6',
 pen:'m5 14 11-11q1-1 2 0l2 2q1 1 0 2L9 18l-5 1zM14 5l5 5M4 22h16',
 folder:'M4 5h5l2 2h9q2 0 2 2v9q0 2-2 2H4q-2 0-2-2V7q0-2 2-2Z',
 calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M3 10h18M8 3v4m8-4v4',
 spark:'M10 3q0 9-8 10 8 0 8 9 1-8 8-9-7-1-8-10Zm8-2q0 5-4 5 4 0 4 4 0-4 4-4-4 0-4-5Z',
 up:'M12 20V4m-7 7 7-7 7 7',
 forward:'M4 12h16m-7-7 7 7-7 7',
 open:'M9 5H5q-2 0-2 2v12q0 2 2 2h12q2 0 2-2v-4M14 3h7v7m0-7L10 14',
 refresh:'M20 10A8.2 8.2 0 1 0 19 17M20 4v6h-6',
 chip:'M5 5h14v14H5zM9 9h6v6H9zM9 5V2m6 3V2M9 22v-3m6 3v-3M2 9h3m-3 6h3m14-6h3m-3 6h3',
 help:'M12 2a10 10 0 1 0 .01 0M9 9a3 3 0 1 1 5 2q-2 1-2 3M12 17h.01',
 play:'M6 3v18l14-9Z',
 stop:'M6 6h12v12H6Z',
 pin:'M8 17 16 9q2-2 0-4t-4 0l-8 8q-4 4 0 7t7-1L21 9',
 copy:'M8 8h12v13H8zM4 16H3V3h12v1',
 save:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
 trash:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
 graph:'M3 3v17h18M7 14l4-5 4 2 5-7',
 loop:'M2 9q0-4 4-4h12l-3-3m3 3-3 3M22 15q0 4-4 4H6l3 3m-3-3 3-3',
 check:'m5 12 4 4L19 6'
};
const icon=(id,small=false)=>`<svg class="ico ${small?'sm':''}" viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[id]}"/></svg>`;
const sp=(id,color='')=>`<span class="spark ${color}">${icon(id)}</span>`;
const pages={home:'연구 개요',chat:'AI 연구 대화',lab:'라우팅 실험',code:'코드 검증',loop:'하네스 실험',news:'데일리 브리핑',papers:'문헌 검색',docs:'문서 도구',memory:'프로젝트 기억'};
const metricNames={delivery_prob:'전달률',latency_avg:'평균 지연',overhead_ratio:'오버헤드'};
const labels=['AI 뉴스','통신 뉴스','AI 논문','통신 논문','AI 서비스','주요 발언'];
const read=(k,f)=>{try{return JSON.parse(localStorage.getItem('signal.'+k))??f}catch{return f}};
const save=(k,v)=>localStorage.setItem('signal.'+k,JSON.stringify(v));
const S={project:read('project','DTN'),projects:read('projects',['DTN']),page:'home',report:null,
  history:[],brief:{sections:[]},notes:[],metric:'delivery_prob',case:'route',filter:-1,
  thread:null,photo:null,stats:null,storing:false,models:[],settings:{},model:'qwen3.5:4b',state:'offline',key:'',conversation:[],ctrl:null,ctx:{report:false,brief:false,recall:true,papers:false}};
let timer;
function notice(text){
 const n=$('#notice');n.textContent=text;n.hidden=false;clearTimeout(timer);
 timer=setTimeout(()=>n.hidden=true,text.length>60?6500:2800);
}
function request(action,data={},signal){
 return fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Signal-Key':S.key},body:JSON.stringify({project:S.project,...data}),signal});
}
async function api(action,data={}){
 const r=await request(action,data);
 const j=await r.json();
 if(!r.ok) throw Error(j.error||'요청을 처리하지 못했습니다.');
 return j;
}
async function busy(btn,label,task){
 if(btn.disabled)return;
 const old=btn.innerHTML;btn.disabled=true;btn.textContent=label;
 try{await task()}catch(err){notice(err.message)}
 finally{btn.disabled=false;btn.innerHTML=old}
}
function modal(title,body){
 $('#dialog-cover').innerHTML=`<div class="sectionbar"><h2>${esc(title)}</h2><button id="close" class="plain" aria-label="닫기">${icon('close')}</button></div>${body}`;
 $('#close').onclick=()=>$('#dialog').close();
 if(!$('#dialog').open)$('#dialog').showModal();
}
const go=(page)=>{if(S.page===page)render();else location.hash=page};
const panelHead=(title,desc='',actions='')=>`<div class="heading"><div><h1>${esc(title)}</h1>${desc?`<p>${esc(desc)}</p>`:''}</div>${actions}</div>`;
const button=(text,id,ic='',style='primary')=>`<button id="${id}" class="${style}">${ic?icon(ic):''}${esc(text)}</button>`;
const options=(obj,current)=>Object.entries(obj).map(([k,v])=>`<option value="${esc(k)}" ${k===current?'selected':''}>${esc(v)}</option>`).join('');
const tags=(label,i)=>`<span class="tag c${i}">${esc(label)}</span>`;
const dateText=()=>new Date().toLocaleDateString('ko-KR',{year:'numeric',month:'long',day:'numeric',weekday:'short',timeZone:'Asia/Seoul'});
const safeLink=u=>{try{const url=new URL(u);return url.protocol==='https:'?esc(url.href):'#'}catch{return '#'}};
function nav(){
 const entries=Object.entries(pages);
 const group=(name,items)=>`<div class="group-label">${name}</div>`+items.map(([k,v])=>`<a class="navlink ${S.page===k?'active':''}" href="#${k}" ${S.page===k?'aria-current="page"':''}>${icon(k)}${v}</a>`).join('');
 $('#nav').innerHTML=group('워크스페이스',entries.slice(0,2))+group('연구 도구',entries.slice(2,5))+group('자료 관리',entries.slice(5));
 $('#choose-project').innerHTML=`<span class="project-mark">${icon('folder')}</span><span class="grow"><small>프로젝트</small><b class="ellipsis">${esc(S.project)}</b></span>${icon('down',true)}`;
 $('#crumb').innerHTML=`<span>워크스페이스</span>${icon('next',true)}<b>${pages[S.page]}</b>`;
 $('#date').innerHTML=icon('calendar',true)+dateText();
 $('#new-chat').innerHTML=icon('add',true)+'새 대화';
 $('#menu').innerHTML=icon('menu');
 $('#help').innerHTML=icon('help')+'사용 안내';
 phoneStatus({state:S.shared?'connected':'off'});statusBox();
}
const stateText=()=>({ready:'로컬 모델 준비됨',missing:'모델 준비 중',offline:'Ollama 연결 대기'})[S.state];
function statusBox(){
 $('#model-info').innerHTML=`<span class="row">${icon('chip')} <span class="ellipsis">${esc(S.auto?'자동 선택':modelTitle(S.model))}</span> <span class="spacer"></span><span class="dot ${S.state}"></span></span><small>${stateText()}</small>`;
}
async function health(){
 try{chooseModel(await api('models'));phoneStatus(await api('phone'))}catch{S.state='offline'}
 statusBox();
}
async function loadProject(){
 await openSavedConversation();
 const [history,notes]=await Promise.all([api('history'),api('memory')]);
 S.history=history.items; S.notes=notes.items;
 const id=read('experiment.'+S.project,'one');
 S.report=await api('result',{id:S.history.some(h=>h.id===id)?id:'one'});
}
function projectDialog(){
 modal('프로젝트 전환',`<div class="stack"><p class="hint">프로젝트별로 대화, 실험 결과와 기억을 분리합니다.</p>${S.projects.map((p,i)=>`<button class="list-btn ${p===S.project?'current':''}" data-project="${i}">${icon('folder')}<span class="ellipsis">${esc(p)}</span></button>`).join('')}
 <form id="project-form" class="row"><input aria-label="새 프로젝트 이름" maxlength="64" required placeholder="새 프로젝트 이름"><button class="primary">추가</button></form></div>`);
 async function choose(name){
  if(!name||S.ctrl||S.storing)return notice('진행 중인 대화가 끝난 뒤 전환해 주세요.');
  if(!S.projects.includes(name)){S.projects.push(name);save('projects',S.projects)}
  S.project=name;save('project',name);$('#dialog').close();S.ctx={report:false,brief:false,recall:true,papers:false};
  S.codeResult=null;S.expResult=null;S.draft=null;S.nsResult=null;S.pairIndex=0;
  await loadProject();go('home');
 }
 $$('[data-project]').forEach(b=>b.onclick=()=>choose(S.projects[+b.dataset.project]));
 $('#project-form').onsubmit=e=>{e.preventDefault();choose($('#project-form input').value.trim())};
}
async function exportFile(btn,format){
 const id=S.report.id;
 await busy(btn,'생성 중…',async()=>{
  const r=await request('export',{id,format});
  if(!r.ok) throw Error((await r.json()).error);
  const el=document.createElement('a');el.href=URL.createObjectURL(await r.blob());
  el.download=`SignalLab-${id}.${format}`;document.body.append(el);el.click();el.remove();
  setTimeout(()=>URL.revokeObjectURL(el.href),60000);
 });
}
function exportBtns(){
 return `<div class="actions">${Object.entries({xlsx:'Excel',pptx:'PowerPoint',docx:'Word',md:'Markdown',...(S.report.config?{zip:'원본과 설정 ZIP'}:{})}).map(([fmt,name])=>`<button class="outline small" data-format="${fmt}">${icon('save',true)} ${name}</button>`).join('')}</div>`;
}
function bindShell(){
 $('#choose-project').onclick=projectDialog;
 $('#new-chat').onclick=resetThread;
 $('#phone-link').onclick=pairDialog;
 $('#menu').onclick=()=>document.body.classList.add('nav-open');
 $('#shade').onclick=()=>document.body.classList.remove('nav-open');
 $('#side').onclick=()=>document.body.classList.remove('nav-open');
 $('#dialog').onclick=e=>{if(e.target===$('#dialog'))$('#dialog').close()};
 $('#model-info').onclick=modelDialog;
 $('#help').onclick=()=>modal('Signal Lab 사용 안내',`<div class="stack"><h3>실험을 시작하려면</h3><p>라우팅 실험에서 노드 수와 사본 수를 정한 후 실행하세요. 결과를 대화에 첨부하거나 문서로 내려받을 수 있습니다.</p><h3>로컬 작업 범위</h3><p>브리핑 새로고침은 외부 공개 사이트를 읽습니다. 대화 기록, 실험 결과와 장기 기억은 PC에 저장됩니다. 휴대폰 연결은 선택한 프로젝트에만 허용됩니다.</p><h3>내 프로젝트에서 코딩</h3><p>WSL에서 작업 폴더로 이동한 뒤 아래 명령을 실행합니다.</p><pre>~/.local/bin/codex-local</pre></div>`);
 window.addEventListener('hashchange',()=>{render();window.scrollTo(0,0)});
 window.addEventListener('unhandledrejection',e=>notice(e.reason?.message||'작업을 완료하지 못했습니다.'));
}


function orbitalArt(){
 const nodes=[[240,87],[290,42],[344,24],[394,73],[355,123],[462,110],[516,36],[441,5],[548,117],[471,168],[310,154],[198,27],[105,93],[376,52]];
 const paths=[[0,1,2,3,4,0,10,4,5,3,6,5,8,6,7,3,13,1,4],[0,11,1],[8,9,5,7,2,13,4],[1,3],[11,2],[12,0],[9,4]];
 return `<svg class="network" aria-hidden="true" viewBox="0 0 570 225" preserveAspectRatio="xMaxYMin slice">
 <defs><radialGradient id="halo"><stop stop-color="#59ffee" stop-opacity=".4"/><stop offset="1" stop-color="#43e2ca" stop-opacity="0"/></radialGradient>
 <pattern height="16" width="16" patternUnits="userSpaceOnUse" id="dots"><circle cx="2" cy="2" r=".8" fill="#a2ede7" opacity=".27"/></pattern>
 <linearGradient id="fade"><stop stop-color="white" stop-opacity="0"/><stop offset=".6" stop-color="white"/></linearGradient>
 <mask id="fog"><rect width="570" height="225" fill="url(#fade)"/></mask></defs>
 <g mask="url(#fog)"><rect width="570" height="225" fill="url(#dots)"/>
 <g stroke="#6bdccf" stroke-width="1" fill="none" opacity=".4">${paths.map(p=>`<polyline points="${p.map(i=>nodes[i].join(',')).join(' ')}"/>`).join('')}</g>
 <g transform="rotate(-21 370 90)" fill="none" stroke="#77dad2">${[0,1,2,3,4,5,6,7].map(i=>`<ellipse cx="370" cy="${90+i*6}" rx="${242+i*12}" ry="${53+i*2}" stroke-width=".8" opacity="${.45-i*.042}"/>`).join('')}</g>
 ${nodes.map(([x,y],i)=>`<circle cx="${x}" cy="${y}" r="${i%3?13:27}" fill="url(#halo)"/><circle cx="${x}" cy="${y}" r="${i%3?2.2:3.5}" fill="#98fbea"/>`).join('')}</g></svg>`;
}
const shortName=n=>n==='EpidemicRouter'?'Epidemic':n==='SprayAndWaitRouter'?'Spray and Wait':n;
const scale=(v,m)=>v==null?null:v*(m==='delivery_prob'?100:1);
const unit=m=>m==='delivery_prob'?'%':m==='latency_avg'?'초':'';
const format=(v,m)=>v==null?'—':scale(v,m).toFixed(2);
const fmtDate=t=>new Date(t).toLocaleString('ko-KR',{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit',timeZone:'Asia/Seoul'});
function chart(r,m){
 const pair=r.data.comparisons[S.pairIndex||0]||r.data.comparisons[0];
 if(!pair)return '<div class="blank">같은 시나리오의 비교 결과가 없습니다.</div>';
 const stat=pair.metrics[m];
 const players=[r.data.baseline,pair.candidate];
 const points=r.series.filter(row=>!row.scenario||row.scenario===pair.scenario);
 const seeds=[...new Set(points.map(p=>p.seed))];
 const series=players.map((name,k)=>seeds.length?seeds.map(seed=>scale(points.find(row=>row.name===name&&row.seed===seed)?.[m],m)):[scale(k?stat.candidate_mean:stat.baseline_mean,m)]);
 const avg=[stat.baseline_mean,stat.candidate_mean];
 if(!stat.n)return '<div class="blank">공통 시드에 유효한 측정값이 없습니다.</div>';
 const colors=['#078577','#7577d8'];
 const values=series.flat().filter(x=>x!=null);
 const min=Math.min(...values),max=Math.max(...values);
 const step=m==='delivery_prob'?Math.max(5,Math.ceil((max-min)/15)*5):Math.max(0.1,Math.ceil((max-min)*3)/10);
 let lo=Math.max(0,Math.floor(min/step)*step);
 let hi=lo+4*step;
 if(m==='delivery_prob'&&hi>100){hi=100;lo=Math.max(0,hi-4*step)}
 if(!seeds.length||seeds.length===1){lo=0;hi=m==='delivery_prob'?100:Math.max(max*1.15,1)}
 const w=458,h=170,l=42,t=15,b=142;
 const x=i=>l+18+(w-l-46)*i/Math.max(1,seeds.length-1);
 const y=v=>b-(v-lo)/(hi-lo)*(b-t);
 const legend=players.map((name,i)=>`<div><div class="legend-name"><i class="swatch ${i?'b':''}"></i><span class="ellipsis" title="${esc(name)}">${esc(shortName(name))}</span></div><div class="value">${format(avg[i],m)}<small>${unit(m)}</small></div></div>`).join('');
 let shapes='';
 for(let i=0;i<=4;i++){
  const num=lo+(hi-lo)*i/4;
  shapes+=`<path d="M${l},${y(num)}H${w-5}" stroke="#dce5ea" stroke-dasharray="${i?'4 4':'0'}"/><text x="${l-8}" y="${y(num)+4}" text-anchor="end">${+num.toPrecision(3)}${m==='delivery_prob'?'%':''}</text>`;
 }
 if(seeds.length>1){
  seeds.forEach((v,i)=>shapes+=`<text x="${x(i)}" y="163" text-anchor="middle">시드 ${v}</text>`);
  series.forEach((points,k)=>{
   let prev=null;
   points.forEach((v,i)=>{
    if(v!=null&&prev!=null)shapes+=`<path d="M${x(i-1)} ${y(prev)}L${x(i)} ${y(v)}" fill="none" stroke="${colors[k]}" stroke-width="3" stroke-linecap="round"/>`;
    prev=v;
   });
   points.forEach((v,i)=>{
    if(v!=null)shapes+=`<circle cx="${x(i)}" cy="${y(v)}" r="4.8" stroke="white" stroke-width="2" fill="${colors[k]}"><title>${esc(players[k])} · 시드 ${seeds[i]} · ${v.toFixed(2)}${unit(m)}</title></circle>`;
   });
  });
 }else{
  avg.forEach((v,i)=>{
   const n=scale(v,m);if(n==null)return;
   shapes+=`<rect x="${127+177*i}" y="${y(n)}" width="70" height="${Math.max(0,b-y(n))}" rx="4" fill="${colors[i]}"/><text x="${162+177*i}" y="162" text-anchor="middle">${esc(shortName(players[i]).slice(0,22))}</text>`;
  });
 }
 return `<div class="legend">${legend}</div><div class="chart-wrap"><svg class="chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="${metricNames[m]} 비교">${shapes}</svg></div>`;
}
function graphCard(compact){
 const r=S.report;
 const cases=r.data.comparisons;
 const select=cases.length>1?`<select id="pair-choice" class="field-sm" aria-label="비교 그래프 조건">${cases.map((pair,i)=>`<option value="${i}" ${i===(S.pairIndex||0)?'selected':''}>${esc(pair.scenario)} · ${esc(shortName(pair.candidate))}</option>`).join('')}</select>`:`<span class="meta">${esc(cases[0]?.scenario||'')}</span>`;
 return `<section class="card">
 <div class="sectionbar"><h2>${compact?'라우팅 실험 결과':'프로토콜 비교'}</h2>${compact?'<a href="#lab" class="link">상세 보기 '+icon('next',true)+'</a>':tags(r.config?'The ONE':'CSV',2)}</div>
 <div class="split wrap"><div class="tabbar">${Object.entries(metricNames).map(([k,v])=>`<button data-metric="${k}" class="${S.metric===k?'selected':''}">${v}</button>`).join('')}</div>${select}</div>
 <div id="graph">${chart(r,S.metric)}</div>
 <div class="chart-legend">${icon(r.config?'lab':'docs',true)}${r.config?`The ONE · 노드 ${r.config.nodes}개 · 시드 ${r.config.seeds}개 · 사본 ${r.config.copies}개`:`CSV · ${r.data.row_count}행 · 조건별 평균`}</div></section>`;
}
function bindGraph(){
 if($('#pair-choice'))$('#pair-choice').onchange=e=>{S.pairIndex=+e.target.value;$('#graph').innerHTML=chart(S.report,S.metric)};
 $$('[data-metric]').forEach(b=>b.onclick=()=>{
  S.metric=b.dataset.metric;
  $$('[data-metric]').forEach(e=>e.classList.toggle('selected',e===b));
  $('#graph').innerHTML=chart(S.report,S.metric);
 });
}
function newsCard(){
 const stories=S.brief.sections.slice(0,6).map((sec,i)=>({...sec.items[0],i})).filter(item=>item.title);
 const top=[0,1,2,3,4,5].map(i=>stories.find(s=>s.i===i)).filter(Boolean).slice(0,4);
 return `<section class="card brief-preview"><div class="sectionbar"><h2>데일리 브리핑</h2><a class="link" href="#news">전체 보기 ${icon('next',true)}</a></div><div>
 ${top.map(s=>`<a class="news" href="${safeLink(s.url)}" target="_blank" rel="noopener noreferrer"><div class="row">${tags(labels[s.i],s.i)}<span class="meta">${esc(new URL(s.url).hostname.replace('www.',''))}</span><span class="spacer"></span>${icon('open',true)}</div><b>${esc(s.title)}</b></a>`).join('')||'<div class="blank">새 브리핑을 수집해 주세요.</div>'}
 </div></section>`;
}
function home(){
 const shortcuts=[['lab','실험 실행','프로토콜 성능 비교',''],['code','코드 검증','C++ · Java 테스트','indigo'],['docs','문서 도구','연구 보고서 내보내기','blue']];
 $('#content').innerHTML=panelHead('연구 개요','',`<a class="link" href="#memory">${icon('memory',true)} 프로젝트 기억 ${S.notes.length}건</a>`)+`
 <section class="hero">${orbitalArt()}
 <div class="eyebrow">${icon('spark')} AI 연구 비서</div>
 <h2>오늘은 무엇을 연구할까요?</h2>
 <form id="quick" class="ask-form"><input aria-label="연구 질문" required maxlength="12000" autocomplete="off" placeholder="연구 질문이나 코드에 대해 물어보세요"><button class="send" aria-label="질문 보내기">${icon('up')}</button></form>
 <div class="hero-prompts">
 <button data-prompt="report">${icon('graph',true)}실험 결과 해석</button>
 <button data-prompt="brief">${icon('news',true)}브리핑 요약</button>
 <button data-prompt="idea">${icon('spark',true)}연구 아이디어</button>
 </div></section>
 <div class="dashboard-grid">${graphCard(true)}${newsCard()}</div>
 <div class="shortcuts">${shortcuts.map(([page,title,desc,c])=>`<a class="shortcut" href="#${page}">${sp(page,c)}<div class="grow"><b>${title}</b><span class="meta">${desc}</span></div>${icon('next',true)}</a>`).join('')}</div>`;
 bindGraph();
 $('#quick').onsubmit=e=>{e.preventDefault();askFromHome($('#quick input').value,'')};
 bindPrompts();
}
function table(report){
 const d=report.data;
 return d.warnings.map(w=>`<p class="panel-note warn">${esc(w)}</p>`).join('')+d.comparisons.map(pair=>{
  const rows=Object.entries(pair.metrics).map(([m,v])=>{
   const delta=scale(v.delta,m);
   const text=delta==null?'—':(delta>0?'+':'')+delta.toFixed(2)+(m==='delivery_prob'?'%p':unit(m));
   return `<tr><td>${metricNames[m]} ${unit(m)?'('+unit(m)+')':''}</td><td>${format(v.baseline_mean,m)}</td><td>${format(v.candidate_mean,m)}</td><td class="${v.direction==='개선'?'good':v.direction==='악화'?'bad':''}">${text}</td><td>${v.n}</td><td>${esc(v.direction)}</td></tr>`;
  }).join('');
  return `<section class="card stack"><div class="split wrap"><h2>${esc(pair.scenario)} · ${esc(shortName(pair.candidate))}</h2><span class="meta">공통 시드 ${pair.seeds.length}개</span></div>
  <div class="overflow"><table><thead><tr><th>지표</th><th>${esc(shortName(d.baseline))}</th><th>${esc(shortName(pair.candidate))}</th><th>변화량</th><th>쌍</th><th>방향</th></tr></thead><tbody>${rows}</tbody></table></div>
  ${pair.tradeoff?'<p class="panel-note">지표별로 결과가 엇갈립니다. 전달률, 지연, 전송 비용 중 연구 목표에 중요한 지표를 기준으로 비교하세요.</p>':''}
  ${pair.baseline_only.length+pair.candidate_only.length?`<p class="hint">제외한 시드 · 기준 ${esc(pair.baseline_only.join(', ')||'없음')} · 후보 ${esc(pair.candidate_only.join(', ')||'없음')}</p>`:''}
  <p class="hint">후보 평균에서 기준 평균을 뺀 값입니다. 지연과 오버헤드는 양쪽 모두 전달에 성공한 시드만 비교합니다. 통계적 유의성은 검정하지 않았습니다.</p></section>`;
 }).join('');
}
function resultPicker(){
 const items=[...S.history,{id:'one',title:'The ONE · 기본 실험 (30노드, 3시드)'}];
 return `<select class="field-sm" id="result-picker" aria-label="실험 결과 선택">${items.map(h=>`<option value="${esc(h.id)}" ${S.report.id===h.id?'selected':''}>${esc(h.title)}${h.date?' · '+fmtDate(h.date):''}</option>`).join('')}</select>`;
}
function bindPicker(){
 $('#result-picker').onchange=async e=>{
  const r=await api('result',{id:e.target.value});
  if(r.project!==S.project)return notice('원래 프로젝트에 저장했습니다.'); S.pairIndex=0;S.report=r;save('experiment.'+S.project,r.id);render();
 };
 $$('[data-format]').forEach(b=>b.onclick=()=>exportFile(b,b.dataset.format));
}
async function useResult(r){
 if(r.project!==S.project)return notice('원래 프로젝트에 저장했습니다.'); S.pairIndex=0;S.report=r;save('experiment.'+S.project,r.id);
 S.history=(await api('history')).items;
 render();notice('결과를 이 프로젝트에 저장했습니다.');
}
function lab(){
 const r=S.report;
 const number=(k,name,min,max,v)=>`<label>${name}<input type="number" name="${k}" min="${min}" max="${max}" value="${v}" required></label>`;
 $('#content').innerHTML=panelHead('라우팅 실험','같은 이동 조건에서 두 프로토콜의 결과를 비교합니다.',resultPicker())+`
 <div class="stack">
 <div>${tabsForLab(false)}</div><div class="cols">${graphCard(false)}<section class="card stack">
 <div class="split"><h2>새 실험</h2>${tags('The ONE',0)}</div>
 <p class="hint">Epidemic과 Binary Spray and Wait를 RandomWaypoint 환경에서 각각 1,800초간 시뮬레이션합니다.</p>
 <form id="simulate" class="stack">
 <div class="three"><label>노드 수<input name="nodes" type="text" value="${esc(String(r.config?.nodes||30))}" required maxlength="16" placeholder="30,50,70"></label>${number('seeds','시드 수',1,5,r.config?.seeds||3)}${number('copies','사본 수',2,20,r.config?.copies||6)}</div>
 <div class="meta">노드 10~100개 · 시드 1~5개 · 사본 2~20개<br>노드 수에 30,50,70처럼 최대 세 조건을 적으면 한 번에 비교합니다.</div>
 <label class="check"><input type="checkbox" name="auto" id="auto-report">실험 후 보고서 5종 자동 생성·검증</label>
 ${button('시뮬레이션 실행','run','play')}</form><hr>
 ${button('CSV 결과 가져오기','import','folder','outline')}
 </section></div>
 ${table(r)}${seedsTable()}
 <section class="card stack"><div class="split wrap"><h2>결과 활용</h2>${button('AI로 해석하기','interpret','spark','link')}</div>${exportBtns()}</section>
 </div>`;
 bindGraph();bindPicker();
 $('#ns-tab').onclick=nsLab;
 $('#simulate').onsubmit=e=>{
  e.preventDefault();
  const form=new FormData(e.target);
  const counts=String(form.get('nodes')).split(',').map(n=>Number(n.trim()));
  if(counts.length>3||new Set(counts).size!==counts.length||counts.some(n=>!Number.isInteger(n)||n<10||n>100))return notice('10~100 사이의 서로 다른 정수를 최대 3개 입력하세요.');
  const data={nodes:counts.length===1?counts[0]:counts,seeds:Number(form.get('seeds')),copies:Number(form.get('copies'))};
  const auto=form.has('auto');
  busy($('#run'),auto?'실험과 보고서 검증 중…':'시드별로 시뮬레이션 실행 중…',async()=>{
   const result=await api(auto?'auto-report':'simulate',data);
   await useResult(result);
   if(auto)notice('보고서 생성·검증 완료 · '+result.id+'/exports');
  });
 };
 $('#interpret').onclick=()=>promptAction('report');
 $('#import').onclick=()=>{
  modal('CSV 결과 가져오기',`<form id="csv" class="stack"><p class="hint">한 행에 한 프로토콜과 한 시드의 결과를 담은 UTF-8 CSV를 선택하세요. 전달률은 0~1, 지연은 초 단위입니다.</p>
  <pre>scenario,protocol,seed,delivery_prob,latency_avg,overhead_ratio</pre>
  <input type="file" id="csv-file" accept=".csv" required aria-label="CSV 파일"><label>기준 프로토콜<input id="base" required value="Epidemic" maxlength="100"></label>
  <div class="bad" id="csv-error"></div>${button('비교하기','compare')}</form>`);
  $('#csv').onsubmit=e=>{e.preventDefault();busy($('#compare'),'분석 중…',async()=>{
   try{
    const file=$('#csv-file').files[0];if(file.size>1000000)throw Error('1MB 이하의 파일을 선택하세요.');
    const r=await api('import',{csv:await file.text(),baseline:$('#base').value.trim()});
    $('#dialog').close();await useResult(r);
   }catch(err){$('#csv-error').textContent=err.message}
  })};
 };
}


function office(){
 $('#content').innerHTML=panelHead('문서 도구','실험 결과를 내려받거나 기존 파일의 구조와 필수 문구를 확인하세요.',resultPicker())+`
 <form id="name-form" class="card stack">
 <h2>이름 넣기</h2>
 <div class="two"><label>기존 PPTX 또는 HWP 파일<input id="name-file" type="file" required accept=".pptx,.hwp"></label>
 <label>표시할 이름<input id="name-text" required maxlength="60" placeholder="이름을 입력하세요"></label></div>
 <p class="hint">PPTX는 표지에 이름을 추가합니다. HWP는 ‘이름’ 열 바로 아래에 빈칸 하나가 있는 일부 한글 5 양식만 지원합니다. 원본은 변경하지 않습니다.</p>
 <div class="actions">${button('이름을 넣은 사본 다운로드','name-download','save')}<span id="name-status" class="hint" role="status"></span></div>
 </form><div class="gap"></div>
 <div class="two"><section class="card stack"><h2>실험 보고서 내보내기</h2>
 <div class="panel-note">${esc(S.report.title)} · 입력 ${S.report.data.row_count}행</div>
 ${[['docx','Word','조건별 표와 분석 요약','docs','blue'],['xlsx','Excel','수치 비교표와 편집 가능한 차트','graph',''],['pptx','PowerPoint','발표용 실험 비교 슬라이드','lab','sand'],['md','Markdown','텍스트로 읽는 비교 결과','news','indigo']].map(([fmt,n,d,i,c])=>`<button class="list-btn" data-format="${fmt}">${sp(i,c)}<span class="grow">${n}<br><span class="meta">${d}</span></span>${icon('save')}</button>`).join('')}
 </section>
 <section class="card stack"><h2>Office 문서 검사</h2>
 <p class="hint">문서의 주요 구성 요소와 필수 문구를 확인합니다. 화면 배치와 수식 재계산은 검사하지 않습니다.</p>
 <form id="office-form" class="stack"><label>파일 · 최대 16MB<input id="doc-file" type="file" accept=".docx,.xlsx,.pptx" required></label>
 <label>필수 문구 · 한 줄에 하나씩<textarea id="terms" maxlength="1900" placeholder="전달률&#10;오버헤드"></textarea></label>
 ${button('문서 검사','inspect','check')}</form>
 <div class="panel-note" id="inspection" hidden></div>
 <p class="meta">이 PC에서만 검사하며 원본 파일은 변경하지 않습니다.</p></section></div>`;
 bindPicker();
 $('#name-form').onsubmit=e=>{
  e.preventDefault();
  const file=$('#name-file').files[0], type=file.name.split('.').pop().toLowerCase();
  const name=$('#name-text').value.trim(),status=$('#name-status');
  status.textContent='';
  busy($('#name-download'),'파일 확인 중…',async()=>{
   try{
    if(!['pptx','hwp'].includes(type)||!name)throw Error('파일 형식과 이름을 확인하세요.');
    if(file.size>(type==='hwp'?8:16)*1024*1024)throw Error('PPTX는 16MB, HWP는 8MB까지 지원합니다.');
    const r=await request('name-copy',{type,name,file:await bytesFor(file)});
    if(!r.ok)throw Error((await r.json()).error);
    const el=document.createElement('a');el.href=URL.createObjectURL(await r.blob());
    el.download=file.name.slice(0,-type.length-1)+'_'+name+'.'+type;
    document.body.append(el);el.click();el.remove();
    setTimeout(()=>URL.revokeObjectURL(el.href),60000);
    status.textContent=type==='hwp'?'한글에서 사본을 열어 이름 칸을 확인하세요. 미리보기는 이전 내용일 수 있습니다.':'표지를 검증하고 사본을 만들었습니다.';
   }catch(err){status.textContent=err.message}
  });
 };
 $('#office-form').onsubmit=e=>{
  e.preventDefault();const file=$('#doc-file').files[0],box=$('#inspection');
  box.hidden=true;
  busy($('#inspect'),'검사 중…',async()=>{
   try{
    if(file.size>16*1024*1024)throw Error('파일이 16MB를 넘습니다.');
    const data=await bytesFor(file);
    const result=await api('office',{type:file.name.split('.').pop().toLowerCase(),file:data,terms:$('#terms').value.split('\n').map(s=>s.trim()).filter(Boolean)});
    box.textContent=result.result;box.classList.remove('warn');
   }catch(err){box.textContent=err.message;box.classList.add('warn')}
   box.hidden=false;
  });
 };
}
function news(){
 const brief=S.brief;
 const categories={'-1':'전체'};
 brief.sections.slice(0,6).forEach((s,i)=>categories[i]=labels[i]);
 $('#content').innerHTML=panelHead('데일리 브리핑','AI와 통신 분야의 뉴스, 논문, 도구와 주요 인물 발언입니다.',
 `<div class="actions"><select id="brief-date" aria-label="브리핑 날짜" class="field-sm">${options(Object.fromEntries(brief.dates.map(v=>[v,v])),brief.date)}</select>
 ${button('새로 수집','refresh','refresh')}</div>`)+`
 <div class="stack">
 <div class="split wrap"><div class="tabbar">${[-1,0,1,2,3,4,5].filter(i=>categories[i]).map(i=>`<button data-cat="${i}" class="${i===S.filter?'selected':''}">${categories[i]}</button>`).join('')}</div>
 <label class="check"><input id="translate" type="checkbox">수집 시 영어 제목 번역</label></div>
 <div class="panel-note">Windows 예약을 등록한 경우 PC가 켜져 있고 로그인한 상태에서 수집합니다. 논문 추천 수와 주제별 편수는 서로 다른 지표입니다. 커뮤니티 발언은 원문을 확인한 후 인용하세요.</div>
 <div class="two" id="stories"></div></div>`;
 function stories(){
  const list=brief.sections.flatMap((section,i)=>section.items.map(item=>({...item,i}))).filter(s=>S.filter<0||s.i===S.filter);
  $('#stories').innerHTML=list.map(s=>`<article class="card story">
  <div class="split"><div class="row">${tags(labels[s.i],s.i)} <span class="meta">${esc(new URL(s.url).hostname.replace('www.',''))}</span></div>
  <a class="link" target="_blank" rel="noopener noreferrer" href="${safeLink(s.url)}">원문 ${icon('open',true)}</a></div>
  <h3><a target="_blank" rel="noopener noreferrer" href="${safeLink(s.url)}">${esc(s.title)}</a></h3>
  ${s.notes.map(n=>`<p class="hint">${esc(n)}</p>`).join('')}<div class="meta">${esc(s.info)}</div>
  ${s.ref?`<a class="link" href="${safeLink(s.ref)}" target="_blank" rel="noopener noreferrer">게시글에 연결된 출처 ${icon('open',true)}</a>`:''}</article>`).join('')||'<p class="blank card">새 항목이 없습니다.</p>';
  for(const sec of brief.sections)if(sec.warnings.length)$('#stories').insertAdjacentHTML('beforeend',`<p class="panel-note warn">${esc(sec.warnings.join(', '))}</p>`);
 }
 stories();
 $$('[data-cat]').forEach(b=>b.onclick=()=>{S.filter=Number(b.dataset.cat);$$('[data-cat]').forEach(el=>el.classList.toggle('selected',el===b));stories()});
 $('#brief-date').onchange=async e=>{S.brief=await api('brief',{date:e.target.value});news()};
 $('#refresh').onclick=e=>busy(e.currentTarget,'수집 중…',async()=>{
  S.brief=await api('refresh',{translate:$('#translate').checked});S.filter=-1;render();notice('브리핑을 갱신했습니다.');
 });
}
const roleLabels={planner:'계획',implementer:'구현',reviewer:'검토'};
const statuses={passed:'통과',limit:'횟수 소진',needs_fix:'수정 필요',repeated:'동일한 수정안',error:'실행 오류'};
const caseOpts={route:'C++ · 다음 홉 선택',spray:'Java · 사본 분배'};
function code(){
 const c=S.cases[S.case];
 $('#content').innerHTML=panelHead('코드 검증','고정된 라우팅 테스트를 이용해 작은 알고리즘을 검증합니다.',`<select class="field-sm" id="case" aria-label="알고리즘">${options(caseOpts,S.case)}</select>`)+`
 <div class="cols"><section class="card stack"><div class="split"><h2>${esc(c.target)}</h2>${button('초기화','reset','refresh','link')}</div>
 <div class="panel-note">${esc(c.goal)}</div>
 <textarea class="editor" id="source" aria-label="검사할 소스 코드" spellcheck="false">${esc(S.draft??c.source)}</textarea>
 <label>추가 지시사항<input id="instruction" maxlength="1500" placeholder="예: 함수 인터페이스를 유지해 줘"></label>
 <div class="actions">${button('현재 코드 검사','test','play','outline')}${button('예제 수정안 비교','sample','code','outline')}</div>
 <p class="meta">원본에 오류가 있는 연습용 예제입니다. 검사는 독립된 샌드박스에서 실행하며 파일을 덮어쓰지 않습니다.</p></section>
 <div class="stack"><section class="card stack"><h2>AI 자동 수정</h2>
 <label>수정 방식<select id="mode"><option value="multi">계획 → 구현 → 검토</option><option value="repair">구현만</option></select></label>
 <label>최대 수정 횟수<select id="attempts">${options({'1':'1회','2':'2회','3':'3회'},'2')}</select></label>
 ${button('수정 루프 실행','repair','spark')}</section><div id="code-result" class="card stack"></div></div></div>`;
 $('#case').onchange=e=>{S.case=e.target.value;S.draft=null;S.codeResult=null;code()};
 $('#reset').onclick=()=>{S.draft=null;S.codeResult=null;code()};
 $('#source').oninput=e=>{S.draft=e.target.value};
 function output(){
  const r=S.codeResult;
  const el=$('#code-result');
  if(!el)return;
  el.innerHTML='<h2>검사 기록</h2>'+(r?`<div class="panel-note ${r.status==='passed'?'':'warn'}">${esc(statuses[r.status]||r.status)} ${esc(r.error)}</div>
   ${r.history.map((h,i)=>`<div class="stack"><div class="split"><b>${i?i+'회차':'원본'}</b>${tags(h.passed?'통과':'실패',h.passed?0:5)}</div><pre>${esc(h.output)}</pre>${h.roles.length?`<div class="meta">${esc(h.roles.map(x=>roleLabels[x]||x).join(' → '))}</div>`:''}${h.feedback?`<p class="hint">${esc(h.feedback)}</p>`:''}</div>`).join('')}
   ${r.diff?`<details open><summary>변경 사항</summary><pre>${esc(r.diff)}</pre></details>${button('수정안을 편집기에 넣기','adopt','check','outline')}`:''}<span class="meta">${esc(r.run_id)}</span>`:'<p class="hint">검사를 시작하면 컴파일 결과와 실패 원인을 표시합니다.</p>');
  if($('#adopt'))$('#adopt').onclick=()=>{S.draft=r.source;$('#source').value=r.source;notice('편집기에 반영했습니다.')};
 }
 output();
 for(const [id,mode] of [['test','verify'],['sample','example'],['repair','ai']]){
  $('#'+id).onclick=e=>busy(e.currentTarget,'검증 중…',async()=>{
   const selected=S.case,project=S.project;
   const r=await api('code',{model:S.auto?'auto':S.model,case:selected,mode:mode==='ai'?$('#mode').value:mode,source:$('#source').value,goal:$('#instruction').value,attempts:+$('#attempts').value});
   if(S.case===selected&&S.project===project){S.codeResult=r;output();S.notes=(await api('memory')).items;}
   notice('코드 검증 · '+(statuses[r.status]||r.status));
  });
 }
}
function loop(){
 const result=S.expResult;
 $('#content').innerHTML=panelHead('하네스 실험','수정 지침을 바꿔서 처음 보는 과제의 통과 여부와 비용을 비교합니다.')+`
 <div class="two"><section class="card stack"><h2>실험 설정</h2>
 <label>개선 지침을 만들 과제<select id="learn">${options(caseOpts,'spray')}</select></label>
 <label>효과를 평가할 과제<input id="holdout" readonly value="${caseOpts.route}"></label>
 <label>조건별 최대 수정 횟수<select id="tries">${options({'1':'1회','2':'2회','3':'3회'},'2')}</select></label>
 <div class="panel-note">같은 모델과 테스트로 기존 지침과 새 지침을 비교합니다. 지침을 자동 적용하거나 모델을 재학습하지 않습니다.</div>
 ${button('비교 실험 시작','compare-harness','play')}</section>
 <section class="card stack"><h2>실험 결과</h2>${result?`
 <div class="panel-note">${result.candidate_for_review?'새 지침 검토 권장':'기존 지침 유지'} · 개선 ${result.gains}건 · 퇴보 ${result.regressions}건</div>
 ${result.pairs.map(p=>`<table><thead><tr><th>조건</th><th>결과</th><th>수정</th><th>소요</th></tr></thead><tbody>${['baseline','revised'].map(k=>`<tr><td>${k==='baseline'?'기존':'변경'}</td><td>${esc(statuses[p[k].status]||p[k].status)}</td><td>${p[k].repairs}회</td><td>${p[k].seconds}초</td></tr>`).join('')}</tbody></table>`).join('')}
 <h3>제안된 지침</h3><p class="note-text">${esc(result.guide)}</p><p class="meta">${esc(result.run_id)}</p>`:
 '<p class="hint">개선용 과제의 실패 기록에서 새 지침을 도출하고, 별도의 평가용 과제에만 적용합니다. 한 번의 비교로 일반화 성능을 판단할 수 없습니다.</p>'}</section></div>`;
 $('#learn').onchange=e=>$('#holdout').value=caseOpts[e.target.value==='route'?'spray':'route'];
 $('#compare-harness').onclick=e=>busy(e.currentTarget,'기존 지침과 개선안 비교 중…',async()=>{
  const p=S.project, r=await api('experiment',{model:S.auto?'auto':S.model,case:$('#learn').value,attempts:+$('#tries').value});
  if(S.project===p){S.expResult=r;S.notes=(await api('memory')).items;render()}
 });
}
function memoryView(){
 $('#content').innerHTML=panelHead('프로젝트 기억',`${S.project} 프로젝트에서 사용할 메모와 작업 기록입니다.`)+`
 <div class="cols"><div class="stack"><input id="find" type="search" placeholder="기억 검색" aria-label="기억 검색"><div class="stack" id="memo-list"></div></div>
 <section class="card stack"><h2>새 기억</h2><p class="hint">코드 자동 수정에서 최근 기억 5건을 참고합니다. 비밀번호와 API 키는 입력하지 마세요.</p>
 <form class="stack" id="memo"><textarea aria-label="메모 내용" id="note" placeholder="예: 라우팅 실험은 노드 30개를 기본으로 사용" maxlength="1500" required></textarea>${button('기억 저장','remember','add')}</form>
 <div class="meta">WSL · 로컬 SQLite 저장소</div></section></div>`;
 function list(){
  const q=$('#find').value.toLowerCase();
  const items=S.notes.filter(n=>n.text.toLowerCase().includes(q));
  $('#memo-list').innerHTML=items.map(n=>`<article class="card">
  <div class="row">${tags(({note:'메모',run:'코드 검증',evaluation:'실험 평가',experiment:'하네스 실험'})[n.kind]||n.kind,0)}<span class="meta">${fmtDate(n.created_at)}</span><span class="spacer"></span><button class="plain" data-remove="${n.id}" aria-label="기억 삭제">${icon('trash',true)}</button></div>
  <p class="note-text">${esc(n.text)}</p></article>`).join('')||'<div class="blank card">저장된 기억이 없습니다.</div>';
  $$('[data-remove]').forEach(b=>b.onclick=()=>{
   modal('기억 삭제',`<div class="stack"><p>이 기록을 삭제하면 복구할 수 없습니다.</p>${button('이 기억 삭제','delete-note','trash','outline danger')}</div>`);
   $('#delete-note').onclick=async()=>{S.notes=(await api('memory',{operation:'delete',id:+b.dataset.remove})).items;$('#dialog').close();list()};
  });
 }
 list();$('#find').oninput=list;
 $('#memo').onsubmit=e=>{e.preventDefault();busy($('#remember'),'저장 중…',async()=>{
  S.notes=(await api('memory',{operation:'add',text:$('#note').value.replace(/\s+/g,' ').trim()})).items;
  $('#note').value='';$('#find').value='';list();
 })};
}


const prompts={
 report:'첨부한 실험의 전달률, 지연, 오버헤드를 기준 및 후보 평균과 단위가 보이는 표로 정리해 줘. 해석과 실제 실행 가능한 후속 실험 한 가지를 합쳐 세 문장 이내로 설명해 줘.',
 brief:'첨부된 브리핑에서 네트워크 연구에 참고할 만한 소식 3개를 골라 한국어로 요약해 줘. 출처가 확인되지 않은 발언은 구분해 줘.',
 idea:'DTN 라우팅의 전달률과 오버헤드를 함께 개선할 연구 아이디어 두 가지와 각각의 검증 방법을 제안해 줘.'
};
function bindPrompts(){
 $$('[data-prompt]').forEach(b=>b.onclick=()=>promptAction(b.dataset.prompt));
}
function promptAction(name){askFromHome(prompts[name],name)}
function askFromHome(text,ctx){
 if(!text.trim())return;
 if(S.ctrl||S.storing)return notice('응답 생성 중입니다.');
 S.ctx.papers=ctx==='papers';S.ctx.report=ctx==='report';S.ctx.brief=ctx==='brief';
 S.pending=text.trim();go('chat');
}
function drawMessages(){
 const box=$('#messages');if(!box)return;
 if(!S.conversation.length){
  box.innerHTML=`<div class="chat-empty"><img src="mark.svg" alt=""><h2>연구를 어디서부터 시작할까요?</h2><p class="hint">실험 결과나 브리핑을 선택하면 해당 자료를 함께 읽고 답변합니다.</p><div class="actions">${['실험 해석','브리핑 요약','연구 아이디어'].map((text,i)=>`<button class="outline" data-prompt="${Object.keys(prompts)[i]}">${text}</button>`).join('')}</div></div>`;bindPrompts();return;
 }
 box.innerHTML=S.conversation.map((m,i)=>`<div class="chat-row ${m.role==='user'?'user':'assistant'}">${m.role==='user'?'':sp('spark')}<div class="bubble">
 ${m.role==='user'?'':`<div class="meta">${m.articles?'뉴스 피드':m.edit?'문서 도구':esc(modelTitle(m.model||S.model))} <button class="plain" data-copy="${i}" aria-label="답변 복사">${icon('copy',true)}</button></div>`}
 <div class="chat-text">${m.role==='assistant'&&m.content?formatAnswer(m.content):esc(m.content||'답변을 준비하고 있습니다…')}</div>
 ${m.articles?.length?`<div class="actions">${m.articles.map((url,index)=>`<a class="link" href="${safeLink(url)}" target="_blank" rel="noopener noreferrer">${index+1}번 원문 ${icon('open',true)}</a>`).join('')}</div>`:''}
 ${m.edit?'<a class="link" href="#docs">문서 도구에서 이름 넣기 →</a>':''}
 ${m.sources?.length?'<div class="meta refs">검색된 문헌 · '+m.sources.map(q=>esc(q.name)+' '+q.page+'쪽').join(' · ')+'</div>':''}</div></div>`).join('');
 $$('[data-copy]').forEach(b=>b.onclick=async()=>{await navigator.clipboard.writeText(S.conversation[+b.dataset.copy].content);notice('답변을 복사했습니다.')});
}
function chat(){
 const toggles={report:`실험 결과 · ${S.report.data.comparisons[0]?.scenario||'선택됨'}`,brief:`브리핑 · ${S.brief.date}`,recall:'프로젝트 기억',papers:'등록 문헌 검색'};
 $('#content').innerHTML=`<div class="chat-shell">
 ${panelHead('AI 연구 대화','',`<div class="actions">${button('대화 기록','chat-list','clock','outline small')}${button('저장','export-thread','save','outline small')}</div>`)}
 <div class="chat-toolbar split wrap"><strong id="thread-title" class="ellipsis"></strong><button class="link" id="chat-model">${esc(S.auto?'자동 선택':modelTitle(S.model))}</button></div>
 <div id="messages" class="chat-messages"></div>
 <div class="bottom">
 <div class="split wrap"><button class="outline small" id="photo-title" hidden></button><span id="stat" class="meta"></span></div>
 <form class="ask-form" id="send-form">
 <input type="file" id="photo-input" accept="image/png,image/webp,image/jpeg" hidden>
 <button type="button" class="plain" id="attach" aria-label="이미지 첨부" title="이미지 한 장 · 최대 6MB · 이번 질문에만 사용">${icon('photo')}</button>
 <textarea rows="1" required maxlength="12000" id="question" aria-label="질문" placeholder="메시지 입력 · Shift + Enter로 줄바꿈"></textarea>
 <button class="send" id="submit" aria-label="${S.ctrl?'중지':'전송'}">${icon(S.ctrl?'stop':'up')}</button>
 </form><div class="actions">${Object.entries(toggles).map(([k,t])=>`<label class="check"><input type="checkbox" data-ctx="${k}" ${S.ctx[k]?'checked':''}>${esc(t)}</label>`).join('')}</div></div></div>`;
 drawMessages();updateThreadInfo();photoPicker();
 $('#chat-list').onclick=threadPicker;
 $('#export-thread').onclick=exportThread;
 $('#chat-model').onclick=modelDialog;
 $$('[data-ctx]').forEach(c=>c.onchange=()=>S.ctx[c.dataset.ctx]=c.checked);
 const form=$('#send-form'),area=$('#question');
 area.oninput=()=>{area.style.height='auto';area.style.height=area.scrollHeight+'px'};
 area.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&!S.ctrl){e.preventDefault();form.requestSubmit()}};
 $('#submit').onclick=e=>{if(S.ctrl){e.preventDefault();S.ctrl.abort()}};
 form.onsubmit=e=>{e.preventDefault();if(!S.ctrl)sendChat(area.value.trim())};
 if(S.pending){
  const text=S.pending;delete S.pending;area.value=text;
  if(S.state==='ready'||/뉴스|소식|news|\.pptx|\.hwp/i.test(text))sendChat(text);else notice('모델이 준비되면 전송 버튼을 눌러 주세요.');
 }
}
async function sendChat(text){
 if(!text||S.ctrl||S.storing)return;
 if(S.conversation.length>=200)return notice('메시지 한도에 도달했습니다. 새 대화를 시작하세요.');
 const txt=$('#question');txt.value='';txt.style.height='auto';
 S.ctrl=new AbortController();
 S.conversation.push({role:'user',content:text});
 const messages=S.conversation.slice(-15).map(m=>({role:m.role,content:m.content.slice(0,12000)}));
 while(messages.length>1&&messages.reduce((n,m)=>n+m.content.length,0)>27000)messages.splice(0,2);
 const answer={role:'assistant',content:''};S.conversation.push(answer);S.stats='';updateThreadInfo();
 drawMessages();$('#submit').innerHTML=icon('stop');$('#submit').ariaLabel='응답 중지';
 const toBottom=()=>{if($('#messages'))window.scrollTo(0,document.body.scrollHeight)};
 toBottom();
 try{
  const photo=S.photo;
  const image=photo?await bytesFor(photo):undefined;
  const response=await request('chat',{messages,image,model:S.auto?'auto':S.model,settings:S.settings,report:S.ctx.report?S.report.id:'',brief:S.ctx.brief?S.brief.date:'',recall:S.ctx.recall,papers:S.ctx.papers},S.ctrl.signal);
  if(!response.ok)throw Error((await response.json()).error);
  const reader=response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer='',done=false;
  while(!done){
   const r=await reader.read(); if(r.done)break;
   const parts=(buffer+r.value).split('\n');buffer=parts.pop();
   for(const line of parts){
    if(!line)continue;
    const obj=JSON.parse(line);if(obj.error)throw Error('모델이 응답을 완료하지 못했습니다.');
    answer.content+=obj.text||'';if(obj.sources)answer.sources=obj.sources;if(obj.done)done=true;
    if(obj.articles)answer.articles=obj.articles;
    if(obj.edit)answer.edit=true;
    if(obj.model)answer.model=obj.model;
    if(obj.tokens)S.stats=obj.tokens+' 토큰'+(obj.speed?' · '+obj.speed+' 토큰/초':'');
   }
   const last=$('#messages .chat-row:last-child .chat-text');
   if(last&&answer.content){
    const scroll=window.innerHeight+window.scrollY>=document.body.scrollHeight-150;
    last.textContent=answer.content;if(scroll)toBottom();
   }
  }
  if(!answer.content.trim()||!done)throw Error('응답이 비어 있거나 중단되었습니다.');
  S.photo=null;
  if($('#photo-title'))$('#photo-title').hidden=true;
 }catch(err){
  if(!answer.content){S.conversation.splice(-2);if($('#question'))$('#question').value=text}
  else answer.content+='\n\n[응답 중지]';
  notice(err.name==='AbortError'?'응답 생성을 중지했습니다.':err.message);
 }finally{
  S.ctrl=null;S.storing=true;
  if($('#submit')){$('#submit').innerHTML=icon('up');$('#submit').ariaLabel='전송';drawMessages()}
  try{
   if(answer.content.trim())await storeConversation();
  }catch(error){notice('대화를 저장하지 못했습니다. 저장 버튼으로 내려받으세요. '+error.message)}
  finally{S.storing=false;updateThreadInfo()}

 }
}
function render(){
 const key=location.hash.slice(1);
 S.page=Object.hasOwn(pages,key)?key:'home';
 document.title=pages[S.page]+' · Signal Lab';
 nav();
 ({home,chat,lab,news,memory:memoryView,code,loop,papers:papersView,docs:office})[S.page]();
}
async function start(){
 const init=await fetch('/api/start');
 if(!init.ok)throw Error('서버에 연결하지 못했습니다.');
 Object.assign(S,await init.json());
 chooseModel(await api('models'));phoneStatus(await api('phone'));
 await Promise.all([loadProject(),api('brief').then(b=>S.brief=b)]);
 bindShell();render();
 setInterval(health,25000);
 setInterval(()=>syncThread().catch(()=>{}),12000);
}
start().catch(err=>{
 $('#content').innerHTML=`<section class="card stack"><h2>자료를 불러오지 못했습니다.</h2><p>${esc(err.message)}</p>${button('다시 연결','reload','refresh')}</section>`;
 $('#reload').onclick=()=>location.reload();
});


function bytesFor(file){
 return new Promise((resolve,reject)=>{
  const reader=new FileReader();
  reader.onload=()=>resolve(reader.result.split(',')[1]);
  reader.onerror=()=>reject(Error('파일을 읽을 수 없습니다.'));
  reader.readAsDataURL(file);
 });
}
async function papersView(){
 $('#content').innerHTML=panelHead('문헌 검색','업로드한 자료를 이 PC에서 검색하고 관련 페이지를 연구 대화에 첨부합니다.')+`
 <div class="cols"><div class="stack"><section class="card stack">
 <h2>프로젝트 문헌 검색</h2>
 <form class="row" id="search-papers"><input id="query" required maxlength="300" placeholder="키워드 또는 질문" aria-label="문헌 검색어"><button class="primary">검색</button></form><p class="hint">검색 결과의 페이지 번호와 발췌문을 원문과 대조하세요.</p></section>
 <div id="matches" class="stack"></div></div>
 <section class="card stack"><h2>문헌 추가</h2>
 <form class="stack" id="paper-form"><input type="file" accept=".pdf,.txt" id="paper-file" aria-label="문헌 파일" required>${button('자료 추가','add-paper','add')}</form>
 <p class="hint">PDF, UTF-8 TXT · 최대 14MB, 300쪽, 100만 자. 텍스트가 없는 스캔본은 지원하지 않습니다.</p>
 <div class="panel-note">추출한 텍스트만 이 PC에 보관합니다. 비밀번호나 민감 정보가 담긴 문서는 제외하세요.</div>
 <hr><h3>저장된 문헌</h3><div id="files" class="stack"></div></section></div>`;
 const scope=S.project;
 function list(rows){
  if(scope!==S.project||!$('#files'))return;
  $('#files').innerHTML=rows.map(r=>`<div class="split"><div class="grow"><div class="note-text">${esc(r.name)}</div><p class="meta">${r.pages}쪽</p></div><button class="plain" data-drop="${r.id}" aria-label="문헌 삭제">${icon('trash')}</button></div>`).join('')||'<p class="hint">이 프로젝트에 문헌을 추가해 보세요.</p>';
  $$('[data-drop]').forEach(b=>b.onclick=()=>{
   modal('문헌 삭제',`<div class="stack"><p>이 프로젝트에서 추출한 문헌 텍스트를 삭제합니다. 원본 파일은 그대로 둡니다.</p>${button('삭제','remove-paper','trash','outline danger')}</div>`);
   $('#remove-paper').onclick=async()=>{const r=await api('papers',{operation:'remove',id:+b.dataset.drop});$('#dialog').close();list(r.items);$('#matches').innerHTML=''};
  });
 }
 $('#paper-form').onsubmit=e=>{e.preventDefault();busy($('#add-paper'),'본문을 추출하고 있습니다…',async()=>{
  const file=$('#paper-file').files[0];
  if(file.size>14*1024*1024)throw Error('14MB 이하의 파일을 선택하세요.');
  const r=await api('papers',{project:scope,operation:'add',file:await bytesFor(file),name:file.name});
  list(r.items);if($('#paper-file'))$('#paper-file').value='';notice('문헌을 추가했습니다.');
 })};
 $('#search-papers').onsubmit=e=>{e.preventDefault();const query=$('#query').value.trim();
  busy(e.target.querySelector('button'),'검색 중…',async()=>{
   const results=await api('papers',{operation:'search',query});if(scope!==S.project||!$('#matches'))return;
   $('#matches').innerHTML=results.items.length?button('이 질문과 문헌으로 AI 대화','paper-chat','spark','outline')+results.items.map(row=>`<article class="card stack"><div class="split"><h3 class="note-text">${esc(row.name)}</h3>${tags(row.page+'쪽',0)}</div><p class="note-text">${esc(row.text)}</p></article>`).join(''):'<p class="blank card">일치하는 자료가 없습니다. 다른 키워드로 검색해 보세요.</p>';
   if($('#paper-chat'))$('#paper-chat').onclick=()=>askFromHome(query,'papers');
  });
 };
 list((await api('papers')).items);
}
function seedsTable(){
 if(!S.report.series.length)return '';
 return `<details class="card"><summary>시드별 측정값 보기</summary><div class="overflow"><table><thead><tr><th>조건</th><th>프로토콜</th><th>시드</th><th>전달률 (%)</th><th>평균 지연 (초)</th><th>오버헤드</th></tr></thead><tbody>${S.report.series.map(row=>`<tr><td>${esc(row.scenario||S.report.data.comparisons[0]?.scenario)}</td><td>${esc(shortName(row.name))}</td><td>${row.seed}</td>${Object.keys(metricNames).map(m=>`<td>${format(row[m],m)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
}


function tabsForLab(active){
 return `<div class="tabbar"><button id="one-tab" class="${active?'':'selected'}">The ONE · DTN</button><button id="ns-tab" class="${active?'selected':''}">ns-3 · 링크 장애</button></div>`;
}
function nsLab(){
 $('#content').innerHTML=panelHead('라우팅 실험','5개 노드에서 링크 장애와 복구에 따른 IPv4 경로 변화를 확인합니다.')+`
 <div class="stack"><div class="split wrap">${tabsForLab(true)}${button('ns-3 실행','run-ns','play')}</div>
 <div class="cols">
 <section class="card stack"><div class="split wrap"><h2>패킷 경로</h2><div id="phase-tabs" class="tabbar"></div></div>
 <div id="topology"></div></section>
 <section class="card stack"><div class="split"><h2>실험 조건</h2>${tags('고정 시나리오',2)}</div>
 <p>10 Mbps 점대점 링크 · 256바이트 UDP 데이터 30개를 노드 0에서 4로 보냅니다.</p>
 <p class="hint">시뮬레이션 2초에 노드 1과 3 사이의 링크를 내리고, 3초에 다시 올립니다. 우회 구간은 링크당 6ms, 나머지는 2ms로 설정했습니다.</p>
 <p class="panel-note">장애와 복구 시점에 전역 라우팅 테이블을 즉시 재계산합니다. 여기서 측정하는 값은 패킷의 종단 간 지연입니다.</p></section>
 </div><section class="card stack" id="ns-result"><h2>구간별 측정값</h2><p class="hint">실행하면 각 구간에서 관측한 경로와 지연을 표시합니다.</p></section></div>`;
 const names=['장애 전','장애 중','복구 후'];
 const draw=idx=>{
  const row=S.nsResult?.phases[idx];
  const pos=[[45,102],[160,35],[160,168],[275,102],[393,102]];
  const edges=[[0,1],[1,3],[0,2],[2,3],[3,4]];
  const outage=idx===1;
  const segs=edges.map(([a,b],i)=>{
   const active=row&&(i===4||((i===2||i===3)===outage));
   return `<line x1="${pos[a][0]}" y1="${pos[a][1]}" x2="${pos[b][0]}" y2="${pos[b][1]}" stroke="${active?'#078577':outage&&i===1?'#cc644e':'#c4d1d9'}" stroke-width="${active?4:2}" stroke-dasharray="${outage&&i===1?'5 5':'none'}"/>`;
  }).join('');
  const dots=pos.map(([x,y],i)=>`<circle cx="${x}" cy="${y}" r="20" fill="${i===0||i===4?'#0a6b61':'#fff'}" stroke="#0a6b61" stroke-width="2"/><text x="${x}" y="${y+5}" text-anchor="middle" fill="${i===0||i===4?'white':'#115b55'}" font-size="14" font-weight="bold">${i}</text>`).join('');
  $('#topology').innerHTML=`<svg viewBox="0 0 438 205" width="100%" role="img" aria-label="5노드 네트워크">${segs}${dots}</svg>`+(row?`<div class="split wrap"><b class="good">${esc(row.route)}</b><strong>${row.mean_delay_ms.toFixed(3)} ms</strong></div>`:'<p class="hint">노드 0에서 노드 4로 연결되는 두 경로입니다.</p>');
  if(!row)return;
  $('#phase-tabs').innerHTML=names.map((s,i)=>`<button class="${i===idx?'selected':''}" data-phase="${i}">${s}</button>`).join('');
  $$('[data-phase]').forEach(el=>el.onclick=()=>draw(+el.dataset.phase));
  $('#ns-result').innerHTML=`<div class="split wrap"><h2>구간별 측정값</h2><span class="tag">ns-3 ${esc(S.nsResult.version)} · ${S.nsResult.received}/${S.nsResult.sent}개 도착</span></div><div class="overflow"><table><thead><tr><th>구간</th><th>경로</th><th>수신 / 송신</th><th>평균 지연 (ms)</th></tr></thead><tbody>${S.nsResult.phases.map((p,i)=>`<tr><td>${names[i]}</td><td>${esc(p.route)}</td><td>${p.received} / ${p.sent}</td><td>${p.mean_delay_ms.toFixed(4)}</td></tr>`).join('')}</tbody></table></div>
  <button class="outline" id="explain-ns">${icon('spark')}AI로 경로 변화 해석</button>`;
  $('#explain-ns').onclick=()=>askFromHome('아래는 ns-3에서 전역 라우팅 테이블을 즉시 갱신한 결과야. 경로 변화와 평균 지연 차이를 설명해 줘. '+JSON.stringify(S.nsResult),'');
 };
 $('#one-tab').onclick=lab;
 $('#run-ns').onclick=e=>busy(e.currentTarget,'실행 중…',async()=>{
  S.nsResult=await api('ns3');if($('#topology'))draw(1);notice('ns-3 실행 완료');
 });
 draw(S.nsResult?1:0);
}


function formatAnswer(input){
 // Escape everything from the model. Only this fixed subset of presentation markup is generated.
 const inline=text=>esc(text).replace(/`([^`\n]+)`/g,'<code>$1</code>').replace(/\*\*([^*\n]+)\*\*/g,'<strong>$1</strong>');
 return input.split('```').map((part,i)=>{
  if(i%2)return `<pre>${esc(part.replace(/^[\w#+.-]*\n/,'').trimEnd())}</pre>`;
  const lines=part.trim().split('\n');
  let html='';
  for(let line=0;line<lines.length;line++){
   const s=lines[line].trim();
   if(!s)continue;
   if(s.startsWith('|')&&/^\|?[\s|:-]+\|?$/.test(lines[line+1]||'')&&lines[line+1]?.includes('---')){
    const row=(str,t)=>'<tr>'+str.trim().replace(/^\||\|$/g,'').split('|').map(v=>`<${t}>${inline(v.trim())}</${t}>`).join('')+'</tr>';
    html+='<div class="overflow"><table><thead>'+row(s,'th')+'</thead><tbody>';line++;
    while(lines[line+1]?.trim().startsWith('|'))html+=row(lines[++line],'td');
    html+='</tbody></table></div>';
   }else if(/^#{1,5}\s/.test(s))html+=`<h3>${inline(s.replace(/^#+\s+/,''))}</h3>`;
   else if(/^[-*]\s+/.test(s))html+=`<p class="bullet">${inline(s.slice(2))}</p>`;
   else if(/^---+$/.test(s))html+='<hr>';
   else html+=`<p>${inline(s)}</p>`;
  }
  return html;
 }).join('');
}
