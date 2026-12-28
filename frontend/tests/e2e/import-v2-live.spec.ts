import {test,expect,type Page} from '@playwright/test';
const live=process.env.IMPORT_V2_LIVE_E2E==='synthetic-only',api='/api/tenants/1/import-v2/';
async function login(page:Page){await page.goto('/organizations');await page.getByRole('textbox',{name:'Brukernavn'}).fill('place-synthetic');await page.getByLabel('Passord',{exact:true}).fill('synthetic-import-only');await page.getByRole('button',{name:'Logg inn',exact:true}).click();await expect(page.getByRole('link',{name:/^Import( 2\.0)?$/})).toBeVisible();await page.getByRole('link',{name:/^Import( 2\.0)?$/}).click();await expect(page.getByRole('heading',{name:'Ny importjobb'})).toBeVisible();}
async function saved(page:Page){await expect(page.locator('.import-v2 .save-status')).toHaveText('Lagret');}
async function group(page:Page,name:string){const details=page.locator('.import-rule-group').filter({has:page.locator('summary').filter({hasText:name})});if(!await details.evaluate(e=>(e as HTMLDetailsElement).open))await details.locator('summary').click();return details;}
test.describe('Import7A actual API / isolatedPG16',()=>{
 test.skip(!live,'Explicit isolated synthetic backend only');test.describe.configure({mode:'serial'});
 for(const [width,height,count]of [[1366,768,100],[1440,900,500],[1024,768,100]]as const)test(`source mapping rules reopen ${width}px ${count}profiles`,async({page},testInfo)=>{
  await page.setViewportSize({width,height});await login(page);await page.getByRole('textbox',{name:/^Jobbnavn/}).fill(`Synthetic ${width}/${count}`);await page.locator('.import-v2').getByRole('combobox',{name:/^Musikkontor/}).selectOption('1');await page.getByRole('combobox',{name:/^Ansvarlig reviewer/}).selectOption('1');await page.getByRole('radio',{name:'Egen CSV eller XLSX',exact:true}).check();
  const csv='name;phone;Region\n'+Array.from({length:count},(_,i)=>`Synthetic long actor ${i} readable name;12345678;Bodø`).join('\n');await page.getByLabel(/^Importfil/).setInputFiles({name:'synthetic.csv',mimeType:'text/csv',buffer:Buffer.from(csv)});
  let writes=0;if(width===1366)await page.route('**/import-v2/jobs/',async route=>{if(route.request().method()!=='POST'){await route.continue();return;}writes++;const response=await route.fetch();expect(response.status()).toBe(201);await route.abort('failed');});
  await page.getByRole('button',{name:'Lagre og gå til mapping'}).click();await expect(page.getByRole('heading',{name:'Kontroller mapping',exact:true})).toBeVisible();if(width===1366){expect(writes).toBe(1);await page.unroute('**/import-v2/jobs/');}
  await page.getByLabel(/Hva inneholder fanen/).selectOption('actor');
  const region=page.locator('.import-mapping-row').filter({has:page.locator('summary').filter({hasText:/^Region/})});if(!await region.evaluate(e=>(e as HTMLDetailsElement).open))await region.locator('summary').click();await page.getByRole('combobox',{name:'Tolk Region'}).selectOption('STEDER.original_place_value');await page.getByRole('button',{name:'Bekreft mapping og fortsett'}).click();await expect(page.getByRole('heading',{name:'Hvem skal reglene gjelde'})).toBeVisible();await saved(page);
  await page.getByRole('radio',{name:'Filtrerte kandidater',exact:true}).click();await expect(page.getByRole('radio',{name:'Filtrerte kandidater',exact:true})).toBeChecked();await saved(page);await expect(page.getByText(`${count} kandidater i valgt omfang.`,{exact:true})).toBeVisible();
  for(const [heading,field,value]of [['Kategorier og tags','Hovedkategori','musikk'],['Telefon','Telefonland','NO'],['Berikelsesnivå','Berikelsesnivå','TARGETED'],['Stedsavklaring','Stedsavklaring','GROUP_EQUAL']]){const section=await group(page,heading);if(field==='Berikelsesnivå'){const option=section.getByRole('radio',{name:'Målrettet ekstern berikelse'});await option.click();await expect(option).toBeChecked();}else await section.getByRole('combobox',{name:field,exact:true}).selectOption(value);await saved(page);}
  await expect(page.getByText(`${count} kandidater i valgt omfang.`,{exact:true})).toBeVisible();if(count===500){const candidates=page.locator('.import-scope-candidates');if(!await candidates.evaluate(e=>(e as HTMLDetailsElement).open))await candidates.locator('summary').click();await page.getByRole('button',{name:'Neste 50'}).click();await expect(page.getByText('51–100 av 500',{exact:true})).toBeVisible();}
  const id=Number(new URL(page.url()).searchParams.get('job'));const stored=await(await page.request.get(api+`jobs/${id}/`)).json();expect(stored.summary.selection_count).toBe(count);expect(stored.summary.effects.find((e:{field:string})=>e.field==='place_mode').count).toBe(count);
  await page.reload();await expect(page.getByRole('heading',{name:'Kontroller mapping',exact:true})).toBeVisible();await page.getByRole('button',{name:'Jobbregler',exact:true}).click();await expect(page.getByText(`${count} kandidater i valgt omfang.`,{exact:true})).toBeVisible();
  await page.getByRole('combobox',{name:'Filter før analyse'}).selectOption('PHONE_COUNTRY');await saved(page);await expect(page.getByText('0 kandidater i valgt omfang.',{exact:true})).toBeVisible();await expect(page.locator('.import-candidate-scroll tbody tr')).toHaveCount(0);
  for(const [heading,field,value]of [['Kategorier og tags','Hovedkategori','musikk'],['Telefon','Telefonland','NO'],['Berikelsesnivå','Berikelsesnivå','EXTENDED'],['Stedsavklaring','Stedsavklaring','GROUP_EQUAL']]){const section=await group(page,heading);if(field==='Berikelsesnivå'){const option=section.getByRole('radio',{name:'Utvidet beriket søk'});await option.click();await expect(option).toBeChecked();}else await section.getByRole('combobox',{name:field,exact:true}).selectOption(value);await saved(page);await expect(section).toContainText('0 berørt');}const zero=await group(page,'Berikelsesnivå');
  expect(await page.locator('.import-v2').evaluate(e=>getComputedStyle(e).fontSize)).toBe('14px');expect(await page.locator('.import-v2').evaluate(e=>getComputedStyle(e).fontFamily)).toContain('IBM Plex Sans');expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);await page.screenshot({path:testInfo.outputPath(`import-${width}.png`),fullPage:true});const context=await(await page.request.get(api+'context/')).json();if(!context.analysis_available)await expect(page.getByRole('button',{name:'Start analyse',exact:true})).toBeDisabled();
  const csrf=(await page.context().cookies()).find(c=>c.name==='csrftoken')!.value,current=await(await page.request.get(api+`jobs/${id}/`)).json();const changed=await page.request.put(api+`jobs/${id}/`,{headers:{'X-CSRFToken':csrf},data:{operation_id:crypto.randomUUID(),expected_revision:current.revision,action:{kind:'SELECT',selection:{scope:'ALL'}}}});expect(changed.status()).toBe(200);await zero.getByRole('radio',{name:'Ingen ekstern berikelse'}).click();await expect(page.locator('.import-v2 .save-status')).toContainText('annen fane');await page.getByRole('button',{name:'Hent siste lagrede utkast'}).click();await saved(page);
 });
});

test('tag autosave, fixed manual scope, explicit mapping revision and failed job switch',async({page})=>{
 test.skip(!live,'Explicit synthetic backend only');await login(page);
 await page.getByRole('textbox',{name:/^Jobbnavn/}).fill(`Synthetic tag autosave ${crypto.randomUUID()}`);await page.locator('.import-v2').getByRole('combobox',{name:/^Musikkontor/}).selectOption('1');await page.getByRole('combobox',{name:/^Ansvarlig reviewer/}).selectOption('1');await page.getByRole('radio',{name:'Egen CSV eller XLSX',exact:true}).check();
 await page.getByLabel(/^Importfil/).setInputFiles({name:'synthetic-tags.csv',mimeType:'text/csv',buffer:Buffer.from('name;phone;Region\nSynthetic tag actor one;12345678;Bodø\nSynthetic tag actor two;12345678;Bodø\n')});await page.getByRole('button',{name:'Lagre og gå til mapping'}).click();
 await expect(page.getByRole('heading',{name:'Kontroller mapping',exact:true})).toBeVisible();await page.getByLabel(/Hva inneholder fanen/).selectOption('actor');const mappingRegion=page.locator('.import-mapping-row').filter({has:page.locator('summary').filter({hasText:/^Region/})});if(!await mappingRegion.evaluate(e=>(e as HTMLDetailsElement).open))await mappingRegion.locator('summary').click();await page.getByRole('combobox',{name:'Tolk Region'}).selectOption('STEDER.original_place_value');await page.getByRole('button',{name:'Bekreft mapping og fortsett'}).click();const id=Number(new URL(page.url()).searchParams.get('job'));
 await page.getByRole('radio',{name:'Manuelt utvalg',exact:true}).click();await expect(page.getByRole('radio',{name:'Manuelt utvalg',exact:true})).toBeChecked();await saved(page);
 const boxes=page.locator('.import-candidate-scroll input[type=checkbox]');await boxes.nth(0).check();await saved(page);
 const cat=await group(page,'Kategorier og tags');
 const mode=cat.getByRole('combobox',{name:'Handling for Redaksjonelle tags'});
 await mode.selectOption('ADD');
 await page.waitForTimeout(600); // Cross the autosave debounce with an empty field.
 await expect(mode).toHaveValue('ADD');
 await cat.getByRole('textbox',{name:'Redaksjonelle tags',exact:true}).fill('Synthetic Jazz');
 await expect(page.locator('.import-v2 .save-status')).not.toHaveText('Lagret');await expect(boxes.nth(1)).toBeDisabled();
 // Another rule before the debounce must not strand the tag or report a false saved result.
 await cat.getByRole('combobox',{name:'Hovedkategori',exact:true}).selectOption('musikk');await saved(page);
 await expect.poll(async()=>{const value=await(await page.request.get(api+`jobs/${id}/`)).json();return value.payload.rules.some((r:{field:string;value:unknown})=>r.field==='editorial_tags'&&JSON.stringify(r.value).includes('Synthetic Jazz'));}).toBe(true);
 await page.getByRole('button',{name:/^Mapping(?: · gjennomført)?$/}).click();const region=page.locator('.import-mapping-row').filter({has:page.locator('summary').filter({hasText:/^Region/})});if(!await region.evaluate(e=>(e as HTMLDetailsElement).open))await region.locator('summary').click();await page.getByRole('combobox',{name:'Tolk Region'}).selectOption('IGNORE');
 const before=await(await page.request.get(api+`jobs/${id}/`)).json();
 await expect(page.getByText('Ny revisjon i samme jobb')).toBeVisible();
 await page.getByRole('link',{name:'Personer',exact:true}).click();await expect(page.getByRole('dialog')).toBeVisible();
 await page.getByRole('button',{name:'Lagre og fortsett',exact:true}).click();
 await page.getByRole('button',{name:'Bli her',exact:true}).click();
 await expect(page.getByText(/Kontroller konsekvensene og bekreft/)).toBeVisible();
 expect((await(await page.request.get(api+`jobs/${id}/`)).json()).revision).toBe(before.revision);
 await page.getByRole('button',{name:'Bekreft ny revisjon og fortsett'}).click();
 await expect(page.getByRole('heading',{name:'Hvem skal reglene gjelde'})).toBeVisible();
 const after=await(await page.request.get(api+`jobs/${id}/`)).json();
 expect(after.payload.mapping.CSV.ignored).toContain('Region');
 expect(after.payload.selection).toEqual(before.payload.selection);
 expect(after.payload.rules).toEqual(before.payload.rules);
 await page.getByRole('link',{name:'Personer',exact:true}).click();await expect(page).toHaveURL(/\/people$/);
 // Failed B load must never leave A writable under B's URL.
 await page.goto(`/import-v2?job=${id}`);await expect(page.getByRole('heading',{name:'Kontroller mapping',exact:true})).toBeVisible();await page.goto('/import-v2?job=999999');await expect(page.getByRole('alert')).toContainText('Kunne ikke åpne');await expect(page.getByRole('button',{name:'Jobbregler',exact:true})).toHaveCount(0);
 await page.goto('/import-v2');await expect(page.getByRole('textbox',{name:/^Jobbnavn/})).toBeEnabled();
});
