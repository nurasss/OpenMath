// Linux, Node 22+, Playwright. Always uses a new temporary project.
const { chromium } = require('playwright')
const { spawn, execFileSync } = require('node:child_process')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { once } = require('node:events')
const { setTimeout: delay } = require('node:timers/promises')

async function main() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'openmath-perf-'))
  execFileSync('python3', ['-c', `import sys
from pathlib import Path
from storage import Store
Store(Path(sys.argv[1]) / "project").save(dict(cells=[], runs=[], precision=6))`, dir])
  const start = performance.now()
  const server = spawn('python3', ['app.py', '--port', '8879', '--data', dir],
    {stdio:['ignore','pipe','inherit']})
  let browser
  try {
    const [buffer] = await once(server.stdout, 'data', {signal:AbortSignal.timeout(5000)})
    const url = buffer.toString().trim()
    if(url !== 'http://127.0.0.1:8879') throw Error(url)
    browser = await chromium.launch({ executablePath:process.env.CHROME })
    const context = await browser.newContext({viewport:{width:1920,height:1080}})
    const cdp = await browser.newBrowserCDPSession()
    const errors = []
    async function open(){
      const page = await context.newPage()
      page.setDefaultTimeout(8000)
      page.on('pageerror', err=>errors.push(err.message))
      await page.goto(url)
      await page.locator('#status').filter({hasText:'Сохранено'}).waitFor()
      return page
    }
    async function memory(){
      await delay(500)
      const {processInfo} = await cdp.send('SystemInfo.getProcessInfo')
      let total = 0
      for(const {id} of [...processInfo,{id:server.pid}]){
        const data = fs.readFileSync('/proc/'+id+'/smaps_rollup','utf8')
        total += Number(data.match(/^Pss:\s+(\d+)/m)[1])
      }
      return total
    }
    console.log(browser.version(),os.release(),os.cpus()[0].model,os.totalmem())
    const first = await open()
    console.log('cold ms', performance.now()-start)
    const times = await first.evaluate(async()=>{
      const frame = ()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
      const times = []
      for(let i=0;i<33;i++){
        const start = performance.now()
        document.querySelector('#add').click()
        await frame()
        if(!document.querySelector('#rows input:focus')) throw Error('No input')
        times.push(performance.now()-start)
        document.querySelector('#rows button').click()
        await frame()
      }
      return times
    })
    console.log('feedback p95 ms',times.slice(3).sort((a,b)=>a-b)[28])
    await first.close()
    let base
    for(let i=1;i<=50;i++){
      await (await open()).close()
      if(i%10===0){
        const kb = await memory()
        base ??= kb
        console.log(i,kb,(kb/base-1)*100)
      }
    }
    if(errors.length) throw Error(errors.join(', '))
  } finally {
    server.kill()
    await browser?.close()
    fs.rmSync(dir,{recursive:true,force:true})
  }
}
main().catch(err=>{console.error(err); process.exitCode=1})
