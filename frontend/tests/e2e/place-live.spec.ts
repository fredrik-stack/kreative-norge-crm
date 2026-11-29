import {test,expect,type Page} from '@playwright/test';
const live=process.env.PLACE_LIVE_E2E==='synthetic-only';
async function login(page:Page,path:string){
  await page.goto('/organizations');await page.getByRole('textbox',{name:'Brukernavn'}).fill('synthetic');await page.getByLabel('Passord',{exact:true}).fill('synthetic-place-only');await page.getByRole('button',{name:'Logg inn',exact:true}).click();
  await expect(page.getByRole('region',{name:'Felles aktører'})).toBeVisible();await page.goto(path);await expect(page.getByRole('heading',{name:/^Steder ·/})).toBeVisible();
  const parts=path.split('/');const kind=parts[1]==='people'?'person':'organization';const api=`/api/tenants/1/place-profiles/${kind}/${parts[2]}/`;
  const before=await(await page.request.get(api)).json();
  if(before.rows.some((r:{active:boolean})=>r.active)){
    const csrf=(await page.context().cookies()).find(c=>c.name==='csrftoken')!.value;
    const rows=before.rows.map((r:Record<string,unknown>)=>({key:String(r.id),id:r.id,place_id:r.place_id,role:r.role,is_primary:r.is_primary,is_public:r.is_public,active:r.active,raw_text:r.raw_text,action:r.active?'REMOVE':'KEEP'}));
    const cleaned=await page.request.put(api,{headers:{'X-CSRFToken':csrf},data:{revision:before.revision,operation_id:crypto.randomUUID(),rows,confirmed_public:true}});expect(cleaned.status()).toBe(200);await page.reload();await expect(page.getByRole('heading',{name:/^Steder ·/})).toBeVisible();
  }
}
async function selectBodo(page:Page){
  await page.getByRole('textbox',{name:'Stedsnavn eller offentlig kode'}).fill('Bodø');await page.getByRole('button',{name:'Søk i steder og offentlige koder'}).click();
  const existing=page.getByRole('button',{name:/Bodø.*velg eksisterende/});
  if(await existing.count()){await existing.first().click();}
  else{await page.getByRole('radio',{name:/Bodø.*SSB_KLASS_131:1804.*3262/}).check();await page.getByRole('checkbox',{name:'Jeg bekrefter stedets navn og geografiske kontekst'}).check();await page.getByRole('button',{name:'Bekreft og bruk sted'}).click();}
}
test.describe('isolated PG16 structured places',()=>{
  test.skip(!live,'Explicit isolated synthetic backend only');test.describe.configure({mode:'serial'});
  for(const [width,actor]of [[1280,1],[390,2]]as const)test(`source/manual/reuse primary/public journey ${width}px`,async({page})=>{
    await page.setViewportSize({width,height:900});await login(page,`/organizations/${actor}/places`);await selectBodo(page);
    await expect(page.getByRole('region',{name:'Stedskobling 1'}).getByRole('heading',{name:'Bodø',exact:true})).toBeVisible();
    await page.getByRole('combobox',{name:'Land',exact:true}).selectOption('GB');const manual=`Synthetic foreign city ${width}`;
    await page.getByRole('textbox',{name:'Stedsnavn eller offentlig kode'}).fill(manual);await page.getByRole('button',{name:'Opprett manuelt sted'}).click();
    await page.getByRole('combobox',{name:'Stedstype'}).selectOption('CITY');await page.getByRole('textbox',{name:'Region/fylke',exact:true}).fill('England');
    await page.getByRole('checkbox',{name:'Jeg bekrefter stedets navn og geografiske kontekst'}).check();
    let createWrites=0,createReads=0;
    if(width===1280){page.on('request',r=>{if(r.url().includes('/places/read-back/'))createReads++;});await page.route('**/api/tenants/1/places/',async route=>{if(route.request().method()!=='POST'){await route.continue();return;}createWrites++;const r=await route.fetch();expect(r.status()).toBe(201);await route.abort('failed');});}
    await page.getByRole('button',{name:'Bekreft og bruk sted'}).click();
    if(width===390){await expect(page.getByRole('alert')).toContainText('Et lignende sted finnes');await page.getByRole('textbox',{name:'Region/fylke',exact:true}).fill('Wales');await page.getByRole('checkbox',{name:'Jeg bekrefter stedets navn og geografiske kontekst'}).check();await page.getByRole('button',{name:'Bekreft og bruk sted'}).click();}
    await expect(page.getByRole('heading',{name:manual,exact:true})).toBeVisible();
    if(width===1280){expect(createWrites).toBe(1);expect(createReads).toBe(1);await page.unroute('**/api/tenants/1/places/');}
    await page.getByRole('combobox',{name:'Stedsrolle 2'}).selectOption('ACTIVITY_LOCATION');await page.getByRole('radio',{name:'Primærsted 2',exact:true}).check();
    await page.getByRole('checkbox',{name:'Vis sted 1 offentlig',exact:true}).check();
    let releaseAdvice:()=>void=()=>{};
    if(width===1280){const gate=new Promise<void>(resolve=>{releaseAdvice=resolve;});await page.route('**/api/tenants/1/places/geography/suggestions/',async route=>{const response=await route.fetch();await gate;await route.fulfill({response});});}
    await page.getByRole('button',{name:'Vis geografiske forslag'}).click();
    if(width===1280){await expect(page.getByRole('textbox',{name:'Stedsnavn eller offentlig kode'})).toBeDisabled();await expect(page.getByRole('button',{name:'Forkast endringer',exact:true})).toBeDisabled();releaseAdvice();}
    const advice=page.getByRole('complementary',{name:'Rådgivende Musikkontor-forslag'});await expect(advice).toContainText('musikkontoretnord');await expect(advice).toContainText('utenlandsk');if(width===1280)await page.unroute('**/api/tenants/1/places/geography/suggestions/');
    await advice.getByRole('checkbox',{name:/Jeg velger å beholde/}).check();await expect(advice).toContainText('Ingen tilordning er skrevet');
    await page.getByRole('checkbox',{name:'Jeg bekrefter endringen av offentlig stedsvisning'}).check();await page.getByRole('button',{name:'Lagre stedskoblinger',exact:true}).click();
    await expect(page.getByRole('status').filter({hasText:'Stedskoblingene er lagret.'})).toBeVisible();await page.reload();
    await expect(page.getByRole('radio',{name:'Primærsted 2',exact:true})).toBeChecked();await expect(page.getByRole('combobox',{name:'Stedsrolle 2'})).toHaveValue('ACTIVITY_LOCATION');
    await page.getByRole('combobox',{name:'Stedsrolle 2'}).selectOption('OTHER');await expect(page.getByRole('button',{name:'Lagre stedskoblinger',exact:true})).toBeEnabled();await page.getByRole('combobox',{name:'Stedsrolle 2'}).selectOption('ACTIVITY_LOCATION');await expect(page.getByRole('button',{name:'Lagre stedskoblinger',exact:true})).toBeDisabled();
    await page.getByRole('button',{name:'Fjern sted 2',exact:true}).click();await page.getByRole('radio',{name:'Primærsted 1',exact:true}).check();await page.getByRole('button',{name:'Angre fjerning',exact:true}).click();await expect(page.getByRole('radio',{name:'Primærsted 1',exact:true})).not.toBeChecked();await expect(page.getByRole('radio',{name:'Primærsted 2',exact:true})).toBeChecked();
    await page.getByRole('button',{name:'Fjern sted 1',exact:true}).click();await page.getByRole('button',{name:'Angre fjerning',exact:true}).click();await expect(page.getByRole('checkbox',{name:'Vis sted 1 offentlig',exact:true})).toBeChecked();await expect(page.getByRole('button',{name:'Lagre stedskoblinger',exact:true})).toBeDisabled();
    const projected=await(await page.request.get(`/api/public/actors/id/${actor}/`)).json();expect(projected.structured_places.map((r:{name:string})=>r.name)).toEqual(['Bodø']);expect(JSON.stringify(projected)).not.toContain(manual);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);await page.screenshot({path:`/private/tmp/kn-6c-20261129/places-${width}.png`,fullPage:true});
    await page.getByRole('textbox',{name:'Original stedstekst 1'}).fill('Unsaved synthetic geography');await page.getByRole('link',{name:'Tilbake til profilen',exact:true}).click();await expect(page.getByRole('dialog')).toBeVisible();await page.getByRole('button',{name:'Bli her',exact:true}).click();await expect(page.getByRole('textbox',{name:'Original stedstekst 1'})).toHaveValue('Unsaved synthetic geography');await page.getByRole('button',{name:'Forkast endringer',exact:true}).click();
  });
  test('person relation lost response readback once and stale preserves draft',async({page})=>{
    await login(page,'/people/1/places');await selectBodo(page);
    let puts=0,reads=0;page.on('request',r=>{if(r.url().includes('/place-profiles/person/1/read-back/'))reads++;});const path='**/api/tenants/1/place-profiles/person/1/';
    await page.route(path,async route=>{if(route.request().method()!=='PUT'){await route.continue();return;}puts++;const r=await route.fetch();expect(r.status()).toBe(200);await route.abort('failed');});
    await page.getByRole('button',{name:'Lagre stedskoblinger',exact:true}).click();await expect(page.getByRole('status').filter({hasText:'Stedskoblingene er lagret.'})).toBeVisible();expect(puts).toBe(1);expect(reads).toBe(1);await page.unroute(path);
    const before=await(await page.request.get('/api/tenants/1/place-profiles/person/1/')).json();const csrf=(await page.context().cookies()).find(c=>c.name==='csrftoken')!.value;
    const rows=before.rows.map((r:Record<string,unknown>)=>({key:String(r.id),id:r.id,place_id:r.place_id,role:r.active?'ACTIVITY_LOCATION':r.role,is_primary:r.is_primary,is_public:false,active:r.active,raw_text:r.raw_text,action:r.active?'SET':'KEEP'}));
    const concurrent=await page.request.put('/api/tenants/1/place-profiles/person/1/',{headers:{'X-CSRFToken':csrf},data:{revision:before.revision,operation_id:crypto.randomUUID(),rows,confirmed_public:false}});expect(concurrent.status()).toBe(200);
    await page.getByRole('textbox',{name:'Original stedstekst 1'}).fill('Synthetic preserved stale draft');await page.getByRole('button',{name:'Lagre stedskoblinger',exact:true}).click();await expect(page.getByRole('alert')).toContainText('Utkastet er beholdt');await expect(page.getByRole('textbox',{name:'Original stedstekst 1'})).toHaveValue('Synthetic preserved stale draft');
    const denied=await page.request.get('/api/public/people/1/map/');expect(denied.status()).toBe(404);
  });
});
