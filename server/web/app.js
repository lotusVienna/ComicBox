const $ = (id) => document.getElementById(id);
const state = { items: [], filtered: [], comic: null, page: 1, continuous: false };
const encPath = (path) => path.split("/").map(encodeURIComponent).join("/");
const api = async (url) => { const r = await fetch(url); if (!r.ok) { let detail = `${r.status} ${r.statusText}`; try { detail = (await r.json()).detail || detail; } catch {} throw new Error(detail); } return r; };
function setStatus(ok, text) { $("server-status").classList.toggle("ok", ok); $("server-status").lastChild.textContent = text; }
function show(view) { ["library-view","detail-view","reader-view"].forEach(id => $(id).hidden = id !== view); window.scrollTo(0,0); }
function coverLabel(title) { return title.length > 54 ? title.slice(0,54)+"…" : title; }
function renderLibrary() {
  const q = $("search").value.trim().toLocaleLowerCase();
  const format = $("format").value;
  let items = state.items.filter(x => (!q || `${x.title} ${x.filename}`.toLocaleLowerCase().includes(q)) && (format === "all" || x.format === format));
  const sort = $("sort").value;
  items.sort((a,b) => sort === "title-desc" ? b.title.localeCompare(a.title) : sort === "pages" ? b.page_count-a.page_count : sort === "pages-asc" ? a.page_count-b.page_count : a.title.localeCompare(b.title,undefined,{numeric:true,sensitivity:"base"}));
  state.filtered = items;
  $("comic-grid").innerHTML = "";
  $("total-count").textContent = state.items.length;
  $("message").hidden = items.length > 0;
  $("message").textContent = state.items.length ? "没有找到匹配的漫画" : "漫画库为空，或服务器尚未扫描到漫画文件";
  for (const item of items) {
    const card = document.createElement("article"); card.className = "comic-card"; card.tabIndex = 0; card.setAttribute("role","button"); card.setAttribute("aria-label",`打开 ${item.title}`);
    const cover = document.createElement("div"); cover.className = "cover";
    const thumb = document.createElement("img"); thumb.className = "cover-image"; thumb.loading = "lazy"; thumb.alt = ""; thumb.src = `/api/comics/${encPath(item.id)}/pages/1`; thumb.onerror = () => { thumb.remove(); const fallback = document.createElement("span"); fallback.className = "cover-label"; fallback.textContent = coverLabel(item.title); cover.append(fallback); };
    const tag = document.createElement("span"); tag.className = "format-tag"; tag.textContent = item.format;
    cover.append(thumb,tag);
    const title = document.createElement("div"); title.className = "comic-title"; title.textContent = item.title;
    const sub = document.createElement("div"); sub.className = "comic-sub"; sub.textContent = `${item.page_count} 页`;
    card.append(cover,title,sub); card.addEventListener("click",()=>openComic(item)); card.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();openComic(item);}});
    $("comic-grid").append(card);
  }
}
async function loadLibrary() {
  $("message").hidden = true; $("message").textContent = "正在读取漫画库…";
  try { const r = await api("/api/library"); const data = await r.json(); state.items = data.items || []; renderLibrary(); setStatus(true,"服务器已连接"); }
  catch(e) { $("message").hidden = false; $("message").textContent = `无法读取漫画库：${e.message}`; setStatus(false,"连接失败"); }
}
async function openComic(item) {
  try {
    const r = await api(`/api/comics/${encPath(item.id)}`); state.comic = await r.json();
    $("detail-title").textContent = state.comic.title || item.title;
    $("detail-meta").replaceChildren();
    for (const text of [state.comic.format || item.format, `${state.comic.page_count || item.page_count} 页`, state.comic.comic_id ? "已分配 ID" : ""]) if(text){const s=document.createElement("span");s.textContent=text;$("detail-meta").append(s);}
    $("detail-description").textContent = state.comic.metadata?.summary || "";
    $("detail-cover").replaceChildren(); const detailThumb = document.createElement("img"); detailThumb.className = "detail-cover-image"; detailThumb.alt = state.comic.title || item.title; detailThumb.src = `/api/comics/${encPath(item.id)}/pages/1`; detailThumb.onerror = () => { $("detail-cover").textContent = state.comic.title || item.title; }; $("detail-cover").append(detailThumb);
    show("detail-view");
  } catch(e) { alert(`无法打开漫画：${e.message}`); }
}
function pageUrl(n) { return `/api/comics/${encPath(state.comic.id)}/pages/${n}`; }
function updateReaderControls() {
  const total = state.comic.page_count || 1;
  $("page-indicator").textContent = `${state.page} / ${total}`;
  $("prev-page").disabled = state.page <= 1;
  $("next-page").disabled = state.page >= total;
}
function loadSinglePage() {
  const img = $("reader-image"); $("reader-loading").hidden = false; $("reader-loading").textContent = `正在加载第 ${state.page} 页…`; img.hidden = true;
  img.onload = () => { $("reader-loading").hidden = true; img.hidden = false; };
  img.onerror = () => { $("reader-loading").hidden = false; $("reader-loading").textContent = "页面加载失败，请检查服务器日志或返回重试"; };
  img.src = pageUrl(state.page); updateReaderControls();
}
function loadContinuous() {
  const stage = $("reader-stage"); stage.classList.add("continuous"); stage.replaceChildren();
  const total = state.comic.page_count || 1;
  for(let n=1;n<=total;n++){const img=document.createElement("img");img.loading=n<=2?"eager":"lazy";img.alt=`第 ${n} 页`;img.src=pageUrl(n);stage.append(img);}
  $("page-indicator").textContent = `共 ${total} 页`; $("prev-page").disabled=true; $("next-page").disabled=true;
}
function startReading() {
  state.page=1; state.continuous=false; $("reader-title").textContent=state.comic.title || "ComicBox Reader";
  $("reader-stage").classList.remove("continuous"); $("reader-stage").replaceChildren($("reader-loading"),$("reader-image"));
  $("scroll-mode").textContent="连续滚动"; $("scroll-mode").disabled=false; show("reader-view"); loadSinglePage();
}
$("search").addEventListener("input",renderLibrary); $("sort").addEventListener("change",renderLibrary); $("format").addEventListener("change",renderLibrary);
$("refresh").addEventListener("click",loadLibrary); $("back-library").addEventListener("click",()=>show("library-view")); $("back-detail").addEventListener("click",()=>show("detail-view"));
$("start-reading").addEventListener("click",startReading);
$("prev-page").addEventListener("click",()=>{if(state.page>1){state.page--;loadSinglePage();}});
$("next-page").addEventListener("click",()=>{if(state.page<(state.comic.page_count||1)){state.page++;loadSinglePage();}});
$("scroll-mode").addEventListener("click",()=>{if(!state.comic)return;state.continuous=!state.continuous;if(state.continuous){$("scroll-mode").textContent="单页模式";loadContinuous();}else{$("scroll-mode").textContent="连续滚动";$("reader-stage").classList.remove("continuous");$("reader-stage").replaceChildren($("reader-loading"),$("reader-image"));loadSinglePage();}});
document.addEventListener("keydown",e=>{if($("reader-view").hidden||state.continuous)return;if(e.key==="ArrowRight")$("next-page").click();if(e.key==="ArrowLeft")$("prev-page").click();});
loadLibrary();