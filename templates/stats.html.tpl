<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Statistics: Awesome Web Online Tools</title>
<meta name="description" content="{{HEADLINE}}.">
<link rel="canonical" href="https://uretgec.github.io/awesome-web-online-tools/stats.html">
<meta property="og:type" content="website">
<meta property="og:title" content="Awesome Web Online Tools in numbers">
<meta property="og:description" content="{{HEADLINE}}.">
<meta property="og:url" content="https://uretgec.github.io/awesome-web-online-tools/stats.html">
<style>
:root{color-scheme:only light;--paper:#fff;--ink:#14233b;--muted:#55647a;--line:#dce3eb;--pine:#0b6b57;--mist:#e8f3f0;--rest:#8492a4}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.45 "Avenir Next","Segoe UI Variable Text","Segoe UI",Roboto,system-ui,sans-serif}
a{color:var(--pine)}
:focus-visible{outline:2px solid var(--pine);outline-offset:2px}
.wrap{max-width:1120px;margin:0 auto;padding:0 24px 64px}
.top{display:flex;align-items:baseline;gap:4px 20px;padding:22px 0 6px}
.top .home{font-size:16px;font-weight:700;color:var(--ink);text-decoration:none;flex:1}
.top .home:hover{color:var(--pine)}
.top a{font-weight:600;white-space:nowrap}
h1{font-size:32px;line-height:1.2;letter-spacing:-.02em;max-width:24em;margin:18px 0 8px;text-wrap:balance}
.lead,.note{color:var(--muted);margin:0;max-width:75ch}
section{margin-top:44px}
h2{font-size:20px;letter-spacing:-.01em;margin:0 0 4px}

.weeks{display:flex;list-style:none;margin:22px 0 0;padding:0 0 26px;overflow-x:auto}
.weeks li{position:relative;flex:1 1 0;min-width:16px;max-width:84px;height:210px;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;border-bottom:1px solid var(--rest)}
.weeks i{display:block;width:24px;max-width:calc(100% - 2px);background:var(--pine);border-radius:4px 4px 0 0}
.weeks li:hover{background:var(--mist)}
.weeks b{font-weight:600;font-variant-numeric:tabular-nums;padding-bottom:3px}
.weeks span{position:absolute;top:100%;padding-top:5px;font-size:13px;color:var(--muted);white-space:nowrap}
.weeks.many b{visibility:hidden}
.weeks.many li:hover b{visibility:visible}
.weeks.many li:last-child span{right:0}
details{margin-top:10px;color:var(--muted)}
summary{cursor:pointer;width:max-content}
details table{border-collapse:collapse;margin-top:8px;font-variant-numeric:tabular-nums}
details th{text-align:left;font-weight:600}
details th,details td{padding:3px 24px 3px 0;border-bottom:1px solid var(--line)}

.bars{list-style:none;margin:18px 0 0;padding:0}
.bars li{break-inside:avoid}
.bars li>*{display:grid;grid-template-columns:var(--name,230px) minmax(0,1fr) auto;gap:14px;align-items:center;padding:5px 8px;margin:0 -8px;border-radius:6px;color:var(--ink);text-decoration:none}
.bars a:hover{background:var(--mist);color:var(--pine)}
.bars i{display:block;height:14px;background:var(--pine);border-radius:0 4px 4px 0}
.bars .rest i{background:var(--rest)}
.bars b{font-weight:600;min-width:2ch;text-align:right;font-variant-numeric:tabular-nums}
.bars small{font-size:13px;font-weight:400;color:var(--muted);display:inline-block;min-width:4ch}
.cats{columns:2;column-gap:56px}
.pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 56px;--name:190px}
footer{margin-top:48px;padding-top:18px;border-top:1px solid var(--line);color:var(--muted);font-size:13px}
footer p{max-width:95ch;margin:0}
@media (max-width:800px){
  .wrap{padding:0 16px 48px}
  .top{gap:4px 14px;padding-top:14px}
  .top .home{white-space:normal}
  h1{font-size:25px}
  .cats{columns:1}
  .pair{display:block}
  .bars{--name:150px}
  .weeks.many li:nth-last-child(n+21){display:none}   /* a phone shows the newest weeks, the table has them all */
}
</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <a class="home" href="./">Awesome Web Online Tools</a>
    <a href="./">Find a tool</a>
    <a href="{{ISSUE_URL}}" rel="noopener noreferrer">Submit a tool</a>
  </header>
  <main>
    <h1>{{HEADLINE}}</h1>
    <p class="lead">{{LEAD}}</p>
{{SECTIONS}}
  </main>
  <footer><p>Counted from the list itself and from the submissions on GitHub. This site does not track visitors, so there are no visit or click numbers here. Updated {{UPDATED}}.</p></footer>
</div>
</body>
</html>
