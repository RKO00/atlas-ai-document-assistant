const $ = id => document.getElementById(id);
const node = (tag, text, cls) => {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
async function call(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed.");
  return data;
}
let documents = [];
let selected = new Set();
let busy = false;
let uploading = false;
const welcome = $("messages").firstElementChild.cloneNode(true);
const evidenceEmpty = $("sources").firstElementChild.cloneNode(true);
function updateScope() {
  $("scope").textContent = selected.size ? selected.size + " selected" : "All documents";
}
function reportUpload(message, type = "") {
  $("uploadstatus").textContent = message;
  $("uploadstatus").className = "uploadstatus " + type;
}
function bindExamples() {
  document.querySelectorAll("[data-question]").forEach(btn => btn.onclick=()=> {
    $("question").value=btn.dataset.question; $("question").focus();
  });
}
$("clearfilter").onclick = () => {
  selected.clear();
  $("documents").querySelectorAll("input[type=checkbox]").forEach(c=>c.checked=false);
  updateScope();
};
$("clearChat").onclick = () => {
  if (busy) return;
  $("messages").replaceChildren(welcome.cloneNode(true));
  $("sources").replaceChildren(evidenceEmpty.cloneNode(true));
  $("sourcecount").textContent="0"; $("providerbadge").textContent="Ready";
  $("question").value=""; bindExamples(); $("question").focus();
};
async function refresh() {
  documents = await call("/api/documents");
  selected = new Set([...selected].filter(id => documents.some(d => d.id === id)));
  updateScope();
  $("count").textContent = documents.length;
  $("chunks").textContent = documents.reduce((n,d) => n+d.chunks, 0);
  $("documents").replaceChildren();
  if (!documents.length) $("documents").append(node("div","No documents yet. Upload a file to get started.","empty"));
  for (const d of documents) {
    const row = node("div",undefined,"docrow");
    const check = document.createElement("input");
    check.type = "checkbox"; check.checked = selected.has(d.id);
    check.setAttribute("aria-label","Search "+d.name);
    check.onchange = () => { check.checked ? selected.add(d.id) : selected.delete(d.id); updateScope(); };
    const info = node("div");
    info.append(node("strong",d.name),node("small",d.chunks+" chunks · "+d.model));
    const remove = node("button","Remove","delete");
    remove.onclick = async () => {
      if (!confirm("Remove "+d.name+" from the local index?")) return;
      try { await call("/api/documents/"+encodeURIComponent(d.id),{method:"DELETE"}); await refresh(); }
      catch(e) { reportUpload(e.message,"error"); }
    };
    row.append(check,info,remove); $("documents").append(row);
  }
}
async function uploadFile(f) {
  if (!f || uploading) return;
  if (!/\.(pdf|docx|txt)$/i.test(f.name) || f.size > 10 * 1024 * 1024 || f.size === 0) {
    reportUpload("Choose a nonempty PDF, DOCX or TXT file up to 10 MB.", "error");
    return;
  }
  uploading = true; $("file").disabled = true; $("dropzone").disabled = true;
  reportUpload("Indexing "+f.name+" locally. Please wait…");
  const data = new FormData(); data.append("file",f);
  try { const result = await call("/api/documents",{method:"POST",body:data});
    reportUpload("Indexed "+result.name+" · "+result.chunks+" chunks.","ok");
    await refresh();
  } catch(e) { reportUpload(e.message,"error"); }
  finally { uploading=false; $("file").disabled=false; $("dropzone").disabled=false; $("file").value=""; }
}
$("file").onchange = () => { const f=$("file").files[0]; $("file").value=""; uploadFile(f); };
$("dropzone").onclick = () => $("file").click();
$("dropzone").ondragover = e => { e.preventDefault(); if (!uploading) $("dropzone").classList.add("dragover"); };
$("dropzone").ondragleave = () => $("dropzone").classList.remove("dragover");
$("dropzone").ondrop = e => {
  e.preventDefault(); $("dropzone").classList.remove("dragover");
  if (e.dataTransfer.files.length !== 1) { reportUpload("Upload one file at a time.","error"); return; }
  uploadFile(e.dataTransfer.files[0]);
};
function bubble(text,type,label) {
  $("messages").querySelector(".welcome")?.remove();
  const el=node("div",undefined,"bubble "+type); el.dir="auto";
  el.append(node("small",label),node("div",text));
  if(type==="answer"){
    const copy=node("button","Copy answer","copy-answer"); copy.type="button";
    copy.onclick=async()=>{try{await navigator.clipboard.writeText(text);copy.textContent="Copied";}catch{copy.textContent="Copy unavailable";}};
    el.append(copy);
  }
  $("messages").append(el); $("messages").scrollTop = $("messages").scrollHeight;
  return el;
}
$("provider").onchange = () => {
  $("cloudlabel").hidden = $("provider").value === "ollama";
  $("cloud").checked = false;
};
$("askform").onsubmit = async event => {
  event.preventDefault();
  if (busy) return;
  const question = $("question").value.trim();
  if (!question) return;
  const provider = $("provider").value;
  if (provider !== "ollama" && !$("cloud").checked) {
    alert("Enable cloud consent first, or select Ollama."); return;
  }
  busy = true; $("send").disabled = true; $("clearChat").disabled = true;
  bubble(question,"user","YOU"); $("question").value="";
  $("sources").replaceChildren(node("div","Retrieving relevant passages…","empty"));
  $("sourcecount").textContent = "…"; $("providerbadge").textContent = "Working…";
  try {
    const result = await call("/api/ask",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({question,provider,allow_cloud:$("cloud").checked,document_ids:[...selected],top_k:Number($("topk").value)})});
    const answerBubble = bubble(result.answer,"answer",result.provider ? result.provider.toUpperCase() : "ASSISTANT");
    const warningLabels = {
      missing_citation: "No inline citation was supplied. Check the retrieved passages.",
      unknown_citation: "An inline citation does not match a retrieved passage.",
      language_mismatch: "The reply may not match the question language."
    };
    for (const warning of result.diagnostics?.warnings || []) {
      answerBubble.append(node("small", "⚠ " + (warningLabels[warning] || warning),"quality-warning"));
    }
    if (result.performance) {
      const p = result.performance;
      answerBubble.append(node("span", "RAG " + p.rag_total_seconds.toFixed(2) +
        " s · Generation " + p.generation_seconds.toFixed(2) +
        " s · " + p.retrieved_passages + " passages", "answer-timing"));
    }
    $("providerbadge").textContent = result.provider || "No documents";
    $("sourcecount").textContent=result.sources.length;
    $("sources").replaceChildren();
    for (const s of result.sources) {
      const card=node("article",undefined,"source");
      const excerpt=node("p",s.text); excerpt.dir="auto";
      card.append(node("strong","["+s.number+"] "+s.name),node("small",s.location+" · cosine "+s.score.toFixed(3)),excerpt);
      $("sources").append(card);
    }
    if (!result.sources.length) $("sources").append(node("div","No retrieved evidence.","empty"));
  } catch(e) {
    bubble(e.message,"error","ERROR"); $("providerbadge").textContent="Error";
    $("sourcecount").textContent="0"; $("sources").replaceChildren(node("div","No evidence available.","empty"));
  } finally { busy=false; $("send").disabled=false; $("clearChat").disabled=false; $("question").focus(); }
};
bindExamples();
(async () => {
  try { const status=await call("/api/status");
    if (Number.isInteger(status.top_k) && status.top_k >= 1 && status.top_k <= 5) {
      if (![...$("topk").options].some(o => Number(o.value) === status.top_k)) {
        const option=node("option","Configured · "+status.top_k);
        option.value=String(status.top_k); $("topk").append(option);
      }
      $("topk").value=String(status.top_k);
    }
    $("embedding").textContent=status.embedding_model; $("status").textContent="API online"; $("statusdot").classList.add("online"); await refresh();
  } catch(e) { $("status").textContent="API unavailable"; $("statusdot").classList.remove("online"); $("statusdot").classList.add("offline"); }
})();
