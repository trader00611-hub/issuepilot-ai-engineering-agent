const $ = (s) => document.querySelector(s);
let activeId = null;
let cases = [];

async function api(path, body) {
  const response = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}
function esc(value) { return String(value ?? "").replace(/[&<>"']/g, c => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;" })[c]); }
function label(value) { return ({ bug:"Bug", feature:"New feature", enhancement:"Enhancement", operations:"Operations / config", uncertain:"Needs clarification" })[value] || value; }
function statusLabel(value) { return value.replaceAll("_", " "); }

async function loadCases() {
  const data = await api("/api/cases"); cases = data.cases;
  $("#caseCount").textContent = cases.length;
  $("#emptyState").style.display = cases.length ? "none" : "block";
  $("#caseList").innerHTML = cases.map(c => `<article class="case-item ${c.id===activeId?'selected':''}" data-id="${esc(c.id)}"><div class="case-title">${esc(c.title)}</div><div class="case-meta"><span class="badge ${esc(c.category)}">${esc(label(c.category))}</span><span>${esc(statusLabel(c.status))}</span></div></article>`).join("");
  document.querySelectorAll(".case-item").forEach(el => el.onclick = () => showCase(el.dataset.id));
  if (activeId && cases.some(c => c.id===activeId)) renderCase(await api(`/api/cases/${activeId}`));
}
async function showCase(id) { activeId = id; await loadCases(); }
function renderCase(c) {
  $("#detail").innerHTML = `<div class="case-detail">
    <div class="eyebrow">CASE ${esc(c.id.toUpperCase())} · OPENED ${esc(new Date(c.created_at).toLocaleDateString())}</div>
    <h2>${esc(c.title)}</h2><div class="tagrow"><span class="badge ${esc(c.category)}">${esc(label(c.category))}</span><span class="badge">${esc(statusLabel(c.status))}</span><span class="confidence">${Math.round(c.confidence*100)}% baseline confidence</span></div>
    <div class="section-label">REQUEST SUMMARY</div><div class="summary">${esc(c.summary)}</div>
    <div class="section-label">DECISION EXPLANATION</div><div class="signal"><strong>Next step</strong> ${esc(c.status==='needs_context'?'Gather missing context':c.status==='escalated'?'Escalate to an authorized policy owner':c.status==='awaiting_product_review'?'Request product approval':'Prepare engineering review')}</div>
    <div class="section-label">CONVERSATION</div><div class="message-list">${c.messages.map(m=>`<div class="message ${m.role==='user'?'user':''}"><small>${esc(m.role==='user'?'REQUESTER':'ISSUEPILOT')}</small>${esc(m.body)}</div>`).join('')}</div>
    <form class="replybox" id="replyForm"><input id="replyText" placeholder="Add context or answer the follow-up…" autocomplete="off"><button class="button primary">Send</button></form>
    ${c.evidence.length?`<div class="section-label">RELATED KNOWLEDGE</div>${c.evidence.map(e=>`<div class="evidence"><strong>${esc(e.title)}</strong><br>${esc(e.body)}</div>`).join('')}`:''}
    ${c.prd?`<div class="section-label">DRAFT PRODUCT REQUIREMENT</div><div class="prd"><strong>Problem</strong><br>${esc(c.prd.problem)}<br><br><strong>Users</strong>: ${esc(c.prd.users)}<br><strong>Outcome</strong>: ${esc(c.prd.outcome)}<br><br><strong>Acceptance criteria</strong><ul>${c.prd.acceptance_criteria.map(x=>`<li>${esc(x)}</li>`).join('')}</ul><strong>Open questions</strong><ul>${c.prd.open_questions.map(x=>`<li>${esc(x)}</li>`).join('')}</ul><strong>${esc(c.prd.approval)}</strong></div>`:''}
    <div class="section-label">AUDIT TRAIL · ${c.audit.length} EVENTS</div><div class="audit"><details><summary>View decisions and workflow changes</summary>${c.audit.map(a=>`<div><strong>${esc(a.event)}</strong> · ${esc(new Date(a.created_at).toLocaleTimeString())}<pre>${esc(JSON.stringify(a.detail,null,2))}</pre></div>`).join('')}</details></div>
  </div>`;
  $("#replyForm").onsubmit = async e => { e.preventDefault(); const text=$("#replyText").value.trim(); if(!text)return; await api(`/api/cases/${c.id}/messages`,{text}); await loadCases(); };
}
function openModal(seed="") { $("#modal").classList.remove("hidden"); $("#requestText").value=seed; $("#requestText").focus(); }
function closeModal() { $("#modal").classList.add("hidden"); }
$("#newCase").onclick = () => openModal(); $("#detailNew").onclick = () => openModal(); $("#startDemo").onclick = () => openModal("The collection dashboard is showing incorrect numbers.");
$("#closeModal").onclick = closeModal; $("#cancelModal").onclick = closeModal;
$("#submitCase").onclick = async () => { const text=$("#requestText").value.trim(); if(!text)return; const c=await api("/api/cases",{text}); activeId=c.id; closeModal(); await loadCases(); };
document.querySelectorAll(".scenario").forEach(b=>b.onclick=()=>openModal(b.dataset.text));
loadCases().catch(e=>console.error(e));
