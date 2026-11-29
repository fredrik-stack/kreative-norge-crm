import {test,expect} from '@playwright/test';
import {writeFileSync} from 'node:fs';
const live=process.env.IMAGE_CONFIRMATION_LIVE_E2E==='synthetic-only';
test('actual synthetic approval, public afterwork and perceived browser wait',async({page},testInfo)=>{
 test.skip(!live,'Explicit isolated local API/PG16 with in-process anchor only');
 await page.goto('http://127.0.0.1:4174/organizations');await page.getByRole('textbox',{name:'Brukernavn'}).fill('workflow-user');await page.getByLabel('Passord',{exact:true}).fill('synthetic-image-only');await page.getByRole('button',{name:'Logg inn',exact:true}).click();
 await expect(page.locator('.editor-card-grid').getByRole('button',{name:'Synthetic PUBLIC actor'})).toBeVisible();await page.locator('.editor-card-grid').getByRole('button',{name:'Synthetic PUBLIC actor'}).click();await page.getByRole('dialog').getByRole('button',{name:'Rediger',exact:true}).click();await page.locator('summary').filter({hasText:'Endre bilde'}).click();
 const entries:{approval_ms:number;completion_ms:number;state_ms:number;browser_idle_ms:number;perceived_chain_ms:number}[]=[];
 for(let index=0;index<3;index++){
  await page.getByRole('button',{name:'Last opp bilde',exact:true}).click();await page.locator('input[type=file][accept^="image/"]').setInputFiles(new URL('../fixtures/editor-image-synthetic.png',import.meta.url).pathname);
  await page.getByRole('button',{name:'Prosesser valgt bilde',exact:true}).click();await expect(page.getByLabel('Serverens bildeformater').getByRole('img')).toHaveCount(3);await page.getByRole('checkbox',{name:/Jeg bekrefter/}).check();
  const button=page.getByRole('button',{name:/^Bekreft og (bruk|erstatt) bildet$/,exact:true});
  await page.evaluate(()=>{performance.clearMeasures();performance.clearMarks();});
  await button.evaluate(node=>node.addEventListener('click',()=>{
   const start=performance.now();let wasBusy=false;
   const observer=new MutationObserver(()=>{
    const upload=Array.from(document.querySelectorAll('button')).find(b=>b.textContent?.trim()==='Last opp bilde');
    if(upload?.disabled)wasBusy=true;
    if(wasBusy&&upload&&!upload.disabled){performance.measure('synthetic_image_click_to_idle',{start,duration:performance.now()-start});observer.disconnect();}
   });observer.observe(document.body,{subtree:true,attributes:true,childList:true});
  },{once:true}));
  await button.click();await expect(page.getByText(/Bildet er bekreftet og brukes for aktøren/)).toBeVisible();await expect(page.getByRole('button',{name:'Last opp bilde',exact:true})).toBeEnabled();await expect.poll(()=>page.evaluate(()=>performance.getEntriesByName("synthetic_image_click_to_idle").length)).toBe(1);const idle=await page.evaluate(()=>performance.getEntriesByName("synthetic_image_click_to_idle")[0].duration);
  // Local Django alone has no nginx X-Accel delivery. Readiness/selection preview
  // is verified, while actual PUBLIC thumbnail bytes remain outside this harness.
  const measures=await page.evaluate(()=>performance.getEntriesByType('measure').filter(e=>e.name.startsWith('image_confirmation_')).map(e=>({name:e.name,duration:e.duration})));
  const value=(name:string)=>measures.find(e=>e.name==='image_confirmation_'+name)?.duration??-1;
  expect(value('approval')).toBeGreaterThanOrEqual(0);expect(value('completion')).toBeGreaterThanOrEqual(0);expect(value('state')).toBeGreaterThanOrEqual(0);
  entries.push({approval_ms:value('approval'),completion_ms:value('completion'),state_ms:value('state'),browser_idle_ms:idle,perceived_chain_ms:value('perceived_total')});
 }
 writeFileSync(testInfo.outputPath('timings.json'),JSON.stringify({synthetic_only:true,samples:entries,thumbnail_bytes_measured:false,real_borg:false},null,2));
 await testInfo.attach('synthetic-image-confirmation-timings',{body:JSON.stringify({synthetic_only:true,samples:entries,thumbnail_bytes_measured:false,real_borg:false}),contentType:'application/json'});
});
