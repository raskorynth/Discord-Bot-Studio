"""Drives the real UI in headless Chrome with a fake Android bridge and takes screenshots."""
import json, pathlib, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent / "app/src/main/assets"
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/shots"); OUT.mkdir(exist_ok=True)
catalog = json.loads((ROOT / "modules/catalog.json").read_text())
MOCK = """
window.calls=[]; const files={'main.py':%s,'botkit.py':'x = 1\\n','requirements.txt':'','config.json':'{}','modules/welcome.py':''};
let projects=['MyBot'], config={modules:{welcome:{}}}, secrets=[];
window.Native={call(id,method,raw){const a=JSON.parse(raw); calls.push([method,a]); let r=null;
 if(method==='state') r={projects,unrestricted:false,android:'15',now:1000,slots:[{project:'MyBot',state:'online',user:'TestBot#0',guilds:2,cpu:1,mem:84,since:400}]};
 if(method==='files') r=Object.keys(files).map(path=>({path,dir:false}));
 if(method==='read') r=files[a.path]??''; if(method==='write') files[a.path]=a.content;
 if(method==='check') r=a.code.includes('def (')?JSON.stringify({line:1,col:5,message:'invalid syntax'}):'';
 if(method==='catalog') r=%s; if(method==='config') r=JSON.parse(JSON.stringify(config)); if(method==='saveConfig') config=a.config;
 if(method==='secrets') r=secrets; if(method==='setSecret') secrets=[a.name];
 if(method==='log') r='[studio] Online as TestBot in 2 server(s)\\n';
 setTimeout(()=>window.__reply(id,{ok:r}),5);}};
""" % (json.dumps((ROOT / "template/main.py").read_text()), json.dumps(catalog))

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--allow-file-access-from-files"])
    page = browser.new_page(viewport={"width": 390, "height": 780}, device_scale_factor=1)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.add_init_script(MOCK)
    page.goto((ROOT / "web/index.html").as_uri())
    shot = lambda n: (page.wait_for_timeout(500), page.screenshot(path=str(OUT / f"{n}.png")))
    def nav(label):
        if label in ("RPC", "Settings"):
            page.locator("#more").click()
            page.locator("#sheet button", has_text=label).click()
        else:
            page.locator("#nav button", has_text=label).click()
    page.wait_for_selector("text=bots running"); shot("1dashboard")
    nav("Editor"); page.wait_for_selector(".cm-content")
    page.locator(".cm-content").click(); page.keyboard.press("Control+End"); page.keyboard.type("\ninteraction.resp")
    page.wait_for_selector(".cm-tooltip-autocomplete"); shot("2editor"); page.keyboard.press("Escape")
    page.keyboard.press("Control+Home"); page.keyboard.type("def (\n")
    page.wait_for_selector(".cm-lint-marker-error", timeout=5000)
    assert any(m == "write" for m, _ in page.evaluate("calls"))
    nav("Modules"); page.wait_for_selector("text=Welcome & Goodbye"); shot("3modules")
    page.get_by_role("button", name="Settings").first.click(); page.wait_for_selector("#modal.on")
    assert "[object" not in page.inner_text("#modal") and page.locator("#modal input, #modal textarea").count() == 3
    page.locator("#modal").get_by_role("button", name="Save").click()
    nav("RPC"); page.locator("main input").first.fill("with slash commands"); shot("4rpc")
    page.get_by_role("button", name="Apply").click()
    page.get_by_role("button", name="Personal RPC").click(); page.wait_for_selector("text=Design and export only"); shot("5personal")
    assert "[object" not in page.inner_text("main") and page.locator("main input").count() == 11
    page.get_by_role("button", name="Export desktop script").click()
    nav("Console"); page.locator(".console-input input").fill("pip list"); page.keyboard.press("Enter"); shot("6console")
    nav("Settings"); page.locator("input[type=password]").fill("abc.def.ghi"); page.get_by_role("button", name="Save secret").click()
    page.wait_for_selector("text=DISCORD_TOKEN"); shot("7settings")
    methods = {m for m, _ in page.evaluate("calls")}
    assert {"check", "saveConfig", "exec", "setSecret", "saveText"} <= methods, methods
    assert not errors, errors
    print("ok   UI flows, no script errors")
