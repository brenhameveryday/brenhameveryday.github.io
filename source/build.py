"""Build brenhameveryday.com from issue fragments.

Each file in issues/ is named YYYY-MM-DD.html (the weekend's first day) and starts with
<!--meta {...} --> holding: start, end, label, range, sent, title, picks, publish_on,
and optionally special (a nav button, e.g. "Halloween"), scene_pumpkins and scene_spooky.

Usage: python3 build.py [--drafts] [--today YYYY-MM-DD]
  --drafts  also include issues whose publish_on is after today (marked as previews)
Output goes to public/: index.html (newest published issue), one folder per issue,
about/index.html, style.css, CNAME.
"""
import datetime, html, json, os, re, shutil, sys

from scene import scene
from sleigh import sleigh_svg
from popup import popup_html

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "public")
DOMAIN = "brenhameveryday.com"

FOOT_SYMBOL = """<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <symbol id="foot" viewBox="0 0 40 50"><ellipse cx="21" cy="33" rx="11" ry="15"/><ellipse cx="10.5" cy="12" rx="4.2" ry="5.2"/><ellipse cx="18.5" cy="8" rx="3.4" ry="4.2"/><ellipse cx="25.5" cy="8.5" rx="3" ry="3.7"/><ellipse cx="31" cy="11.5" rx="2.6" ry="3.2"/><ellipse cx="35" cy="16" rx="2.2" ry="2.7"/></symbol>
</svg>"""

FB_URL = 'https://www.facebook.com/share/19rUeAqB4Z/'
FB_ICON = '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><path d="M15 8h-1.5A1.5 1.5 0 0 0 12 9.5V21M9.5 13H15" stroke-linecap="round"/></svg>'
IG_ICON = '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/></svg>'


def load_issues():
    issues = []
    for name in sorted(os.listdir(os.path.join(ROOT, "issues"))):
        if not name.endswith(".html"):
            continue
        text = open(os.path.join(ROOT, "issues", name), encoding="utf-8").read()
        m = re.match(r"<!--meta (\{.*?\}) -->\n", text, re.S)
        meta = json.loads(m.group(1))
        meta["slug"] = name[:-5]
        meta["body"] = text[m.end():]
        issues.append(meta)
    return issues


BH_FORM_ID = "9bd79a0c-a3ea-40ff-a7f8-a820b5fc88b1"  # beehiiv inline form "Website signup (brenhameveryday.com)"


def bhform(href, label="Sign me up"):
    """Type-your-email box (beehiiv embed). If it hasn't loaded after 6s, the plain button shows instead."""
    return (f'<div class="bhform"><script async src="https://subscribe-forms.beehiiv.com/v3/loader.js" data-beehiiv-form="{BH_FORM_ID}"></script>'
            f'<a class="btn bhfallback" href="{href}" target="_blank" rel="noopener">{label}</a></div>')


def footer_signup(form=True):
    """form=False: plain button (holiday pages already use the email form in their top box; one form per page)."""
    gift = False  # Holiday Guide retired Dec 30 2026
    href = "https://brenhameveryday.beehiiv.com/subscribe?utm_source=footer"
    small = ("Free every Wednesday morning." if gift
             else "Like a friend who knows what&rsquo;s going on&hellip; for the most part.")
    return ('<div class="signup"><h3>Get it in your inbox every Wednesday morning</h3>'
            + (bhform(href) if form else '<a class="btn" href="' + href + '" target="_blank" rel="noopener">Sign me up</a>')
            + '<small>' + small + '</small></div>')


TG_TOP = '''<div class="signup tgsign">
    <h3>Get our free weekly Brenham guide</h3>
    ''' + bhform("https://brenhameveryday.beehiiv.com/subscribe?utm_source=weekly-guide", "Sign me up") + '''
    <small>The best family things to do in and around Brenham, every Wednesday morning. Free, one email a week.</small>
  </div>'''
SHOW_SPOTLIGHTS = True
TODAY = datetime.date.today().isoformat()
SHOW_WILD = True  # footer "Made in wildflower country" (live 2026-12-06, "bluebonnet bouquet")
TDAY_END = "2026-11-30"  # Thanksgiving nav button retires after this day


def page(title, description, prefix, body, issues, current=None, preview=False, pumpkins=False, spooky=False, christmas=False, thanks=False, guides=False, og_img=None, slim=False, weekly=False):
    """prefix is the relative path back to the site root ("" or "../")."""
    opts = []
    newest_pub = issues_published(issues)[-1]
    for i in reversed(issues):
        if i.get("draft") and current is not i:
            continue
        label = i["label"].rsplit(", ", 1)[0]
        if i is newest_pub:
            label = "Newest: " + label
        if i.get("draft"):
            label += " (preview)"
        cur_attr = ' aria-current="page"' if current is i else ""
        opts.append((current is i, f'<a href="{prefix}{i["slug"]}/index.html"{cur_attr}>{html.escape(label)}</a>'))
    # Caroline 2026-12-30: short menu. Newest 4 weekends (+ the one you're on), then one link to the full list.
    opts = [a for n, (is_cur, a) in enumerate(opts) if n < 4 or is_cur]
    opts.append(f'<a class="wkall" href="{prefix}weekends/index.html">All past weekends</a>')
    specials = "".join(
        f'<a class="special" href="{prefix}{i["slug"]}/index.html">{html.escape(i["special"])}</a>'
        for i in issues if i.get("special") and not i.get("past"))
    data = json.dumps([{"slug": i["slug"], "start": i["start"], "end": i["end"], "label": i["label"], "draft": bool(i.get("draft"))} for i in issues])
    cur = current["slug"] if current else ""
    if current:
        status = f'<span class="status" id="status">This week</span><strong>{html.escape(current["range"])}</strong>'
        issue_line = f'<div class="issue"><span class="chip-dark">{html.escape(current["title"])}</span><span>Sent {html.escape(current["sent"])}</span><span>·</span><span>{current["picks"]} picks</span></div>'
    else:
        status = f'<strong>{html.escape(title)}</strong>'
        issue_line = ""
    banner = '<div class="preview">Preview. This issue isn\'t published yet.</div>' if preview else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(description)}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(description)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Brenham Every Day">
<meta property="og:image" content="https://brenhameveryday.com/img/{og_img or ('share-thanksgiving.png?v=2' if thanks else 'share-christmas.png?v=1' if christmas else 'share.png?v=2')}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{'The free Brenham Holiday Guide: every Christmas and New Year&rsquo;s plan on printable pages' if og_img and 'holiday-guide' in og_img else 'Brenham Every Day: the Brenham water tower, courthouse and Main Street'}">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:ital,wght@0,400;0,700;1,400&display=swap">
<link rel="preload" href="{prefix}fonts/TAYBartender.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{prefix}fonts/TAYTaxiDriver.woff2" as="font" type="font/woff2" crossorigin>
<link rel="icon" href="{prefix}img/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="{prefix}img/apple-touch-icon.png">
<link rel="stylesheet" href="{prefix}style.css?v=20261211a">
<script type="text/javascript" async src="https://subscribe-forms.beehiiv.com/attribution.js"></script>
</head>
<body{' class="slim"' if slim else ''}>
{FOOT_SYMBOL}
{banner}
<div class="band">
  <div class="wrap">
    <div class="topbar">
      <div class="toprow"><div class="when">{status}</div><div class="topsocial"><a href="https://www.instagram.com/brenhameveryday/" target="_blank" rel="noopener" aria-label="Instagram">{IG_ICON}</a><a href="{FB_URL}" target="_blank" rel="noopener" aria-label="Facebook">{FB_ICON}</a></div></div>
      <nav>
        {specials}
        {'' if TODAY > TDAY_END else f'<a class="special tday" href="{prefix}thanksgiving/index.html"' + (' aria-current="page"' if thanks else '') + '>Thanksgiving</a>'}
        <a class="special tw" href="{prefix}index.html"{' aria-current="page"' if (current is not None and current is issues_published(issues)[-1]) else ''}>This week</a>
        <a class="special xmas" href="{prefix}christmas-break/index.html">Christmas break</a><a class="special xmas" href="{prefix}new-years-eve/index.html">New Year&rsquo;s Eve</a>
        <a class="special wk" href="{prefix}every-week/index.html"{' aria-current="page"' if weekly else ''}>Every week</a>
        <details class="menu"><summary>Menu</summary>
          <div class="menudrop">
            <a href="{prefix}index.html">This week</a>
            <details class="wkmenu"><summary>Past weekends</summary><div class="wkdrop">{''.join(opts)}</div></details>
            <a href="{prefix}every-week/index.html">Every week in Brenham</a>
            <a href="{prefix}things-to-do-with-kids/index.html">Things to do with kids</a>
            <a href="{prefix}christmas-break/index.html">Christmas break</a><a href="{prefix}new-years-eve/index.html">New Year&rsquo;s Eve</a><a href="{prefix}christmas/index.html">Christmas in Brenham</a>
            {'' if TODAY > TDAY_END else f'<a class="tday-link" href="{prefix}thanksgiving/index.html">Thanksgiving in Brenham</a>'}
            <a href="{prefix}guides/index.html"{' aria-current="page"' if guides else ''}>Guides</a>
            <a href="{prefix}spotlights/index.html">Local spotlights</a>
            <a href="{prefix}contact/index.html?topic=event">Send us your event</a>
            <a href="{prefix}about/index.html">About</a>
            <a href="{prefix}contact/index.html">Contact</a>
            <div class="menusocial"><a href="https://www.instagram.com/brenhameveryday/" target="_blank" rel="noopener" aria-label="Instagram">{IG_ICON}</a><a href="{FB_URL}" target="_blank" rel="noopener" aria-label="Facebook">{FB_ICON}</a></div>
            <a class="btn menusub" href="https://brenhameveryday.beehiiv.com/subscribe" target="_blank" rel="noopener">Get it every Wednesday morning</a>
          </div>
        </details>
      </nav>
      <p class="over" id="over" hidden></p>
    </div>
    <header class="mast">
      <a class="logo" href="{prefix}index.html" aria-label="Brenham Every Day home"><span class="s">every</span><span class="b">BRENHAM</span><span class="s">day</span></a>{sleigh_svg() if christmas else ''}
      <p class="sub">The best of what's happening {'this Christmas season' if christmas else ('every week' if weekly else 'this weekend')} in and around Brenham</p>
      {issue_line}
    </header>
  </div>
  {'' if slim else '<div class="scene">' + scene(pumpkins=pumpkins and not thanks, spooky=spooky, christmas=christmas, thanks=thanks) + '</div>'}
</div>
<main class="wrap">
  {TG_TOP if (thanks or christmas) and not slim else ''}
{body}
  <footer>
    <h2>Never miss <span class="s">a weekend</span></h2>
    {'' if slim else footer_signup(form=not (thanks or christmas))}
    <div class="follow">
      <h3>Follow along</h3>
      <div class="follow-row"><a class="btn ghost" href="https://www.instagram.com/brenhameveryday/" target="_blank" rel="noopener">{IG_ICON}Instagram</a><a class="btn ghost" href="{FB_URL}" target="_blank" rel="noopener">{FB_ICON}Facebook</a></div>
    </div>
    <p>We check every pick against the venue or event page before it goes out, but plans change, especially with Texas weather. Double-check before you load up the truck.</p>
    <p>Covering Brenham and towns within about 30 miles, including Chappell Hill, Burton, Independence, Washington, Round Top, Bellville, Somerville, Hempstead and Navasota. Follow along on <a href="https://www.instagram.com/brenhameveryday/" target="_blank" rel="noopener">Instagram</a> and <a href="{FB_URL}" target="_blank" rel="noopener">Facebook</a>.</p>
    <p>Hosting something? <a href="{prefix}contact/index.html?topic=event">Send us your event</a>.</p>
    <p class="love">I love Brenham, yes I do. I love Brenham, how &rsquo;bout you?</p>
    {'<p class="wild"><img src="' + prefix + 'img/bouquet.png" alt="" width="72" height="86">Made in wildflower country</p>' if SHOW_WILD else ''}
    <p class="copy">&copy; 2026 Brenham Every Day. All rights reserved. <a href="{prefix}about/index.html#how-we-pick">Our picks are never for sale &middot; How we pick</a> &middot; <a href="{prefix}privacy/index.html">Privacy</a></p>
  </footer>
</main>
<script>
(function () {{
  var issues = {data}, cur = "{cur}", prefix = "{prefix}";
  if (!cur) return;
  var today = new Intl.DateTimeFormat("en-CA", {{ timeZone: "America/Chicago" }}).format(new Date());
  var me = issues.filter(function (i) {{ return i.slug === cur; }})[0];
  var live = issues.filter(function (i) {{ return !i.draft; }});
  var newest = live[live.length - 1];
  var status = document.getElementById("status"), over = document.getElementById("over");
  if (today > me.end) {{
    status.textContent = "Past issue";
    var next = issues.filter(function (i) {{ return i.end >= today && !i.draft; }})[0] || newest;
    if (next && next.slug !== cur) {{
      over.innerHTML = 'This weekend is over. <a href="' + prefix + next.slug + '/index.html">Newest issue: ' + next.label.replace(/, \\d{{4}}$/, "") + "</a>";
    }} else {{
      over.textContent = "This weekend is over. A new issue is on the way.";
    }}
    over.hidden = false;
  }} else if (today < me.start) {{
    status.textContent = "Coming up";
  }}
}})();
</script>
<script>
(function () {{
  var cards = document.querySelectorAll("article.card[data-f]");
  if (!cards.length) return;
  var opts = [["all","All picks"],["order","Order ahead"],["tday","Thanksgiving Day"],["kidsout","Kids out of school"],["giveback","Give back"],["shop","Shop small"],["kidevents","Kids events"],["santa","Santa"],["lights","Christmas lights"],["shopping","Shopping"],["nativity","Nativities"],["music","Music"],["kids","For kids"],["adults","For the adults"],["free","Free"],["outdoors","Outdoors"],["brenham","In Brenham"],["nearby","Nearby towns"]];
  var have = {{}};
  cards.forEach(function (c) {{ c.getAttribute("data-f").split(" ").forEach(function (t) {{ have[t] = 1; }}); }});
  var bar = document.createElement("div");
  bar.className = "filters"; bar.setAttribute("role", "group"); bar.setAttribute("aria-label", "Filter the picks");
  bar.innerHTML = '<p class="filters-title">Show me</p>';
  var row = document.createElement("div"); row.className = "filters-row"; bar.appendChild(row);
  var note = document.createElement("p"); note.className = "filters-note"; note.hidden = true; bar.appendChild(note);
  opts.forEach(function (o) {{
    if (o[0] !== "all" && !have[o[0]]) return;
    var b = document.createElement("button"); b.type = "button"; b.textContent = o[1]; b.setAttribute("data-k", o[0]);
    b.setAttribute("aria-pressed", o[0] === "all" ? "true" : "false");
    b.addEventListener("click", function () {{ apply(o[0]); }});
    row.appendChild(b);
  }});
  var first = document.getElementById("filters-here") || document.getElementById("weekend") || cards[0];
  first.parentNode.insertBefore(bar, first);
  // group each section heading with what follows it, up to the next h2
  var groups = [], g = null;
  // day sections may sit inside .dayblk wrappers (and past ones inside the "Already happened" box), so walk into those
  function walk(parent) {{
    Array.prototype.forEach.call(parent.children, function (el) {{
      if (el.classList.contains("dayblk") || el.classList.contains("pastin")) {{ walk(el); return; }}
      if (el.classList.contains("pastblk")) {{ var pi = el.querySelector(".pastin"); if (pi) walk(pi); return; }}
      if (el.tagName === "H2") {{ g = {{ head: [el], cards: [], past: !!el.closest(".pastblk") }}; groups.push(g); return; }}
      if (!g) return;
      if (el.matches("article.card[data-f]")) g.cards.push(el); else if (!g.cards.length) g.head.push(el);
    }});
  }}
  walk(document.querySelector("main"));
  function apply(k) {{
    row.querySelectorAll("button").forEach(function (b) {{ b.setAttribute("aria-pressed", b.getAttribute("data-k") === k ? "true" : "false"); }});
    var shown = 0;
    groups.forEach(function (gr) {{
      if (!gr.cards.length) return;
      var n = 0;
      gr.cards.forEach(function (c) {{
        var on = k === "all" || (" " + c.getAttribute("data-f") + " ").indexOf(" " + k + " ") > -1;
        c.hidden = !on; if (on) n++;
      }});
      gr.head.forEach(function (h) {{ if (!h.classList.contains("filters")) h.hidden = n === 0; }});
      if (!gr.past) shown += n;
    }});
    note.hidden = k === "all";
    note.textContent = k === "all" ? "" : shown + (shown === 1 ? " pick" : " picks") + " below. Tap All picks to see everything.";
  }}
}})();
</script>
<script>
(function () {{
  // weekend guide pages only (they have a Plan ahead section)
  var heads = document.querySelectorAll("main h2.dayh[id], main h2#ahead");
  var spot = document.getElementById("filters-here");
  if (heads.length < 3 || !spot || !document.getElementById("ahead")) return;
  var named = {{ season: "All season", order: "Order ahead", "break": "Thanksgiving break", give: "Give back", ahead: "Plan ahead" }};
  function short(h) {{
    if (named[h.id]) return named[h.id];
    var t = h.cloneNode(true); var w = t.querySelector(".wxs"); if (w) w.remove();
    t = t.textContent.trim();
    if (/^Thanksgiving Day/.test(t)) return "Thanksgiving Day";
    var m = t.match(/^[A-Za-z]+, ([A-Z][a-z]{{2}} \\d+)/); if (m) return m[1];
    return t.slice(0, 3);
  }}
  var nav = document.createElement("nav");
  nav.className = "jumpto"; nav.setAttribute("aria-label", "Jump to a section");
  nav.innerHTML = '<span class="jumpto-title">Jump to</span>';
  heads.forEach(function (h) {{
    var a = document.createElement("a"); a.href = "#" + h.id; a.textContent = short(h);
    a.addEventListener("click", function (e) {{ if (h.hidden) {{ e.preventDefault(); }} }});
    nav.appendChild(a);
  }});
  spot.parentNode.insertBefore(nav, spot);
}})();
</script>
<script>(function () {{ var t = new Intl.DateTimeFormat("en-CA", {{ timeZone: "America/Chicago" }}).format(new Date()); if (t > "{TDAY_END}") document.querySelectorAll(".special.tday, .tday-link").forEach(function (a) {{ a.remove(); }}); }})();</script>
<script>document.addEventListener("click", function (e) {{ var m = document.querySelector(".menu"); if (m && m.open && !m.contains(e.target)) m.open = false; }});</script>
<script>window.goatcounter = {{ path: function () {{ return location.pathname.replace(/index\\.html$/, "").replace(/([^/])$/, "$1/"); }}, referrer: function () {{ return /[?&]_bhlid=/.test(location.search) ? "Email (beehiiv)" : document.referrer; }} }};</script>
{'' if slim else popup_html(TODAY)}
<script>setTimeout(function () {{ document.querySelectorAll(".bhform").forEach(function (f) {{ if (!f.querySelector("iframe")) f.classList.add("nofrm"); }}); }}, 6000);</script>
<script data-goatcounter="https://brenhameveryday.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</body>
</html>
"""


def issues_published(issues):
    return [i for i in issues if not i.get("draft")] or issues


# Caroline 2026-12-02: past days drop off the top on their own and collect in a closed
# "Already happened" section below the remaining days. Done at build time (works without JS)
# and again in the browser each day (America/Chicago), so it stays right between deploys.
MONTHS = {m: n for n, m in enumerate(["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"], 1)}
WEEKDAYS = ["monday","tuesday","wednesday","thursday","friday","saturday","sunday"]
_DAYH = re.compile(r'\n?[ \t]*<h2 class="dayh"[^>]*>(.*?)</h2>', re.S)

def _day_end(label, year, start=None, end=None):
    """Last date a day heading covers, or None if it isn't a dated day (e.g. 'All season long')."""
    t = re.sub(r"<span.*?</span>", "", label, flags=re.S)
    t = re.sub(r"<[^>]+>", "", t).strip().lower()
    m = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:\s*(?:to|-|–|&ndash;)\s*(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+)?(\d{1,2}))?", t)
    if m:
        mon = MONTHS[(m.group(3) or m.group(1))[:3]]
        d = int(m.group(4) or m.group(2))
        return datetime.date(year, mon, d).isoformat()
    if start and end and t.split()[0:1] and t.split()[0] in WEEKDAYS and len(t.split()) == 1:
        wd = WEEKDAYS.index(t.split()[0])
        d = datetime.date.fromisoformat(start)
        while d.isoformat() <= end:
            if d.weekday() == wd:
                return d.isoformat()
            d += datetime.timedelta(days=1)
    return None

def fold_past(body, today, year=2026, start=None, end=None):
    """Wrap each dated day section in .dayblk[data-end] and move past ones into a closed
    'Already happened' box placed right after the last day section."""
    hs = list(_DAYH.finditer(body))
    if not hs:
        return body
    out, past, i, pos, last = [], [], 0, 0, None
    for k, h in enumerate(hs):
        e = _day_end(h.group(1), year, start, end)
        if e is None:
            continue
        # section runs to the next <h2 / <section or the end of the body
        nm = re.compile(r"<h2|<section").search(body, h.end())
        stop = nm.start() if nm else len(body)
        # keep the blank line/indent of the next heading outside the block
        while stop > h.end() and body[stop - 1] in " \t":
            stop -= 1
        out.append(body[pos:h.start()])
        blk = f'\n  <div class="dayblk" data-end="{e}">{body[h.start():stop]}</div>'
        if e < today:
            past.append(blk)
        else:
            out.append(blk)
        pos = stop
        last = len(out)
    if last is None:
        return body
    box = ('\n  <details class="pastblk"' + ('' if past else ' hidden') + '><summary>Already happened</summary>'
           '<div class="pastin">' + "".join(past) + '</div></details>\n')
    out.insert(last, box)
    out.append(body[pos:])
    return "".join(out)

PAST_JS = """<script>(function () {
  var box = document.querySelector(".pastblk"); if (!box) return;
  var t = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Chicago" }).format(new Date());
  var inner = box.querySelector(".pastin"), moved = false;
  document.querySelectorAll(".dayblk").forEach(function (b) {
    if (b.parentNode !== inner && b.getAttribute("data-end") < t) { inner.appendChild(b); moved = true; }
  });
  if (moved || inner.children.length) box.hidden = false;
})();</script>"""

def main():
    args = sys.argv[1:]
    drafts = "--drafts" in args
    global SHOW_SPOTLIGHTS
    SHOW_SPOTLIGHTS = True  # launched 2026-11-14
    today = datetime.date.today().isoformat()
    if "--today" in args:
        today = args[args.index("--today") + 1]
    global TODAY
    TODAY = today
    issues = [i for i in load_issues() if i["publish_on"] <= today or drafts]
    for i in issues:
        i["draft"] = i["publish_on"] > today
        i["past"] = i["end"] < today
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    shutil.copy(os.path.join(ROOT, "style.css"), OUT)
    shutil.copytree(os.path.join(ROOT, "fonts"), os.path.join(OUT, "fonts"))  # woff2 webfonts only
    shutil.copy(os.path.join(ROOT, "img", "favicon.ico"), OUT)
    if os.path.isdir(os.path.join(ROOT, "img")):
        shutil.copytree(os.path.join(ROOT, "img"), os.path.join(OUT, "img"),
                        ignore=None if SHOW_SPOTLIGHTS else shutil.ignore_patterns("spotlights"))
    open(os.path.join(OUT, "CNAME"), "w").write(DOMAIN + "\n")
    open(os.path.join(OUT, ".nojekyll"), "w").write("")
    for i in issues:
        title = f"Things to Do in Brenham, TX: {i['label']} | Brenham Every Day"
        desc = f"The best of what's happening in and around Brenham, TX, {i['range']}."
        d = os.path.join(OUT, i["slug"])
        os.makedirs(d)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(
            page(title, desc, "../", (i["body"] if i["past"] else fold_past(i["body"], today, int(i["start"][:4]), i["start"], i["end"])) + ("" if i["past"] else PAST_JS), issues, i, preview=i["draft"], pumpkins=i.get("scene_pumpkins", False), spooky=i.get("scene_spooky", False)))
    newest = issues_published(issues)[-1]
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(
        page("Things to Do in Brenham, TX with Kids This Weekend | Brenham Every Day", "Family-friendly things to do in Brenham, TX and nearby towns this weekend: events, kids' activities, free fun and more. A fresh list every Wednesday.", "", (newest["body"] if newest["past"] else fold_past(newest["body"], today, int(newest["start"][:4]), newest["start"], newest["end"]) + PAST_JS) + spot_teaser(""),
             issues, newest, preview=newest["draft"], pumpkins=newest.get("scene_pumpkins", False), spooky=newest.get("scene_spooky", False)))
    about = open(os.path.join(ROOT, "about.html"), encoding="utf-8").read()
    os.makedirs(os.path.join(OUT, "about"))
    open(os.path.join(OUT, "about", "index.html"), "w", encoding="utf-8").write(
        page("About Brenham Every Day", "Who we are and why we do this.", "../", about, issues))
    eat = open(os.path.join(ROOT, "eat-with-kids.html"), encoding="utf-8").read()
    os.makedirs(os.path.join(OUT, "eat-with-kids"))
    open(os.path.join(OUT, "eat-with-kids", "index.html"), "w", encoding="utf-8").write(
        page("Where to Eat with Kids", "The most family-friendly spots around Brenham, checked by real parents.", "../", eat, issues))
    ew = open(os.path.join(ROOT, "every-week.html"), encoding="utf-8").read()
    os.makedirs(os.path.join(OUT, "every-week"))
    open(os.path.join(OUT, "every-week", "index.html"), "w", encoding="utf-8").write(
        page("Weekly Things to Do in Brenham, TX | Brenham Every Day", "The regulars: storytimes, game nights and live music that happen every week in Brenham, TX.", "../", ew, issues, weekly=True))
    wk_rows = "".join(
        f'<article class="card mini"><a class="rowlink" href="../{i["slug"]}/index.html"><span class="rt">{html.escape(i["label"].rsplit(", ", 1)[0])}</span><span class="rn"><b>{html.escape(i["title"])}</b><small>{html.escape(i["range"])}</small></span></a></article>'
        for i in reversed(issues_published(issues)))
    wk_body = '<section class="intro"><h2 style="margin-top:40px">Past <span class="s">weekends</span></h2><p>Every weekend guide we have sent, newest first.</p></section>' + wk_rows
    os.makedirs(os.path.join(OUT, "weekends"))
    open(os.path.join(OUT, "weekends", "index.html"), "w", encoding="utf-8").write(
        page("Past Weekends in Brenham | Brenham Every Day", "Every weekend guide for Brenham, TX and nearby towns, newest first.", "../", wk_body, issues))
    privacy = open(os.path.join(ROOT, "privacy.html"), encoding="utf-8").read()
    os.makedirs(os.path.join(OUT, "privacy"))
    open(os.path.join(OUT, "privacy", "index.html"), "w", encoding="utf-8").write(
        page("Privacy Policy", "How Brenham Every Day handles your email and information.", "../", privacy, issues))
    contact = open(os.path.join(ROOT, "contact.html"), encoding="utf-8").read()
    os.makedirs(os.path.join(OUT, "contact"))
    open(os.path.join(OUT, "contact", "index.html"), "w", encoding="utf-8").write(
        page("Contact Us", "Send us your event, work with us, or just say hi.", "../", contact, issues))
    os.makedirs(os.path.join(OUT, "send-your-event"))
    open(os.path.join(OUT, "send-your-event", "index.html"), "w", encoding="utf-8").write(
        '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=../contact/?topic=event"><link rel="canonical" href="../contact/">')
    xmas = open(os.path.join(ROOT, "christmas.html"), encoding="utf-8").read()
    os.makedirs(os.path.join(OUT, "christmas"))
    open(os.path.join(OUT, "christmas", "index.html"), "w", encoding="utf-8").write(
        page("Christmas Events in Brenham, TX | Brenham Every Day", "Every Christmas event in and around Brenham, TX, all in one place: Santa, lights, markets, kids' activities and more.", "../", fold_past(xmas, today) + PAST_JS, issues, christmas=True))
    tg = open(os.path.join(ROOT, "thanksgiving.html"), encoding="utf-8").read()
    os.makedirs(os.path.join(OUT, "thanksgiving"))
    open(os.path.join(OUT, "thanksgiving", "index.html"), "w", encoding="utf-8").write(
        page("Thanksgiving in Brenham", "Thanksgiving meal pre-orders, things to do over Thanksgiving break, and ways to give back in and around Brenham, TX.", "../", fold_past(tg, today) + PAST_JS, issues, pumpkins=True, thanks=True))
    os.makedirs(os.path.join(OUT, "scorecard"))
    open(os.path.join(OUT, "scorecard", "index.html"), "w", encoding="utf-8").write(
        '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=../eat-with-kids/"><link rel="canonical" href="../eat-with-kids/">')
    build_spotlights(issues)
    build_guides(issues)
    build_subscribe(issues)
    print("built", [i["slug"] + (" (draft)" if i["draft"] else "") for i in issues], "newest:", newest["slug"])



GUIDES = [
    ("christmas/index.html", "xmas", "Christmas in Brenham", "Every Christmas event around Brenham in one place: Santa, lights, parades, nativities and more."),
    ("things-to-do-with-kids/index.html", "", "Things to do with kids", "Farms, parks, rainy-day spots and day trips around Brenham, with hours and prices, for babies through elementary school."),
    ("spotlights/index.html", "spot", "Local spotlights", "Small farms, makers and businesses around Brenham worth knowing."),
]


SUB_URL = "https://brenhameveryday.beehiiv.com/subscribe?utm_source=subscribe-page"


def build_subscribe(issues):
    """/subscribe: one-box signup page for bio links, DMs and Story stickers. Gift line runs through New Year's."""
    gift = False  # Holiday Guide retired Dec 30 2026
    head = ('<p class="kicker">Free for subscribers</p><h2>Get the Brenham Holiday Guide</h2>'
            '<p class="lede">Every Christmas book-it-now date, December day by day, plus Christmas break and New Year&rsquo;s, on three printable pages. Sign up and it lands in your inbox right away.</p>'
            if gift else
            '<h2>Get the weekend guide <span class="s">every Wednesday morning</span></h2>')
    body = ('<section class="subpage">' + head +
            bhform(SUB_URL) +
            '<p class="subnote"><b>Every Wednesday morning:</b> the best family things to do in and around Brenham, plus a few just for adults. One email a week.</p>'
            '<p class="subnote small">Like a friend who knows what&rsquo;s going on&hellip; for the most part.</p>'
            '<p class="subnote small"><a href="../index.html">See this weekend&rsquo;s guide</a></p></section>')
    os.makedirs(os.path.join(OUT, "subscribe"))
    open(os.path.join(OUT, "subscribe", "index.html"), "w", encoding="utf-8").write(
        page("Free Brenham Holiday Guide" if gift else "Sign up for Brenham Every Day", "Every Christmas book-it-now date, December day by day, Christmas break and New Year's on three printable pages. Free for subscribers." if gift else "The best family things to do in and around Brenham, every Wednesday morning.", "../", body, issues, og_img=("share-holiday-guide.jpg?v=2" if gift else None), slim=True))


def build_guides(issues):
    """Guides hub: one card per evergreen guide page."""
    cards = "".join(
        f'<a class="guide-card {cls}" href="../{href}"><span class="gtag">Guide</span><h4>{html.escape(name)}</h4><p>{html.escape(blurb)}</p><span class="go">Open the guide</span></a>'
        for href, cls, name, blurb in GUIDES)
    body = ('<section class="intro"><h2 style="margin-top:40px">Brenham <span class="s">guides</span></h2>'
            '<p>The good stuff that sticks around longer than a weekend. Save this page!</p>'
            f'<div class="guide-list">{cards}</div>'
            '<h3>Coming soon</h3>'
            '<p>Favorite playgrounds, rainy-day spots, coffee shops, and a new-to-Brenham guide. Got a favorite we should include? '
            '<a href="../contact/index.html">Tell us</a>.</p></section>')
    os.makedirs(os.path.join(OUT, "guides"))
    open(os.path.join(OUT, "guides", "index.html"), "w", encoding="utf-8").write(
        page("Family Guides for Brenham, TX | Brenham Every Day", "Seasonal and evergreen guides for families in and around Brenham, TX.", "../", body, issues, guides=True))


def spot_share(sp):
    """Crop the spotlight's thumb photo to a 1200x630 link-preview image; returns its path under img/."""
    from PIL import Image
    folder = sp["slug"].split("-")[0]
    src = os.path.join(ROOT, "img", "spotlights", folder, sp["thumb"])
    im = Image.open(src).convert("RGB")
    w, h = im.size; tw = min(w, int(h * 1200 / 630)); th = int(tw * 630 / 1200)
    left, top = (w - tw) // 2, (h - th) // 2
    im = im.crop((left, top, left + tw, top + th)).resize((1200, 630))
    out = os.path.join(OUT, "img", "spotlights", folder, "share.jpg")
    im.save(out, quality=85, optimize=True)
    return f"spotlights/{folder}/share.jpg?v=1"


def spot_teaser(prefix=""):
    """Small 'Local spotlight' card for the newest spotlight (homepage bottom)."""
    src = os.path.join(ROOT, "spotlights")
    spots = []
    for f in os.listdir(src):
        if f.endswith(".html"):
            raw = open(os.path.join(src, f), encoding="utf-8").read()
            spots.append(json.loads(raw[raw.index("<!--spot") + 8:raw.index("-->")]))
    if not spots:
        return ""
    sp = max(spots, key=lambda x: datetime.datetime.strptime(x["date"], "%b %d, %Y"))
    return (f'<section class="spot-teaser"><h2>Local <span class="s">spotlight</span></h2>'
            f'<a class="spot-card" href="{prefix}spotlights/{sp["slug"]}/index.html"><img src="{prefix}img/spotlights/{sp["slug"].split("-")[0]}/{sp["thumb"]}" alt="" loading="lazy">'
            f'<div><p class="kicker">{sp["town"]} · {sp["date"]}</p><h4>{sp["name"]}</h4><p>{sp["blurb"]}</p></div></a>'
            f'<p class="more-spots"><a href="{prefix}spotlights/index.html">See all our local spotlights</a></p></section>')


def build_spotlights(issues):
    """Local Spotlights: one page per spotlights/*.html (first line <!--spot {...} -->), plus a list page."""
    src = os.path.join(ROOT, "spotlights")
    spots = []
    for f in sorted(os.listdir(src)):
        if not f.endswith(".html"):
            continue
        raw = open(os.path.join(src, f), encoding="utf-8").read()
        meta = json.loads(raw[raw.index("<!--spot") + 8:raw.index("-->")])
        meta["body"] = raw[raw.index("-->") + 3:]
        spots.append(meta)
    spots.sort(key=lambda sp: datetime.datetime.strptime(sp["date"], "%b %d, %Y"))  # newest shows first
    os.makedirs(os.path.join(OUT, "spotlights"))
    for sp in spots:
        d = os.path.join(OUT, "spotlights", sp["slug"])
        os.makedirs(d)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(
            page(f"{sp['name']}: Local Spotlight", sp["blurb"], "../../", sp["body"], issues, og_img=spot_share(sp)))
    cards = "".join(
        f'<a class="spot-card" href="{sp["slug"]}/index.html"><img src="../img/spotlights/{sp["slug"].split("-")[0]}/{sp["thumb"]}" alt="" loading="lazy">'
        f'<div><p class="kicker">{sp["town"]} · {sp["date"]}</p><h4>{sp["name"]}</h4><p>{sp["blurb"]}</p></div></a>'
        for sp in reversed(spots))
    body = ('<section class="intro"><h2 style="margin-top:40px">Local <span class="s">spotlights</span></h2>'
            '<p>Every Thursday we shine a light on a small business, farm or maker around Brenham that we think you should know about. These are never ads, just places we love.</p>'
            f'<div class="spot-list">{cards}</div>'
            '<h3>Know a local business we should spotlight?</h3>'
            '<p><a href="../contact/index.html?topic=spotlight">Send us a message</a> and tell us about them.</p></section>')
    open(os.path.join(OUT, "spotlights", "index.html"), "w", encoding="utf-8").write(
        page("Local Spotlights", "Small businesses, farms and makers around Brenham worth knowing.", "../", body, issues))

# Caroline 2026-12-02: never show "Price not listed/posted" on the site. When a price
# is unknown, leave it off. This pass scrubs every built page so it can't come back.
_NP = r"[Pp]rices? (?:not|un)\s?(?:listed|posted)(?: yet)?"
# Taxi Driver's lowercase r reads like a c ("Bcenham"), and the font has no alternate r.
# Script words that contain an r get a readable italic instead (Editor 2026-12-06).
def script_r_fix(h):
    return re.sub(r'<span class="s">([^<]*[rR][^<]*)</span>', r'<span class="s s-r">\1</span>', h)

def scrub_prices(h):
    h = re.sub(r"\s*·\s*" + _NP + r"(?=</small>)", "", h)
    h = re.sub(r"<(b|span)>" + _NP + r"</\1>", "", h)
    h = re.sub(r"<(b|span)>" + _NP + r"\s*[,·]\s*(\w)", lambda m: "<%s>%s" % (m.group(1), m.group(2).upper()), h)
    return h

def scrub_all():
    for root, _, files in os.walk(OUT):
        for f in files:
            if f.endswith(".html"):
                fp = os.path.join(root, f)
                h = open(fp, encoding="utf-8").read()
                h2 = scrub_prices(h)  # r auto-swap removed: Caroline keeps Taxi Driver r as is (2026-12-06)
                if h2 != h:
                    open(fp, "w", encoding="utf-8").write(h2)

def seo_files(base=None):
    """canonical link on every real page + sitemap.xml + robots.txt (skips redirects and noindex pages).
    Also run on the deployed repo root (python3 source/build.py --seo .) so pages added outside this
    generator (break + NYE pages) are included."""
    base = base or OUT
    urls = []
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in ("source", "fonts", "img", ".git", "public")]
        if "index.html" not in files:
            continue
        fp = os.path.join(root, "index.html")
        h = open(fp, encoding="utf-8").read()
        if 'http-equiv="refresh"' in h or 'name="robots"' in h or "<title>" not in h:
            continue
        rel = os.path.relpath(root, base).replace(os.sep, "/")
        url = f"https://{DOMAIN}/" + ("" if rel == "." else rel + "/")
        if 'rel="canonical"' not in h:
            h = h.replace("</title>", f'</title>\n<link rel="canonical" href="{url}">', 1)
            open(fp, "w", encoding="utf-8").write(h)
        urls.append(url)
    urls.sort(key=lambda u: (u.count("/"), u))
    sm = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"  <url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    open(os.path.join(base, "sitemap.xml"), "w", encoding="utf-8").write(sm)
    open(os.path.join(base, "robots.txt"), "w", encoding="utf-8").write(f"User-agent: *\nAllow: /\n\nSitemap: https://{DOMAIN}/sitemap.xml\n")

if __name__ == "__main__":
    if "--seo" in sys.argv:  # post-deploy pass over the repo root
        seo_files(os.path.abspath(sys.argv[sys.argv.index("--seo") + 1]))
    else:
        main()
        scrub_all()
        seo_files()
