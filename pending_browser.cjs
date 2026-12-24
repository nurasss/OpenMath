const { chromium } = require("playwright");
const { spawn, execFileSync } = require("node:child_process");
const { once } = require("node:events");
const { mkdtempSync, rmSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join } = require("node:path");
const assert = require("node:assert/strict");

async function scenario(browser, code) {
  const dir = mkdtempSync(join(tmpdir(), "om-pending-"));
  let server;
  try {
    const op = execFileSync("python3", ["-c", `
import sys, sqlite3
from pathlib import Path
from test_pending import Pending
fixture=Pending()
try:
    fixture.setUp()
    if sys.argv[2]=="404":
        fixture.step(404,10)
        fixture.step(404,950)
    else:
        fixture.step(422,10)
    db=sqlite3.connect(Path(sys.argv[1])/"api.sqlite")
    fixture.db.backup(db)
    db.close()
    print(fixture.op)
finally:
    fixture.doCleanups()
`,dir,String(code)],{encoding:"utf8"}).trim();
    server=spawn("python3",["app.py","--data",dir,"--port","0"],{stdio:["ignore","pipe","inherit"]});
    const [line]=await once(server.stdout,"data");
    const url=line.toString().trim();
    const page=await browser.newPage();
    page.setDefaultTimeout(10000);
    await page.goto(url);
    await page.click("#outbox");
    await page.locator("#vbody").getByText("test-trace",{exact:false}).first().waitFor();
    const click=name=>page.getByRole("button",{name,exact:true}).click();
    if(code===404){
      await click("Повторить проверку по ID");
      await page.getByText("Ожидается ответ",{exact:true}).waitFor();
    }else{
      await click("Сохранить отдельно");
      await page.locator("#vbody pre").filter({hasText:"held"}).waitFor();
      await click("Отложенные команды");
      await page.getByText(/Отложено без опроса/).waitFor();
    }
    const reply=await page.request.get(url+"/v1/operations/"+op);
    assert.equal(reply.status(),code===404?202:200);
    assert.equal((await reply.json()).status,code===404?"pending":"held");
    await page.close();
    console.log("PASS",code,browser.version());
  } finally {
    if(server){server.kill(); await once(server,"exit");}
    rmSync(dir,{recursive:true,force:true});
  }
}
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME});
 try{for(const code of [404,422])await scenario(browser,code);}
 finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
