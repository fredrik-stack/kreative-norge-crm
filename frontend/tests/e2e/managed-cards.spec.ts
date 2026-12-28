import { expect, test, type Page } from "@playwright/test";
import { loginAsEditor, setupMockEditorApi } from "./mockEditorApi";

async function setup(page: Page, path: string) {
  const state=await setupMockEditorApi(page);
  state.tenants.push({...state.tenants[0],id:2,name:"Andre kontor",slug:"andre"});
  await page.route("**/api/tenants/2/editorial-tags/",r=>r.fulfill({json:{
    mode:"shared",enabled:true,profile_journey:true,contact_journey:true,shared_catalog:[],
  }}));
  await page.route("**/api/tenants/2/managed-profiles/*/",r=>r.fulfill({status:503,json:{}}));
  const labels = (name: string) => Array.from({length: 5}, (_,id) => ({id:id+1, name:name+" "+id, slug:name+id}));
  const common = {tags:labels("Sommerfestival"),internal_tags:labels("Årlig møte"),categories:labels("Scene"),
    subcategories:labels("Arrangør").map(t=>({...t,category_id:t.id})), place_text:"Harstad",place_search:"Harstad - Hárstták",note:"Privat oppfølging",note_state:"text"};
  const actors = ["Fiktiv scene", "Prøveklubb", ...Array.from({length:14},(_,i)=>"Langt fiktivt navn på konsertscene med mange ord i Nord-Norge og veien videre "+i)].map((name,i) => ({
    ...common, id:i+10, name, description:"Åpen programtekst. ".repeat(40),is_published:true,
  }));
  const contacts = ["+4790000002","to@example.invalid","+4790000001","en@example.invalid"].map((value,idx)=>({
    id:idx+1, type:idx%2?"EMAIL":"PHONE", value, is_primary:idx>1, phone_dial_uri:idx%2?null:"tel:"+value,
  }));
  const relations = actors.slice(0,2).map((actor,i)=>({
    id:i+50,organization_id:actor.id, organization_name:actor.name, role:i?"Program":"Ledelse",
    status:"ACTIVE",publish_person:true, actor_published:true,public_contact_ids:[i+3],
    title:i?"Bookingansvarlig":"Daglig leder",
  }));
  const person = {...common,id:23,full_name:"Ada Eksempel",relations,contacts};
  const colleague={...person,id:24,full_name:"Bea Test",relations:[{...relations[0],id:99,public_contact_ids:[]}],
    contacts:contacts.map(c=>({...c,id:c.id+10})).reverse()};
  const others = Array.from({length:16},(_,i)=>({...common,full_name:"Fiktiv person "+i,id:100+i,contacts:[],relations:[]}));
  await page.route("**/api/tenants/1/contact-profiles/23/",r=>r.fulfill({json:{
    ...person,actors,can_write:true,revision:"c".repeat(64),
  }}));
  await page.route("**/api/tenants/1/editorial-tags/",r=>r.fulfill({json:{
    mode:"shared",enabled:true,profile_journey:true,contact_journey:true,shared_catalog:common.tags,
  }}));
  await page.route("**/api/tenants/1/managed-profiles/organization/",async r=>{
    await new Promise(resolve=>setTimeout(resolve,100));
    await r.fulfill({json:actors});
  });
  await page.route("**/api/tenants/1/managed-profiles/person/",async r=>{
    await new Promise(resolve=>setTimeout(resolve,100));
    await r.fulfill({json:[...others,person,colleague]});
  });
  await page.route("**/api/tenants/1/places/context/",r=>r.fulfill({json:{enabled:false}}));
  await page.route("**/api/tenants/1/import-v2/context/",r=>r.fulfill({json:{enabled:false}}));
  for (const [kind,id,core] of [["organization",10,{name:actors[0].name}],["person",23,{full_name:person.full_name}]] as const) {
    await page.route(`**/api/tenants/1/editorial-tags/${kind}/${id}/`,r=>r.fulfill({json:{
      revision:"b".repeat(64),shared:[],internal:[],internal_catalog:[],can_write_shared:true,can_write_internal:true,
    }}));
    await page.route(`**/api/tenants/1/managed-profiles/${kind}/${id}/`,r=>r.fulfill({json:{
      preview:{places:["Valgt sted"],image:{url:"/synthetic.png",alt:"Offentlig logo"},
        people:[{full_name:"Ada Eksempel",title:"Daglig leder",public_contacts:[{type:"EMAIL",value:"en@example.invalid"}]}]},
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
  if(path==="/organizations?filters"){
    actors[0].tags=[{name:"jazz",id:400,slug:"jazz"}];
    actors[0].internal_tags=[{name:"arrangør Nordland",id:410,slug:"nordland"}];
    actors[1].tags=[];
    state.categories.push({...state.categories[0],id:101,name:"Litteratur",slug:"litteratur"});
    state.subcategories.push({...state.subcategories[0],id:201,name:"Konsertarrangører",slug:"konsertarrangrer"});
    state.subcategories.push({...state.subcategories[0],id:202,name:"Musikere",slug:"musikere",category:state.categories[1]});
    actors.forEach((actor,i)=>{
      actor.categories=i?[state.categories[0]]:[];
      actor.subcategories=i?[{...state.subcategories[1],category_id:100}]:[];
    });
  }
  await page.goto(path); await loginAsEditor(page);
  await expect(page.locator("#tenant-select")).toBeVisible();
  return {actors,person};
}

for (const width of [390, 1366]) test(`shared contact cards, filters, focus and role per office at ${width}`, async ({page},info)=>{
  await page.setViewportSize({width,height:776});
  const {actors,person} = await setup(page,"/people");
  const search = page.getByRole("searchbox",{name:"Søk personer"});
  await expect(page.getByText("Finn en person")).toBeVisible();
  await expect(page.locator("article, tbody")).toHaveCount(0);
  const tag = page.getByRole("textbox",{name:"Søk tag"});
  await tag.fill(" A\u030ARLIG   møte ");
  await page.getByRole("button",{name:"Årlig møte 2 Intern tag"}).click();
  await search.fill("Hárstták");
  await expect(page.locator(".person-results th")).toHaveText(["Navn og tittel","Aktører","Kontakt","Sted","Kategorier og tags"]);
  const row = page.locator(".person-results tbody tr").filter({hasText:person.full_name});
  await expect(row).toContainText("Daglig leder");
  await expect(row.locator("td").nth(3)).toHaveText("Harstad");
  if(width>800) {
    const widths=await row.locator("td").evaluateAll(cells=>cells.map(c=>Math.round(100*c.getBoundingClientRect().width/c.parentElement!.getBoundingClientRect().width)));
    expect(widths).toEqual([22,22,24,14,18]);
  } else await expect(row.locator("td").first()).not.toHaveCSS("display","table-cell");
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
    await expect(dialog.locator(".editor-contact-card")).toHaveCount(2);
    await expect(dialog.locator(".contact-channels a")).toHaveText([...expected,...expected]);
    await expect(dialog.locator(".contact-channels svg")).toHaveCount(8);
    await expect(dialog.locator(".contact-channels a").last()).toHaveAttribute("href","tel:+4790000002");
    await expect(dialog.getByText("Offentlig",{exact:true})).toHaveCount(1);
    if(mode==="x"){
      await page.screenshot({path:info.outputPath("shared-actor.png")});
      await dialog.getByRole("button",{name:"Vis mer",exact:true}).click();
      await dialog.getByRole("button",{name:"Vis mindre",exact:true}).click();
      await dialog.getByRole("button",{name:"Lukk kort",exact:true}).click();
    }else if(mode==="escape")await page.keyboard.press("Escape");
    else if(mode==="back")await page.goBack();
    else await page.mouse.click(3,3);
    await expect(opener).toBeFocused();
    expect(await page.evaluate(()=>scrollY)).toBe(top);
    await expect(search).toHaveValue("Hárstták");
    await expect(tag).toHaveValue("Årlig møte 2");
  }
  await search.fill("Bookingansvarlig");
  await expect(page.locator(".person-results tbody tr")).toHaveCount(1);
  await page.getByRole("button",{name:person.full_name,exact:true}).click();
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
  await actorRow.locator(".card-fit-internal-tag > .tag-count").click();
  await expect(dialog).toContainText("Årlig møte 4");
  await dialog.getByRole("button",{name:person.full_name}).click();
  await expect(page.getByRole("dialog",{name:person.full_name})).toBeVisible();
  await expect(page.getByRole("dialog",{name:person.full_name}).locator(".modal-thumb, img")).toHaveCount(0);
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
  await expect(page.getByRole("textbox",{name:/Fullt navn/})).toHaveValue("Ada Eksempel");
  await page.locator("summary").filter({hasText:"Aktørkoblinger"}).click();
  await expect(page.getByRole("textbox",{name:"Tittel hos aktøren"})).toHaveCount(2);
  await expect(page.getByRole("group",{name:"E-post hos aktøren"})).toHaveCount(2);
  await expect(page.getByText("Rolle hos aktøren")).toHaveCount(0);
});

test.describe("shared actor layout", () => {
  test.use({hasTouch:true});
  test("7C geometry, real overflow counts, one accessible control, also after resize",async({page})=>{
    await setup(page,"/organizations");
    const cards=page.locator(".managed-profiles .editor-card-grid article");
    await expect(cards).toHaveCount(16);
    const first=cards.first();
    await expect(first.locator("a, button")).toHaveCount(1);
    await expect(page.getByText("Vis kort",{exact:true})).toHaveCount(0);
    for(const width of [1920,1366,1440,1024,390,320,960]){
      await page.mouse.move(0,0);
      await page.setViewportSize({width,height:width===960?540:844});
      await page.evaluate(async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))});
      const rows=await cards.evaluateAll(items=>items.map(card=>{
        const el=(q:string)=>card.querySelector<HTMLElement>(q)!;
        const rect=(q:string)=>el(q).getBoundingClientRect();
        const box=card.getBoundingClientRect(),image=rect(".editor-card-thumb"), name=getComputedStyle(el(".card-name"));
        const place=rect(".editor-card-head .meta");
        const tags=Array.from(card.querySelectorAll(".card-fit")).map(slot=>{
          const area=slot.getBoundingClientRect(), pills=slot.querySelectorAll(":scope > .mini-pill");
          const count=slot.querySelector(":scope > .tag-count");
          const style=getComputedStyle(pills[0]);
          return {count:pills.length+Number(count?.textContent??0),color:style.color,font:style.fontSize,line:style.lineHeight,
            inside:[...pills,...count?[count]:[]].every(p=>{
              const r=p.getBoundingClientRect();
              return r.right<=area.right+.1 && r.bottom<=Math.min(box.bottom-11,area.bottom)+.1 && r.width>0;
            })};
        });
        // A GPU hover transform may introduce a fraction of a thousandth of a CSS pixel.
        const px=(n:number)=>Number(n.toFixed(3));
        return {height:px(box.height),width:box.width,top:box.top,img:[px(image.width),px(image.height)],mid:px(image.y+45-box.y),
          gap:px(rect(".card-name").left-image.right),weight:name.fontWeight,font:name.fontSize,line:name.lineHeight,
          place:getComputedStyle(el(".editor-card-head .meta")).fontSize,right:px(box.right-place.right),tags};
      }));
      if(width===1920)expect(rows.filter(r=>Math.abs(r.top-rows[0].top)<=1)).toHaveLength(5);
      for(const row of rows){
        expect(Math.abs(row.width-rows[0].width)).toBeLessThan(1);
        expect(row).toMatchObject({height:148,img:[90,90],mid:74,gap:10,weight:"600",font:width<=600?"17px":"13px",
          line:width<=600?"21px":"17px",place:width<=600?"13px":"12px",right:13});
        expect(row.tags).toEqual([0,1,2,3].map(i=>({count:5,color:i===3?"rgb(0, 0, 0)":"rgb(255, 255, 255)",
          font:width<=600?"12px":"10px",line:width<=600?"16px":"14px",inside:true})));
      }
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    }
    const dialog=page.getByRole("dialog",{name:"Fiktiv scene"});
    for(const q of [".card-name",".editor-card-thumb",".meta",".mini-pill",".tag-count",""]){
      if(q)await first.locator(q).first().click();else await first.click({position:{x:8,y:8}});
      await expect(dialog).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(dialog).toHaveCount(0);
    }
    await first.locator(".card-name").press("Enter");
    await expect(dialog).toBeFocused();await page.keyboard.press("Escape");
    await expect(first.locator(".card-name")).toBeFocused();
    await first.tap();await expect(dialog).toBeVisible();
  });
});

test("dependent filters and failed office switch discard private suggestions",async({page})=>{
  await setup(page,"/organizations?filters");
  const main=page.getByLabel("Hovedkategori",{exact:true});
  const sub=page.getByLabel("Underkategori",{exact:true});
  await expect(sub).toBeDisabled();
  await expect(main.locator("option")).toHaveText(["Velg hovedkategori","Ingen hovedkategori","Musikk","Litteratur"]);
  await main.selectOption("none");
  await expect(page.locator(".editor-card-grid article")).toHaveCount(1);
  await main.selectOption({label:"Musikk"});
  await sub.selectOption({label:"Konsertarrangører"});
  await expect(sub.locator("option")).toHaveCount(2);
  await expect(page.locator(".filter-summary")).toContainText("Konsertarrangører");
  await expect(page.locator(".editor-card-grid article")).toHaveCount(15);
  await main.selectOption("101");
  await expect(sub).toBeDisabled();
  await expect(sub).toHaveValue("");
  await main.selectOption("");
  const tags=page.getByRole("textbox",{name:"Søk tag"});
  await tags.fill("Årlig");
  await page.getByRole("searchbox").fill("Privat oppfølging");
  await expect(page.locator(".editor-card-grid article")).toHaveCount(15);
  await page.getByLabel("Aktivt Musikkontor").selectOption("2");
  await expect(tags).toBeDisabled();
  await expect(tags).toHaveValue("");
  await expect(page.getByRole("searchbox")).toHaveValue("");
  await expect(page.locator(".editor-card-grid article,.overview-tag-suggestion")).toHaveCount(0);
  await expect(page.locator("body")).not.toContainText("Privat oppfølging");
});

test("both save buttons, specific errors, phone country and selected preview",async({page})=>{
  await setup(page,"/organizations/10");
  const country=page.getByLabel("Land/region for telefonnummer");
  const save=page.getByRole("button",{name:"Lagre aktør",exact:true});
  await expect(save).toHaveCount(2);
  await country.selectOption("SE");
  await expect(save.first()).toBeDisabled();
  await page.getByLabel("Telefon",{exact:true}).fill("+4790000001");
  await expect(country).toHaveValue("");
  await expect(country).toBeDisabled();
  const preview=page.locator("details").filter({has:page.locator("summary strong",{hasText:"Forhåndsvisning"})});
  await preview.locator("summary").click();
  await expect(preview).toContainText("Valgt sted");
  await expect(preview.getByAltText("Offentlig logo")).toHaveAttribute("src","/synthetic.png");
  await expect(preview).toContainText("en@example.invalid");
  await expect(preview).not.toContainText(/Harstad|Årlig møte|Privat oppfølging|to@example.invalid|90000001/);
  await page.getByText("Lenker og sosiale medier",{exact:true}).click();
  const address=page.getByLabel("Facebook",{exact:true});
  await address.fill("https://x");
  let count=0;
  await page.route("**/managed-profiles/organization/10/",async r=>{
    expect(r.request().method()).toBe("PUT");
    expect(r.request().postDataJSON().values.phone_normalization_region).toBeNull();
    count++;
    await r.fulfill(count===1?{status:400,json:{code:"INVALID_FACEBOOK_URL"}}:{status:409,json:{code:"NO_CHANGES"}});
  });
  await save.first().click();
  await expect(page.locator(".field.has-error")).toHaveCount(1);
  await expect(address).toHaveAttribute("aria-invalid","true");
  await address.fill("https://example.org");
  await save.last().click();
  await expect(page.getByRole("alert").filter({hasText:"Ingen endrede verdier"})).toBeVisible();
  expect(count).toBe(2);
});

test("shared chips pack left and internal tags are discoverable in either search",async({page})=>{
  await page.setViewportSize({width:1920,height:1080});
  await setup(page,"/organizations?filters");
  await page.evaluate(()=>document.fonts.ready);
  const cards=page.locator(".editor-card-grid article");
  await expect(cards).toHaveCount(16);
  const left=cards.first().locator(".card-fit-tag > .mini-pill");
  const right=cards.first().locator(".card-fit-internal-tag > .mini-pill");
  await expect(right).toHaveText("arrangør Nordland");
  const a=(await left.boundingBox())!,b=(await right.boundingBox())!;
  expect(Math.abs(b.x-a.x-a.width-4)).toBeLessThan(.2);
  expect(b.y).toBe(a.y);
  expect(await right.evaluate(el=>el.scrollWidth<=el.clientWidth)).toBe(true);
  const second=cards.nth(1);
  expect((await second.locator(".card-fit-internal-tag > .mini-pill").first().boundingBox())!.x)
    .toBe((await second.locator(".card-name").boundingBox())!.x);
  for(const element of [page.getByRole("searchbox"),page.getByRole("textbox",{name:"Søk tag"})]){
    await element.fill("Arrangør Nordland");
    await expect(cards).toHaveCount(1);
    await element.clear();
  }
});

test("public changes keep keyboard control on top of navigation confirmation",async({page})=>{
  await setup(page,"/people/23");
  await page.locator("summary").filter({hasText:"Aktørkoblinger"}).click();
  const title=page.getByRole("textbox",{name:"Tittel hos aktøren"}).first();
  await title.fill("Ny tittel");
  await page.getByRole("link",{name:/Til personoversikt/}).click();
  await page.getByRole("button",{name:"Lagre og fortsett"}).click();
  const confirm=page.getByRole("button",{name:"Bekreft og lagre"});
  await expect(confirm).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(confirm).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(confirm).not.toBeVisible();
  await page.getByRole("button",{name:"Bli her"}).click();
  await expect(title).toHaveValue("Ny tittel");
});

test("bounded keyboard search, existing link, cancellation and atomic contact save",async({page})=>{
  const {person,actors}=await setup(page,"/organizations/10");
  const newPerson={...person,id:42,relations:[],public_places:["Synlig personsted"],full_name:"Prøve"};
  let stale=false;
  const candidates=Array.from({length:2000},(_,i)=>({...newPerson,id:42+i,full_name:"Prøve "+i}));
  await page.route("**/managed-profiles/person/",r=>r.fulfill({json:[person,...candidates]}));
  await page.route("**/managed-profiles/organization/10/",async r=>{
    if(r.request().method()==="PUT"){stale=true;return r.fulfill({status:409,json:{code:"STALE_REVISION"}});}
    return r.fulfill({json:{core:{name:stale?"Nytt grunnlag":actors[0].name,is_published:true},revision:(stale?"d":"a").repeat(64),
      preview:{places:["Synlig sted"],image:null,people:[]},publication:{revision:"e".repeat(64),people:[],tag_names:["Korrekt tag"]},
      can_write_core:true,can_publish:true,can_write_private:true,note:{state:"absent",value:null}}});
  });
  await page.route("**/contact-profiles/42/",r=>r.fulfill({json:{...newPerson,can_write:true,actors,revision:"c".repeat(64)}}));
  await page.reload();
  await expect(page.locator("#tenant-select")).toBeVisible();
  const search=page.getByRole("combobox",{name:"Knytt til eksisterende person"});
  await search.fill("Ingen match");
  await expect(page.getByText("Ingen treff",{exact:true})).toBeVisible();
  await search.fill(person.full_name);
  await expect(page.getByRole("option",{name:/Allerede tilknyttet/})).toBeDisabled();
  await search.press("Escape");
  await expect(search).toHaveValue("");
  await search.fill("Prøve");
  await expect(page.getByRole("listbox",{name:"Personforslag"}).getByRole("option")).toHaveCount(8);
  await search.press("ArrowDown");await search.press("ArrowUp");await search.press("Enter");
  const title=page.getByLabel("Tittel hos aktøren");
  await title.fill("Ny tittel");
  await expect.poll(async()=>title.evaluate(el=>el.getBoundingClientRect().bottom<=document.querySelector(".profile-save")!.getBoundingClientRect().top)).toBeTruthy();
  await page.getByLabel("Vis personen",{exact:true}).check();
  await page.getByLabel("en@example.invalid",{exact:true}).check();
  await page.getByRole("button",{name:"Forhåndsvis denne kontaktpersonen"}).click();
  const small=page.getByLabel("Offentlig kontaktforhåndsvisning");
  await expect(small).toContainText("Synlig personsted");
  const preview=page.locator("details").filter({has:page.locator("summary strong",{hasText:"Forhåndsvisning"})});
  await preview.locator("summary").click();
  await expect(preview).toContainText("Ny tittel");
  const publish=page.getByRole("switch",{name:"Vis aktøren offentlig"});
  await publish.uncheck();
  await expect(small).toContainText("Aktøren er ikke publisert");
  await expect(preview).not.toContainText("Ny tittel");
  await publish.check();
  await page.getByLabel("Beskrivelse").fill("Felles endring");
  const save=page.getByRole("button",{name:"Lagre aktør"}).last();
  await save.click();
  const dialog=page.getByRole("dialog");
  await expect(dialog).toContainText("en@example.invalid");
  await expect(dialog).not.toContainText("to@example.invalid");
  await expect(dialog).toContainText("Synlig personsted");
  await dialog.getByText("Avbryt").click();
  await expect(title).toHaveValue("Ny tittel");
  await save.click();
  const sent=page.waitForRequest(r=>r.method()==="PUT");
  await dialog.getByText("Bekreft og lagre").click();
  expect((await sent).postDataJSON()).toMatchObject({values:{description:"Felles endring"},confirmed_public:true,
    actor_contacts:[{person_id:42,revision:"c".repeat(64),relation:{action:"SET",organization_id:10,public_contact_keys:["4"]}}]});
  await expect(page.getByText(/Profilen er endret/)).toBeVisible();
  await expect(title).toHaveValue("Ny tittel");
  await page.getByRole("button",{name:"Forkast endringer"}).click();
  await expect(title).toHaveCount(0);
  await expect(page.getByRole("textbox",{name:/^Navn/})).toHaveValue("Nytt grunnlag");
  await page.getByRole("textbox",{name:/Org.nr/}).fill("974760673");
  await save.click();
  await expect(dialog).toContainText("974760673");
  await expect(dialog).toContainText("Nytt grunnlag");
  await dialog.getByText("Avbryt").click();
  await publish.uncheck();
  await save.click();
  await expect(dialog).toContainText("Synlig sted");
  await expect(dialog).toContainText("Korrekt tag");
  await expect(dialog).not.toContainText("Sommerfestival");
  const resent=page.waitForRequest(r=>r.method()==="PUT");
  await dialog.getByText("Bekreft og lagre").click();
  expect((await resent).postDataJSON().revision).toBe("d".repeat(64));
});

test("limited public preview replaces only the assigned contact without duplicating it",async({page})=>{
  await setup(page,"/organizations/10");
  await page.route("**/managed-profiles/organization/10/",r=>r.fulfill({json:{
    core:{name:"Scene",is_published:true},revision:"a".repeat(64),publication:null,
    preview:{places:[],image:null,people:[{person_id:23,full_name:"Ada Eksempel",title:"Daglig leder",public_contacts:[]}]},
    shared_names:["Sommerfestival 0"],can_write_core:true,can_publish:true,can_write_private:true,note:{state:"absent",value:null}
  }}));
  await page.reload();
  await expect(page.locator("#tenant-select")).toBeVisible();
  const preview=page.locator("details").filter({has:page.locator("summary strong",{hasText:"Forhåndsvisning"})});
  await preview.locator("summary").click();
  await expect(preview).toContainText("Daglig leder");
  await page.getByRole("button",{name:"Rediger kobling"}).click();
  await page.getByLabel("Tittel hos aktøren").fill("Programansvarlig");
  await expect(preview).toContainText("Programansvarlig");
  await expect(preview).not.toContainText("Daglig leder");
  await page.getByRole("button",{name:"Fjern kobling"}).click();
  await expect(preview).not.toContainText("Ada Eksempel");
  await page.getByText("Kategorisering og tags",{exact:true}).click();
  await page.getByPlaceholder("Søk i tags",{exact:true}).fill("Sommerfestival 1");
  await page.getByPlaceholder("Søk i tags",{exact:true}).press("Enter");
  await page.getByRole("button",{name:"Lagre aktør"}).last().click();
  await expect(page.getByRole("dialog")).toContainText("Tags · Sommerfestival 0 → Sommerfestival 1");
  await expect(page.getByRole("dialog")).not.toContainText("Årlig møte");
});
