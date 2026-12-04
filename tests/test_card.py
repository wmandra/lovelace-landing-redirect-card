"""Browser tests for landing-redirect-card (stubbed hass, headless Chromium).

Run: python tests/test_card.py
"""
import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

JS = (Path(__file__).resolve().parent.parent / "lovelace-landing-redirect-card.js").read_text()

# Each scenario runs in the page at a given URL and returns what it observed.
SCENARIO = """async(sc)=>{
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const events=[];
  window.addEventListener('location-changed',e=>events.push([location.pathname+location.search,e.detail.replace]));
  const host=document.createElement('div');document.body.appendChild(host);
  if(sc.wrap==='hidden')host.hidden=true;
  if(sc.root_edit){const r=document.createElement('hui-root');r.lovelace={editMode:true};document.body.appendChild(r)}
  if(sc.dialog){document.body.appendChild(document.createElement('hui-dialog-edit-card'))}
  const e=document.createElement('landing-redirect-card');
  host.appendChild(e);
  let err=null;
  try{e.setConfig(sc.config)}catch(x){err=x.message}
  if(err)return{err};
  e.hass={states:{}};
  if(sc.hass_updates){for(let i=0;i<sc.hass_updates;i++){e.hass={states:{}};await sleep(20)}}
  await sleep(sc.wait||250);
  const out={path:location.pathname,events:[...events]};
  if(sc.unhide){host.hidden=false;for(let t=0;t<sc.unhide;t+=50){e.hass={states:{}};await sleep(50)}await sleep(250);out.after_unhide={path:location.pathname,events:events.length}}
  const note=e.shadowRoot.querySelector('.note');
  out.note={hidden:note.hidden,text:note.textContent};
  out.height=e.getBoundingClientRect().height;
  return out}"""

META = """()=>{
  const C=customElements.get('landing-redirect-card');
  return{
    registered:window.customCards.some(c=>c.type==='landing-redirect-card'),
    fields:C.getConfigForm().schema.map(s=>s.name),
    stub:C.getStubConfig(),
    size:document.createElement('landing-redirect-card').getCardSize(),
    grid:document.createElement('landing-redirect-card').getGridOptions(),
    configErrors:[undefined,{},{redirect_url:''},{redirect_url:7},{redirect_url:'/x',redirect_delay:-1},{redirect_url:'/x',redirect_delay:'abc'}].map(c=>{try{document.createElement('landing-redirect-card').setConfig(c);return null}catch(x){return x.message}})
  }}"""

CASES = [
    # name, url, scenario, check(result) -> expected description
    ("no trailing slash", "/lovelace-debug", {"config": {"redirect_url": "/lovelace-debug/rooms"}}),
    ("trailing slash", "/lovelace-debug/", {"config": {"redirect_url": "/lovelace-debug/rooms"}}),
    ("view path", "/lovelace-debug/start", {"config": {"redirect_url": "/lovelace-debug/rooms"}}),
    ("view path, trailing slash", "/lovelace-debug/start/", {"config": {"redirect_url": "/lovelace-debug/rooms"}}),
    ("other dashboard, no leading slash", "/lovelace-debug/start", {"config": {"redirect_url": "other/rooms/"}}),
]


async def run(browser, url, sc):
    page = await browser.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
    await page.route("http://x.test/**", lambda r: r.fulfill(body="<html><body></body></html>", content_type="text/html"))
    await page.goto("http://x.test" + url)
    await page.add_script_tag(content=JS)
    res = await page.evaluate(SCENARIO, sc)
    await page.close()
    return res, errs


async def main():
    fails = []

    def eq(name, got, want):
        if got != want:
            fails.append(f"{name}: got {got!r}, want {want!r}")

    async with async_playwright() as p:
        b = await p.chromium.launch()

        for name, url, sc in CASES:
            r, errs = await run(b, url, sc)
            target = "/" + sc["config"]["redirect_url"].strip("/")
            eq(f"redirect from {name}", [r["path"], r["events"]], [target, [[target, True]]])
            eq(f"{name}: no page errors", errs, [])

        r, _ = await run(b, "/d/start", {"config": {"redirect_url": "/d/rooms", "redirect_delay": 400}, "wait": 200})
        eq("delay: not yet", [r["path"], len(r["events"])], ["/d/start", 0])
        r, _ = await run(b, "/d/start", {"config": {"redirect_url": "/d/rooms", "redirect_delay": 100}, "wait": 400})
        eq("default delay: redirected", r["path"], "/d/rooms")
        r, _ = await run(b, "/d/start", {"config": {"redirect_url": "/d/rooms", "redirect_delay": 0}, "wait": 100})
        eq("zero delay", r["path"], "/d/rooms")

        r, _ = await run(b, "/d/start", {"config": {"redirect_url": "/d/rooms"}, "hass_updates": 15, "wait": 300})
        eq("one redirect despite many hass updates", len(r["events"]), 1)

        for cur in ("/d/rooms", "/d/rooms/"):
            r, _ = await run(b, cur, {"config": {"redirect_url": "d/rooms/"}, "wait": 300})
            eq(f"no redirect when already at target ({cur})", [r["path"], len(r["events"])], [cur, 0])

        r, _ = await run(b, "/d/start?edit=1", {"config": {"redirect_url": "/d/rooms"}, "wait": 300})
        eq("no redirect with ?edit=1", [r["path"], len(r["events"])], ["/d/start", 0])
        eq("edit note shown", [r["note"]["hidden"], "/d/rooms" in r["note"]["text"], "100 ms" in r["note"]["text"]], [False, True, True])
        r, _ = await run(b, "/d/start", {"config": {"redirect_url": "/d/rooms"}, "root_edit": True, "wait": 300})
        eq("no redirect with lovelace editMode", len(r["events"]), 0)
        r, _ = await run(b, "/d/start", {"config": {"redirect_url": "/d/rooms"}, "dialog": True, "wait": 300})
        eq("no redirect with card editor open", len(r["events"]), 0)

        r, _ = await run(b, "/d/start", {"config": {"redirect_url": "/d/rooms"}, "wait": 300})
        eq("note hidden outside edit mode", r["note"]["hidden"], True)
        eq("takes no space outside edit mode", r["height"], 0)

        r, _ = await run(b, "/d/start", {"config": {"redirect_url": "/d/rooms"}, "wrap": "hidden", "wait": 400, "unhide": 1400})
        eq("hidden card does not redirect", [r["path"], len(r["events"])], ["/d/start", 0])
        eq("redirects once it becomes visible", [r["after_unhide"]["path"], r["after_unhide"]["events"]], ["/d/rooms", 1])

        page = await b.new_page()
        await page.route("http://x.test/**", lambda r: r.fulfill(body="<html><body></body></html>", content_type="text/html"))
        await page.goto("http://x.test/d/start")
        await page.add_script_tag(content=JS)
        r = await page.evaluate("""async()=>{
          const e=document.createElement('landing-redirect-card');document.body.appendChild(e);
          e.setConfig({redirect_url:'/d/rooms',redirect_delay:200});e.hass={states:{}};
          e.remove();await new Promise(r=>setTimeout(r,500));return location.pathname}""")
        eq("removed card never redirects", r, "/d/start")
        meta = await page.evaluate(META)
        await page.close()
        await b.close()

    eq("registered in card picker", meta["registered"], True)
    eq("editor fields", meta["fields"], ["redirect_url", "redirect_delay"])
    eq("stub config", meta["stub"], {"redirect_url": "", "redirect_delay": 100})
    eq("card size", meta["size"], 0)
    eq("grid options", meta["grid"], {"columns": "full", "rows": "auto"})
    eq("config errors", meta["configErrors"], [
        "landing-redirect-card: 'redirect_url' is required.",
        "landing-redirect-card: 'redirect_url' is required.",
        "landing-redirect-card: 'redirect_url' is required.",
        "landing-redirect-card: 'redirect_url' is required.",
        "landing-redirect-card: 'redirect_delay' must be 0 or more (milliseconds).",
        "landing-redirect-card: 'redirect_delay' must be 0 or more (milliseconds).",
    ])

    for f in fails:
        print("FAIL", f)
    print("OK" if not fails else f"{len(fails)} failure(s)")
    return 1 if fails else 0


sys.exit(asyncio.run(main()))
