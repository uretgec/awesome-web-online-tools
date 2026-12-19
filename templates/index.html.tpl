<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">
<title>Awesome Web Online Tools</title>
<meta name="description" content="Free, online, no-install web tools for developers. Checked automatically, approved by a human.">
<link rel="canonical" href="https://uretgec.github.io/awesome-web-online-tools/">
<meta property="og:type" content="website">
<meta property="og:title" content="Awesome Web Online Tools">
<meta property="og:description" content="Free, online, no-install web tools for developers. Checked automatically, approved by a human.">
<meta property="og:url" content="https://uretgec.github.io/awesome-web-online-tools/">
<style>
:root{--bg:#fafaf8;--card:#fff;--text:#1d1d1b;--muted:#6b6b66;--line:#e3e3dd;--accent:#2457d6;--chip:#eef0f6}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--card:#1f1f1d;--text:#ececE8;--muted:#9b9b94;--line:#33332f;--accent:#7ea2ff;--chip:#2a2b33}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.wrap{max-width:960px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:28px;margin:0 0 6px}
.sub{color:var(--muted);margin:0 0 24px}
.bar{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:12px}
input,select,button{font:inherit;color:var(--text);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:9px 12px}
input{flex:1 1 240px}
button.on{background:var(--accent);border-color:var(--accent);color:#fff}
.meta{color:var(--muted);font-size:14px;margin:8px 0 16px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;display:flex;flex-direction:column;gap:6px}
.card a.name{font-weight:600;color:var(--accent);text-decoration:none;overflow-wrap:anywhere}
.card a.name:hover{text-decoration:underline}
.desc{font-size:14px;color:var(--text);margin:0}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:auto;padding-top:6px}
.tag{font-size:12px;background:var(--chip);border-radius:999px;padding:2px 9px;color:var(--muted)}
.tag a{color:inherit}
.empty{padding:40px 0;text-align:center;color:var(--muted)}
footer{margin-top:40px;color:var(--muted);font-size:14px}
footer a{color:var(--accent)}
footer .disc{margin-top:10px;font-size:13px}
</style>
</head>
<body>
<div class="wrap">
  <h1>Awesome Web Online Tools</h1>
  <p class="sub">Free, online, no-install tools for developers. Checked automatically, approved by a human.</p>
  <div class="bar">
    <input id="q" type="search" placeholder="Search tools..." aria-label="Search tools" autofocus>
    <select id="cat" aria-label="Category"></select>
    <select id="price" aria-label="Pricing">
      <option value="">Any pricing</option>
      <option value="free">Free</option>
      <option value="freemium">Freemium</option>
    </select>
    <button id="feat" type="button" aria-pressed="false">Editor's picks</button>
  </div>
  <div class="meta" id="meta"></div>
  <div class="grid" id="grid"></div>
  <footer>Know a good tool? <a href="{{ISSUE_URL}}" rel="noopener noreferrer">Submit it</a>. Every submission is reviewed by a human. Updated {{UPDATED}}. <a href="tools.json">tools.json</a>
  <p class="disc">Disclaimer: this is a list of links to third-party sites. Entries are checked automatically and reviewed by a maintainer, but we do not own, control or endorse them and cannot guarantee that they are safe. Visiting and using any tool is at your own discretion and risk; the list is provided &ldquo;as is&rdquo; without warranty or liability. Never enter passwords, keys or confidential data into a tool you do not trust. <a href="{{REPORT_URL}}" rel="noopener noreferrer">Report a problem or request removal</a>.</p></footer>
</div>
<script id="data" type="application/json">{{DATA_JSON}}</script>
<script>
(function(){
  var D=JSON.parse(document.getElementById('data').textContent);
  var catName={};D.categories.forEach(function(c){catName[c.id]=c.name});
  var q=document.getElementById('q'),cat=document.getElementById('cat'),price=document.getElementById('price'),
      feat=document.getElementById('feat'),grid=document.getElementById('grid'),meta=document.getElementById('meta');
  var featOn=false;

  function opt(v,t){var o=document.createElement('option');o.value=v;o.textContent=t;return o}
  cat.appendChild(opt('','All categories'));
  D.categories.forEach(function(c){cat.appendChild(opt(c.id,c.name))});

  function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
  function safe(u){return /^https?:\/\//i.test(u)?u:'#'}

  function render(){
    var s=q.value.trim().toLowerCase();
    var list=D.tools.filter(function(t){
      if(cat.value&&t.category!==cat.value)return false;
      if(price.value&&t.pricing!==price.value)return false;
      if(featOn&&!t.featured)return false;
      if(!s)return true;
      return (t.name+' '+t.description+' '+catName[t.category]+' '+t.url).toLowerCase().indexOf(s)>-1;
    });
    grid.textContent='';
    list.forEach(function(t){
      var c=el('div','card');
      var a=el('a','name',t.name);a.href=safe(t.url);a.rel='noopener noreferrer nofollow';a.target='_blank';
      c.appendChild(a);
      c.appendChild(el('p','desc',t.description));
      var tags=el('div','tags');
      tags.appendChild(el('span','tag',catName[t.category]));
      tags.appendChild(el('span','tag',t.pricing==='free'?'Free':'Freemium'));
      if(t.featured)tags.appendChild(el('span','tag','Editor\u2019s pick'));
      if(t.repo){var r=el('span','tag');var ra=el('a',null,'Source code');ra.href=safe(t.repo);ra.rel='noopener noreferrer';ra.target='_blank';r.appendChild(ra);tags.appendChild(r)}
      c.appendChild(tags);
      grid.appendChild(c);
    });
    if(!list.length)grid.appendChild(el('div','empty','No tools match your filters.'));
    meta.textContent=list.length+' of '+D.tools.length+' tools';
  }
  q.addEventListener('input',render);cat.addEventListener('change',render);price.addEventListener('change',render);
  feat.addEventListener('click',function(){featOn=!featOn;feat.classList.toggle('on',featOn);feat.setAttribute('aria-pressed',featOn);render()});
  render();
})();
</script>
</body>
</html>
