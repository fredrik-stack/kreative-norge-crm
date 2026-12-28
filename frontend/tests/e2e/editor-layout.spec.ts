import {test,expect} from '@playwright/test';
import {setupMockEditorApi,loginAsEditor} from './mockEditorApi';

test('outer actor footer submits the main form, validates hidden fields, and follows every separate section',async({page})=>{
 const state=await setupMockEditorApi(page);state.tenants[0].current_user_role='gruppeadmin';await page.goto('/organizations');await loginAsEditor(page);
 await page.getByRole('button',{name:'Ny aktør',exact:true}).click();
 const footer=page.locator('.actor-profile-footer'); const submit=footer.getByRole('button',{name:'Opprett aktør',exact:true});
 expect(await submit.evaluate((button:HTMLButtonElement)=>button.form?.id)).toBe('organization-profile-form');
 await submit.click();await expect(page.getByLabel('Navn',{exact:false}).first()).toBeFocused();
 await page.getByLabel('Navn',{exact:false}).first().fill('Footeraktør');
 const links=page.locator('summary').filter({hasText:/^Lenker og sosiale medier/});
 await links.click();await page.getByLabel('Nettside',{exact:true}).fill('broken');await links.click();
 await submit.click();await expect(page.getByLabel('Nettside',{exact:true})).toBeFocused();
 await page.getByLabel('Nettside',{exact:true}).fill('https://example.invalid');await links.click();
 const request=page.waitForRequest(r=>r.method()==='POST'&&r.url().endsWith('/organizations/'));
 await submit.click();expect((await request).postDataJSON().name).toBe('Footeraktør');
 await expect(footer.getByRole('button',{name:'Lagre aktør',exact:true})).toBeDisabled();
 expect(await footer.evaluate(e=>Boolean(e.previousElementSibling?.textContent?.includes('Forhåndsvisning')))).toBe(true);
 await expect(footer.getByRole('button',{name:'Fjern aktør',exact:true})).toBeEnabled();
});

for (const width of [390,1366]) test(`archive preview, stale protection, restore and explicit removal at ${width}`,async({page})=>{
  await page.setViewportSize({width,height:830});
  const state = await setupMockEditorApi(page);
  state.tenants[0].current_user_role="gruppeadmin";
  const actor = state.organizations[0];
  let archived=false, protectedActor=true, stale=true;
  const operations:string[]=[];
  await page.route("**/api/tenants/1/actor-archive/", route=>route.fulfill({json:archived?[{id:10,name:actor.name}]:[]}));
  await page.route("**/api/tenants/1/actor-archive/10/", async route=>{
    if(route.request().method()==="GET")return route.fulfill({json:{
      name:actor.name,id:10,archived,basis:"unchanged",contacts:1,published:!archived,other_active:false,
      protected_assignment:protectedActor,protected_release:protectedActor,can_delete:!protectedActor,
    }});
    const payload=route.request().postDataJSON();
    expect(payload).toMatchObject({basis:"unchanged",confirmed:true});
    expect(payload.operation_id).toBeTruthy();
    if(stale){stale=false;return route.fulfill({status:409,json:{}});}
    operations.push(payload.action);
    archived=payload.action==="archive";
    state.organizations=payload.action==="restore"?[actor]:[];
    return route.fulfill({json:{archived,deleted:payload.action==="delete"}});
  });
  await page.goto("/organizations"); await loginAsEditor(page);
  const openActor = page.locator(".editor-card-grid").getByRole("button",{name:actor.name,exact:true});
  const dialog=page.getByRole("dialog");
  const edit=async()=>{
    await openActor.click();
    await dialog.getByRole("button",{name:"Rediger",exact:true}).click();
    await page.getByRole("button",{name:"Fjern aktør"}).click();
  };
  await edit();
  await expect(dialog.getByText(/Bildeutgivelser må bevares/)).toBeVisible();
  await expect(dialog.getByText(/siste synlige/)).toBeVisible();
  await expect(dialog.getByText("Slett aktør")).toHaveCount(0);
  const archive=dialog.getByRole("button",{name:"Arkiver for mitt musikkontor"});
  await page.keyboard.press("Escape");
  expect(operations).toHaveLength(0);
  await page.getByRole("button",{name:"Fjern aktør"}).click();
  await archive.click();
  await expect(dialog.getByRole("alert")).toContainText("Grunnlaget er endret");
  await dialog.getByRole("button",{name:"Lukk"}).click();
  await page.getByRole("button",{name:"Fjern aktør"}).click();
  await archive.click();
  await expect(page).toHaveURL(/\/organizations$/);
  await expect(openActor).toHaveCount(0);
  if(width<=900) {
    await expect(page.getByRole("link",{name:"Admin"})).toHaveCount(0);
    await page.setViewportSize({width:1024,height:768});
  }
  await page.getByRole("link",{name:"Admin"}).click();
  await page.getByText("Arkiverte aktører").click();
  await page.getByRole("searchbox",{name:"Søk i arkivet"}).fill("no-such-actor");
  await expect(page.getByRole("button",{name:"Gjenopprett"})).toHaveCount(0);
  await page.getByRole("searchbox",{name:"Søk i arkivet"}).clear();
  await page.getByRole("button",{name:"Gjenopprett"}).click();
  await expect(dialog.getByText(/publiseres ikke automatisk/)).toBeVisible();
  await dialog.getByRole("button",{name:"Gjenopprett aktør"}).click();
  await expect(openActor).toBeVisible();
  if(width<=900) await page.setViewportSize({width,height:844});
  // A different history in the mock represents a separate, unprotected actor.
  protectedActor=false;
  await edit();
  await expect(dialog.getByLabel("Arkiver for mitt musikkontor")).toBeChecked();
  await dialog.getByLabel("Slett aktør").check();
  await expect(dialog.getByText(/Sletting kan ikke angres/)).toBeVisible();
  await dialog.getByRole("button",{name:"Slett aktør"}).click();
  await expect(page).toHaveURL(/\/organizations$/);
  expect(operations).toEqual(["archive","restore","delete"]);
});
