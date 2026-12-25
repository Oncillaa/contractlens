"""Generate a strictly local, self-contained view of the existing report."""
from html import escape
import base64
import hashlib
import unicodedata

# Inputs only appear as escaped HTML text, never inside script, CSS or URL values.
def _safe(value):
    text = ''.join(c if unicodedata.category(c)[0] != "C" else ascii(c)[1:-1] for c in str(value))
    return escape(text, quote=True)


CSS = """
:root{color-scheme:dark;--bg:#0a0e16;--panel:#121c2d;--line:#25354b;--muted:#91a5bd;--text:#e9eff8;--blue:#59a5fa;--red:#f8949d;--gold:#e5c181}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;color:var(--text);background:var(--bg);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
button,input{font:inherit}
.frame{max-width:1180px;padding:0 40px;margin:auto}
.top{border-bottom:1px solid var(--line);padding:19px 0}
.top .frame{display:flex;justify-content:space-between;align-items:center;gap:12px}
.brand{font-size:12px;font-weight:800;letter-spacing:.21em;display:flex;align-items:center;gap:12px}
.brand-mark{height:30px;width:30px;background:var(--blue);color:#071524;display:grid;place-items:center;font-size:20px;letter-spacing:-.08em}
.stamp,.eyebrow,.small{font-size:11px;text-transform:uppercase;letter-spacing:.13em;font-weight:700}
.stamp{border:1px solid var(--line);padding:7px 10px;color:var(--muted)}
main.frame{padding-top:42px;padding-bottom:38px}
.eyebrow{color:var(--blue)}
h1{font-size:clamp(34px,5vw,56px);font-weight:700;letter-spacing:-.048em;line-height:1.04;margin:12px 0 15px}
.description{font-size:16px;color:var(--muted);max-width:750px;margin:0}
.hero{display:flex;justify-content:space-between;align-items:end;gap:24px;padding-bottom:28px}
.state{display:inline-flex;align-items:center;gap:8px;color:var(--text);font-size:12px;font-weight:650;border-left:3px solid var(--blue);padding:10px 12px;background:var(--panel);white-space:nowrap;align-self:start;margin-top:27px}
.stats{display:grid;grid-template-columns:repeat(var(--columns),minmax(0,1fr));border:1px solid var(--line);background:var(--panel)}
.stat{padding:20px 22px 18px;min-width:0;border-left:1px solid var(--line)}
.stat:first-child{border-left:0}
.stat-value{font-size:38px;line-height:1.12;font-weight:700;letter-spacing:-.06em;font-variant-numeric:tabular-nums;margin:4px 0 8px}
.stat-label{font-size:12px;color:var(--muted)}
.stat-name{display:flex;align-items:center;gap:8px;font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.08em}
.dot{width:7px;height:7px;background:currentColor;display:inline-block;border-radius:50%;flex:none}
.breaking,.error{color:var(--red)} .review{color:var(--gold)} .info{color:var(--blue)} .total{color:var(--text)}
.section-heading{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin:34px 0 14px}
h2{font-size:22px;letter-spacing:-.03em;margin:0}
.counter{color:var(--muted);font:12px ui-monospace,SFMono-Regular,Consolas,monospace}
.controls{display:flex;justify-content:space-between;align-items:end;gap:12px;margin:0 0 14px}
.filters{display:flex;flex-wrap:wrap;gap:6px;padding:2px 0}
.filter{border:1px solid var(--line);color:var(--muted);background:#101724;padding:7px 13px;font-size:12px;font-weight:650;cursor:pointer}
.filter[aria-pressed=true]{color:var(--text);border-color:var(--blue);background:#1b3555}
.search{display:flex;flex-direction:column;gap:5px;width:min(290px,100%);color:var(--muted);font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.06em}
.search input{width:100%;border:1px solid var(--line);color:var(--text);background:var(--panel);padding:8px 11px;font-size:13px;font-weight:400;letter-spacing:0}
.search input::placeholder{color:var(--muted)}
button:focus-visible,input:focus-visible{outline:2px solid var(--blue);outline-offset:3px}
.findings{background:#101724;border:1px solid var(--line)}
.finding{display:grid;grid-template-columns:126px minmax(0,1fr);gap:16px;padding:18px 22px;border-bottom:1px solid var(--line)}
.finding:last-of-type{border-bottom:0}
.index{font:11px ui-monospace,SFMono-Regular,Consolas,monospace;color:var(--muted);margin:0 0 8px}
.badge{display:inline-flex;align-items:center;gap:7px;font-size:11px;letter-spacing:.05em;text-transform:uppercase;font-weight:750;background:#121c2d;border:1px solid currentColor;padding:5px 8px}
.finding-head{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 12px}
.finding h3{margin:0;font-size:16px;line-height:1.4;overflow-wrap:anywhere}
.rule,.source{font:12px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace;color:var(--muted);overflow-wrap:anywhere}
.finding p{color:#d0ddee;margin:7px 0 8px;font-size:14px;overflow-wrap:anywhere}
.path{display:block;color:#9ebae0;font:12px/1.55 ui-monospace,SFMono-Regular,Consolas,monospace;overflow-wrap:anywhere;white-space:pre-wrap;padding:6px 9px;border-left:2px solid #3b5f87;background:#0c1320}
.empty{padding:28px;color:var(--muted);text-align:left}
.notice{border-top:1px solid var(--line);padding:18px 0 0;margin-top:22px;font-size:12px;line-height:1.65;color:var(--muted)}
.notice strong{color:var(--text)}
@media(max-width:700px){.frame{padding:0 20px}.top .frame{align-items:flex-start}.top .stamp{font-size:9px;white-space:normal;text-align:right}.brand{font-size:10px;letter-spacing:.12em}.brand-mark{height:25px;width:25px;font-size:16px}.hero{display:block}.state{margin-top:16px}.stats{grid-template-columns:repeat(2,minmax(0,1fr))}.stat{padding:14px;border:0;border-top:1px solid var(--line)}.stat:nth-child(odd){border-right:1px solid var(--line)}.stat:nth-child(-n+2){border-top:0}.stat:last-child:nth-child(odd){grid-column:1/-1;border-right:0}.stat-value{font-size:29px}.stat-name{font-size:10px}.stat-label{font-size:11px}main.frame{padding-top:28px}.controls{display:block}.search{margin-top:8px;width:100%}.finding{display:block;padding:15px}.index{display:none}.badge{margin-bottom:8px}.finding-head{display:block}.rule,.source{display:block;margin-top:3px}.path{font-size:11px}.section-heading{margin-top:25px}}
@media print{body{background:#fff;color:#152336}.frame{max-width:none;padding:0 12px}.top,.stats,.findings,.notice{border-color:#919db0}.stats,.findings,.path,.state{background:#fff;color:#142135}.description,.stat-label,.rule,.source,.index,.notice,.path,.brand{color:#253d54}.controls{display:none}.finding{break-inside:avoid}.finding p{color:#233b52}.breaking,.error{color:#9e243a}.review{color:#765000}.info{color:#0d4c95}.total{color:#142135}.notice strong{color:#142135}.finding[hidden]{display:grid!important}}
"""

JS = """
(() => {
  const box = document.querySelector('#search');
  const buttons = Array.from(document.querySelectorAll('.filter'));
  const rows = Array.from(document.querySelectorAll('.finding'));
  const count = document.querySelector('#visible');
  const empty = document.querySelector('#search-empty');
  let active = 'all';
  function refresh() {
    const query = box.value.trim().toLowerCase();
    let shown = 0;
    rows.forEach(row => {
      const match = (active === 'all' || row.dataset.level === active)
        && (!query || row.textContent.toLowerCase().includes(query));
      row.hidden = !match;
      if (match) shown += 1;
    });
    count.textContent = shown + ' of ' + rows.length + ' findings';
    if (rows.length) empty.hidden = shown !== 0;
  }
  buttons.forEach(button => button.addEventListener('click', () => {
    active = button.dataset.filter;
    buttons.forEach(other => other.setAttribute('aria-pressed', other === button ? 'true' : 'false'));
    refresh();
  }));
  box.addEventListener('input', refresh);
  refresh();
})();
"""


def render_html(report):
    """Render the already-computed findings without changing comparison or exit semantics."""
    name = 'ContractLens'
    eyebrow = 'OPENAPI CONTRACTS'
    intro = 'Compare local API contracts and review which changes can affect existing clients.'
    scope = 'Static comparison of supported OpenAPI 3.0/3.1 rules, not a proof of compatibility. No API was called.'
    levels = ("breaking","review","info")
    labels = {"error":"Invalid input or schema", "breaking":"Compatibility risk", "review":"Manual review", "info":"Context only", "total":"Reported findings"}
    total = len(report["findings"])
    values = {**report["summary"], "total":total}
    stats = "".join(
        f'<div class="stat"><div class="stat-name {level}"><span class="dot"></span>{level}</div>'
        f'<div class="stat-value">{values[level]}</div><div class="stat-label">{labels[level]}</div></div>'
        for level in (*levels,"total")
    )
    filters = '<button type="button" class="filter" data-filter="all" aria-pressed="true">All findings</button>' + "".join(
        f'<button type="button" class="filter" data-filter="{level}" aria-pressed="false">{level.title()} ({values[level]})</button>'
        for level in levels
    )
    rows = []
    for i, finding in enumerate(report["findings"],1):
        level = finding["level"]
        if level not in levels:
            raise ValueError("Unexpected report level.")
        title = _safe(finding['operation'])
        rule = _safe(finding["rule"])
        msg = _safe(finding["message"])
        path = _safe(finding['location'] or "/")
        source = ""
        rows.append(f'<article class="finding" data-level="{level}">'
                    f'<div><div class="index">{i:03}</div><span class="badge {level}"><span class="dot"></span>{level}</span></div>'
                    f'<div><div class="finding-head"><h3>{title}</h3><span class="rule">{rule}</span>{source}</div>'
                    f'<p>{msg}</p><code class="path">{path}</code></div></article>')
    severity = "Review report"
    if values.get("error"):
        severity = "Input validation findings"
    elif values["breaking"]:
        severity = "Breaking findings detected"
    elif not total:
        severity = "No findings under supported rules"
    csp_hash = base64.b64encode(hashlib.sha256(JS.encode("utf-8")).digest()).decode("ascii")
    body = "".join(rows) if rows else '<p class="empty">No differences or issues were detected under the supported rules. This is not a compatibility guarantee.</p>'
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{csp_hash}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{name} | Local report</title><style>{CSS}</style></head>
<body><header class="top"><div class="frame"><div class="brand"><span class="brand-mark" aria-hidden="true">O</span>ONCILLA / WORKBENCH</div><div class="stamp">Local report &nbsp; / &nbsp; Offline</div></div></header>
<main class="frame"><section class="hero"><div><div class="eyebrow">{eyebrow} / STATIC REVIEW</div><h1>{name}</h1><p class="description">{intro}</p></div><div class="state"><span class="dot"></span>{severity}</div></section>
<section class="stats" aria-label="Report totals" style="--columns:{len(levels)+1}">{stats}</section>
<div class="section-heading"><h2>Findings</h2><span class="counter" id="visible" aria-live="polite">{total} of {total} findings</span></div>
<div class="controls"><div class="filters" aria-label="Filter by severity">{filters}</div><label class="search">Search findings<input id="search" type="search" placeholder="Rule, name or path"></label></div>
<section class="findings" aria-label="Finding details">{body}<p class="empty" id="search-empty" hidden>No findings match the selected filters. Clear the search or choose another severity.</p></section>
<footer class="notice"><strong>Scope.</strong> {scope} Reports may contain data from your input; review before sharing.</footer></main>
<script>{JS}</script></body></html>"""
    # ASCII-only stdout also works with Windows console/redirection encodings.
    return document.encode("ascii","xmlcharrefreplace").decode("ascii")
