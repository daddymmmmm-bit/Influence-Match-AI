/* InfluenceMatch — browser-only prototype. No API keys or server required. */
const $ = (id) => document.getElementById(id);
const state = { creators: [], filtered: [], results: [], brief: null, page: 0, pageSize: 12, fileName: "" };
const numberFmt = new Intl.NumberFormat("ru-RU");
const fmt = (v) => v === null || v === undefined || v === "" || !Number.isFinite(Number(v)) ? "—" : numberFmt.format(Number(v));
const clean = (v) => String(v ?? "").trim();
const norm = (v) => clean(v).toLocaleLowerCase("ru-RU").replace(/ё/g,"е");
const asNumber = (v) => {
  if (v === null || v === undefined || v === "") return null;
  if (typeof v === "number" && Number.isFinite(v)) return v;
  const s = String(v).replace(/\s/g,"").replace(",",".").replace(/[^\d.-]/g,"");
  const n = Number(s); return Number.isFinite(n) && s !== "" ? n : null;
};
function toast(message){ const el=$("toast"); el.textContent=message; el.classList.add("show"); clearTimeout(toast.timer); toast.timer=setTimeout(()=>el.classList.remove("show"),3000); }
function escapeHtml(s){return String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function statusLabel(s){return s==="ELIGIBLE_TO_SCREEN"?"Доступен":s==="REVIEW"?"Проверка":"Исключён";}
function statusClass(s){return s==="ELIGIBLE_TO_SCREEN"?"status-eligible":s==="REVIEW"?"status-review":"status-excluded";}
function viewValue(c){return c.avgViews ?? c.predictedViews ?? c.postViews ?? null;}
function normalizeCreator(row){
  const get=(...names)=>{for(const n of names){if(row[n]!==undefined)return row[n];}return null;};
  const link=clean(get("Ссылка на профиль","Ссылка","Profile URL","URL"));
  return {
    name:clean(get("Блогер / ник","Блогер","Ник","Username","Name"))||"Без имени",
    link, platform:clean(get("Соцсеть","Площадка","Platform"))||"Other",
    topic:clean(get("Тематика","Ниша","Topic")),
    followers:asNumber(get("Подписчики","Подписчики (шт.)","Followers")),
    avgViews:asNumber(get("Средние просмотры","Средние просмотры (шт.)","Average views")),
    predictedViews:asNumber(get("Прогноз просмотров","Predicted views")),
    postViews:asNumber(get("Просмотры поста","Просмотры публикации","Post views")),
    er:asNumber(get("ER","ER (%)")),
    price:asNumber(get("Стоимость","Цена","Price")),
    currency:clean(get("Валюта","Currency")),
    status:clean(get("Статус","Status"))||"ELIGIBLE_TO_SCREEN",
    quality:clean(get("Качество статистики","Data quality")),
    sources:clean(get("Источников","Sources count")),
    source:clean(get("Источник данных","Источник","Source"))
  };
}
function setView(name){
  document.querySelectorAll(".view").forEach(v=>v.classList.toggle("active",v.id==="view-"+name));
  document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.view===name));
  const labels={dashboard:"Обзор",database:"База блогеров",brief:"Новый бриф",results:"Результаты подбора"};
  $("breadcrumbCurrent").textContent=labels[name]||"Обзор";
  window.scrollTo({top:0,behavior:"smooth"});
  if(name==="database") renderDatabase();
}
document.querySelectorAll("[data-view]").forEach(b=>b.addEventListener("click",()=>setView(b.dataset.view)));
document.querySelectorAll("[data-go]").forEach(b=>b.addEventListener("click",()=>setView(b.dataset.go)));
function updateStats(){
  const all=state.creators;
  $("statTotal").textContent=fmt(all.length);
  $("statEligible").textContent=fmt(all.filter(c=>c.status==="ELIGIBLE_TO_SCREEN").length);
  $("statReview").textContent=fmt(all.filter(c=>c.status==="REVIEW").length);
  $("statExcluded").textContent=fmt(all.filter(c=>c.status==="EXCLUDED").length);
  const platforms=[...new Set(all.map(c=>c.platform).filter(Boolean))];
  $("dbPlatforms").textContent=fmt(platforms.length);
  $("dbWithViews").textContent=fmt(all.filter(c=>viewValue(c)!==null).length);
  populateSelects(platforms);
}
function populateSelects(platforms){
  const options=platforms.sort((a,b)=>a.localeCompare(b,"ru"));
  const currentDb=$("platformFilter").value, currentBrief=$("platform").value;
  $("platformFilter").innerHTML='<option value="">Все площадки</option>'+options.map(p=>`<option>${escapeHtml(p)}</option>`).join("");
  $("platform").innerHTML='<option value="">Любая площадка</option>'+options.map(p=>`<option>${escapeHtml(p)}</option>`).join("");
  $("platformFilter").value=options.includes(currentDb)?currentDb:"";
  $("platform").value=options.includes(currentBrief)?currentBrief:"";
}
function setFileStatus(message,ok=false){$("fileStatus").innerHTML=`<span class="status-dot" style="background:${ok?"#35b58a":"#c9c8d2"}"></span><span>${escapeHtml(message)}</span>`;}
function parseWorkbook(buffer,fileName){
  if(typeof XLSX==="undefined"){toast("Не удалось загрузить Excel-модуль. Проверь подключение к интернету.");return;}
  const workbook=XLSX.read(buffer,{type:"array",cellDates:false});
  let sheet=workbook.Sheets["Все блогеры"];
  if(!sheet) sheet=workbook.Sheets[workbook.SheetNames[0]];
  if(!sheet){toast("В файле не найден лист с данными.");return;}
  const raw=XLSX.utils.sheet_to_json(sheet,{defval:null,raw:true});
  if(!raw.length){toast("В выбранном листе нет строк с данными.");return;}
  const creators=raw.map(normalizeCreator).filter(c=>c.name!=="Без имени"||c.link);
  if(!creators.length){toast("Не удалось распознать строки. Проверь названия столбцов.");return;}
  state.creators=creators; state.fileName=fileName; state.results=[]; state.brief=null;
  updateStats(); renderDatabase(); renderResults();
  setFileStatus(`${fileName} · ${fmt(creators.length)} профилей загружено`,true);
  toast(`База загружена: ${fmt(creators.length)} профилей`);
}
function handleFile(file){
  if(!file)return;
  const ext=file.name.split(".").pop().toLowerCase();
  if(!["xlsx","xls","csv"].includes(ext)){toast("Выбери файл .xlsx, .xls или .csv");return;}
  const reader=new FileReader();
  reader.onload=e=>{try{parseWorkbook(e.target.result,file.name)}catch(err){console.error(err);toast("Не получилось прочитать файл. Проверь формат Excel.");}};
  reader.readAsArrayBuffer(file);
}
["topUploadBtn","sidebarUploadBtn","uploadEmptyBtn","databaseUploadBtn","chooseFileBtn"].forEach(id=>$(id).addEventListener("click",()=>$("fileInput").click()));
$("fileInput").addEventListener("change",e=>{handleFile(e.target.files[0]);e.target.value="";});
const drop=$("dropzone");
["dragenter","dragover"].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.add("dragover");}));
["dragleave","drop"].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.remove("dragover");}));
drop.addEventListener("drop",e=>handleFile(e.dataTransfer.files[0]));
function renderDatabase(){
  const q=norm($("dbSearch").value), platform=$("platformFilter").value, status=$("statusFilter").value;
  const filtered=state.creators.filter(c=>{
    const matchesText=!q||norm(c.name).includes(q)||norm(c.topic).includes(q);
    const matchesPlatform=!platform||c.platform===platform;
    const matchesStatus=status==="ALL"||c.status===status;
    return matchesText&&matchesPlatform&&matchesStatus;
  });
  state.filtered=filtered;
  const pages=Math.max(1,Math.ceil(filtered.length/state.pageSize));state.page=Math.min(state.page,pages-1);
  const start=state.page*state.pageSize, rows=filtered.slice(start,start+state.pageSize);
  $("dbCount").textContent=fmt(filtered.length);
  $("databaseBody").innerHTML=rows.length?rows.map(c=>`<tr>
    <td><div class="creator-cell"><span class="creator-avatar">${escapeHtml(c.name.slice(0,1).toUpperCase())}</span><div><span class="creator-name">${escapeHtml(c.name)}</span><span class="creator-link">${c.link?escapeHtml(c.link):"Ссылка не указана"}</span></div></div></td>
    <td><span class="platform-pill">${escapeHtml(c.platform)}</span></td><td>${escapeHtml(c.topic||"—")}</td>
    <td>${fmt(c.followers)}</td><td>${fmt(viewValue(c))}</td><td>${c.er===null?"—":c.er+"%"}</td>
    <td><span class="status-pill ${statusClass(c.status)}">${statusLabel(c.status)}</span></td></tr>`).join(""):`<tr><td colspan="7" class="empty-cell">${state.creators.length?"По заданным фильтрам ничего не найдено.":"Сначала загрузи Excel-базу."}</td></tr>`;
  $("dbPaginationText").textContent=filtered.length?`Показано ${fmt(start+1)}–${fmt(Math.min(start+state.pageSize,filtered.length))} из ${fmt(filtered.length)}`:"Нет данных";
  $("prevPage").disabled=state.page===0;$("nextPage").disabled=state.page>=pages-1;
}
["dbSearch","platformFilter","statusFilter"].forEach(id=>$(id).addEventListener(id==="dbSearch"?"input":"change",()=>{state.page=0;renderDatabase();}));
$("prevPage").addEventListener("click",()=>{state.page--;renderDatabase();});
$("nextPage").addEventListener("click",()=>{state.page++;renderDatabase();});
function tokenize(s){return norm(s).split(/[^a-zа-я0-9]+/i).filter(w=>w.length>2&&!["для","или","это","the","and","with"].includes(w));}
function topicScore(topic,niche){
  const a=tokenize(topic), b=tokenize(niche); if(!b.length)return 0;
  if(!a.length)return 0;
  let hits=0;
  for(const term of b){if(a.some(t=>t===term||t.includes(term)||term.includes(t)))hits++;}
  if(norm(topic).includes(norm(niche)))return 1;
  return Math.min(1,hits/b.length);
}
function scoreCreator(c,brief){
  const topic=topicScore(c.topic,brief.niche);
  const platform=brief.platform?(c.platform===brief.platform?1:0):1;
  const views=viewValue(c);
  let view=brief.targetViews? (views===null?0.35:Math.min(1,views/brief.targetViews)) : (views===null?0.5:0.75);
  if(brief.targetViews&&views>=brief.targetViews)view=1;
  let followers=1;
  if(brief.minFollowers||brief.maxFollowers){
    if(c.followers===null)followers=.35;
    else if(brief.minFollowers&&c.followers<brief.minFollowers)followers=0;
    else if(brief.maxFollowers&&c.followers>brief.maxFollowers)followers=0;
    else followers=1;
  }
  let cost=brief.budget?0.5:0.75;
  let costNote="Стоимость не указана";
  if(brief.budget){
    if(c.price===null||!c.currency){cost=.35;costNote="Стоимость нужно уточнить";}
    else if(c.currency!=="RUB"){cost=.35;costNote=`Цена указана в ${c.currency}, сравнение с бюджетом в ₽ невозможно`;}
    else if(c.price<=brief.budget){cost=1;costNote="Цена в пределах бюджета";}
    else {cost=0;costNote="Цена выше бюджета";}
  } else if(c.price!==null&&c.currency){cost=.75;costNote=`Стоимость: ${fmt(c.price)} ${c.currency}`;}
  const total=Math.round((topic*.45+view*.25+platform*.15+followers*.10+cost*.05)*100);
  const reasons=[];
  if(topic>=.6)reasons.push("совпадает тематика");
  else if(topic>0)reasons.push("частичное совпадение тематики");
  if(brief.platform&&platform)reasons.push("подходящая площадка");
  if(brief.targetViews&&views!==null)reasons.push(views>=brief.targetViews?"достигает ориентира по просмотрам":"ниже ориентира по просмотрам");
  if(brief.budget)reasons.push(costNote.toLowerCase());
  return {...c,score:total,views,topicMatch:topic,viewMatch:view,costNote,reasons};
}
function runMatching(brief){
  if(!state.creators.length){toast("Сначала загрузи Excel-базу.");setView("dashboard");return;}
  const warnings=[];
  if(brief.audience)warnings.push("Описание целевой аудитории не сопоставляется автоматически: в загруженной базе нет подтверждённых демографических характеристик аудитории.");
  if(brief.budget)warnings.push("Бюджет сравнивается только с известной стоимостью в RUB. Профили без цены или с другой валютой остаются в подборе с пометкой «уточнить стоимость».");
  warnings.push("Результат — предварительный рейтинг по данным файла. Статистика не проверяется онлайн; перед размещением проверь актуальность профилей, просмотров, ER и цены.");
  const pool=state.creators.filter(c=>c.status==="ELIGIBLE_TO_SCREEN"&&c.link);
  const scored=pool.map(c=>scoreCreator(c,brief)).filter(c=>{
    if(brief.platform&&c.platform!==brief.platform)return false;
    if(brief.minFollowers&&c.followers!==null&&c.followers<brief.minFollowers)return false;
    if(brief.maxFollowers&&c.followers!==null&&c.followers>brief.maxFollowers)return false;
    if(brief.budget&&c.price!==null&&c.currency==="RUB"&&c.price>brief.budget)return false;
    if(brief.budget&&c.price!==null&&c.currency&&c.currency!=="RUB")return true;
    return true;
  });
  scored.sort((a,b)=>b.score-a.score||(b.views||0)-(a.views||0));
  state.results=scored.slice(0,20);state.brief=brief;state.warnings=warnings;
  renderResults();setView("results");
  if(!state.results.length)toast("Подходящих кандидатов не найдено. Попробуй изменить фильтры.");
}
$("briefForm").addEventListener("submit",e=>{
  e.preventDefault();
  const niche=$("niche").value.trim();
  if(!niche){toast("Укажи тематику кампании.");return;}
  const brief={name:$("campaignName").value.trim()||"Без названия",niche,audience:$("audience").value.trim(),platform:$("platform").value,budget:asNumber($("budget").value),targetViews:asNumber($("targetViews").value),minFollowers:asNumber($("minFollowers").value),maxFollowers:asNumber($("maxFollowers").value)};
  if(brief.minFollowers&&brief.maxFollowers&&brief.minFollowers>brief.maxFollowers){toast("Минимум подписчиков не может быть больше максимума.");return;}
  runMatching(brief);
});
$("clearBrief").addEventListener("click",()=>{$("briefForm").reset();toast("Поля брифа очищены.");});
function renderResults(){
  const results=state.results||[];
  $("resultsSubtitle").textContent=state.brief?`Кампания: ${state.brief.name} · Тематика: ${state.brief.niche}`:"Заполни бриф, чтобы получить список кандидатов.";
  $("resultsSummary").hidden=!state.brief;
  $("resultCount").textContent=fmt(results.length);
  $("avgScore").textContent=results.length?Math.round(results.reduce((s,c)=>s+c.score,0)/results.length)+"%":"—";
  $("resultCampaign").textContent=state.brief?state.brief.name:"—";
  $("exportBtn").disabled=!results.length;
  $("resultsWarnings").innerHTML=state.warnings?.length?`<div class="warning-card"><strong>Ограничения данных:</strong><br>${state.warnings.map(escapeHtml).join("<br>")}</div>`:"";
  if(!results.length){$("resultsList").innerHTML=`<div class="empty-results"><div>◎</div><h3>${state.brief?"Кандидаты не найдены":"Пока нет результатов"}</h3><p>${state.brief?"Измени тематику или параметры кампании и попробуй снова.":"Загрузи базу и заполни рекламный бриф, чтобы увидеть подходящих блогеров."}</p><button class="button button-primary" data-go="brief">Изменить бриф</button></div>`;document.querySelectorAll("#resultsList [data-go]").forEach(b=>b.addEventListener("click",()=>setView("brief")));return;}
  $("resultsList").innerHTML=results.map((c,i)=>`<article class="result-row">
    <div class="rank-number">#${String(i+1).padStart(2,"0")}</div>
    <div class="result-person"><span class="creator-avatar">${escapeHtml(c.name.slice(0,1).toUpperCase())}</span><div><strong>${escapeHtml(c.name)}</strong><small>${escapeHtml(c.platform)} · ${escapeHtml(c.topic||"Тематика не указана")}</small></div></div>
    <div class="result-metric"><span>ПОДПИСЧИКИ</span><strong>${fmt(c.followers)}</strong></div>
    <div class="result-metric"><span>СР. ПРОСМОТРЫ</span><strong>${fmt(c.views)}</strong></div>
    <div class="result-metric"><span>СТОИМОСТЬ</span><strong>${c.price!==null&&c.currency?`${fmt(c.price)} ${escapeHtml(c.currency)}`:"Уточнить"}</strong></div>
    <div class="score-wrap"><span class="score">${c.score}%</span><span class="score-label">match score</span></div>
    <div class="reason-note">${escapeHtml(c.reasons.join(" · ")||"Оценка по доступным данным")} · ${escapeHtml(c.costNote)}</div>
    </article>`).join("");
}
$("exportBtn").addEventListener("click",()=>{
  if(!state.results.length)return;
  const headers=["Rank","Match score","Influencer","Profile URL","Platform","Topic","Followers","Average views used","ER","Price","Currency","Data status","Match notes"];
  const rows=state.results.map((c,i)=>[i+1,c.score,c.name,c.link,c.platform,c.topic,c.followers??"",c.views??"",c.er??"",c.price??"",c.currency,c.status,c.reasons.join("; ")]);
  const csv=[headers,...rows].map(row=>row.map(v=>`"${String(v??"").replace(/"/g,'""')}"`).join(";")).join("\r\n");
  const blob=new Blob(["\ufeff"+csv],{type:"text/csv;charset=utf-8;"});
  const url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="InfluenceMatch_TOP20.csv";a.click();URL.revokeObjectURL(url);
});
updateStats();
