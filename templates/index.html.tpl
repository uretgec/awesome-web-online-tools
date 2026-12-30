<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">
<title>Awesome Web Online Tools</title>
<meta name="description" content="Free, online, no-install web tools for developers and designers. Checked automatically, approved by a human.">
<link rel="canonical" href="https://uretgec.github.io/awesome-web-online-tools/">
<link rel="alternate" type="application/rss+xml" title="Recently added tools" href="feed.xml">
<meta property="og:type" content="website">
<meta property="og:title" content="Awesome Web Online Tools">
<meta property="og:description" content="Free, online, no-install web tools for developers and designers. Checked automatically, approved by a human.">
<meta property="og:url" content="https://uretgec.github.io/awesome-web-online-tools/">
<style>
:root{color-scheme:only light;--paper:#fff;--ink:#14233b;--muted:#55647a;--line:#dce3eb;--pine:#0b6b57;--mist:#e8f3f0}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.45 "Avenir Next","Segoe UI Variable Text","Segoe UI",Roboto,system-ui,sans-serif}
a{color:var(--pine)}
button,input{font:inherit;color:inherit}
:focus-visible{outline:2px solid var(--pine);outline-offset:2px}
[hidden]{display:none!important}
.wrap{max-width:1120px;margin:0 auto;padding:0 24px 64px}

.top{display:flex;align-items:baseline;gap:4px 20px;padding:22px 0 6px}
.top h1{font-size:16px;font-weight:700;margin:0}
.top p{margin:0;color:var(--muted);flex:1}
.top a{font-weight:600;white-space:nowrap}

.finder{position:sticky;top:0;z-index:3;background:var(--paper);padding:8px 0 12px}
.search{display:flex;align-items:center;border-bottom:3px solid var(--ink)}
.search:focus-within{border-color:var(--pine)}
.search input{flex:1;min-width:0;border:0;background:none;padding:6px 0 8px;font-size:32px;font-weight:600;letter-spacing:-.02em;outline:0;-webkit-appearance:none;appearance:none}
.search input::placeholder{color:#6d7b8f;opacity:1}
.search input::-webkit-search-cancel-button{display:none}
.search kbd{font:inherit;font-size:13px;color:var(--muted);border:1px solid var(--line);border-radius:4px;padding:1px 8px}
.search:focus-within kbd{visibility:hidden}
.chips{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding-top:12px}
.chips button{border:1px solid var(--line);background:none;border-radius:999px;padding:4px 13px;cursor:pointer}
.chips button:hover{border-color:var(--pine)}
.chips button[aria-pressed=true]{background:var(--pine);border-color:var(--pine);color:#fff}
.count{margin:0 0 0 auto;color:var(--muted);font-variant-numeric:tabular-nums}

.cols{display:grid;grid-template-columns:236px minmax(0,1fr);gap:36px;align-items:start}
.rail{position:sticky;top:126px;max-height:calc(100vh - 126px);overflow-y:auto;padding:4px 4px 24px;margin-left:-10px;scrollbar-width:thin;scrollbar-color:var(--line) transparent}
.rail h2{font-size:13px;font-weight:600;color:var(--muted);margin:14px 10px 4px}
.rail a{display:flex;justify-content:space-between;gap:10px;padding:4px 10px;border-radius:6px;color:var(--ink);text-decoration:none}
.rail a:hover{background:var(--mist)}
.rail a[aria-current]{background:var(--mist);color:var(--pine);font-weight:700}
.rail .n{color:var(--muted);font-weight:400;font-variant-numeric:tabular-nums}
.rail .none{color:var(--muted)}

.group h2{font-size:20px;letter-spacing:-.01em;margin:0;padding:22px 12px 8px}
.group:first-child h2{padding-top:4px}
.group .note{margin:-4px 0 10px;padding:0 12px;color:var(--muted)}
.group ul{list-style:none;margin:0;padding:0}
.row{position:relative;scroll-margin:132px 0 12px;display:grid;grid-template-columns:minmax(0,1fr) auto 40px;column-gap:14px;align-items:center;padding:9px 4px 9px 12px;border-top:1px solid var(--line)}
.row:hover{background:var(--mist)}
.row .name{font-size:16px;font-weight:700;color:var(--ink);text-decoration:none;overflow-wrap:anywhere}
.row:hover .name{color:var(--pine)}
.row .name::after{content:"";position:absolute;inset:0}
.row .name:focus-visible{outline:0}
.row .name:focus-visible::after{outline:2px solid var(--pine);outline-offset:-2px;border-radius:4px}
.row .pick{font-size:13px;color:var(--pine);margin-left:10px;white-space:nowrap}
.row p{grid-column:1/3;margin:1px 0 0;color:var(--muted);max-width:80ch}
.facts{display:flex;gap:14px;font-size:13px;color:var(--muted);white-space:nowrap}
.facts a{position:relative;z-index:1}
.star{grid-column:3;grid-row:1/3;position:relative;z-index:1;width:40px;height:40px;border:0;background:none;border-radius:6px;cursor:pointer;color:#6d7b8f;padding:9px}
.star:hover{color:var(--pine);background:var(--paper)}
.star svg{display:block;width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linejoin:round}
.star[aria-pressed=true]{color:var(--pine)}
.star[aria-pressed=true] svg{fill:currentColor}
mark{background:#cfe8e1;color:inherit;border-radius:2px}
.empty{padding:28px 12px}
.empty p{margin:0 0 12px;font-size:18px}
.empty button{border:1px solid var(--pine);background:none;color:var(--pine);font-weight:600;border-radius:6px;padding:7px 14px;cursor:pointer}

footer{margin-top:48px;padding-top:18px;border-top:1px solid var(--line);color:var(--muted);font-size:13px}
footer p{max-width:95ch;margin:0 0 10px}

@media (max-width:800px){
  .wrap{padding:0 16px 48px}
  .top{flex-wrap:wrap;gap:4px 14px;padding-top:14px}
  .top h1{flex:1}
  .top p{order:3;flex-basis:100%}
  .search input{font-size:24px}
  .search kbd{display:none}
  .chips{flex-wrap:nowrap;overflow-x:auto;margin:0 -16px;padding:12px 16px 2px;scrollbar-width:none}
  .chips button{white-space:nowrap;flex:none}
  .count{display:none}
  .cols{display:block}
  .rail{position:static;display:flex;gap:4px;max-height:none;overflow-x:auto;margin:0 -16px 12px;padding:4px 16px 10px;scrollbar-width:none;border-bottom:1px solid var(--line)}
  .rail h2{display:none}
  .rail a{flex:none;white-space:nowrap;padding:7px 10px}
  .group h2,.group .note{padding-left:0}
  .row{grid-template-columns:minmax(0,1fr) 40px;padding-left:0}
  .row p{grid-column:1}
  .facts{grid-column:1;order:1;padding-top:3px;flex-wrap:wrap}
  .star{grid-column:2}
}
</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <h1>Awesome Web Online Tools</h1>
    <p>For developers and designers. Nothing to install, every tool reviewed by a human.</p>
    <a href="stats.html">Stats</a>
    <a href="{{ISSUE_URL}}" rel="noopener noreferrer">Submit a tool</a>
  </header>
  <div class="finder">
    <div class="search">
      <input id="q" type="search" aria-label="Search tools" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="go">
      <kbd title="Press / to search">/</kbd>
    </div>
    <div class="chips" id="chips" role="group" aria-label="Filters">
      <button type="button" data-f="free">Free</button>
      <button type="button" data-f="picks">Editor&rsquo;s picks</button>
      <button type="button" data-f="browser" title="Your input stays in your browser, according to the person who submitted the tool">Runs in browser</button>
      <button type="button" data-f="source">Open source</button>
      <p class="count" id="count" role="status"></p>
    </div>
  </div>
  <div class="cols">
    <nav class="rail" id="rail" aria-label="Categories"></nav>
    <main id="list"></main>
  </div>
  <noscript><p>This page needs JavaScript. The same list is available <a href="https://github.com/uretgec/awesome-web-online-tools#readme">on GitHub</a>.</p></noscript>
  <footer>
    <p>Favorites are saved only in this browser. &ldquo;Runs in browser&rdquo; is what the submitter told us; we cannot guarantee it. Updated {{UPDATED}}. <a href="tools.json">Download the list as JSON</a> or <a href="feed.xml">follow new tools by RSS</a>. The list is public domain (<a href="https://creativecommons.org/publicdomain/zero/1.0/" rel="license noopener noreferrer">CC0 1.0</a>).</p>
    <p>Disclaimer: this is a list of links to third-party sites. Entries are checked automatically and reviewed by a maintainer, but we do not own, control or endorse them and cannot guarantee that they are safe. Visiting and using any tool is at your own discretion and risk; the list is provided &ldquo;as is&rdquo; without warranty or liability. Never enter passwords, keys or confidential data into a tool you do not trust. <a href="{{REPORT_URL}}" rel="noopener noreferrer">Report a problem or request removal</a>.</p>
  </footer>
</div>
<script id="data" type="application/json">{{DATA_JSON}}</script>
<script>
(function(){
  'use strict';
  const $=id=>document.getElementById(id);
  const D=JSON.parse($('data').textContent), q=$('q'), rail=$('rail'), list=$('list'), chips=[...$('chips').querySelectorAll('button')];
  const catName=new Map(D.categories.map(c=>[c.id,c.name]));
  const groups=[...new Set(D.categories.map(c=>c.group))].sort().reverse();      // Tools, then Services
  const cats=groups.flatMap(g=>D.categories.filter(c=>c.group===g));
  const FILTERS={free:t=>t.pricing==='free',picks:t=>t.featured,browser:t=>t.client_side,source:t=>!!t.repo};
  const newest=new Map(D.recent.map((id,i)=>[id,i]));                          // id: position, newest first
  const FAV_KEY='awot-favorites';
  let favs=loadFavs();
  let state=readUrl();                        // {cat, view, q, f:Set}: the address bar always describes the view

  // ---- favorites: only in this browser ----
  function loadFavs(){
    try{const v=JSON.parse(localStorage.getItem(FAV_KEY));return new Set(Array.isArray(v)?v:[])}catch(e){return new Set()}
  }
  function toggleFav(id){
    favs=loadFavs();                          // another tab may have changed them
    if(!favs.delete(id))favs.add(id);
    try{localStorage.setItem(FAV_KEY,JSON.stringify([...favs]))}catch(e){/* private mode: kept until the page closes */}
  }

  // ---- address ----
  function readUrl(){
    const p=new URLSearchParams(location.search), c=p.get('category');
    return {cat:catName.has(c)?c:'',view:['favorites','new'].includes(p.get('view'))?p.get('view'):'',q:p.get('q')||'',
            f:new Set((p.get('filter')||'').split(',').filter(x=>Object.hasOwn(FILTERS,x)))};
  }
  function urlFor(s){
    const p=new URLSearchParams();
    if(s.view)p.set('view',s.view);else if(s.cat)p.set('category',s.cat);
    if(s.q.trim())p.set('q',s.q.trim());
    if(s.f.size)p.set('filter',[...s.f].join(','));
    return location.pathname+(p.size?'?'+p.toString().replace(/%2C/g,','):'');
  }
  function go(change,push){
    state=Object.assign({},state,change);
    try{history[push?'pushState':'replaceState'](null,'',urlFor(state))}catch(e){/* the view still works without it */}
    render();
    if(push)scrollTo(0,0);
  }

  // ---- search: every word must match; matches in the name come first ----
  const words=s=>s.toLowerCase().split(/\s+/).filter(Boolean);
  function score(t,ws){
    const name=t.name.toLowerCase(), cat=catName.get(t.category).toLowerCase(), rest=(t.description+' '+t.url).toLowerCase();
    let total=0;
    for(const w of ws){
      const i=name.indexOf(w);
      if(i===0)continue;
      if(i>0)total+=/[a-z0-9]/.test(name[i-1])?2:1;
      else if(cat.includes(w))total+=4;
      else if(rest.includes(w))total+=8;
      else return -1;
    }
    return total;
  }

  // ---- drawing (text is always set as text, never as HTML) ----
  function el(tag,attrs,...kids){
    const e=document.createElement(tag);
    for(const k in attrs||{})if(attrs[k]!=null)e.setAttribute(k,attrs[k]);
    e.append(...kids.filter(k=>k!=null));
    return e;
  }
  const safe=u=>/^https?:\/\//i.test(u)?u:'#';
  function marked(text,ws){
    if(!ws.length)return [text];
    const rx=new RegExp('('+ws.map(w=>w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).sort((a,b)=>b.length-a.length).join('|')+')','gi');
    return text.split(rx).map((x,i)=>i%2?el('mark',null,x):x);
  }
  function starIcon(){
    const ns='http://www.w3.org/2000/svg', s=document.createElementNS(ns,'svg'), p=document.createElementNS(ns,'path');
    s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');
    p.setAttribute('d','M12 3.2l2.7 5.6 6.1.8-4.5 4.3 1.1 6.1L12 17l-5.4 3 1.1-6.1L3.2 9.6l6.1-.8z');
    s.append(p);return s;
  }
  function row(t,ws,showCat){
    const star=el('button',{type:'button',class:'star','aria-label':'Favorite '+t.name,title:'Favorite','aria-pressed':favs.has(t.id)},starIcon());
    star.addEventListener('click',()=>{       // the row stays, so a slip can be undone at once
      toggleFav(t.id);star.setAttribute('aria-pressed',favs.has(t.id));drawRail(ws);
    });
    return el('li',{class:'row'},
      el('div',null,
        el('a',{class:'name',href:safe(t.url),target:'_blank',rel:'noopener noreferrer nofollow'},...marked(t.name,ws)),
        t.featured?el('span',{class:'pick'},'Editor\u2019s pick'):null),
      el('div',{class:'facts'},
        showCat?el('span',null,catName.get(t.category)):null,
        t.client_side?el('span',{title:'Your input stays in your browser, according to the submitter'},'In browser'):null,
        t.repo?el('a',{href:safe(t.repo),target:'_blank',rel:'noopener noreferrer','aria-label':'Source code of '+t.name},'Source'):null,
        el('span',null,t.pricing==='free'?'Free':'Freemium')),
      el('p',null,...marked(t.description,ws)),
      star);
  }
  const group=(title,tools,ws,showCat)=>el('section',{class:'group'},el('h2',null,title),el('ul',null,...tools.map(t=>row(t,ws,showCat))));

  function byDay(tools,ws){                   // newest first, one heading per day
    const days=new Map();
    tools.sort((a,b)=>newest.get(a.id)-newest.get(b.id)).forEach(t=>days.set(t.added,(days.get(t.added)||[]).concat(t)));
    const parts=[...days].map(([d,ts])=>group(new Date(d+'T00:00:00Z').toLocaleDateString('en-US',{timeZone:'UTC',day:'numeric',month:'long',year:'numeric'}),ts,ws,true));
    parts[0].querySelector('h2').after(el('p',{class:'note'},'The newest '+D.recent.length+' tools. ',el('a',{href:'feed.xml'},'Follow by RSS'),'.'));
    return parts;
  }
  function matching(ws){                      // search and filters, before the category
    return D.tools.map(t=>[t,score(t,ws)]).filter(([t,s])=>s>=0&&[...state.f].every(f=>FILTERS[f](t)))
      .sort((a,b)=>a[1]-b[1]).map(x=>x[0]);
  }
  function drawRail(ws){
    const found=matching(ws), n=new Map();
    found.forEach(t=>n.set(t.category,(n.get(t.category)||0)+1));
    const link=(label,count,change,on)=>{
      const a=el('a',{href:urlFor(Object.assign({},state,change)),'aria-current':on?'true':null,class:count?null:'none'},
        el('span',null,label),el('span',{class:'n'},String(count)));
      a.addEventListener('click',e=>{
        if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;      // open in a new tab as usual
        e.preventDefault();go(change,true);
        const now=rail.querySelector('[aria-current]');if(now)now.focus({preventScroll:true});
      });
      return a;
    };
    const top=rail.scrollTop, left=rail.scrollLeft;
    rail.replaceChildren(
      link('All tools',found.length,{cat:'',view:''},!state.cat&&!state.view),
      link('Recently added',found.filter(t=>newest.has(t.id)).length,{cat:'',view:'new'},state.view==='new'),
      link('Favorites',found.filter(t=>favs.has(t.id)).length,{cat:'',view:'favorites'},state.view==='favorites'),
      ...groups.flatMap(g=>[el('h2',null,g.replace(/^Web Online /,'')),
        ...cats.filter(c=>c.group===g).map(c=>link(c.name,n.get(c.id)||0,{cat:c.id,view:''},!state.view&&state.cat===c.id))]));
    rail.scrollTop=top;rail.scrollLeft=left;
  }
  function emptyNote(){
    const narrowed=state.q.trim()||state.f.size;
    if(state.view==='favorites'&&!narrowed)return el('div',{class:'empty'},el('p',null,'No favorites yet. Use the star next to a tool to keep it here.'),
      button('Show all tools',()=>go({view:''},true)));
    const elsewhere=(state.cat||state.view)?matching(words(state.q)).length:0;
    return el('div',{class:'empty'},el('p',null,'No tools match here.'),
      elsewhere?button('Show '+elsewhere+' in all categories',()=>go({cat:'',view:''},true))
               :button('Clear search and filters',()=>{q.value='';go({q:'',f:new Set()},true);q.focus()}));
  }
  function button(text,fn){const b=el('button',{type:'button'},text);b.addEventListener('click',fn);return b}

  function render(){
    const ws=words(state.q);
    const shown=matching(ws).filter(t=>state.view==='favorites'?favs.has(t.id):state.view==='new'?newest.has(t.id):!state.cat||t.category===state.cat);
    chips.forEach(b=>b.setAttribute('aria-pressed',state.f.has(b.dataset.f)));
    drawRail(ws);
    let parts;
    if(!shown.length)parts=[emptyNote()];
    else if(state.view==='new')parts=byDay(shown,ws);
    else if(state.view==='favorites')parts=[group('Favorites',shown,ws,true)];
    else if(state.cat)parts=[group(catName.get(state.cat),shown,ws,false)];
    else if(ws.length)parts=[group('Best matches',shown,ws,true)];
    else parts=cats.map(c=>[c,shown.filter(t=>t.category===c.id)]).filter(x=>x[1].length).map(([c,ts])=>group(c.name,ts,ws,false));
    list.replaceChildren(...parts);
    $('count').textContent=shown.length+(shown.length===1?' tool':' tools');
  }
  function showCurrent(){                     // bring the chosen category into view inside the menu only
    const a=rail.querySelector('[aria-current]');if(!a)return;
    const r=rail.getBoundingClientRect(), b=a.getBoundingClientRect();
    if(b.left<r.left||b.right>r.right)rail.scrollLeft+=b.left-r.left-16;
    if(b.top<r.top||b.bottom>r.bottom)rail.scrollTop+=b.top-r.top-40;
  }

  // ---- events ----
  q.placeholder='Search '+D.tools.length+' tools';
  q.addEventListener('input',()=>{go({q:q.value});if(scrollY>0)scrollTo(0,0)});
  chips.forEach(b=>b.addEventListener('click',()=>{
    const f=new Set(state.f);if(!f.delete(b.dataset.f))f.add(b.dataset.f);go({f});
  }));
  const names=()=>[...list.querySelectorAll('.name')];
  document.addEventListener('keydown',e=>{
    if(e.isComposing||e.ctrlKey||e.metaKey||e.altKey)return;
    const at=document.activeElement;
    if(e.key==='/'&&at!==q){e.preventDefault();q.focus();q.select();return}
    if(at===q){
      if(e.key==='ArrowDown'){const n=names()[0];if(n){e.preventDefault();n.focus()}}
      else if(e.key==='Enter'&&q.value.trim()){const n=names()[0];if(n)n.click()}
      else if(e.key==='Escape'&&q.value){e.preventDefault();q.value='';go({q:''})}
      return;
    }
    if((e.key==='ArrowDown'||e.key==='ArrowUp')&&at.classList.contains('name')){
      const all=names(), i=all.indexOf(at)+(e.key==='ArrowDown'?1:-1);
      e.preventDefault();
      if(i<0)q.focus();else if(all[i]){all[i].focus({preventScroll:true});all[i].closest('.row').scrollIntoView({block:'nearest'})}
    }
  });
  addEventListener('popstate',()=>{state=readUrl();q.value=state.q;render();showCurrent()});
  addEventListener('storage',e=>{if(e.key===FAV_KEY){favs=loadFavs();render()}});

  q.value=state.q;
  render();showCurrent();
  if(matchMedia('(hover:hover)').matches)q.focus({preventScroll:true});      // no surprise keyboard on phones
})();
</script>
</body>
</html>
