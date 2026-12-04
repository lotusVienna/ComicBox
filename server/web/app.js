const $ = id => document.getElementById(id);
const state={items:[],filtered:[],comic:null,page:1,view:"all",fit:false,observer:null,saveTimer:null};
const encPath=p=>p.split("/").map(encodeURIComponent).join("/");
const api=async(url,opts={})=>{const r=await fetch(url,opts);if(!r.ok){let d=`${r.status}`;try{d=(await r.json()).detail||d}catch{}throw Error(d)}return r};
function setStatus(ok,t){$("server-status").classList.toggle("ok",ok);$("server-status").lastChild.textContent=t}
function show(v){["library-view","detail-view","reader-view"].forEach(id=>$(id).hidden=id!==v);window.scrollTo(0,0)}
function esc(s){return String(s??"")}
function renderLibrary(){
 const q=$("search").value.trim().toLocaleLowerCase(),cat=$("category").value,fmt=$("format").value,sort=$("sort").value;
 let a=state.items.filter(x=>(!q||`${x.title} ${x.filename} ${x.category} ${x.folder} ${x.metadata?.series||""}`.toLocaleLowerCase().includes(q))&&(cat==="all"||x.category===cat)&&(fmt==="all"||x.format===fmt));
 if(state.view==="recent")a=a.slice().sort((x,y)=>(y.modified_at||0)-(x.modified_at||0));
 else if(state.view==="reading")a=a.filter(x=>x.last_page>0).sort((x,y)=>(y.progress_updated||0)-(x.progress_updated||0));
 if(sort==="pages")a.sort((x,y)=>y.page_count-x.page_count);else if(sort==="pages-asc")a.sort((x,y)=>x.page_count-y.page_count);else if(sort==="recent")a.sort((x,y)=>(y.modified_at||0)-(x.modified_at||0));else a.sort((x,y)=>x.title.localeCompare(y.title,undefined,{numeric:true,sensitivity:"base"}));
 state.filtered=a;$("comic-grid").replaceChildren();$("total-count").textContent=state.items.length;$("message").hidden=a.length>0;$("message").textContent=state.items.length?"没有找到匹配的漫画":"漫画库为空";
 for(const item of a){const card=document.createElement("article");card.className="comic-card";card.tabIndex=0;
 const cover=document.createElement("div");cover.className="cover";const img=document.createElement("img");img.className="cover-image";img.loading="lazy";img.alt="";img.src=`/api/comics/${encPath(item.id)}/pages/1`;img.onerror=()=>img.remove();
 const tag=document.createElement("span");tag.className="format-tag";tag.textContent=item.format;cover.append(img,tag);
 const title=document.createElement("div");title.className="comic-title";title.textContent=item.title;
 const meta=document.createElement("div");meta.className="comic-sub";meta.textContent=`${item.category||"未分类"} · ${item.page_count} 页${item.last_page?` · 读至 ${item.last_page} 页`:""}`;
 card.append(cover,title,meta);card.onclick=()=>openComic(item);card.onkeydown=e=>{if(e.key==="Enter")openComic(item)};$("comic-grid").append(card)}
}
async function loadLibrary(){try{const d=await(await api("/api/library")).json();state.items=d.items||[];const cats=[...new Set(state.items.map(x=>x.category||"未分类"))].sort((a,b)=>a.localeCompare(b));$("category").replaceChildren(new Option("全部分类","all"),...cats.map(c=>new Option(c,c)));renderLibrary();setStatus(true,"服务器已连接")}catch(e){$("message").hidden=false;$("message").textContent=`读取失败：${e.message}`;setStatus(false,"连接失败")}}
async function openComic(item){try{const d=await(await api(`/api/comics/${encPath(item.id)}`)).json();state.comic={...d,...item};$("detail-title").textContent=d.title||item.title;$("detail-meta").replaceChildren();[d.format||item.format,`${d.page_count||item.page_count} 页`,item.category||"未分类"].forEach(t=>{const s=document.createElement("span");s.textContent=t;$("detail-meta").append(s)});$("detail-description").textContent=d.metadata?.summary||d.metadata?.series||item.folder||"";$("detail-cover").replaceChildren();const im=document.createElement("img");im.className="detail-cover-image";im.src=`/api/comics/${encPath(item.id)}/pages/1`;$("detail-cover").append(im);show("detail-view")}catch(e){alert(`无法打开漫画：${e.message}`)}}
function pageUrl(n){return `/api/comics/${encPath(state.comic.id)}/pages/${n}`}
function saveProgress(){if(!state.comic)return;clearTimeout(state.saveTimer);state.saveTimer=setTimeout(()=>fetch(`/api/comics/${encPath(state.comic.id)}/progress`,{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({page:state.page})}).catch(()=>{}),350)}
function setPage(n,scroll=true){const total=state.comic.page_count||1;state.page=Math.max(1,Math.min(total,n));$("page-indicator").textContent=`${state.page} / ${total}`;const target=document.querySelector(`[data-page="${state.page}"]`);if(scroll&&target)target.scrollIntoView({behavior:"smooth",block:"start"});preload(state.page+1);preload(state.page+2);saveProgress()}
function preload(n){if(!state.comic||n<1||n>state.comic.page_count)return;const im=new Image();im.src=pageUrl(n)}
function startReading(){const c=state.comic;state.page=Math.max(1,Math.min(c.last_page||c.page_count?c.last_page||1:1,c.page_count||1));$("reader-title").textContent=c.title||"ComicBox";$("reader-stage").replaceChildren();state.observer?.disconnect();state.observer=new IntersectionObserver(entries=>{let best=entries.filter(e=>e.isIntersecting).sort((a,b)=>b.intersectionRatio-a.intersectionRatio)[0];if(best){const n=Number(best.target.dataset.page);if(n){state.page=n;$("page-indicator").textContent=`${n} / ${c.page_count}`;saveProgress();preload(n+1);preload(n+2)}}},{threshold:[.25,.55,.8]});
for(let n=1;n<=c.page_count;n++){const img=document.createElement("img");img.dataset.page=n;img.alt=`第 ${n} 页`;img.loading=n<=3?"eager":"lazy";img.decoding="async";img.src=pageUrl(n);img.onclick=()=>{state.fit=!state.fit;img.classList.toggle("fit-width",state.fit);};$("reader-stage").append(img);state.observer.observe(img)}
show("reader-view");requestAnimationFrame(()=>{const target=document.querySelector(`[data-page="${state.page}"]`);target?.scrollIntoView({block:"start"});$("page-indicator").textContent=`${state.page} / ${c.page_count}`;preload(state.page+1);preload(state.page+2)})}
function movePage(delta){if(!$("reader-view").hidden)setPage(state.page+delta)}
function switchComic(delta){const same=state.items.filter(x=>(x.folder||"")===(state.comic.folder||"")).sort((a,b)=>a.title.localeCompare(b.title,undefined,{numeric:true}));let i=same.findIndex(x=>x.id===state.comic.id);let next=same[i+delta];if(next)openComic(next)}
$("search").oninput=renderLibrary;$("category").onchange=renderLibrary;$("format").onchange=renderLibrary;$("sort").onchange=renderLibrary;$("refresh").onclick=loadLibrary;$("back-library").onclick=()=>show("library-view");$("back-detail").onclick=()=>{state.observer?.disconnect();show("detail-view")};$("start-reading").onclick=startReading;
$("library-tabs").onclick=e=>{const b=e.target.closest("button[data-view]");if(!b)return;state.view=b.dataset.view;[...$("library-tabs").children].forEach(x=>x.classList.toggle("active",x===b));renderLibrary()};
$("fit-toggle").onclick=()=>{state.fit=!state.fit;$("reader-stage").classList.toggle("fit-width",state.fit);$("fit-toggle").textContent=state.fit?"原始比例":"适屏"};
$("fullscreen").onclick=()=>{if(!document.fullscreenElement)$("reader-view").requestFullscreen?.();else document.exitFullscreen?.()};
document.addEventListener("keydown",e=>{if($("reader-view").hidden)return;if(e.key==="ArrowRight")movePage(1);else if(e.key==="ArrowLeft")movePage(-1);else if(e.key==="ArrowDown"){e.preventDefault();switchComic(1)}else if(e.key==="ArrowUp"){e.preventDefault();switchComic(-1)}});
loadLibrary();