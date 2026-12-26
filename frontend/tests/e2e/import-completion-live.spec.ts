import {expect,test,type Page} from "@playwright/test";

const evidence=process.env.IMPORT_COMPLETION_EVIDENCE;
const host="http://127.0.0.1:4283";
const enabled=process.env.IMPORT_COMPLETION_E2E==="synthetic-only";

test.beforeEach(async({page,baseURL})=>{
  test.skip(!enabled,"Requires scripts/import_completion_e2e_fixture.py and an isolated server");
  if(baseURL!==host||!["kn_dec_ux_final","kn_dec_ux_rerun"].includes(process.env.DB_NAME??""))throw new Error("Expected isolated PostgreSQL fixture");
  await page.goto("/organizations");
  await page.getByRole("textbox",{name:"Brukernavn"}).fill("synthetic");
  await page.getByLabel("Passord",{exact:true}).fill("synthetic-import-only");
  await page.getByRole("button",{name:"Logg inn",exact:true}).click();
  await page.getByRole("link",{name:"Import 2.0",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Ny importjobb"})).toBeVisible();
});

async function capture(page:Page,view:string){
  for(const [width,height] of [[1366,768],[1440,900],[1920,1080],[390,844],[683,384]]){
    await page.setViewportSize({width,height});
    await page.evaluate(async()=>{await document.fonts.ready;window.scrollTo(0,0);});
    await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    if(evidence)await page.screenshot({path:evidence+"/after-"+view+"-"+width+".png",fullPage:true});
  }
  await page.setViewportSize({width:1440,height:900});
}

test("an open candidate can be located and returned to without completing",async({page})=>{
  await page.goto("/import-v2?job=3&step=analysis");
  await page.getByRole("button",{name:/Samlet sluttkontroll/}).click();
  await expect(page.getByRole("heading",{name:"Planlagte handlinger"})).toBeVisible();
  await expect(page.getByRole("button",{name:"Fullfør import"})).toHaveCount(0);
  await page.getByRole("button",{name:"Åpne første uavklarte"}).click();
  await expect(page.locator(".import-review-profile")).toContainText("Scene Nord");
  await page.getByRole("button",{name:/Samlet sluttkontroll/}).click();
  await expect(page.getByRole("button",{name:"Åpne første uavklarte"})).toBeVisible();
});

test("three actors and a person are visible together and can be inspected and edited",async({page})=>{
  await page.goto("/import-v2?job=1&step=review");
  await expect(page.locator(".import-review-profile")).toBeVisible();
  await page.getByRole("button",{name:/Samlet sluttkontroll/}).click();
  await expect(page.getByRole("button",{name:/^Åpne /})).toHaveCount(5);
  await capture(page,"finalcheck");
  await page.getByRole("button",{name:/Kontroller offentlige endringer/}).click();
  const rows=page.locator(".import-public-row");
  await expect(rows).toHaveCount(4);
  await expect(rows.last()).toContainText("Saga Lund hos Fjordfestivalen");
  const confirm=page.getByRole("checkbox",{name:/Jeg har kontrollert/});
  await expect(confirm).not.toBeChecked();
  await expect(page.getByRole("button",{name:"Fullfør import"})).toBeDisabled();
  await capture(page,"publiccheck");
  await rows.last().getByRole("button",{name:"Se før og etter"}).click();
  await expect(page.locator(".import-public-compare")).toContainText("Produsent");
  await expect(page.locator(".import-public-compare")).toContainText("Ikke offentlig");
  await confirm.check();
  await rows.last().getByRole("button",{name:"Endre"}).click();
  await expect(page.locator(".import-review-profile")).toContainText("Saga Lund");
  await page.getByRole("button",{name:/Samlet sluttkontroll/}).click();
  await page.getByRole("button",{name:/Kontroller offentlige endringer/}).click();
  await expect(confirm).not.toBeChecked();
});

test("a committed import survives lost response, report failure, retry and reopen",async({page})=>{
  await page.goto("/import-v2?job=1&step=finalcheck");
  await page.getByRole("button",{name:/Kontroller offentlige endringer/}).click();
  await page.getByRole("checkbox",{name:/Jeg har kontrollert/}).check();
  let saves=0, deliveries=0;
  await page.route("**/final/",async route=>{
    if(route.request().method()!=="POST")return route.continue();
    saves++;
    expect((await route.fetch()).status()).toEqual(200);
    return route.abort("failed");
  });
  await page.route("**/result/",async route=>{
    if(route.request().method()!=="POST")return route.continue();
    if(++deliveries===1)return route.fulfill({status:503,json:{}});
    return route.continue();
  });
  await page.getByRole("button",{name:"Fullfør import"}).click({clickCount:2});
  await expect(page.getByRole("heading",{name:"Importen er fullført"})).toBeVisible();
  await expect(page.getByRole("alert")).toContainText("Importen er lagret");
  await page.reload();
  await expect(page.getByRole("button",{name:"Lag rapport"})).toBeVisible();
  expect(deliveries).toBe(1);
  await page.getByRole("button",{name:"Lag rapport"}).click();
  await expect(page.getByRole("link",{name:"Last ned rapport"})).toBeVisible();
  await capture(page,"result");
  const download=page.waitForEvent("download");
  await page.getByRole("link",{name:"Last ned rapport"}).click();
  expect((await download).suggestedFilename()).toBe("import-1.json");
  await page.getByRole("button",{name:"Se rapporten"}).click();
  await expect(page.getByText("Kobling mellom person og aktør")).toBeVisible();
  await page.getByRole("button",{name:/Start ny import/}).click();
  await page.getByRole("button",{name:"Importoversikt"}).click();
  await page.getByRole("button",{name:/Åpne Kulturkontakter/}).click();
  await expect(page.getByRole("heading",{name:"Importen er fullført"})).toBeVisible();
  await page.goto("/import-v2?job=1&step=review");
  await expect(page.getByRole("link",{name:"Saga Lund"})).toHaveAttribute("href",/^\/people\/\d+$/);
  await page.getByRole("link",{name:"Fjordfestivalen"}).click();
  await expect(page).toHaveURL(/\/organizations\/\d+$/);
  expect(saves).toBe(1);
  expect(deliveries).toBe(2);
});

test("private actions finish directly and only once",async({page})=>{
  await page.goto("/import-v2?job=2&step=finalcheck");
  await expect(page.getByText("Ingen offentlige endringer.")).toBeVisible();
  await expect(page.getByRole("checkbox")).toHaveCount(0);
  await page.getByRole("button",{name:"Fullfør import"}).click();
  await expect(page.getByRole("link",{name:"Scene Vest"})).toBeVisible();
  await expect(page.getByRole("link",{name:"Last ned rapport"})).toBeVisible();
});

test("a new logo is previewed in the plan and an interrupted image delivery resumes separately",async({page})=>{
  await page.goto("/import-v2?job=4&step=review");
  await page.getByRole("button",{name:"Velg aktørbilde"}).click();
  const logo=await page.evaluate(()=>{
    const canvas=document.createElement("canvas");
    canvas.width=1024;canvas.height=768;
    const ctx=canvas.getContext("2d")!;
    ctx.fillStyle="#174839";ctx.fillRect(0,0,1024,768);
    ctx.font="bold 300px sans-serif";ctx.fillStyle="white";ctx.fillText("SL",320,500);
    return canvas.toDataURL().split(",")[1];
  });
  await page.getByLabel("Bildetype",{exact:true}).selectOption("logo");
  await page.getByLabel("Bildefil",{exact:true}).setInputFiles({name:"logo.png",mimeType:"image/png",buffer:Buffer.from(logo,"base64")});
  const prepare=page.getByRole("button",{name:"Bearbeid opplastet bilde"});
  if(await prepare.isVisible())await prepare.click();
  await page.getByLabel("Alternativ tekst",{exact:true}).fill("Scene Logo");
  await page.locator(".import-image-rights input").check();
  await page.getByRole("button",{name:/Lagre bildevalg|Godkjenn bildevalget/}).click();
  await expect(page.getByRole("img",{name:"Privat godkjent aktørbilde"})).toBeVisible();
  await page.getByRole("button",{name:"Godkjenn og neste"}).click();
  await page.getByRole("button",{name:/Samlet sluttkontroll/}).click();
  await page.getByRole("button",{name:/Kontroller offentlige endringer/}).click();
  await expect.poll(()=>page.locator("img.import-public-square").evaluate(el=>(el as HTMLImageElement).naturalWidth)).toEqual(512);
  await page.getByRole("checkbox",{name:/Jeg har kontrollert/}).check();
  let saves=0;
  page.on("request",r=>{if(r.url().endsWith("/final/")&&r.method()==="POST")saves++;});
  const delivered:number[]=[];
  await page.route("**/result/",async route=>{
    if(route.request().method()!=="POST")return route.continue();
    const ordinal=route.request().postDataJSON().ordinal;
    if(ordinal===0&&delivered.length===1){delivered.push(ordinal);return route.fulfill({status:503,json:{}});}
    delivered.push(ordinal);
    return route.continue();
  });
  await page.getByRole("button",{name:"Fullfør import"}).click();
  await expect(page.getByRole("alert")).toContainText("Importen er lagret");
  await expect(page.getByRole("link",{name:"Last ned rapport"})).toBeVisible();
  await page.reload();
  await page.getByRole("button",{name:"Fullfør bildelevering"}).click();
  await expect(page.getByRole("heading",{name:"Gjenstående arbeid"})).toHaveCount(0);
  expect(delivered).toEqual([-1,0,0]);
  expect(saves).toBe(1);
});
