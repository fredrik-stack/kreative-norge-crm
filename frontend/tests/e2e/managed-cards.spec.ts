import { expect, test, type Page } from "@playwright/test";
import { loginAsEditor, setupMockEditorApi } from "./mockEditorApi";

async function setup(page: Page, path: string) {
  await setupMockEditorApi(page);
  const labels = (name: string) => Array.from({length: 5}, (_,id) => ({id:id+1, name:name+" "+id, slug:name+id}));
  const common = {tags:labels("Sommerfestival"),internal_tags:labels("Årlig møte"),categories:labels("Scene"),
    subcategories:labels("Arrangør"), place_text:"Harstad",note:"Privat oppfølging",note_state:"text"};
  const actors = ["Fiktiv scene", "Prøveklubb"].map((name,i) => ({
    ...common, id:i+10, name, description:"Åpen programtekst. ".repeat(40),is_published:true,
  }));
  const contacts = ["+4790000002","to@example.invalid","+4790000001","en@example.invalid"].map((value,idx)=>({
    id:idx+1, type:idx%2?"EMAIL":"PHONE", value, is_primary:idx>1, phone_dial_uri:idx%2?null:"tel:"+value,
  }));
  const relations = actors.map((actor,i)=>({
    id:i+50,organization_id:actor.id, organization_name:actor.name, role:i?"Program":"Ledelse",
    status:"ACTIVE",publish_person:true, actor_published:true,public_contact_ids:[i+3],
    title:i?"Bookingansvarlig":"Daglig leder",
  }));
  const person = {...common,id:23,full_name:"Ada Eksempel",relations,contacts};
  const others = Array.from({length:16},(_,i)=>({...common,full_name:"Fiktiv person "+i,id:100+i,contacts:[],relations:[]}));
  await page.route("**/api/tenants/1/editorial-tags/",r=>r.fulfill({json:{
    mode:"shared",enabled:true,profile_journey:true,contact_journey:true,shared_catalog:common.tags,
  }}));
  await page.route("**/api/tenants/1/managed-profiles/organization/",async r=>{
    await new Promise(resolve=>setTimeout(resolve,100));
    await r.fulfill({json:actors});
  });
  await page.route("**/api/tenants/1/managed-profiles/person/",async r=>{
    await new Promise(resolve=>setTimeout(resolve,100));
    await r.fulfill({json:[...others,person]});
  });
  await page.route("**/api/tenants/1/places/context/",r=>r.fulfill({json:{enabled:false}}));
  await page.route("**/api/tenants/1/import-v2/context/",r=>r.fulfill({json:{enabled:false}}));
  for (const [kind,id,core] of [["organization",10,{name:actors[0].name}],["person",23,{full_name:person.full_name}]] as const) {
    await page.route(`**/api/tenants/1/editorial-tags/${kind}/${id}/`,r=>r.fulfill({json:{
      revision:"b".repeat(64),shared:[],internal:[],internal_catalog:[],can_write_shared:true,can_write_internal:true,
    }}));
    await page.route(`**/api/tenants/1/managed-profiles/${kind}/${id}/`,r=>r.fulfill({json:{
      revision:"b".repeat(64),core,can_write_core:true,can_write_private:true,can_publish:false,note:{state:"null",value:null},
    }}));
  }
  await page.route("**/api/tenants/1/image-home/10/",r=>r.fulfill({json:{
    revision:{organization_id:10,assignment_id:1,tenant_id:1,revision:1},
    home_tenant_name:"Fiktivt kontor",targets:[],can_write_private_image:false,
  }}));
  await page.route("**/api/tenants/1/contact-actors/10/",r=>r.fulfill({json:[
    {...relations[0], person_id:person.id, person__full_name:person.full_name},
  ]}));
  await page.goto(path); await loginAsEditor(page);
  return {actors,person};
}

for (const width of [390, 1366]) test(`shared contact cards, filters, focus and role per office at ${width}`, async ({page},info)=>{
  await page.setViewportSize({width,height:776});
  const {actors,person} = await setup(page,"/people");
  const search = page.getByRole("searchbox",{name:"Søk personer"});
  const tag = page.getByRole("textbox",{name:"Søk tag"});
  await tag.fill(" A\u030ARLIG   møte ");
  await page.getByRole("button",{name:"Årlig møte 2 Intern tag"}).click();
  await search.fill("HARSTAD");
  const row = page.getByRole("article").filter({hasText:person.full_name});
  await expect(row).toContainText("Daglig leder");
  await expect(row).toContainText("Bookingansvarlig");
  const expected = ["en@example.invalid","to@example.invalid","+4790000001","+4790000002"];
  await expect(row.locator(".contact-channels a")).toHaveText(expected);
  await expect(row.locator(".contact-channels svg")).toHaveCount(4);
  const opener = row.getByRole("button",{name:actors[0].name,exact:true});
  const dialog=page.getByRole("dialog",{name:actors[0].name});
  for(const mode of ["x","escape","back","outside"]){
    await opener.scrollIntoViewIfNeeded();
    const top = await page.evaluate(()=>scrollY);
    await opener.click();
    await expect(dialog).toBeFocused();
    await expect(dialog).toContainText("Daglig leder");
    await expect(dialog).not.toContainText("Bookingansvarlig");
    await expect(dialog.getByRole("heading",{name:"Beskrivelse"})).toBeVisible();
    await expect(dialog.getByRole("heading",{name:"Internt notat"})).toBeVisible();
    await expect(dialog.locator(".contact-channels a")).toHaveText(expected);
    await expect(dialog.locator(".contact-channels a").last()).toHaveAttribute("href","tel:+4790000002");
    await expect(dialog.getByText("Offentlig",{exact:true})).toHaveCount(1);
    if(mode==="x"){
      await page.screenshot({path:info.outputPath("shared-actor.png")});
      await dialog.getByRole("button",{name:"Lukk"}).click();
    }else if(mode==="escape")await page.keyboard.press("Escape");
    else if(mode==="back")await page.goBack();
    else await page.mouse.click(3,3);
    await expect(opener).toBeFocused();
    expect(await page.evaluate(()=>scrollY)).toBe(top);
    await expect(search).toHaveValue("HARSTAD");
    await expect(tag).toHaveValue("Årlig møte 2");
  }
  await search.fill("Bookingansvarlig");
  await expect(page.getByRole("article")).toHaveCount(1);
  await page.getByRole("button",{name:`Vis kort for ${person.full_name}`}).click();
  const linked=page.getByRole("dialog").getByRole("button",{name:actors[1].name});
  await linked.click();
  await expect(page.getByRole("dialog",{name:actors[1].name})).toContainText("Bookingansvarlig");
  await page.keyboard.press("Escape");
  await expect(linked).toBeFocused();
  await page.keyboard.press("Escape");
  await page.getByRole("link",{name:"Aktører",exact:true}).click();
  const actorSearch=page.getByPlaceholder("Søk navn, sted, kategori eller tag");
  await actorSearch.fill(" a\u030Arlig   MØTE ");
  const actorRow=page.getByRole("article").filter({hasText:actors[0].name});
  await expect(actorRow.locator(".card-fit-tag > .mini-pill").first()).toBeVisible();
  await expect(actorRow.locator(".card-fit-internal-tag > .mini-pill").first()).toBeVisible();
  await actorRow.getByRole("button",{name:/flere interne tags/}).click();
  await expect(dialog).toContainText("Årlig møte 4");
  await dialog.getByRole("button",{name:person.full_name}).click();
  await expect(page.getByRole("dialog",{name:person.full_name})).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog.getByRole("button",{name:person.full_name})).toBeFocused();
  await page.keyboard.press("Escape");
  await page.getByRole("link",{name:/Editor CRM/}).click();
  await expect(actorSearch).toHaveValue("");
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width+1);
});

test("direct card link and profile destinations from a completed import",async({page})=>{
  await setup(page,"/people?openOrg=10");
  await expect(page.getByRole("dialog",{name:"Fiktiv scene"})).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(/\/people$/);
  await page.goto("/organizations/10");
  await expect(page.getByRole("textbox",{name:"Navn",exact:true})).toHaveValue("Fiktiv scene");
  await expect(page.getByRole("region",{name:"Kontaktpersoner"}).locator(".contact-channels svg")).toHaveCount(4);
  await page.goto("/people/23");
  await expect(page.getByRole("textbox",{name:"Navn",exact:true})).toHaveValue("Ada Eksempel");
  await expect(page.getByRole("link",{name:/Rediger person, kontakter/})).toHaveAttribute("href","/people/23/contacts");
});
