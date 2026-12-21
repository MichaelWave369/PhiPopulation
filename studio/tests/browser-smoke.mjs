/** Actual Chromium E2E; start the loopback server before running. */
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import assert from 'node:assert/strict';
const require = createRequire(import.meta.url);
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const url = process.env.STUDIO_URL || 'http://127.0.0.1:8769/';
const browser = await chromium.launch({executablePath:process.env.CHROMIUM_BINARY||undefined,args:['--no-sandbox']});
const requests=[];
try {
  for (const width of [390,1280]) {
    const context=await browser.newContext({viewport:{width,height:900},acceptDownloads:true});
    const page=await context.newPage();
    page.on('request',r=>requests.push(r.url()));
    await page.goto(url);
    await page.getByRole('button',{name:'Start world',exact:true}).click();
    await page.getByRole('heading',{name:'Population atlas'}).waitFor();
    await page.getByText('27 of 27 participants').waitFor();
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    assert.match(await page.locator('h1').evaluate(e=>getComputedStyle(e).fontFamily), /system-ui/);
    const locator=page.getByRole('searchbox');
    await locator.fill('no-such-member'); await page.getByText('0 of 27 participants').waitFor();await locator.clear();
    await page.getByRole('button',{name:'Step once'}).focus();
    await page.keyboard.press('Enter');
    await page.getByRole('status').filter({hasText:'Tick 1'}).waitFor();
    await page.getByRole('button',{name:'Run five ticks'}).click();
    await page.getByRole('status').filter({hasText:'Tick 6'}).waitFor();
    await page.getByRole('button',{name:'Timeline',exact:true}).click();
    await page.getByRole('heading',{name:'Rule timeline'}).waitFor();
    await page.getByRole('button',{name:'Fork world'}).click();
    await page.getByText('This is a fork.',{exact:false}).waitFor();
    await page.getByRole('button',{name:'Agreements',exact:true}).click();
    await page.getByText('Genesis 150; available 150; reserved 0.',{exact:false}).waitFor();
    await page.getByRole('cell',{name:'refused',exact:true}).waitFor();
    await page.getByRole('button',{name:'Institutions',exact:true}).click();
    await page.getByRole('cell',{name:'adverse-overhead',exact:true}).waitFor();
    await page.getByRole('button',{name:'Evidence',exact:true}).click();
    const [download]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'Export snapshot'}).click()]);
    const bytes=await readFile(await download.path());
    const decoded=JSON.parse(bytes);assert.equal(decoded.body.tick,6);
    await page.locator('input[type=file]').setInputFiles({name:'bad.json',mimeType:'application/json',buffer:Buffer.from('{}')});
    await page.getByRole('alert').getByText('bundle integrity check failed').waitFor();
    await page.locator('input[type=file]').setInputFiles({name:'good.json',mimeType:'application/json',buffer:bytes});
    await page.getByRole('status').filter({hasText:'Tick 6'}).waitFor();
    await page.getByText(decoded.body.state_sha256,{exact:true}).waitFor();
    await page.reload();
    await page.getByRole('button',{name:'Reopen last world',exact:true}).click();
    await page.getByRole('status').filter({hasText:'Tick 6'}).waitFor();
    await page.getByRole('button',{name:'Atlas',exact:true}).click();
    if(process.env.SHOTS)await page.screenshot({path:process.env.SHOTS+'/studio-'+width+'.png',fullPage:true});
    await context.close();
  }
  assert.equal(requests.every(r=>new URL(r).origin===new URL(url).origin),true);
  console.log('Chromium desktop + 390px: navigation, keyboard, real ticks, fork, refusal, adverse outcome, exact snapshot recovery and no off-origin requests passed.');
} finally {await browser.close();}
