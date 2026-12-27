'use strict';

// Consume the one-time fragment before requesting anything beyond local assets.
let initialCode = new URLSearchParams(location.hash.slice(1)).get('p');
if (location.hash) history.replaceState(null, '', location.pathname);
const $ = id => document.getElementById(id);
const tabs = [...document.querySelectorAll('nav button')];
let session = null, thread = null, pairing = 0, sending = null, active = 'chat', revision = 0;

function el(tag, text = '', cls = '') {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function link(parent, label, url, cls = '') {
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== 'https:') return;
    const a = el('a', label, cls);
    a.href = parsed.href;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    parent.append(a);
  } catch { /* Ignore invalid links. */ }
}

function notice(text = '') {
  $('notice').textContent = text;
  $('notice').hidden = !text;
}

function reset(text = '') {
  session = thread = null;
  pairing++;
  revision++;
  sending?.abort();
  $('app').hidden = $('waiting').hidden = $('logout').hidden = true;
  $('pair').hidden = $('pin-form').hidden = false;
  $('pair-title').textContent = '연구 PC와 연결';
  $('confirm').textContent = $('project').textContent = $('date').textContent = '';
  $('pin-form').reset();
  $('composer').reset();
  for (const id of ['threads', 'report', 'reports', 'messages', 'data', 'stories']) $(id).replaceChildren();
  notice(text);
}

async function api(path, data, signal) {
  const options = {cache:'no-store', credentials:'same-origin', redirect:'error', signal};
  if (data !== undefined) {
    options.method = 'POST';
    options.headers = {'Content-Type':'application/json'};
    if (session) options.headers['X-Signal-Key'] = session.key;
    options.body = JSON.stringify(data);
  }
  const response = await fetch('/api/' + path, options);
  if (response.ok && path === 'chat') return response;
  const json = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(typeof json.error === 'string' ? json.error : '요청을 처리하지 못했습니다.');
    error.status = response.status;
    throw error;
  }
  return json;
}

function problem(error) {
  if (error.status === 401 || error.status === 403) reset('연결이 만료되었거나 해제되었습니다. 새 연결 번호로 다시 연결하세요.');
  else if (error.status === 409) notice('대화가 변경됐거나 PC에서 다른 작업을 진행 중입니다. 새로고침 후 다시 시도하세요.');
  else notice(error instanceof TypeError ? 'PC와 통신할 수 없습니다. 네트워크와 PC의 연결 상태를 확인하세요.' : error.message);
}

async function pair(code) {
  const current = ++pairing;
  notice();
  $('pin-form').hidden = true;
  $('pair-title').textContent = 'PC에 연결 요청 중…';
  try {
    const result = await api('pair', {code});
    if (pairing !== current) return;
    $('confirm').textContent = result.confirm;
    $('pair-title').textContent = '확인 번호를 비교하세요';
    $('waiting').hidden = false;
    const deadline = Date.now() + 180000;
    while (Date.now() < deadline) {
      await new Promise(resolve => setTimeout(resolve, 2000));
      if (pairing !== current) return;
      const state = await api('claim', {ticket: result.ticket});
      if (pairing !== current) return;
      if (state.ok) return connect(await api('me'));
      if (!state.pending) break;
    }
    reset('승인 시간이 지났습니다. 새 연결 번호를 받으세요.');
  } catch (error) {
    if (pairing === current) reset(error.status ? error.message : 'PC에 연결하지 못했습니다. 다시 시도하세요.');
  }
}

function connect(me) {
  session = me;
  $('pair').hidden = true;
  $('app').hidden = $('logout').hidden = false;
  $('project').textContent = me.project;
  options('threads', [], '', '새 대화');
  drawChat();
  show('chat');
}

function options(id, rows, chosen, empty) {
  const field = $(id);
  field.replaceChildren();
  if (empty) field.add(new Option(empty, ''));
  for (const item of rows) field.add(new Option((item.pinned ? '★ ' : '') + item.title, item.id));
  if (rows.some(row => row.id === chosen)) field.value = chosen;
}

function message(item) {
  const user = item.role === 'user';
  const box = el('article', '', user ? 'message user' : 'message');
  const sender = item.articles ? '뉴스 피드' : item.model || session.model;
  box.append(el('span', user ? '나' : sender, 'badge'));
  const p = el('p', item.content);
  box.append(p);
  item.articles?.forEach((url, i) => link(box, (i + 1) + '번 원문 ↗', url));
  for (const source of item.sources || []) box.append(el('div', source.name + ' · ' + source.page + '쪽', 'muted'));
  $('messages').append(box);
  return p;
}

function drawChat() {
  const list = $('messages');
  list.replaceChildren();
  if (!thread) {
    const card = el('div', '', 'empty');
    card.append(el('span', session.model, 'badge'), el('h1', '어떤 연구를 이어갈까요?'),
      el('p', '위에서 PC 대화를 선택하거나 아래 질문으로 시작하세요. 대화는 PC에 저장됩니다.', 'muted'));
    const choices = el('div', '', 'suggestions');
    for (const prompt of ['최신 AI 뉴스 좀', '통신 뉴스 알려줘', 'DTN 라우팅의 원리를 설명해 줘']) {
      const chip = el('button', prompt);
      chip.onclick = () => { $('question').value = prompt; $('question').focus(); };
      choices.append(chip);
    }
    card.append(choices);
    list.append(card);
  } else {
    thread.messages.forEach(message);
  }
  list.scrollTop = list.scrollHeight;
}

async function syncChat(id = thread?.id || '') {
  const current = ++revision;
  const [threads, history] = await Promise.all([api('threads', {}), api('history', {})]);
  const selected = id && threads.items.some(row => row.id === id) ? await api('thread', {id}) : null;
  if (revision !== current) return;
  thread = selected;
  options('threads', threads.items, thread?.id, '새 대화');
  options('report', history.items, $('report').value, '실험 결과 첨부 안 함');
  drawChat();
}

function lock(value) {
  $('send').hidden = value;
  $('stop').hidden = !value;
  $('question').readOnly = value;
  for (const id of ['threads', 'new', 'sync', 'papers', 'recall', 'report']) $(id).disabled = value;
  tabs.forEach(tab => { tab.disabled = value; });
}

async function send(text) {
  if (!text || sending || !session) return;
  if ($('threads').value !== (thread?.id || '')) return notice('선택한 대화를 불러온 뒤 전송하세요.');
  revision++;
  notice();
  const controller = new AbortController();
  sending = controller;
  lock(true);
  $('references').open = false;
  const list = $('messages');
  if (!thread) list.replaceChildren();
  message({role:'user', content:text});
  const bubble = message({role:'assistant', content:'응답 준비 중…'});
  $('question').value = '';
  list.scrollTop = list.scrollHeight;
  const args = {text, papers:$('papers').checked, recall:$('recall').checked, report:$('report').value};
  if (thread) Object.assign(args, {id:thread.id, version:thread.version});
  const result = {role:'assistant', content:''};
  let saved = false;
  try {
    const response = await api('chat', args, controller.signal);
    const reader = response.body.getReader(), decoder = new TextDecoder();
    let buffer = '', completed = false;
    while (!completed) {
      const chunk = await reader.read();
      buffer += decoder.decode(chunk.value, {stream:!chunk.done});
      const lines = buffer.split('\n');
      buffer = chunk.done ? '' : lines.pop();
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (event.error) throw new Error('응답이 중단되었습니다. 대화를 새로고침하세요.');
        result.content += event.text || '';
        if (event.articles) result.articles = event.articles;
        if (event.sources) result.sources = event.sources;
        if (event.thread) saved = event.thread;
        if (event.done) completed = true;
      }
      const follow = list.scrollHeight - list.scrollTop - list.clientHeight < 100;
      bubble.textContent = result.content || '응답 준비 중…';
      if (follow) list.scrollTop = list.scrollHeight;
      if (chunk.done) break;
    }
    if (!completed || !session) throw new Error('응답을 끝까지 받지 못했습니다.');
    bubble.parentElement.remove();
    message(result);
    list.scrollTop = list.scrollHeight;
    if (!saved?.id) return notice('저장 상태를 확인하려면 대화를 새로고침하세요.');
    thread = saved;
    const choice = new Option(saved.title, saved.id, true, true);
    for (const option of [...$('threads').options]) if (option.value === saved.id) option.remove();
    $('threads').add(choice, 1);
    $('threads').value = saved.id;
  } catch (error) {
    if (!session) return;
    if (!saved) $('question').value = text;
    bubble.textContent = result.content + '\n[응답 중단]';
    if (controller.signal.aborted) notice('응답을 중지했습니다. 저장 상태는 새로고침으로 확인하세요.');
    else problem(error);
  } finally {
    sending = null;
    lock(false);
  }
}

function drawResult(report) {
  const box = $('data');
  box.replaceChildren(el('p', report.title, 'badge'));
  const stats = [['delivery_prob', '전달률 (%)', 100], ['latency_avg', '지연 (초)', 1], ['overhead_ratio', '오버헤드', 1]];
  for (const pair of report.data.comparisons) {
    const card = el('article', '', 'card');
    card.append(el('h2', pair.scenario), el('p', '기준 ' + report.data.baseline + ' → 후보 ' + pair.candidate),
      el('p', '공통 시드 ' + pair.seeds.length + '개 · 변화량은 후보에서 기준을 뺀 값입니다.', 'muted'));
    const table = el('table'), headings = table.createTHead().insertRow();
    for (const label of ['지표', '기준', '후보', '변화량']) headings.append(el('th', label));
    const body = table.createTBody();
    for (const [key, title, scale] of stats) {
      const stat = pair.metrics[key], row = body.insertRow();
      row.append(el('th', title));
      for (const field of ['baseline_mean', 'candidate_mean', 'delta']) {
        const value = stat[field];
        row.append(el('td', value == null ? '—' : (value * scale).toFixed(2) + (scale === 100 && field === 'delta' ? '%p' : '')));
      }
    }
    card.append(table);
    box.append(card);
  }
  for (const warning of report.data.warnings) box.append(el('p', warning, 'muted'));
}

async function results(id) {
  const current = ++revision;
  const history = await api('history', {});
  if (revision !== current) return;
  options('reports', history.items, id);
  const report = await api('result', {id:$('reports').value || 'one'});
  if (revision === current) drawResult(report);
}

async function briefing() {
  const current = ++revision;
  const data = await api('brief', {});
  if (current !== revision) return;
  $('date').textContent = data.date;
  const box = $('stories');
  box.replaceChildren();
  if (!data.sections.length) box.append(el('p', 'PC에서 브리핑을 먼저 수집하세요.', 'card'));
  for (const section of data.sections) {
    box.append(el('h2', section.title));
    for (const item of section.items) {
      const card = el('article', '', 'card');
      link(card, item.title, item.url, 'story');
      card.append(el('p', item.info, 'muted'));
      for (const note of item.notes) card.append(el('p', note));
      if (item.ref) link(card, '연결된 출처 확인 ↗', item.ref);
      box.append(card);
    }
    for (const warning of section.warnings) box.append(el('p', warning, 'muted'));
  }
}

function show(tab) {
  active = tab;
  notice();
  tabs.forEach(b => {
    const selected = b.dataset.tab === tab;
    $(b.dataset.tab).hidden = !selected;
    if (selected) b.setAttribute('aria-current', 'page');
    else b.removeAttribute('aria-current');
  });
  const promise = tab === 'chat' ? syncChat() : tab === 'results' ? results($('reports').value) : briefing();
  promise.catch(problem);
}

$('pin-form').onsubmit = e => { e.preventDefault(); pair($('pin').value); };
$('cancel').onclick = () => reset();
$('logout').onclick = async () => {
  sending?.abort();
  try { await api('logout', {}); reset('PC 연결을 해제했습니다.'); }
  catch (error) { problem(error); }
};
tabs.forEach(b => { b.onclick = () => show(b.dataset.tab); });
$('new').onclick = () => { $('question').value = ''; showNew(); };
function showNew() {
  revision++;
  thread = null;
  $('threads').value = '';
  drawChat();
  notice();
  $('question').focus();
}
$('sync').onclick = () => show(active);
$('threads').onchange = () => syncChat($('threads').value).catch(problem);
$('reports').onchange = () => results($('reports').value).catch(problem);
$('refresh-results').onclick = $('refresh-brief').onclick = () => show(active);
$('composer').onsubmit = e => { e.preventDefault(); send($('question').value.trim()); };
$('stop').onclick = () => sending?.abort();

async function start() {
  try { connect(await api('me')); }
  catch (error) {
    if (error.status === 401 && initialCode) pair(initialCode);
    else reset(error.status === 401 ? '' : '연결 상태를 확인하지 못했습니다. PC 연결을 점검하세요.');
  } finally {
    initialCode = null;
  }
}
start();
let checking = false;
async function validateSession() {
  if (!session || document.hidden || checking) return;
  const current = session, controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 7500);
  checking = true;
  try {
    const me = await api('me', undefined, controller.signal);
    if (current !== session) return;
    if (me.key !== current.key || me.project !== current.project) reset('연결 정보가 변경되었습니다. 다시 연결하세요.');
    else session.model = me.model;
  } catch {
    if (current === session) reset('PC 연결이 종료되었거나 만료되었습니다. 다시 연결하세요.');
  } finally {
    clearTimeout(timer);
    checking = false;
  }
}
document.addEventListener('visibilitychange', validateSession);
window.addEventListener('pageshow', e => { if (e.persisted) validateSession(); });
setInterval(validateSession, 12000);
