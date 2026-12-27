
'use strict';

// Load once per project. The last open thread is a browser preference; its contents live on the PC.
async function openSavedConversation(){
 const project=S.project;
 const id=read('thread.'+project,null);
 S.thread=null;S.photo=null;S.stats=null;
 S.conversation=read('chat.'+project,[]);
 if(id){
  try{
   const record=await api('threads',{operation:'load',id});
   if(S.project===project)useThread(record);
  }catch{notice('지난 대화를 불러오지 못했습니다. 대화 기록을 확인하세요.')}
 }
}
function useThread(record){
 S.thread=record;S.conversation=record?.messages||[];S.stats=null;
 save('thread.'+S.project,record?.id||null);
}
async function storeConversation(){
 if(!S.conversation.length)return;
 const project=S.project;
 const changes={operation:'save',messages:S.conversation};
 if(S.thread)Object.assign(changes,{id:S.thread.id,version:S.thread.version});
 const result=await request('threads',changes);
 let record=await result.json();
 if(result.status===409){
  // A different device updated this thread, so preserve the user's draft as an independent branch.
  record=await api('threads',{operation:'save',messages:changes.messages,project});
  notice('다른 기기에서 대화가 변경돼 현재 내용을 별도 대화로 저장했습니다.');
 }else if(!result.ok)throw Error(record.error||'대화를 저장하지 못했습니다.');
 if(project===S.project){
  const stats=S.stats;useThread(record);S.stats=stats;
  localStorage.removeItem('signal.chat.'+project);
 }
}
async function resetThread(){
 if(S.ctrl||S.storing)return notice('진행 중인 응답을 마치거나 중지해 주세요.');
 if(!S.thread&&S.conversation.length)await storeConversation();
 S.photo=null;useThread(null);S.ctx={report:false,brief:false,recall:true,papers:false};
 $('#dialog').close();go('chat');
}
async function syncThread(){
 if(!S.thread||S.ctrl||S.storing||S.page!=='chat'||document.hidden||$('#dialog').open||$('#question')?.value)return;
 const id=S.thread.id;
 const items=(await api('threads')).items;
 if(S.thread?.id!==id||S.ctrl||S.storing)return;
 const item=items.find(x=>x.id===id);
 if(!item||item.version===S.thread.version)return;
 const record=await api('threads',{operation:'load',id});
 if(S.thread?.id===id&&!S.ctrl&&!S.storing&&S.page==='chat'&&!$('#question')?.value){
  useThread(record);drawMessages();updateThreadInfo();notice('다른 기기의 대화를 반영했습니다.');
 }
}
function updateThreadInfo(){
 if(!$('#thread-title'))return;
 $('#thread-title').textContent=S.thread?.title||'새 대화';
 $('#export-thread').disabled=!S.conversation.length||!!S.ctrl;
 $('#stat').textContent=S.stats||'';
}
function exportThread(){
 if(!S.conversation.length)return;
 const content=['# '+(S.thread?.title||'연구 대화'),...S.conversation.map(m=>{
  const refs=[...(m.articles||[]),...(m.sources||[]).map(r=>r.name+' '+r.page+'쪽')];
  return `## ${m.role==='user'?'질문':m.model||'답변'}\n\n${m.content}`+(refs.length?'\n\n'+refs.join('\n\n'):'');
 })].join('\n\n');
 const el=document.createElement('a');
 el.href=URL.createObjectURL(new Blob([content],{type:'text/markdown;charset=utf-8'}));
 el.download='SignalLab-chat-'+(S.thread?.id.slice(0,8)||'draft')+'.md';
 document.body.append(el);el.click();el.remove();setTimeout(()=>URL.revokeObjectURL(el.href),30000);
}
function threadPicker(){
 if(S.ctrl||S.storing)return notice('먼저 응답을 마치거나 중지해 주세요.');
 modal('대화 기록',`<div class="stack"><div class="row"><input id="thread-search" type="search" maxlength="256" placeholder="제목·메시지 검색" aria-label="대화 검색">${button('새 대화','empty-thread','add','outline')}</div>
 <div id="thread-list" class="thread-list"><p class="hint">기록을 불러오고 있습니다.</p></div>
 <div class="meta">현재 프로젝트의 대화입니다. 휴대폰에서 저장한 대화도 이곳에서 이어갈 수 있습니다.</div></div>`);
 $('#empty-thread').onclick=resetThread;
 const search=$('#thread-search'),list=$('#thread-list');
 let timerID,seq=0;
 async function populate(){
  const order=++seq;
  const {items}=await api('threads',{search:search.value.trim()});
  if(order!==seq||!list.isConnected)return;
  items.sort((a,b)=>Number(b.pinned)-Number(a.pinned));
  list.innerHTML=items.map((r,i)=>`<div class="thread-row ${r.id===S.thread?.id?'current':''}">
   <button class="thread-open" data-index="${i}"><b class="ellipsis">${r.pinned?'★ ':''}${esc(r.title)}</b><span class="meta">${fmtDate(r.updated_at)} · 메시지 ${r.count}개</span></button>
   ${['pin','rename','delete'].map((act,j)=>`<button class="plain ${act==='delete'?'danger':''}" title="${[r.pinned?'고정 해제':'고정','이름 변경','삭제'][j]}" aria-label="${[r.pinned?'고정 해제':'고정','이름 변경','삭제'][j]}" data-index="${i}" data-change="${act}">${j?icon(j===1?'pen':'trash',true):r.pinned?'★':'☆'}</button>`).join('')}</div>`).join('')||'<p class="blank">일치하는 대화가 없습니다.</p>';
  list.querySelectorAll('button').forEach(btn=>btn.onclick=async()=>{
   const r=items[Number(btn.dataset.index)],op=btn.dataset.change;
   const key={id:r.id,version:r.version,operation:op||'load'};
   if(op==='pin')key.pinned=!r.pinned;
   if(op==='rename'){
    const title=prompt('대화 제목을 입력하세요.',r.title)?.trim();if(!title)return;key.title=title;
   }
   if(op==='delete'&&!confirm('선택한 대화를 PC와 연결된 기기에서 삭제할까요? 복구할 수 없습니다.'))return;
   try{
    const changed=await api('threads',key);
    if(!op){
     S.photo=null;useThread(changed);$('#dialog').close();go('chat');
    }else{
     if(S.thread?.id===r.id){useThread(op==='delete'?null:changed);if(S.page==='chat')chat()}
     await populate();
    }
   }catch(error){list.innerText=error.message}
  });
 }
 search.oninput=()=>{clearTimeout(timerID);timerID=setTimeout(populate,160)};
 populate();
}
function modelTitle(name){
 return name==='qwen3.5:4b'?'Qwen3.5 · 4B':name;
}
function chooseModel(inv){
 S.models=inv.models;
 S.auto=read('autoModel',true);
 const desired=read('localModel',inv.default);
 S.model=inv.models.some(m=>m.name===desired)?desired:inv.default;
 S.state=inv.state;
 S.settings=read('settings.'+S.model,{think:false,temperature:0.25,num_predict:3072});
}
async function modelDialog(){
 if(S.ctrl)return notice('답변이 끝난 후 설정을 변경할 수 있습니다.');
 const inv=await api('models');
 chooseModel(inv);statusBox();
 if(!S.models.length){
  modal('로컬 모델',`<p class="panel-note warn">${stateText()} · 설치된 로컬 대화 모델을 찾을 수 없습니다. 설치 폴더에서 bash start.sh를 다시 실행하세요.</p>`);
  return;
 }
 modal('로컬 모델 설정',`<form id="choose-model" class="stack">
 <label class="check"><input id="auto-model" type="checkbox" ${S.auto?'checked':''}>작업에 맞춰 설치된 로컬 모델 자동 선택</label>
 <p class="hint">일반 대화는 Qwen 4B, 코드는 Qwen 9B, 연구·분석은 Gemma 12B를 우선합니다. 설치 전에는 사용 가능한 모델로 처리합니다.</p>
 <label>기본 모델 · 자동 선택을 끄면 고정<select id="model-choice">${options(Object.fromEntries(S.models.map(m=>[m.name,modelTitle(m.name)])),S.model)}</select></label>
 <div id="capabilities" class="panel-note"></div>
 <div class="two"><label>온도 · 0~1.5<input id="temperature" type="number" min="0" max="1.5" step=".05" required></label>
 <label>최대 출력 토큰<input id="prediction" type="number" step="1" min="128" max="8192" required></label></div>
 <label class="check"><input id="thinking" type="checkbox">답변 전 추론 사용</label>
 <p class="hint">낮은 온도는 답변의 변동을 줄입니다. 추론을 켜면 응답 시간이 길어질 수 있으며 최종 답변만 표시됩니다. 모델 선택은 대화와 코드 작업에, 세부 설정은 대화에 적용됩니다.</p>
 ${button('적용','apply-model','check')}</form>
 <hr class="model-separator"><div id="download-list" class="stack"></div>
 <div class="split wrap"><h3>로컬 성능 검사</h3><button id="run-bench" class="outline small">선택 모델 검사</button></div>
 <div id="bench-list" class="hint"></div>`);
 const dropdown=$('#model-choice');
 function fields(){
  const info=S.models.find(m=>m.name===dropdown.value);
  const value=read('settings.'+info.name,{think:false,temperature:0.25,num_predict:3072});
  $('#temperature').value=value.temperature;$('#prediction').value=value.num_predict;
  $('#thinking').disabled=!info.thinking;$('#thinking').checked=info.thinking&&value.think;
  const gb=v=>(v/1e9).toFixed(1)+' GB';
  $('#capabilities').innerHTML=`${info.loaded?'실행 중 · GPU 메모리 '+gb(info.vram_bytes):'대기 중'} · 파일 ${gb(info.size_bytes)}<br>
   문맥 ${info.context.toLocaleString()} 토큰 · ${['텍스트',info.vision?'이미지':'',info.tools?'도구 호출':'',info.thinking?'추론':''].filter(Boolean).join(' · ')}`;
 }
 dropdown.onchange=fields;fields();
 const root=$('#download-list');
 async function refreshStats(){
  const stats=await api('downloads');
  if(!root.isConnected)return;
  const labels={ready:'설치됨',pulling:'다운로드 중',failed:'실패',waiting:'대기',space:'용량 부족',missing:'미설치',paused:'중단됨'};
  root.innerHTML='<h3>모델 다운로드 · 남은 디스크 '+(stats.free/1e9).toFixed(1)+' GB</h3>'+stats.models.map(m=>
   `<div><div class="split"><b>${esc(m.name)}</b><span class="meta">${esc(labels[m.state]||m.state)} · ${(m.done/1e9).toFixed(2)} / ${(m.bytes/1e9).toFixed(1)} GB</span></div><progress style="width:100%;height:7px;accent-color:#08796e" max="${m.bytes}" value="${m.done}"></progress></div>`).join('');
  const judge=v=>v==null?'미지원':v?'통과':'실패';
  $('#bench-list').innerHTML=stats.bench.map(m=>`<div class="panel-note"><b>${esc(m.model)}</b> · ${esc(m.tokens_per_second||'—')} 토큰/초 · GPU ${esc(m.gpu_pct??'—')}%<br>한국어 ${judge(m.korean)} · 도구 ${judge(m.tools)} · 코딩 ${judge(m.coding)}</div>`).join('')||'아직 측정 결과가 없습니다.';
 }
 refreshStats();
 const poll=setInterval(()=>{if(!root.isConnected||!$('#dialog').open)clearInterval(poll);else refreshStats()},5000);
 $('#run-bench').onclick=e=>busy(e.currentTarget,'검사 중…',async()=>{
  try{await api('benchmark',{model:dropdown.value});await refreshStats()}
  catch(err){if(root.isConnected)$('#bench-list').textContent=err.message}
 });

 $('#choose-model').onsubmit=e=>{
  e.preventDefault();const model=dropdown.value;
  save('autoModel',$('#auto-model').checked);save('localModel',model);
  save('settings.'+model,{temperature:+$('#temperature').value,num_predict:+$('#prediction').value,think:$('#thinking').checked});
  chooseModel(inv);$('#dialog').close();statusBox();
  if($('#chat-model'))$('#chat-model').textContent=S.auto?'자동 선택':modelTitle(S.model);
  notice('다음 요청부터 선택한 로컬 모델을 사용합니다.');
 };
}
function photoPicker(){
 const input=$('#photo-input'),label=$('#photo-title');
 if(!input)return;
 function display(){
  label.hidden=!S.photo;
  if(S.photo)label.textContent=S.photo.name+' · 이번 질문만 · 취소 ×';
 }
 $('#attach').onclick=()=>input.click();
 label.onclick=()=>{S.photo=null;display()};
 input.onchange=()=>{
  const file=input.files[0];input.value='';if(!file)return;
  if(file.size>6*1024*1024||!['image/jpeg','image/png','image/webp'].includes(file.type))return notice('JPEG, PNG, WebP 이미지 한 장을 6MB 이내로 선택하세요.');
  S.photo=file;display();
 };
 display();
}


function phoneStatus(status){
 S.shared=status.state!=='off';
 const b=$('#phone-link');if(!b)return;
 b.innerHTML=icon('phone')+`<span>${S.shared?'연동 관리':'휴대폰 연결'}</span>`;
 b.classList.toggle('sharing',S.shared);
}
async function pairDialog(){
 modal('휴대폰 연결','<div id="share-body" class="stack"><p class="hint">연결 상태 확인 중…</p></div>');
 const content=$('#share-body');
 let last='',pending=false;
 const alive=()=>content.isConnected&&$('#dialog').open;
 const send=(operation,attrs={})=>api('phone',{operation,...attrs});
 const stop=async()=>{await send('stop');phoneStatus({state:'off'});$('#dialog').close();notice('휴대폰 연결을 종료했습니다.')};
 function problem(error){
  if(alive()){
   content.innerHTML=`<p class="panel-note warn">${esc(error.message)}</p>${button('상태 다시 확인','again','refresh')}`;
   $('#again').onclick=pairDialog;
  }
 }
 async function show(status){
  phoneStatus(status);
  if(!alive())return;
  if(status.state==='off'){
   content.innerHTML='<p class="hint">사용할 수 있는 사설 네트워크를 찾고 있습니다…</p>';
   const {addresses}=await send('addresses');if(!alive())return;
   const choices=Object.fromEntries(addresses.map(h=>[h,`${h.startsWith('100.')?'Tailscale':'사설 네트워크'} · ${h}`]));
   choices['127.0.0.1']='Android USB · ADB 필요';
   content.innerHTML=`<label>연결 방식<select id="phone-host">${options(choices,addresses[0]||'127.0.0.1')}</select></label>
    <div id="method-info" class="hint"></div>
    <p class="panel-note"><b>${esc(S.project)}</b> 프로젝트만 공유합니다. 연결한 휴대폰은 이 프로젝트의 대화·문헌·기억·실험 결과와 브리핑을 참고하고 대화를 이어갈 수 있습니다. 코드 실행과 파일 변경은 차단됩니다.</p>
    <p class="hint">인증서 지문과 확인 번호가 일치할 때만 승인하세요. 연결 요청은 3분, 승인된 세션은 최대 8시간입니다.</p>
    ${button('연결 코드 만들기','begin-link','phone')}`;
   function describe(){
    $('#method-info').innerHTML=$('#phone-host').value==='127.0.0.1'?
      `${addresses.length?'':'현재 사용할 수 있는 사설 주소가 없습니다. 같은 공유기나 Tailscale에 연결한 뒤 이 창을 다시 열어 보세요.<br><br>'}USB는 신뢰하는 PC에서 Android 디버깅을 허용한 뒤 Windows 터미널에서 아래 명령을 실행하세요.<pre>adb reverse tcp:8766 tcp:8766</pre>`:
      '휴대폰을 같은 사설망 또는 같은 Tailscale 네트워크에 연결하세요. 공인 IP는 지원하지 않습니다. 방화벽과 공유기 설정은 자동으로 바뀌지 않습니다.';
   }
   $('#phone-host').onchange=describe;describe();
   $('#begin-link').onclick=e=>busy(e.currentTarget,'연결 준비 중…',async()=>{
    try{const state=await send('start',{host:$('#phone-host').value});await show(state)}
    catch(err){problem(err)}
   });
   return;
  }
  if(status.state!==last){
   last=status.state;
   const usb=status.url.startsWith('https://127.0.0.1:');
   const headline={pairing:'휴대폰에서 연결을 요청하세요',pending:'두 화면의 번호를 비교하세요',approved:'휴대폰 응답을 기다리고 있습니다',connected:'휴대폰이 연결됐습니다',locked:'연결 요청이 잠겼습니다'}[last];
   let task='';
   if(last==='pairing'){
    task=`<div class="pair-code"><img alt="휴대폰 연결 QR 코드" src="${status.qr}">
     <div><p class="hint">${usb?'USB 연결 설정 후 QR을 읽거나 아래 주소를 여세요.':'카메라로 QR을 읽거나 주소와 연결 번호를 직접 입력하세요.'}</p>
     <code>${esc(status.url)}</code><b>${esc(status.pin)}</b></div></div>
     <p class="hint">자체 서명 인증서입니다. 브라우저에 경고가 표시되면 아래 SHA-256 지문을 대조하세요. 확인할 수 없거나 다르면 연결을 중단하세요.</p>
     <code class="fingerprint">${esc(status.fingerprint)}</code>`;
   }else if(last==='pending'){
    task=`<p class="match-code">${esc(status.confirm)}</p><p>내 휴대폰과 같은 6자리 숫자가 보일 때만 승인하세요. 본인이 요청하지 않았다면 연결을 종료하세요.</p>${button('번호 일치 · 이 휴대폰 승인','approve-link','check')}`;
   }else if(last==='connected'){
    task='<p class="panel-note">연결을 종료하면 이 세션의 접근 권한이 사라집니다. 다시 연결하려면 새 번호가 필요합니다.</p>';
   }else if(last==='locked'){task='<p class="hint">연결을 종료한 뒤 새 코드로 시도하세요.</p>'}
   content.innerHTML=`<div class="split wrap"><h3>${headline}</h3><span class="tag" id="until"></span></div>
    <div class="hint">공유 프로젝트 · ${esc(status.project)}</div>${task}
    ${button('연결 종료','stop-phone','close','outline danger')}<span class="meta">창을 닫아도 제한 시간까지 연결은 유지됩니다.</span>`;
   $('#stop-phone').onclick=()=>{pending=true;stop().catch(problem)};
   if($('#approve-link'))$('#approve-link').onclick=e=>busy(e.currentTarget,'승인 중…',async()=>{
    try{await send('approve',{confirm:status.confirm})}catch(err){problem(err)}
   });
  }
  if($('#until'))$('#until').textContent=Math.floor(status.remaining/60)+'분 '+status.remaining%60+'초 남음';
  if(!pending)setTimeout(poll,1800);
 }
 async function poll(){
  if(!alive()||pending)return;
  try{await show(await send('status'))}catch(err){problem(err)}
 }
 await poll();
}
