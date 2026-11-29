import {test,expect} from '@playwright/test';
test.describe('isolated PG16 contact journey',()=>{
  test.skip(process.env.CONTACT_LIVE_E2E!=='synthetic-only','Explicit isolated local backend only');
  test.describe.configure({mode:'serial'});
  for(const width of [1280,390])test(`two-actor contact journey ${width}px`,async({page})=>{
    await page.setViewportSize({width,height:900});
    await page.goto('/organizations/1/contacts/new');
    await page.getByRole('textbox',{name:'Brukernavn'}).fill('synthetic');
    await page.getByLabel('Passord',{exact:true}).fill('synthetic-contact-only');
    await page.getByRole('button',{name:'Logg inn',exact:true}).click();
    await expect(page.getByRole('heading',{name:'Ny kontaktperson'})).toBeVisible();
    const name=`Synthetic browser ${width} ${Date.now()}`;
    await page.getByRole('textbox',{name:'Navn',exact:true}).fill(name);
    for(let i=1;i<=2;i++){
      await page.getByRole('button',{name:'Legg til e-post',exact:true}).click();
      await page.getByRole('textbox',{name:`E-post ${i}`,exact:true}).fill(`${i===1?'first':'second'}-${width}@example.invalid`);
    }
    await page.getByRole('button',{name:'Legg til telefon',exact:true}).click();
    await page.getByRole('textbox',{name:'Telefon 1',exact:true}).fill('+47 900 12 345');
    await page.getByRole('combobox',{name:'Land/region telefon 1'}).selectOption('NO');
    const first=page.locator('.contact-relation').filter({has:page.getByRole('heading',{name:'Actor 0',exact:true})});
    await first.getByRole('textbox',{name:'Tittel hos aktøren',exact:true}).fill('Director A');
    await first.getByRole('textbox',{name:'Rolle hos aktøren',exact:true}).fill('Booking');
    await first.getByRole('checkbox',{name:'Vis personen offentlig hos denne aktøren'}).check();
    await first.getByRole('checkbox',{name:`first-${width}@example.invalid`,exact:true}).check();
    await first.getByRole('button',{name:'Forhåndsvis denne kontaktpersonen'}).click();
    const preview=page.getByRole('complementary',{name:'Offentlig kontaktforhåndsvisning'});
    await expect(preview).toContainText('Director A');await expect(preview).toContainText(`first-${width}@example.invalid`);
    await expect(preview).not.toContainText(`second-${width}@example.invalid`);
    await page.getByRole('combobox',{name:'Koble personen til en annen aktør'}).selectOption('2');
    await page.getByRole('button',{name:'Legg til aktørkobling',exact:true}).click();
    const second=page.locator('.contact-relation').filter({has:page.getByRole('heading',{name:'Actor 1',exact:true})});
    await second.getByRole('textbox',{name:'Tittel hos aktøren',exact:true}).fill('Adviser B');
    await second.getByRole('checkbox',{name:'Vis personen offentlig hos denne aktøren'}).check();
    await second.getByRole('checkbox',{name:`second-${width}@example.invalid`,exact:true}).check();
    const emailRow=page.locator('.contact-edit-row').filter({has:page.getByRole('textbox',{name:'E-post 2',exact:true})});
    await emailRow.getByRole('radio',{name:'Primær intern',exact:true}).check();
    await page.getByRole('checkbox',{name:/Jeg bekrefter at endringen/}).check();
    await page.getByRole('button',{name:'Lagre person og kontakter',exact:true}).click();
    await expect(page).toHaveURL(/\/people\/\d+\/contacts$/);
    await expect(page.getByRole('textbox',{name:'Navn',exact:true})).toHaveValue(name);
    await expect(page.getByRole('button',{name:'Lagre person og kontakter',exact:true})).toBeDisabled();
    for(const [actor,title,email] of [[1,'Director A',`first-${width}@example.invalid`],[2,'Adviser B',`second-${width}@example.invalid`]] as const){
      const api=await page.request.get(`/api/public/actors/id/${actor}/`);expect(api.status()).toBe(200);
      const projected=(await api.json()).people.find((p:{full_name:string})=>p.full_name===name);
      expect(projected.title).toBe(title);expect(projected.public_contacts).toEqual([{type:'EMAIL',value:email}]);
    }
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    await page.screenshot({path:`/private/tmp/kn-6b-20261129/contacts-${width}.png`,fullPage:true});
    await page.getByRole('textbox',{name:'Navn',exact:true}).fill(name+' unsaved');
    await page.getByRole('link',{name:'Tilbake til profilen',exact:true}).click();
    await expect(page.getByRole('dialog')).toBeVisible();await page.getByRole('button',{name:'Bli her',exact:true}).click();
    await expect(page.getByRole('textbox',{name:'Navn',exact:true})).toHaveValue(name+' unsaved');
    await page.getByRole('button',{name:'Forkast endringer',exact:true}).click();
    await expect(page.getByRole('textbox',{name:'Navn',exact:true})).toHaveValue(name);
  });
});

test('live contact lost response reads exact commit once; stale draft survives',async({page})=>{
  test.skip(process.env.CONTACT_LIVE_E2E!=='synthetic-only','Explicit isolated backend only');
  await page.goto('/people/1/contacts');
  await page.getByRole('textbox',{name:'Brukernavn'}).fill('synthetic');await page.getByLabel('Passord',{exact:true}).fill('synthetic-contact-only');await page.getByRole('button',{name:'Logg inn',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Person og kontakter'})).toBeVisible();
  let puts=0,readbacks=0;
  page.on('request',r=>{if(r.url().includes('contact-profiles/1/read-back/'))readbacks++;});
  const path='**/api/tenants/1/contact-profiles/1/';
  await page.route(path,async route=>{if(route.request().method()!=='PUT'){await route.continue();return;}puts++;const response=await route.fetch();expect(response.status()).toBe(200);await route.abort('failed');});
  const committed=`Synthetic lost reply ${Date.now()}`;
  await page.getByRole('textbox',{name:'Navn',exact:true}).fill(committed);await page.getByRole('checkbox',{name:/Jeg bekrefter at endringen/}).check();await page.getByRole('button',{name:'Lagre person og kontakter',exact:true}).click();
  await expect(page.getByRole('status').filter({hasText:'Person, kontakter og aktørkoblinger er lagret.'})).toBeVisible();expect(puts).toBe(1);expect(readbacks).toBe(1);
  await page.unroute(path);
  const current=await (await page.request.get('/api/tenants/1/contact-profiles/1/')).json();
  const csrf=(await page.context().cookies()).find(c=>c.name==='csrftoken')!.value;
  const external=await page.request.put('/api/tenants/1/contact-profiles/1/',{headers:{'X-CSRFToken':csrf},data:{revision:current.revision,operation_id:crypto.randomUUID(),full_name:committed+' concurrent',contact_patch:{action:'KEEP'},relation_patch:[],confirmed_public:true}});
  expect(external.status()).toBe(200);
  await page.getByRole('textbox',{name:'Navn',exact:true}).fill(committed+' draft');await page.getByRole('checkbox',{name:/Jeg bekrefter at endringen/}).check();await page.getByRole('button',{name:'Lagre person og kontakter',exact:true}).click();
  await expect(page.getByRole('alert')).toContainText('Utkastet er beholdt');await expect(page.getByRole('textbox',{name:'Navn',exact:true})).toHaveValue(committed+' draft');
});
