const {chromium} = require('playwright');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const fs = require('node:fs/promises');
(async()=>{
  const root=path.resolve(__dirname,'..');
  await fs.mkdir(path.join(root,'tmp/slides'),{recursive:true});
  const browser=await chromium.launch({headless:true,...(process.env.DEMO_BROWSER?{executablePath:process.env.DEMO_BROWSER}:{})});
  const page=await browser.newPage({viewport:{width:1380,height:800}});
  await page.goto(pathToFileURL(path.join(root,'docs/presentation.html')).href);
  const slideCount=await page.locator('.slide').count();
  for(let i=0;i<slideCount;i++){
    await page.evaluate(n=>show(n),i);
    await page.evaluate(()=>document.fonts.ready);
    await page.waitForTimeout(150);
    const slide=page.locator('.slide.active');
    const over=await slide.evaluate(s=>[...s.querySelectorAll('h1,h2,h3,p,li,table,.source')].filter(e=>{const r=e.getBoundingClientRect(),b=s.getBoundingClientRect();return r.right>b.right||r.bottom>b.bottom||r.left<b.left||r.top<b.top}).map(e=>e.textContent));
    if(over.length) throw Error(`Slide ${i+1} overflow: ${over}`);
    await slide.screenshot({path:path.join(root,`tmp/slides/slide-${i+1}.png`)});
  }
  const outputName=process.env.PRESENTATION_OUTPUT || 'presentation-defense.pdf';
  await page.pdf({path:path.join(root,'docs',outputName),printBackground:true,preferCSSPageSize:true});
  await browser.close();
  console.log(`${slideCount} presentation slides rendered; no content outside slide bounds`);
})().catch(e=>{console.error(e);process.exit(1)});
