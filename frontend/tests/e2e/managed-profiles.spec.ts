import {expect,test,type Page} from '@playwright/test';
import {setupMockEditorApi,loginAsEditor} from './mockEditorApi';

async function setup(page:Page,entity:'organization'|'person',lost=false,stale=false) {
  const fixture=await setupMockEditorApi(page);
  const id=entity==='organization'?fixture.organizations[0].id:fixture.persons[0].id;
  const name=entity==='organization'?fixture.organizations[0].name:fixture.persons[0].full_name;
  const catalog=[{id:500,name:'Felles musikk',slug:'felles',kind:'shared_editorial'},{id:501,name:'Annet kontors begrep',slug:'annet',kind:'shared_editorial'}];
  let selected=[catalog[0]],internals=[{id:500,name:'Privat gul',slug:'privat',kind:'internal'}];
  let record={core:entity==='organization'?{name,description:null,email:null,is_published:false}:{full_name:name},note:{state:'null',value:null as string|null,revision:0},revision:'a'.repeat(64),can_write_core:true,can_publish:entity==='organization',can_write_private:true};
  let puts=0,readbacks=0,operation='',before='';const requests:Array<{path:string;method:string}>=[];
  page.on('request',r=>{if(r.url().includes('/api/tenants/'))requests.push({path:r.url(),method:r.method()});});
  await page.route('**/api/tenants/1/editorial-tags/',r=>r.fulfill({json:{mode:'shared',enabled:true,profile_journey:true,can_create_shared:true,shared_catalog:catalog}}));
  await page.route(`**/api/tenants/1/editorial-tags/${entity}/${id}/`,r=>r.fulfill({json:{shared:selected,internal:internals,internal_catalog:internals,revision:record.revision,can_write_shared:true,can_write_internal:true}}));
  await page.route(`**/api/tenants/1/managed-profiles/${entity==='organization'?'person':'organization'}/`,r=>r.fulfill({json:[]}));
  await page.route(`**/api/tenants/1/managed-profiles/${entity}/`,r=>r.fulfill({json:[{id,...record.core,note:record.note.value,note_state:record.note.state,tags:selected,internal_tags:internals,image:null}]}));
  await page.route(`**/api/tenants/1/managed-profiles/${entity}/${id}/`,async r=>{
    if(r.request().method()!=='PUT'){await r.fulfill({json:record});return;}
    puts++;const payload=r.request().postDataJSON();expect(payload.revision).toBe(record.revision);operation=payload.operation_id;before=payload.revision;
    if(stale){await r.fulfill({status:409,json:{code:'STALE_REVISION'}});return;}
    record={...record,core:{...record.core,...payload.values},revision:'b'.repeat(64)};
    if(payload.note_patch){record.note={state:payload.note_patch.action==='delete'?'deleted':payload.note_patch.value===null?'null':'text',value:payload.note_patch.value??null,revision:record.note.revision+1};}
    if(payload.tag_patch){selected=catalog.filter(t=>payload.tag_patch.shared_ids.includes(t.id));internals=payload.tag_patch.internal_names.map((name:string,i:number)=>({id:600+i,name,slug:'private',kind:'internal'}));}
    if(lost){await r.abort('failed');return;}await r.fulfill({json:{saved:true,revision:record.revision}});
  });
  await page.route(`**/api/tenants/1/managed-profiles/${entity}/${id}/read-back/`,async r=>{readbacks++;expect(r.request().postDataJSON()).toEqual({operation_id:operation,before_revision:before});await r.fulfill({json:{committed:true,current:true,revision:record.revision}});});
  await page.goto(`/${entity==='organization'?'organizations':'people'}/${id}`);await loginAsEditor(page);
  await expect(page.getByRole('textbox',{name:'Navn',exact:true})).toHaveValue(name);
  await page.locator('summary').filter({hasText:'Kategorisering og tags'}).click();
  await page.locator('summary').filter({hasText:'Internt notat'}).click();
  await expect(page.getByRole('group',{name:'Valgte tags',exact:true})).toBeVisible();
  return {name,record:()=>record,counts:()=>({puts,readbacks}),requests};
}
for(const width of [1280,390])for(const entity of ['organization','person'] as const) {
  test(`${entity} atomic managed profile at ${width}px`,async({page})=>{
    await page.setViewportSize({width,height:900});const f=await setup(page,entity);
    await page.getByRole('textbox',{name:'Navn',exact:true}).fill('Updated canonical');
    await page.getByRole('textbox',{name:'Privat notat',exact:true}).fill('  Private exact\n');
    await page.getByRole('textbox',{name:'Tags',exact:true}).fill('Annet');
    await page.getByRole('group',{name:'Taggforslag'}).getByRole('button',{name:'Annet kontors begrep',exact:true}).click();

    await page.getByRole('textbox',{name:'Interne tags',exact:true}).fill('Ny privat');await page.getByRole('button',{name:/Legg til intern tag/}).click();
    await expect(page.getByRole('button',{name:'Fjern intern tag Privat gul',exact:true})).toHaveCSS('background-color','rgb(200, 250, 0)');
    await page.getByRole('button',{name:/^Lagre (aktør|person)$/}).first().click();await expect(page.getByRole('status').filter({hasText:'Profilen er lagret.'})).toBeVisible();
    expect(f.counts().puts).toBe(1);expect(f.record().note.value).toBe('  Private exact\n');
    await page.reload();
    await expect(page.getByRole('textbox',{name:'Navn',exact:true})).toBeVisible();
    await page.getByRole('link',{name:entity==='person'?'Personer':'Aktører',exact:true}).click();
    await page.getByRole('searchbox').fill('Updated canonical');
    await page.getByRole('button',{name:'Updated canonical',exact:true}).click();
    await page.getByRole('dialog').getByText('Rediger',{exact:true}).click();
    await page.locator('summary').filter({hasText:'Internt notat'}).click();
    await expect(page.getByRole('textbox',{name:'Navn',exact:true})).toHaveValue('Updated canonical');await expect(page.getByRole('textbox',{name:'Privat notat',exact:true})).toHaveValue('  Private exact\n');
    expect(f.requests.some(r=>r.path.match(/\/organizations\/|\/persons\/|\/internal-tags\//))).toBe(false);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);
    await page.screenshot({path:`test-results/managed-profile-${entity}-${width}.png`,fullPage:true});
  });
}
test('managed lost reply reads exact receipt, never retries',async({page})=>{
  const f=await setup(page,'organization',true);await page.getByRole('textbox',{name:'Privat notat',exact:true}).fill('Committed once');await page.getByRole('button',{name:/^Lagre (aktør|person)$/}).first().click();await expect(page.getByRole('status').filter({hasText:'Profilen er lagret.'})).toBeVisible();expect(f.counts()).toEqual({puts:1,readbacks:1});
});
test('stale managed save preserves the draft',async({page})=>{
  const f=await setup(page,'person',false,true);await page.getByRole('textbox',{name:'Privat notat',exact:true}).fill('Keep draft');await page.getByRole('button',{name:/^Lagre (aktør|person)$/}).first().click();await expect(page.getByRole('alert')).toContainText('Utkastet er beholdt');await expect(page.getByRole('textbox',{name:'Privat notat',exact:true})).toHaveValue('Keep draft');expect(f.counts().puts).toBe(1);
});
test('managed draft uses existing navigation guard',async({page})=>{
  await setup(page,'organization');await page.getByRole('textbox',{name:'Privat notat',exact:true}).fill('Unsaved');await page.getByRole('link',{name:/Til aktøroversikt/}).click();await expect(page.getByRole('dialog')).toBeVisible();await page.getByRole('dialog').getByRole('button',{name:/forlat uten å lagre/i}).click();await expect(page).toHaveURL(/\/organizations$/);
});
test('pending atomic PUT locks tag editing until commit readback',async({page})=>{
  await setup(page,'organization');let release!:()=>void;const gate=new Promise<void>(resolve=>release=resolve);let pending=false;
  await page.route('**/api/tenants/1/managed-profiles/organization/*/',async route=>{
    if(route.request().method()==='PUT'){pending=true;await gate;}await route.fallback();
  });
  await page.getByRole('textbox',{name:'Navn',exact:true}).fill('Wait for commit');await page.getByRole('button',{name:/^Lagre (aktør|person)$/}).first().click();
  await expect.poll(()=>pending).toBe(true);
  const tag=page.getByRole('button',{name:'Fjern tag Felles musikk',exact:true});
  await expect(tag).toBeDisabled();await expect(page.getByRole('textbox',{name:'Tags',exact:true})).toBeDisabled();
  await tag.evaluate(button=>(button as HTMLButtonElement).click()); // Native disabled interaction must not edit the draft.
  await expect(tag).toHaveCount(1);release();await expect(page.getByRole('status').filter({hasText:'Profilen er lagret.'})).toBeVisible();await expect(tag).toBeEnabled();
});
test('pending catalog creation locks the parent profile save',async({page})=>{
  await setup(page,'organization');let release!:()=>void;const gate=new Promise<void>(resolve=>release=resolve);let pending=false;
  await page.route('**/api/tenants/1/editorial-tags/',async route=>{
    if(route.request().method()!=='POST'){await route.fallback();return;}
    pending=true;await gate;await route.fulfill({status:201,json:{id:502,name:'Ny felles',slug:'ny',kind:'shared_editorial'}});
  });
  await page.getByRole('textbox',{name:'Navn',exact:true}).fill('Pending catalog');await page.getByRole('textbox',{name:'Tags',exact:true}).fill('Ny felles');await page.getByRole('button',{name:/^Opprett tag/}).click();
  await expect.poll(()=>pending).toBe(true);await expect(page.getByRole('button',{name:/^Lagre (aktør|person)$/}).first()).toBeDisabled();release();await expect(page.getByRole('button',{name:'Fjern tag Ny felles',exact:true})).toBeVisible();await expect(page.getByRole('button',{name:/^Lagre (aktør|person)$/}).first()).toBeEnabled();
});
test('failed post-commit tag refresh locks discard and next save',async({page})=>{
  const f=await setup(page,'organization');
  await page.route('**/api/tenants/1/editorial-tags/organization/*/',async route=>{
    if(f.counts().puts>0){await route.fulfill({status:503,json:{code:'synthetic_unavailable'}});return;}await route.fallback();
  });
  await page.getByRole('textbox',{name:'Interne tags',exact:true}).fill('New committed private');await page.getByRole('button',{name:/Legg til intern tag/}).click();
  await page.getByRole('button',{name:/^Lagre (aktør|person)$/}).first().click();await expect(page.getByText('Lagringen er bekreftet. Last inn gjeldende status før neste endring.',{exact:true})).toBeVisible();
  const discard=page.getByRole('button',{name:'Forkast endringer',exact:true});await expect(discard).toBeDisabled();await expect(page.getByRole('button',{name:/^Lagre (aktør|person)$/}).first()).toBeDisabled();
  await discard.evaluate(button=>(button as HTMLButtonElement).click());expect(f.counts().puts).toBe(1);
  await expect(page.getByRole('button',{name:'Fjern intern tag New committed private',exact:true})).toBeVisible();
});
test('shared mode without full profile gates never attempts legacy reads',async({page})=>{
  await setupMockEditorApi(page);const legacy:string[]=[];page.on('request',r=>{if(r.url().match(/\/api\/tenants\/1\/(organizations|persons|tags|internal-tags|organization-people)\//))legacy.push(r.url());});
  await page.route('**/api/tenants/1/editorial-tags/',r=>r.fulfill({json:{mode:'shared',enabled:true,profile_journey:false}}));await page.goto('/organizations');await loginAsEditor(page);await expect(page.getByText('Profiltilgangen er midlertidig utilgjengelig.',{exact:true})).toBeVisible();expect(legacy).toEqual([]);await expect(page.getByRole('button',{name:'Logg inn',exact:true})).toHaveCount(0);
});

test("a denied tag and a lost catalog response leave the profile editable",async({page})=>{
  await setup(page,"organization");
  const input=page.getByRole("textbox",{name:"Navn",exact:true});
  await input.fill("Behold dette");
  let count=0;
  await page.route("**/api/tenants/1/editorial-tags/",async r=>{
    if(r.request().method()!=="POST")return r.fallback();
    if(count++)return r.abort("failed");
    return r.fulfill({status:403,json:{detail:"avvist"}});
  });
  await page.getByRole("textbox",{name:"Tags",exact:true}).fill("Ny tagg");
  const create=page.getByRole("button",{name:/Opprett tag/});
  await create.click();
  await expect(page.getByText(/Taggen ble avvist/)).toBeVisible();
  await expect(page.getByRole("button",{name:"Lagre aktør"}).first()).toBeEnabled();
  await create.click();
  await page.getByRole("button",{name:"Kontroller katalogen"}).click();
  await expect(page.getByRole("button",{name:"Lagre aktør"}).first()).toBeEnabled();
  await expect(input).toHaveValue("Behold dette");
  expect(count).toBe(2);
});
