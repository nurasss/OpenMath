"""Run against the installed Firefox in an isolated disposable test profile."""

import json
from pathlib import Path
from queue import Queue
from subprocess import Popen, check_output
from tempfile import TemporaryDirectory
from threading import Thread

import app

DRIVER = """
;(async()=>{
 const get=s=>document.querySelector(s)
 const check=async (f,name)=>{
    for(let i=0;i<200;i++) {
      if(f()) return
      await new Promise(resolve=>setTimeout(resolve,50))
    }
    throw Error(name+' '+get('#status').innerText)
 }
 const verify=(s,t)=>check(()=>get(s)?.textContent.includes(t),t)
 const edit=v=>{
    const f=get('#rows tr td:nth-child(2) input')
    f.focus()
    f.value=v
    f.dispatchEvent(new Event('input',{bubbles:true}))
 }
 const click=s=>get(s).click()
 let result
 try {
    await verify('#rows','6000 мм²')
    await verify('#rows','120 мм')
    click('#run')
    await check(()=>get('#history button'),'first run')
    edit('0,15 м')
    await verify('#rows','7500 мм²')
    click('#run')
    await check(()=>get('#history button:nth-child(2)'),'second run')
    click('#history button')
    click('#repeat')
    await verify('#message','Совпадает')
    click('#offer')
    await verify('#message','150 mm')
    click('#message button:nth-of-type(2)')
    await verify('#message','Отклонено · 0 mm')
    get('#detail').close()
    edit('12 с')
    await check(()=>get('#run').disabled&&document.querySelectorAll('.error').length>=2,'N01')
    result='PASS'
 } catch (e) {
    result=String(e)
 }
 await fetch('/test-result',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({result,agent:navigator.userAgent})})
})()
"""


def main():
    version = check_output(["firefox", "--version"], text=True).strip()
    report: Queue[dict] = Queue()

    class TestHandler(app.Handler):
        def route(self):
            if self.command == "GET" and self.path == "/":
                content = (app.WEB / "index.html").read_bytes()
                return self.send(
                    content + b'<script src="/driver.js"></script>',
                    mime="text/html; charset=utf-8",
                )
            if self.command == "GET" and self.path == "/driver.js":
                return self.send(DRIVER.encode(), mime="text/javascript; charset=utf-8")
            if self.command == "POST" and self.path == "/test-result":
                n = min(int(self.headers["Content-Length"]), 4096)
                data = json.loads(self.rfile.read(n))
                self.send({})
                report.put(data)
                return
            super().route()

    with (
        TemporaryDirectory() as temp,
        app.ThreadingHTTPServer(("127.0.0.1", 0), TestHandler) as server,
    ):
        app.root = Path(temp)
        app.store = app.Store(app.root / "project")
        profile = app.root / "profile"
        profile.mkdir()
        Thread(target=server.serve_forever, daemon=True).start()
        proc = Popen(
            [
                "firefox",
                "--headless",
                "--no-remote",
                "--profile",
                str(profile),
                f"http://127.0.0.1:{server.server_port}/",
            ]
        )
        try:
            info = report.get(timeout=75)
            print(version, info)
            if info["result"] != "PASS" or "Firefox/" not in info["agent"]:
                raise RuntimeError("Firefox test failed")
        finally:
            proc.terminate()
            proc.wait(timeout=15)
            server.shutdown()


if __name__ == "__main__":
    main()
