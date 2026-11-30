const $ = id => document.getElementById(id);
const HISTORY_PREFIX = 'orbitill.fieldpilot.v2.';
let activeController = null;
let activePlot = null;
let farmContext = () => ({});

const questions = {
  en: ['What conditions should I monitor this week?', 'What can you tell me about the soil?', 'Which crops have compatible climate indicators?', 'What evidence is still missing?'],
  bn: ['আগামী সাত দিনে কোন পরিস্থিতিগুলো নজরে রাখব?', 'এই জমির মাটি সম্পর্কে কী জানা যায়?', 'কোন ফসলগুলো জলবায়ুর সাথে সামঞ্জস্যপূর্ণ হতে পারে?', 'কোন প্রমাণ এখনও অনুপস্থিত?']
};

function installInterface() {
  if ($('fieldpilot-panel')) return;
  const article = document.createElement('article');
  article.id = 'fieldpilot-panel'; article.className = 'fieldpilot-shell'; article.setAttribute('aria-labelledby', 'fieldpilot-title');
  article.innerHTML = `<div class="fieldpilot-heading"><div><p class="kicker">FIELDPILOT / EVIDENCE-GROUNDED ASSISTANT</p><h2 id="fieldpilot-title">Ask about this plot</h2><p id="fieldpilot-context" class="small"></p></div><div class="tools"><label class="fieldpilot-language">Language<select id="fieldpilot-language"><option value="en">English</option><option value="bn">বাংলা</option></select></label><button id="fieldpilot-new" class="secondary" type="button">New conversation</button></div></div><div id="fieldpilot-status" class="fieldpilot-status" role="status"></div><div id="fieldpilot-suggestions" class="fieldpilot-suggestions" aria-label="Suggested questions"></div><div id="fieldpilot-messages" class="fieldpilot-messages" aria-live="polite"></div><form id="fieldpilot-form" class="fieldpilot-form"><label for="fieldpilot-input">Your question</label><textarea id="fieldpilot-input" maxlength="2400" rows="3" placeholder="What should I monitor on this plot this week?" required></textarea><div class="fieldpilot-actions"><p class="small">FieldPilot uses allowlisted ORBITILL tools. It does not issue official warnings, chemical prescriptions or guaranteed outcomes.</p><button id="fieldpilot-stop" class="secondary" type="button" hidden>Stop</button><button id="fieldpilot-send" type="submit">Ask FieldPilot</button></div></form>`;
  const mount = $('fieldpilot-mount');
  if (mount) mount.replaceWith(article); else document.querySelector('#command-center-overview')?.after(article);
  $('fieldpilot-form').onsubmit = submitQuestion; $('fieldpilot-stop').onclick = () => activeController?.abort(); $('fieldpilot-new').onclick = clearConversation;
  $('fieldpilot-language').onchange = () => { renderSuggestions(questions[$('fieldpilot-language').value]); renderHistory(); };
}

const historyKey = () => `${HISTORY_PREFIX}${activePlot.id}`;
function loadHistory() { try { return JSON.parse(localStorage.getItem(historyKey())) || []; } catch { return []; } }
function saveHistory(messages) { localStorage.setItem(historyKey(), JSON.stringify(messages.slice(-12))); }
function plotPayload() { return {id: activePlot.id, name: activePlot.name, centroid: activePlot.centroid, areaHectares: activePlot.areaHectares, countryCode: activePlot.countryCode, regionId: activePlot.regionId, farmInputs: farmContext()}; }

function cleanAssistantText(content) {
  return String(content || '')
    .replace(/\\([*_#|`\[\]])/g, '$1')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/^#{1,6}\s*/gm, '')
    .replace(/^\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?$/gm, '')
    .replace(/^\|(.+)\|$/gm, (_, row) => row.split('|').map(value => value.trim()).filter(Boolean).join(' — '))
    .replace(/\n{3,}/g, '\n\n').trim();
}

function assistantAnswerNode(content) {
  const host = document.createElement('div'); host.className = 'fieldpilot-answer';
  const sectionLabels = new Set(['Main point', 'What to do now', 'What this is based on', 'What still needs checking']);
  let list = null;
  cleanAssistantText(content).split('\n').forEach(rawLine => {
    const line = rawLine.trim();
    if (!line) { list = null; return; }
    if (sectionLabels.has(line)) { const heading = document.createElement('h3'); heading.textContent = line; host.append(heading); list = null; return; }
    if (/^[-•]\s+/.test(line)) { if (!list) { list = document.createElement('ul'); host.append(list); } const item = document.createElement('li'); item.textContent = line.replace(/^[-•]\s+/, ''); list.append(item); return; }
    const paragraph = document.createElement('p'); paragraph.textContent = line; host.append(paragraph); list = null;
  });
  return host;
}

function messageNode(role, content, meta = {}) {
  const item = document.createElement('section'); item.className = `fieldpilot-message ${role}`;
  const label = document.createElement('strong'); label.textContent = role === 'user' ? 'You' : 'FieldPilot';
  item.append(label);
  if (role === 'assistant') item.append(assistantAnswerNode(content));
  else { const body = document.createElement('p'); body.textContent = content; item.append(body); }
  if (meta.executedTools?.length) {
    const details = document.createElement('details'), summary = document.createElement('summary'), list = document.createElement('ul'); summary.textContent = `Scientific tool activity (${meta.executedTools.length})`;
    meta.executedTools.forEach(tool => { const li = document.createElement('li'); li.textContent = `${tool.tool}: ${tool.status} · ${tool.durationMs} ms`; list.append(li); }); details.append(summary, list); item.append(details);
  }
  if (meta.evidenceReferences?.length) {
    const details = document.createElement('details'), summary = document.createElement('summary'), list = document.createElement('div'); summary.textContent = `Evidence references (${meta.evidenceReferences.length})`; list.className = 'fieldpilot-evidence';
    meta.evidenceReferences.forEach(record => { const card = document.createElement('div'), title = document.createElement('strong'), note = document.createElement('p'); title.textContent = [record.provider, record.kind].filter(Boolean).join(' · '); note.textContent = record.limitation || record.spatialSupport || 'Inspect the provider record for scope and limitations.'; card.append(title, note); if (/^https:\/\//.test(record.url || '')) { const link = document.createElement('a'); link.href = record.url; link.target = '_blank'; link.rel = 'noopener noreferrer'; link.textContent = 'Open provider evidence'; card.append(link); } list.append(card); }); details.append(summary, list); item.append(details);
  }
  if (meta.limitations?.length) { const details = document.createElement('details'), summary = document.createElement('summary'), list = document.createElement('ul'); summary.textContent = 'Important limitations'; meta.limitations.forEach(value => { const li = document.createElement('li'); li.textContent = value; list.append(li); }); details.append(summary, list); item.append(details); }
  return item;
}

function renderHistory() {
  const host = $('fieldpilot-messages'); host.replaceChildren(); const history = loadHistory();
  if (!history.length) { host.append(messageNode('assistant', $('fieldpilot-language').value === 'bn' ? 'এই নির্বাচিত জমি সম্পর্কে আবহাওয়া, জলবায়ু, মাটি, পানি ও ফসলের প্রমাণ জিজ্ঞাসা করুন। আমি অনুপস্থিত তথ্য স্পষ্টভাবে বলব।' : 'Ask about weather, climate, soil, water or crop evidence for this selected plot. I will state when evidence is missing.')); return; }
  history.forEach(item => host.append(messageNode(item.role, item.content, item.meta))); host.lastElementChild?.scrollIntoView({block: 'nearest'});
}
function renderSuggestions(values) { const host = $('fieldpilot-suggestions'); host.replaceChildren(); values.slice(0, 5).forEach(question => { const button = document.createElement('button'); button.type = 'button'; button.className = 'secondary'; button.textContent = question; button.onclick = () => { $('fieldpilot-input').value = question; $('fieldpilot-input').focus(); }; host.append(button); }); }
function setBusy(busy) { $('fieldpilot-send').disabled = busy; $('fieldpilot-input').disabled = busy; $('fieldpilot-stop').hidden = !busy; }

async function submitQuestion(event) {
  event.preventDefault(); const input = $('fieldpilot-input'), question = input.value.trim(); if (!question) return;
  const history = loadHistory(); history.push({role: 'user', content: question}); saveHistory(history); input.value = ''; renderHistory(); setBusy(true); $('fieldpilot-status').textContent = 'FieldPilot is selecting scientific tools for this plot…'; activeController = new AbortController();
  try {
    const response = await fetch('/api/fieldpilot/chat', {method: 'POST', headers: {'Content-Type': 'application/json'}, signal: activeController.signal, body: JSON.stringify({plotContext: plotPayload(), messages: history.map(({role, content}) => ({role, content})), language: $('fieldpilot-language').value})});
    const data = await response.json(); if (!response.ok) throw new Error(data.message || 'FieldPilot is unavailable.');
    history.push({role: 'assistant', content: data.assistant.content, meta: {executedTools: data.executedTools, evidenceReferences: data.evidenceReferences, limitations: data.limitations}}); saveHistory(history); renderHistory(); renderSuggestions(data.suggestedQuestions); $('fieldpilot-status').textContent = `Completed with ${data.executedTools.length} scientific tool call${data.executedTools.length === 1 ? '' : 's'} · ${data.model}`;
  } catch (error) { $('fieldpilot-status').textContent = error.name === 'AbortError' ? 'Request stopped. No partial answer was saved.' : error.message; }
  finally { activeController = null; setBusy(false); }
}
function clearConversation() { activeController?.abort(); localStorage.removeItem(historyKey()); renderHistory(); renderSuggestions(questions[$('fieldpilot-language').value]); $('fieldpilot-status').textContent = 'New conversation started for this plot.'; }

export async function mountFieldPilot(plot, getFarmContext) {
  installInterface(); activePlot = plot; farmContext = getFarmContext; $('fieldpilot-context').textContent = `${plot.name} · ${Number(plot.areaHectares).toLocaleString(undefined, {maximumFractionDigits: 2})} ha · isolated to this saved plot`; renderHistory(); renderSuggestions(questions[$('fieldpilot-language').value]);
  try { const response = await fetch('/api/fieldpilot/status'), data = await response.json(); $('fieldpilot-status').textContent = data.status === 'available' ? `Ready · backend model ${data.model}` : 'Awaiting secure backend configuration. Command Center evidence remains available.'; }
  catch { $('fieldpilot-status').textContent = 'Status unavailable. Command Center evidence remains available.'; }
}
