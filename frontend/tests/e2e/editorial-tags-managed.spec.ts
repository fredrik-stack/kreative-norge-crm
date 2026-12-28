/** The B typed-tag regressions now run through D's supported atomic profile journey. */
import {expect,test,type Page} from '@playwright/test';
import {setupMockEditorApi,loginAsEditor} from './mockEditorApi';
async function setup(page:Page,entity:'organization'|'person',lost=false,missing=false) {
  const fixture=await setupMockEditorApi(page),id=entity==='organization'?fixture.organizations[0].id:fixture.persons[0].id;
  const name=entity==='organization'?fixture.organizations[0].name:fixture.persons[0].full_name;
  let catalog=[{id:300,name:'Samme navn',slug:'samme',kind:'shared_editorial'},{id:301,name:'Annet Musikkontors tag',slug:'annet',kind:'shared_editorial'}];
  let data={shared:[catalog[0]],internal:[{id:300,name:'Samme navn',slug:'samme',kind:'internal'}],revision:'a'.repeat(64)};
  const core=entity==='organization'?{name,description:null,email:null,is_published:false}:{full_name:name};let puts=0,readbacks=0,operation='';const writes:Array<{path:string;method:string;payload:any}>=[];
  page.on('request',r=>{if(['PUT','POST','PATCH','DELETE'].includes(r.method())&&r.url().includes('/api/tenants/'))writes.push({path:r.url(),method:r.method(),payload:r.postDataJSON()});});
  await page.route('**/api/tenants/1/editorial-tags/',async r=>{
    if(r.request().method()==='POST'){const p=r.request().postDataJSON();expect(p.kind).toBe('shared_editorial');const tag={id:302,name:p.name,slug:'new-shared',kind:'shared_editorial'};catalog=[...catalog,tag];await r.fulfill({status:201,json:tag});return;}
    await r.fulfill({json:{mode:'shared',enabled:true,profile_journey:true,can_create_shared:true,shared_catalog:catalog}});
  });
  await page.route(`**/api/tenants/1/editorial-tags/${entity}/${id}/`,r=>r.fulfill({json:{...data,internal_catalog:data.internal,can_write_shared:true,can_write_internal:true}}));
  await page.route(`**/api/tenants/1/managed-profiles/${entity==='organization'?'person':'organization'}/`,r=>r.fulfill({json:[]}));
  await page.route(`**/api/tenants/1/managed-profiles/${entity}/`,r=>r.fulfill({json:[{id,...core,note:null,note_state:'absent',tags:data.shared,internal_tags:data.internal,image:null}]}));
  await page.route(`**/api/tenants/1/managed-profiles/${entity}/${id}/`,async r=>{
    if(missing){await r.fulfill({status:404,json:{detail:'Not found'}});return;}
    if(r.request().method()==='PUT'){puts++;const p=r.request().postDataJSON();operation=p.operation_id;expect(p.revision).toBe(data.revision);data={...data,shared:catalog.filter(t=>p.tag_patch.shared_ids.includes(t.id)),internal:p.tag_patch.internal_names.map((name:string,i:number)=>({id:900+i,name,slug:'private',kind:'internal'})),revision:'b'.repeat(64)};if(lost){await r.abort('failed');return;}await r.fulfill({json:{saved:true,revision:data.revision}});return;}
    await r.fulfill({json:{core,note:{state:'absent',value:null,revision:0},revision:data.revision,can_write_core:true,can_publish:entity==='organization',can_write_private:true}});
  });
  await page.route(`**/api/tenants/1/managed-profiles/${entity}/${id}/read-back/`,async r=>{readbacks++;expect(r.request().postDataJSON().operation_id).toBe(operation);await r.fulfill({json:{committed:true,current:true,revision:data.revision}});});
  await page.goto(`/${entity==='organization'?'organizations':'people'}/${id}`);await loginAsEditor(page);
  if(!missing)await page.locator('summary').filter({hasText:'Kategorisering og tags'}).click();
  const section=page.locator('.editorial-tags-field');if(!missing)await expect(section.getByRole('group',{name:'Valgte tags',exact:true})).toBeVisible();
  return {section,writes,name,counts:()=>({puts,readbacks})};
}
for(const width of [1280,390])for(const entity of ['organization','person'] as const)test(`${entity} typed tags save/reopen at ${width}px`,async({page})=>{
  await page.setViewportSize({width,height:900});const f=await setup(page,entity),selected=f.section.getByRole('group',{name:'Valgte tags',exact:true});
  await expect(selected.getByRole('button',{name:'Fjern intern tag Samme navn',exact:true})).toHaveCSS('background-color','rgb(200, 250, 0)');await expect(selected.getByRole('button',{name:'Fjern tag Samme navn',exact:true})).not.toHaveCSS('background-color','rgb(200, 250, 0)');
  await f.section.getByRole('textbox',{name:'Tags',exact:true}).fill('Annet');await f.section.getByRole('button',{name:'Annet Musikkontors tag',exact:true}).click();await f.section.getByRole('textbox',{name:'Tags',exact:true}).fill('Ny felles');await f.section.getByRole('button',{name:/^Opprett tag/}).click();await expect(selected.getByRole('button',{name:'Fjern tag Ny felles',exact:true})).toBeVisible();
  await f.section.getByRole('button',{name:'Fjern intern tag Samme navn'}).click();await f.section.getByRole('textbox',{name:'Interne tags',exact:true}).fill('Samme');await expect(f.section.getByRole('group',{name:'Interne taggforslag'}).getByRole('button',{name:'Samme navn',exact:true})).toBeVisible();await f.section.getByRole('group',{name:'Interne taggforslag'}).getByRole('button',{name:'Samme navn'}).click();await f.section.getByRole('textbox',{name:'Interne tags',exact:true}).fill('Privat ny');await page.getByRole('button',{name:/Legg til intern tag/}).click();
  await page.getByRole('button',{name:/^Lagre (aktør|person)$/}).first().click();await expect(page.getByRole('status').filter({hasText:'Profilen er lagret.'})).toBeVisible();expect(f.counts().puts).toBe(1);expect(f.writes.find(w=>w.method==='PUT')?.payload.tag_patch).toEqual({shared_ids:[300,301,302],internal_names:['Samme navn','Privat ny']});expect(f.writes.some(w=>w.method==='PATCH')).toBe(false);
  await page.reload();
    await expect(page.getByRole('textbox',{name:'Navn',exact:true})).toBeVisible();
    await page.getByRole('link',{name:entity==='person'?'Personer':'Aktører',exact:true}).click();
    await page.getByRole('searchbox').fill(f.name);
    await page.getByRole('button',{name:f.name,exact:true}).click();
    await page.getByRole('dialog').getByText('Rediger',{exact:true}).click();
    await page.locator('summary').filter({hasText:'Kategorisering og tags'}).click();
    await expect(selected.getByRole('button',{name:'Fjern tag Ny felles',exact:true})).toBeVisible();await expect(selected.getByRole('button',{name:'Fjern intern tag Privat ny',exact:true})).toBeVisible();expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);
});
test('lost typed tag write reads exact receipt without legacy retry',async({page})=>{const f=await setup(page,'organization',true);await f.section.getByRole('textbox',{name:'Interne tags',exact:true}).fill('Committed private');await page.getByRole('button',{name:/Legg til intern tag/}).click();await page.getByRole('button',{name:/^Lagre (aktør|person)$/}).first().click();await expect(page.getByRole('status').filter({hasText:'Profilen er lagret.'})).toBeVisible();expect(f.counts()).toEqual({puts:1,readbacks:1});expect(f.writes.some(w=>w.method==='PATCH')).toBe(false);});
test('typed tag draft participates in existing navigation guard',async({page})=>{const f=await setup(page,'organization');await f.section.getByRole('textbox',{name:'Interne tags',exact:true}).fill('Unsaved private');await page.getByRole('button',{name:/Legg til intern tag/}).click();await page.getByRole('link',{name:'Personer',exact:true}).click();await expect(page.getByRole('dialog')).toBeVisible();await page.getByRole('dialog').getByRole('button',{name:'Bli her',exact:true}).click();await expect(f.section.getByRole('button',{name:'Fjern intern tag Unsaved private'})).toBeVisible();});
test('profile404 after managed context never falls back to legacy',async({page})=>{const f=await setup(page,'organization',false,true);await expect(page.getByRole('alert')).toContainText('Profilen kunne ikke hentes');await expect(page.getByRole('button',{name:/^Lagre (aktør|person)$/}).first()).toHaveCount(0);expect(f.writes).toEqual([]);});
