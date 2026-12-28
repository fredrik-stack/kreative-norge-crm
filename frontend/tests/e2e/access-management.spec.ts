import { test, expect, type Page } from "@playwright/test";
import { loginAsEditor, setupMockEditorApi } from "./mockEditorApi";

async function start(page: Page, type: "member" | "manager" | "publisher", stale = false) {
  await setupMockEditorApi(page);
  await page.route("**/api/tenants/*/places/context/",r=>r.fulfill({json:{enabled:false}}));
  await page.route("**/api/tenants/*/import-v2/context/",r=>r.fulfill({json:{enabled:false}}));
  const context = {enabled:true,published_agreements:[] as unknown[],grants:[] as unknown[],acceptances:[] as unknown[],memberships:[] as unknown[]};
  if (type === "member") context.memberships=[{tenant_id:1,tenant_name:"Syntetisk kontor",domain_id:10,role:"leser",
    agreement:{id:20,version:1,text:"Syntetisk avtale.\nBare testdata.",effective_at:"2026-01-01T00:00:00Z"}}];
  if (type === "manager") context.grants=[{action:"manage_tenant_memberships",domain_id:10,tenant_id:1,tenant_name:"Syntetisk kontor",domain_name:"Syntetisk"}];
  if (type === "publisher") context.grants=[{action:"publish_sharing_agreement",domain_id:10,tenant_id:null,tenant_name:null,domain_name:"Syntetisk"}];
  let members: unknown[]=[];
  await page.route("**/api/auth/access-management/**",async route => {
    const path=new URL(route.request().url()).pathname;
    const data=route.request().method()==="POST" ? route.request().postDataJSON() : null;
    const json=(body: unknown,status=200)=>route.fulfill({status,json:body});
    if(path==="/api/auth/access-management/") return json(context);
    if(path.endsWith("/memberships/")) {
      if(data){members=[{...data,expected_updated_at:"2026-11-08T14:00:00+00:00"}];return json(members[0]);}
      return json(members);
    }
    if(path.endsWith("/agreements/")) {
      context.published_agreements=[{id:20,domain_id:10,...data}];return json({agreement_id:20,version:data.version},201);
    }
    if(path.endsWith("/acceptances/")) {
      if(stale)return json({code:"STALE_AGREEMENT"},409);
      context.acceptances=[{id:30,agreement_id:20,domain_id:10,version:1,revoked:false}];return json({acceptance_id:30},201);
    }
    if(path.endsWith("/revoke/")){context.acceptances=[];return json({revoked:true});}
    return json({code:"ACCESS_DENIED"},403);
  });
  await page.goto("/organizations");await loginAsEditor(page);
  await page.getByRole("link",{name:"Admin"}).click();
  await page.getByRole("link",{name:"Tilgang og avtale"}).click();
}

test("explicit own acceptance and withdrawal, desktop and mobile",async ({page},testInfo)=>{
  await start(page,"member");
  const accept=page.getByRole("button",{name:"Aksepter delingsavtalen"});await expect(accept).toBeDisabled();
  await expect(page.getByText(/Bare testdata/)).toBeVisible();
  await page.screenshot({path:testInfo.outputPath("member.png"),fullPage:true});
  await page.getByRole("checkbox").check();await accept.click();
  await expect(page.getByText("Du har akseptert denne versjonen.",{exact:false})).toBeVisible();
  await page.setViewportSize({width:390,height:844});
  await expect(page.getByText(/Åpne denne siden på en datamaskin/)).toBeVisible();
  await expect(page.getByRole("button",{name:"Tilbakekall min aksept"})).toHaveCount(0);
  await page.setViewportSize({width:1024,height:768});
  await page.getByRole("button",{name:"Tilbakekall min aksept"}).click();
  await expect(page.getByRole("button",{name:"Aksepter delingsavtalen"})).toBeVisible();
  await page.screenshot({path:testInfo.outputPath("mobile.png"),fullPage:true});
});
test("stale agreement is visible and never silently retried",async ({page},testInfo)=>{
  await start(page,"member",true);await page.getByRole("checkbox").check();
  await page.getByRole("button",{name:"Aksepter delingsavtalen"}).click();
  await expect(page.getByRole("alert")).toContainText("STALE_AGREEMENT");
  await expect(page.getByRole("button",{name:"Aksepter delingsavtalen"})).toBeDisabled();
  await page.getByRole("button",{name:"Hent status på nytt"}).click();
  await expect(page.getByRole("checkbox")).not.toBeChecked();
});
test("manager can add existing synthetic account without publication authority",async ({page},testInfo)=>{
  await start(page,"manager");await page.getByLabel("Eksisterende brukernavn").fill("synthetic-member");
  await page.getByRole("button",{name:"Lagre medlemskap"}).click();
  await expect(page.getByRole("list").getByText(/synthetic-member/)).toBeVisible();
  await expect(page.getByRole("button",{name:"Publiser godkjent versjon"})).toHaveCount(0);
  await page.screenshot({path:testInfo.outputPath("manager.png"),fullPage:true});
});
test("publisher must affirm legal approval and can read back exact publication",async ({page},testInfo)=>{
  await start(page,"publisher");
  await expect(page.getByRole("button",{name:"Publiser godkjent versjon"})).toBeDisabled();
  await page.getByLabel("Godkjent avtaletekst").fill("Syntetisk juridisk tekst – ingen reell avtale.");
  await page.getByLabel("Gjelder fra (lokal tid)").fill("2026-11-08T15:00");
  await page.getByLabel("Referanse til juridisk godkjenning").fill("SYNTHETIC-ONLY");
  await page.getByRole("checkbox").check();await page.getByRole("button",{name:"Publiser godkjent versjon"}).click();
  await page.getByText(/Publisert i domene 10/).click();
  await expect(page.getByText("Juridisk referanse: SYNTHETIC-ONLY")).toBeVisible();
  await expect(page.getByRole("button",{name:"Lagre medlemskap"})).toHaveCount(0);
  await page.screenshot({path:testInfo.outputPath("publisher.png"),fullPage:true});
});

for(const width of [1280,390]){
  test("login, single domain acceptance and immediate access refresh at "+width+" px",async ({page},testInfo)=>{
    await page.setViewportSize({width,height:844});
    const fixture=await setupMockEditorApi(page);
    fixture.tenants[0].name="Kontor 1";
    fixture.tenants[0].current_user_role="superadmin";
    await page.route("**/api/tenants/*/places/context/",r=>r.fulfill({json:{enabled:false}}));
    const agreement={id:20,version:3,text:"SYNTETISK TEST 307",effective_at:"2026-01-01T00:00:00Z"};
    const memberships=[4,5,6,7,1,2,3].map(id=>({tenant_id:id,tenant_name:"Kontor "+id,
      role:"superadmin",domain_id:10,agreement}));
    const grants=memberships.map(m=>({tenant_id:m.tenant_id,tenant_name:m.tenant_name,domain_id:10,
      action:"manage_tenant_memberships",domain_name:"Syntetisk"}));
    const accepted={id:30,agreement_id:20,domain_id:10,version:3,revoked:false};
    let posts=0;
    await page.route("**/api/auth/access-management/**",route=>{
      const path=new URL(route.request().url()).pathname;
      if(path==="/api/auth/access-management/")return route.fulfill({json:{
        enabled:true,memberships,acceptances:posts?[accepted]:[],
        grants:[...grants,{action:"publish_sharing_agreement",domain_id:10,tenant_id:null,domain_name:"Syntetisk"}],
        published_agreements:[{...agreement,domain_id:10,legal_approval_reference:"TEST-ONLY"}],
      }});
      if(path.endsWith("/memberships/"))return route.fulfill({json:[]});
      expect(path).toBe("/api/auth/access-management/domains/10/acceptances/");
      expect(route.request().postDataJSON()).toEqual({tenant_id:1,agreement_id:20,confirmed:true});
      posts++;
      return route.fulfill({status:201,json:{acceptance_id:30}});
    });
    await page.route("**/api/tenants/1/editorial-tags/",r=>r.fulfill({json:posts?
      {enabled:true,mode:"shared",profile_journey:true,shared_catalog:[]}:{enabled:false,mode:"unavailable"}}));
    await page.route("**/api/tenants/1/import-v2/context/",r=>r.fulfill({json:{enabled:!!posts}}));
    await page.goto("/organizations");
    await loginAsEditor(page);
    if(width<=900){
      await expect(page.getByText(/Les og godta gjeldende/)).toBeVisible();
      await expect(page.getByRole("button",{name:"Logg ut"})).toBeVisible();
      await expect(page.getByRole("link",{name:"Se delingsavtalen"})).toHaveCount(0);
      await page.goto("/access");
      await expect(page.getByText(/Les og godta gjeldende/)).toBeVisible();
      await expect(page.getByRole("checkbox")).toHaveCount(0);
      await page.goto("/organizations");
      await page.setViewportSize({width:1024,height:844});
    }
    const invitation=page.getByRole("region",{name:"Delingsavtale"});
    await expect(invitation).toContainText("Kontor 1");
    await expect(invitation).toContainText("versjon 3");
    await expect(invitation).toContainText("editor");
    await page.screenshot({path:testInfo.outputPath("agreement-entry.png"),fullPage:true});
    await invitation.getByRole("link",{name:"Se delingsavtalen"}).click();
    await expect(page.getByText(agreement.text)).toHaveCount(1);
    await expect(page.getByText(/Gjelder for/)).toContainText("Kontor 3");
    const box=page.getByRole("checkbox");
    const accept=page.getByRole("button",{name:"Aksepter delingsavtalen"});
    await expect(box).not.toBeChecked();
    await expect(accept).toBeDisabled();
    await expect(page.getByText(/Delt CRM-tilgang er fortsatt av/)).toHaveCount(0);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBe(true);
    await page.screenshot({path:testInfo.outputPath("single-agreement.png"),fullPage:true});
    expect(posts).toBe(0);
    await box.check();
    await accept.click();
    await expect(page.getByText(/Du har akseptert denne versjonen/)).toBeVisible();
    expect(posts).toBe(1);
    await expect(page.getByRole("link",{name:"Import",exact:true})).toBeVisible();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBe(true);
    await page.getByRole("button",{name:"Vis medlemskap og forvaltning"}).click();
    await page.getByText(/Publisert i domene 10/).click();
    await expect(page.getByText(agreement.text)).toHaveCount(1);
    await expect(page.getByText(/Juridisk referanse/)).toContainText("TEST-ONLY");
    expect(posts).toBe(1);
  });
}

test("disabled access management leaves the regular editor available",async({page})=>{
  await setupMockEditorApi(page);
  await page.goto("/organizations");
  await loginAsEditor(page);
  await expect(page.getByRole("link",{name:"Aktører"})).toBeVisible();
  await expect(page.getByRole("link",{name:"Tilgang og avtale"})).toHaveCount(0);
  await expect(page.getByRole("link",{name:"Se delingsavtalen"})).toHaveCount(0);
});
