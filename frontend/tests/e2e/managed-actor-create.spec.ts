import {expect,test} from "@playwright/test";
import {readFileSync} from "node:fs";
import {loginAsEditor,setupMockEditorApi} from "./mockEditorApi";

for(const lost of [true,false,"before"]) test("shared form selects registry values and private image once"+(lost==="before"?" after interrupted request":lost?" after interrupted reply":""),async({page})=>{
  const fixture=await setupMockEditorApi(page);
  Object.assign(fixture.tenants[0],{image_asset_feature_enabled:true});
  const catalog=[{id:500,name:"Felles musikk",slug:"music",kind:"shared_editorial"}];
  const profile={name:"Ny scene",org_number:"974760673",email:"info@example.org",website_url:"https://scene.example.org/",description:null};
  const image=readFileSync("tests/fixtures/editor-image-synthetic.png");
  const tags={shared:catalog,internal:[],internal_catalog:[],revision:"a".repeat(64),can_write_shared:true,can_write_internal:true};
  const queryIds:(number|null)[]=[];
  let puts=0,reads=0,operation="",draftId="";
  await page.route("**/api/tenants/1/editorial-tags/",r=>r.fulfill({json:{mode:"shared",enabled:true,profile_journey:true,shared_catalog:catalog}}));
  await page.route("**/api/tenants/1/editorial-tags/organization/81/",r=>r.fulfill({json:tags}));
  await page.route("**/api/tenants/1/places/context/",r=>r.fulfill({json:{enabled:false}}));
  await page.route("**/api/tenants/1/managed-profiles/organization/",r=>r.fulfill({json:[]}));
  await page.route("**/api/tenants/1/managed-profiles/organization/brreg/",async r=>{
    const body=r.request().postDataJSON();
    expect(body.query).toEqual(body.organization_id?{org_number:profile.org_number}:{name:profile.name});
    queryIds.push(body.organization_id);
    await r.fulfill({json:{candidates:[{name:"Ny scene AS",org_number:profile.org_number,
      unit_type:"enhet",website_url:profile.website_url,municipalities:"Harstad"}]}});
  });
  await page.route("**/api/tenants/1/managed-image-drafts/state/",async r=>{
    draftId=r.request().postDataJSON().draft_id;
    await r.fulfill({json:{active_selection:null,expected_revision:0,brave_search_enabled:true}});
  });
  await page.route("**/api/tenants/1/managed-image-drafts/upload-process/",async r=>{
    expect(r.request().postDataBuffer()!.toString("latin1")).not.toContain("Testnotat");
    await r.fulfill({json:{status:"draft",approval_ref:"private-ref",warnings:[],variants:["square"],
      draft_preview:"data:image/png;base64,"+image.toString("base64")}});
  });
  await page.route("**/api/tenants/1/managed-profiles/organization/new/",async r=>{
    const body=r.request().postDataJSON();if(puts)expect(body.operation_id).toBe(operation);operation=body.operation_id;
    expect(body.values).toEqual(profile);
    expect(body.tags).toEqual({shared_ids:[500],internal_names:["Test"]});
    expect(body.note).toBe("Testnotat");
    expect(body.image_draft).toMatchObject({draft_id:draftId,approval_ref:"private-ref",rights_confirmed:true});
    puts++;
    if(lost&&puts===1){await r.abort("failed");return;}
    await r.fulfill({status:201,json:{entity_id:81,operation_id:operation}});
  });
  await page.route("**/api/tenants/1/canonical-assignment-read-back/",async r=>{
    expect(r.request().postDataJSON()).toEqual({operation_id:operation});reads++;
    await r.fulfill({json:{committed:lost!=="before",entity_id:81,entity_type:"organization"}});
  });
  await page.route("**/api/tenants/1/managed-profiles/organization/81/",r=>r.fulfill({json:{
    core:{...profile,is_published:false},revision:"a".repeat(64),note:{state:"text",value:"Testnotat",revision:1},
    can_write_core:true,can_publish:true,can_write_private:true,
  }}));
  await page.route("**/api/tenants/1/image-home/81/",r=>r.fulfill({status:403,json:{}}));
  await page.goto("/organizations");await loginAsEditor(page);
  await page.getByRole("link",{name:"Ny aktør"}).click();
  await page.getByRole("textbox",{name:/^Navn/}).fill(profile.name);
  await page.locator("summary").filter({hasText:"Internt notat"}).click();
  await page.locator("summary").filter({hasText:"Kategorisering og tags"}).click();
  await page.getByRole("textbox",{name:/Privat notat/}).fill("Testnotat");
  await page.getByRole("textbox",{name:/Interne tags/}).fill("Test");
  await page.getByRole("textbox",{name:/E-post/}).fill(profile.email);
  await page.getByRole("button",{name:/Legg til intern tag/}).click();
  await page.getByRole("button",{name:"Felles musikk"}).click();
  await page.getByRole("button",{name:"Velg bilde",exact:true}).click();
  await page.getByRole("button",{name:"Last opp bilde",exact:true}).click();
  await page.locator("input[type=file]").setInputFiles("tests/fixtures/editor-image-synthetic.png");
  await page.getByRole("button",{name:"Prosesser valgt bilde"}).click();
  await page.getByRole("checkbox",{name:/Jeg bekrefter/}).check();
  await page.getByRole("button",{name:"Godkjenn bildevalget"}).click();
  await page.getByRole("button",{name:"Hent fra BRREG"}).click();
  await page.getByRole("radio",{name:/Ny scene AS/}).check();
  await page.getByRole("checkbox",{name:/Org.nr/}).check();
  await page.getByRole("checkbox",{name:/Nettside/}).check();
  await page.getByRole("button",{name:"Bruk valgte felt"}).click();
  await expect(page.getByRole("textbox",{name:/^Navn/})).toHaveValue(profile.name);
  await expect(page.getByRole("textbox",{name:/Privat notat/})).toHaveValue("Testnotat");
  await expect(page.getByText("Bildevalget er godkjent")).toBeVisible();
  await page.getByRole("button",{name:"Opprett aktør",exact:true}).last().click();
  if(lost==="before")await page.getByRole("button",{name:"Send samme utkast igjen"}).click();
  await page.getByRole("link",{name:"Åpne lagret aktør"}).click();
  await expect(page.getByRole("textbox",{name:/^Navn/})).toHaveValue(profile.name);
  await page.locator("summary").filter({hasText:"Lenker og sosiale medier"}).click();
  await expect(page.getByRole("textbox",{name:/Nettside/})).toHaveValue(profile.website_url);
  await page.getByRole("button",{name:"Hent fra BRREG"}).click();
  await expect(page.getByText("Ny scene AS · enhet")).toBeVisible();
  expect(queryIds).toEqual([null,81]);
  expect([puts,reads]).toEqual([lost==="before"?2:1,lost?1:0]);
});
