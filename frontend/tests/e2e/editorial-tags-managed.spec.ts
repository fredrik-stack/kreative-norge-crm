import {expect,test,type Page} from "@playwright/test";
import {setupMockEditorApi,loginAsEditor} from "./mockEditorApi";

async function setup(page:Page,entity:"organization"|"person",lostReply=false,missingProfile=false){
  const state=await setupMockEditorApi(page);
  const id=entity==="organization"?state.organizations[0].id:state.persons[0].id;
  let catalog=[{id:300,name:"Samme navn",slug:"samme",kind:"shared_editorial"},{id:301,name:"Annet Musikkontors tag",slug:"annet",kind:"shared_editorial"}];
  let data={shared:[catalog[0]],internal:[{id:300,name:"Samme navn",slug:"samme",kind:"internal"}],internal_catalog:[{id:300,name:"Samme navn",slug:"samme",kind:"internal"}],revision:"a".repeat(64),can_write_shared:true,can_write_internal:true};
  const writes:Array<{path:string;method:string;payload:unknown}>=[];
  const prefix=`/api/tenants/1/editorial-tags/${entity}/${id}/`;
  let puts=0,readbacks=0,committedOperation="";
  await page.route("**/api/tenants/1/editorial-tags/",async route=>{
    if(route.request().method()==="POST"){
      const p=route.request().postDataJSON();expect(p.kind).toBe("shared_editorial");
      const tag={id:302,name:p.name,slug:"new-shared",kind:"shared_editorial"};catalog=[...catalog,tag];
      await route.fulfill({status:201,json:tag});return;
    }
    await route.fulfill({json:{mode:"shared",enabled:true,shared_catalog:catalog,can_create_shared:true}});
  });
  await page.route(`**${prefix}`,async route=>{
    if(route.request().method()==="PUT"){
      puts++;const p=route.request().postDataJSON();committedOperation=p.operation_id;expect(p.revision).toBe(data.revision);
      data={...data,shared:catalog.filter(t=>p.shared_ids.includes(t.id)),internal:p.internal_names.map((name:string,i:number)=>({id:900+i,name,slug:"private",kind:"internal"})),revision:"b".repeat(64)};
      if(lostReply){await route.abort("failed");return;}
      await route.fulfill({json:{revision:data.revision,saved:true}});return;
    }
    if(missingProfile){await route.fulfill({status:404,json:{detail:"Not found"}});return;}
    await route.fulfill({json:data});
  });
  await page.route(`**${prefix}read-back/`,async route=>{readbacks++;expect(route.request().postDataJSON().operation_id).toBe(committedOperation);await route.fulfill({json:{committed:true,current:true,revision:data.revision}});});
  page.on("request",r=>{if(["PUT","POST","PATCH","DELETE"].includes(r.method())&&r.url().includes("/api/tenants/"))writes.push({path:r.url(),method:r.method(),payload:r.postDataJSON()});});
  await page.goto(entity==="organization"?`/organizations/${id}`:`/people/${id}`);await loginAsEditor(page);
  const section=page.locator("details").filter({has:page.locator("summary strong",{hasText:"Kategorisering og tags"})});
  if(!missingProfile){await section.locator("summary").click();await expect(section.getByRole("group",{name:"Valgte tags",exact:true})).toBeVisible();}
  return {section,writes,profileName:entity==="organization"?state.organizations[0].name:state.persons[0].full_name,counters:()=>({puts,readbacks}),data:()=>data};
}

for(const width of [1280,390])for(const entity of ["organization","person"] as const){
  test(`${entity} typed tags save/reopen at ${width}px`,async({page})=>{
    await page.setViewportSize({width,height:900});const f=await setup(page,entity);
    const selected=f.section.getByRole("group",{name:"Valgte tags",exact:true});
    const shared=selected.getByRole("button",{name:"Fjern felles tag Samme navn",exact:true});
    const internal=selected.getByRole("button",{name:"Fjern intern tag Samme navn",exact:true});
    await expect(shared).toBeVisible();await expect(internal).toHaveCSS("background-color","rgb(200, 250, 0)");
    await expect(shared).not.toHaveCSS("background-color","rgb(200, 250, 0)");
    await f.section.getByRole("textbox",{name:"Søk tag",exact:true}).fill("Annet");
    await f.section.getByRole("group",{name:"Felles taggforslag"}).getByRole("button",{name:"Annet Musikkontors tag",exact:true}).click();
    await f.section.getByRole("textbox",{name:"Søk tag",exact:true}).fill("Ny felles");
    await f.section.getByRole("button",{name:"Opprett felles tag",exact:true}).click();
    await expect(selected.getByRole("button",{name:"Fjern felles tag Ny felles",exact:true})).toBeVisible();
    await f.section.getByRole("radio",{name:"Intern tag",exact:true}).check();
    await f.section.getByRole("textbox",{name:"Søk tag",exact:true}).fill("Samme");
    await expect(f.section.getByRole("group",{name:"Interne taggforslag"}).getByRole("button",{name:"Samme navn",exact:true})).toBeVisible();
    await f.section.getByRole("textbox",{name:"Interne tags",exact:true}).fill("Samme navn, Privat ny");
    await f.section.locator("summary").click();await expect(f.section.locator("summary small")).toContainText("Privat ny");
    await page.getByRole("button",{name:entity==="organization"?"Lagre aktør":"Lagre person",exact:true}).first().click();
    await expect.poll(()=>f.counters().puts).toBe(1);
    await expect(page.locator(".profile-form-actions .profile-status").first()).toContainText(/lagret/i);
    const write=f.writes.find(r=>r.method==="PUT")!;
    expect(write.payload).toMatchObject({shared_ids:[300,301,302],internal_names:["Samme navn","Privat ny"]});
    expect(f.writes.some(r=>r.method==="PATCH"||r.path.includes("/tags/"))).toBe(false);
    await page.reload();
    if(entity==="person"){await page.getByRole("link",{name:"Personer",exact:true}).click();await page.getByRole("searchbox",{name:"Søk personer",exact:true}).fill(f.profileName);}
    await page.locator(entity==="organization"?".editor-card-grid":".person-results").getByRole("button",{name:f.profileName,exact:true}).click();
    await page.getByRole("dialog").getByRole("button",{name:"Rediger",exact:true}).click();
    await expect(f.section.locator("summary small")).toContainText("Ny felles");
    await expect(f.section.locator("summary small")).toContainText("Privat ny");
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);
  });
}

test("lost tag PUT is read back, never retried or sent through legacy",async({page})=>{
  const f=await setup(page,"organization",true);
  await f.section.getByRole("radio",{name:"Intern tag",exact:true}).check();
  await f.section.getByRole("textbox",{name:"Interne tags",exact:true}).fill("Confirmed private");
  await page.getByRole("button",{name:"Lagre aktør",exact:true}).first().click();
  await expect(page.locator(".profile-form-actions .profile-status").first()).toContainText(/lagret/i);
  expect(f.counters()).toEqual({puts:1,readbacks:1});
  expect(f.writes.some(r=>r.method==="PATCH")).toBe(false);
});


test("managed tag draft participates in the existing navigation guard",async({page})=>{
  const f=await setup(page,"organization");
  await f.section.getByRole("radio",{name:"Intern tag",exact:true}).check();
  await f.section.getByRole("textbox",{name:"Interne tags",exact:true}).fill("Unsaved private");
  await page.getByRole("link",{name:"Personer",exact:true}).click();
  await expect(page.getByRole("dialog").getByText("Aktørskjema",{exact:true})).toBeVisible();
  expect(f.counters().puts).toBe(0);
});


test("profile 404 after managed context never falls back to legacy form or writer",async({page})=>{
  const f=await setup(page,"organization",false,true);
  await expect(f.section.getByRole("alert")).toContainText("Tags kunne ikke hentes");
  await expect(f.section.getByRole("textbox",{name:"Interne tags",exact:true})).toHaveCount(0);
  await page.getByRole("textbox",{name:"Navn",exact:true}).fill("Retained draft");
  await page.getByRole("button",{name:"Lagre aktør",exact:true}).first().click();
  await expect(page.getByRole("textbox",{name:"Navn",exact:true})).toHaveValue("Retained draft");
  expect(f.writes.some(r=>r.method==="PATCH"||r.method==="PUT")).toBe(false);
});
