import {test, expect, type Page} from "@playwright/test";
import {writeFile} from "node:fs/promises";
import {join} from "node:path";

const enabled = process.env.IMPORT_REVIEW_E2E === "synthetic-only";
const url = process.env.IMPORT_REVIEW_E2E_URL ?? "http://127.0.0.1:4273";
if (new URL(url).hostname !== "127.0.0.1") throw new Error("Review journeys require the isolated local synthetic runtime");
const evidence = process.env.IMPORT_REVIEW_EVIDENCE;
const measurements: Record<string, number> = {};
const jobIds = {
  1: Number(process.env.IMPORT_REVIEW_E2E_JOB_100 ?? 1),
  2: Number(process.env.IMPORT_REVIEW_E2E_JOB_500 ?? 2),
};

async function open(page: Page, job: 1 | 2, step = "review") {
  await page.goto(`${url}/import-v2?job=${jobIds[job]}&step=${step}`);
  const name = page.getByRole("textbox", {name:"Brukernavn"});
  await Promise.race([name.waitFor(), page.getByRole("link",{name:/^Import( 2\.0)?$/}).waitFor()]);
  if (await name.isVisible()) {
    await name.fill("place-synthetic");
    await page.getByLabel("Passord", {exact:true}).fill("synthetic-import-only");
    await page.getByRole("button", {name:"Logg inn", exact:true}).click();
  }
  if (step === "review") await expect(page.getByRole("heading", {name:"Gjennomgang", exact:true})).toBeVisible();
}

async function screenshot(page: Page, name: string) {
  if (evidence) await page.screenshot({path:join(evidence,name)});
}

async function section(page: Page, name: string) {
  const button = page.getByRole("button", {name,exact:true});
  if (await button.getAttribute("aria-expanded") !== "true") await button.click();
}

async function search(page: Page, name: string) {
  const filtered=page.waitForResponse(response=>response.request().method()==="GET"&&response.status()===200
    && response.url().includes("/review/?")&&new URL(response.url()).searchParams.get("q")===name);
  await page.getByLabel("Søk oppføring", {exact:true}).fill(name);
  const result=await (await filtered).json();
  await expect(page.locator(".import-review-controls .meta")).toContainText(`${result.total} i utvalget`);
  const candidate=page.locator(".import-review-row").filter({has:page.getByText(name,{exact:true})});
  await expect(candidate).toHaveCount(1);
  await candidate.click();
  await expect(page.getByRole("heading", {name,exact:true})).toBeVisible();
}

async function chooseVik(page:Page, originalName:string) {
  const found=page.waitForResponse(response=>response.request().method()==="GET"&&response.status()===200
    && /\/places\/\?/.test(response.url())&&new URL(response.url()).searchParams.get("q")==="Vik");
  await page.getByRole("button",{name:"Søk etter steder",exact:true}).click();
  const results=await(await found).json();
  if(results.places.some((place:{name:string;country_code:string;region:string;municipality:string})=>
    place.name==="Vik"&&place.country_code==="NO"&&place.region==="Nordland"&&place.municipality==="Sortland")) {
    await page.getByRole("button",{name:"Vik · Tettsted/sted · Sortland · Nordland · NO",exact:true}).click();
  } else {
    await page.getByRole("button",{name:"Nytt felles sted",exact:true}).click();
    await page.getByRole("textbox",{name:"Region",exact:true}).fill("Nordland");
    await page.getByRole("textbox",{name:"Kommune",exact:true}).fill("Sortland");
    await expect(page.getByRole("button",{name:`Tilbake til ${originalName}`,exact:true})).toBeDisabled();
    await page.getByRole("checkbox",{name:/Jeg bekrefter at stedet lagres/}).check();
    await page.getByRole("button",{name:"Opprett eller gjenbruk felles sted",exact:true}).click();
  }
  await expect(page.getByText("Stedet er valgt for denne kandidaten.",{exact:true})).toBeVisible();
}

test("7C: trippelpanel, 500-kandidatkjø, nabo over puljegrensen og tapt lagringssvar",async ({page})=>{
  test.skip(!enabled,"Requires the dedicated 7C browser database and API");
  test.setTimeout(75_000);
  await page.setViewportSize({width:1366,height:768});
  await open(page, 2, "analysis");
  await expect(page.getByRole("button",{name:/^(Start|Fortsett) gjennomgang$/})).toBeVisible();
  let start=performance.now();
  await page.getByRole("button",{name:/^(Start|Fortsett) gjennomgang$/}).click();
  await expect(page.locator(".import-review-row")).toHaveCount(50);
  measurements.open500=performance.now()-start;
  await expect(page.getByText("500 i utvalget", {exact:false})).toBeVisible();
  const scroll = page.locator(".import-review-scroll").first();
  await scroll.evaluate(el => el.scrollTop = el.scrollHeight);
  await expect.poll(() => scroll.evaluate(el=>el.scrollTop)).toBeGreaterThan(0);
  await screenshot(page,"7c-ko-500-laptop.png");
  await page.getByLabel("Filter",{exact:true}).selectOption("NOT_REVIEWED");
  await page.locator('[data-ordinal="49"]').click();
  await expect(page.getByRole("heading",{name:"Syntetisk aktør 047", exact:true})).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Filter",{exact:true})).toHaveValue("NOT_REVIEWED");
  await expect(page.locator('[data-ordinal="49"]')).toHaveAttribute("aria-current","true");
  let lostResponse=false;
  await page.route("**/review/49/?card=1",async route=>{
    if(route.request().method()!=="PUT") return route.continue();
    const response=await route.fetch();
    expect(response.status()).toBe(200);
    lostResponse=true;
    await route.abort("failed");
  },{times:1});
  start=performance.now();
  await page.getByRole("button",{name:"Godkjenn og gå videre",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Syntetisk aktør 048",exact:true})).toBeVisible();
  measurements.approveNextLostResponse=performance.now()-start;
  expect(lostResponse).toBeTruthy();
  await expect(page.getByLabel("Filter",{exact:true})).toHaveValue("NOT_REVIEWED");
  await page.getByRole("heading",{name:"Syntetisk aktør 048",exact:true}).click();
  await page.keyboard.press("Alt+ArrowRight");
  await expect(page.getByRole("heading",{name:"Syntetisk aktør 049",exact:true})).toBeVisible();
  await page.keyboard.press("Alt+ArrowLeft");
  await expect(page.getByRole("heading",{name:"Syntetisk aktør 048",exact:true})).toBeVisible();
  start=performance.now();
  await page.getByLabel("Søk oppføring",{exact:true}).fill("zzzz-kandidat-finnes-ikke");
  await expect(page.getByText("Ingen kandidater i dette utvalget.",{exact:true})).toBeVisible();
  await expect(page.locator(".import-review-row")).toHaveCount(0);
  measurements.searchEmpty=performance.now()-start;
  await screenshot(page,"7c-tom-ko.png");
});

test("7C: O-21, kontakt, sted, offentlig valg og privat bilde i faktisk API",async ({page})=>{
  test.skip(!enabled,"Requires the dedicated 7C browser database and API");
  test.setTimeout(100_000);
  await page.setViewportSize({width:1440,height:900});
  await open(page,1);
  await expect(page.locator(".import-review-profile h2")).toContainText("Nordlys Verksted");
  await expect(page.getByRole("complementary",{name:"Matcher og kilder"})).toBeVisible();
  await screenshot(page,"7c-avklaringer-desktop.png");
  const website = page.locator("[data-section=sources]").getByRole("button",{name:/Velg riktig nettside/}).last();
  await website.click();
  await expect(page.locator("[data-section=core]").getByRole("button",{name:"Kjerneopplysninger",exact:true}).first()).toHaveAttribute("aria-expanded","true");
  let start=performance.now();
  await page.getByRole("button",{name:"https://nordlys.example.invalid",exact:true}).click();
  await expect(page.getByRole("status").filter({hasText:/^Lagret$/})).toBeVisible();
  measurements.fieldSave=performance.now()-start;
  await expect(page.getByRole("textbox",{name:"Nettside",exact:true})).toHaveValue("https://nordlys.example.invalid");
  await section(page,"Identitet og matching");
  await section(page,"Kjerneopplysninger");
  const title=page.getByRole("textbox",{name:"Aktørnavn",exact:true});
  const description=page.getByRole("textbox",{name:"Beskrivelse",exact:true});
  const neighbor = /\/review\/\?.*direction=next/;
  let releaseNeighbor:()=>void = ()=>{};
  let markNeighborRequested:()=>void = ()=>{};
  const heldNeighbor = new Promise<void>(resolve=>{releaseNeighbor=resolve;});
  const neighborRequested = new Promise<void>(resolve=>{markNeighborRequested=resolve;});
  await page.route(neighbor, async route=>{
    markNeighborRequested();
    await heldNeighbor;
    await route.continue();
  },{times:1});
  await page.getByRole("button",{name:"Neste uten godkjenning",exact:true}).click();
  await neighborRequested;
  const writeKey=`${jobIds[1]}-${Date.now()}`;
  const revisedName = `Nordlys Verksted – syntetisk navnevalg ${writeKey}`;
  const revisedDescription = `Syntetisk beskrivelse i samme lagringspause ${writeKey}.`;
  try {
    await title.fill(revisedName);
    await description.fill(revisedDescription);
    await expect(page.getByRole("button",{name:"Neste uten godkjenning",exact:true})).toBeDisabled();
  } finally { releaseNeighbor(); }
  await expect(page.getByRole("status").filter({hasText:/^Lagret$/})).toBeVisible();
  await expect(page.getByRole("heading",{name:revisedName,exact:true})).toBeVisible();
  await open(page,1);
  await expect(page.getByRole("heading",{name:revisedName,exact:true})).toBeVisible();
  await section(page,"Identitet og matching");
  await section(page,"Kjerneopplysninger");
  await expect(title).toHaveValue(revisedName);
  await expect(description).toHaveValue(revisedDescription);
  await section(page,"Kjerneopplysninger");
  await expect(page.getByRole("textbox",{name:"Nettside",exact:true})).toHaveValue("https://nordlys.example.invalid");
  await screenshot(page,"7c-identitet-kilder.png");
  await page.getByRole("button",{name:"Opprett ny aktør",exact:true}).click();
  await expect(page.getByRole("button",{name:"Opprett ny aktør",exact:true})).toHaveAttribute("aria-pressed","true");
  await section(page,"Sted");
  await page.getByRole("button",{name:"Åpne sted · Vik",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Vik",exact:true})).toBeVisible();
  await section(page,"Sted");
  await chooseVik(page,revisedName);
  await screenshot(page,"7c-stedsavklaring.png");
  await page.getByRole("button",{name:`Tilbake til ${revisedName}`,exact:true}).click();
  await expect(page.getByRole("heading",{name:revisedName,exact:true})).toBeVisible();
  await section(page,"Offentlig synlighet");
  await expect(page.getByRole("switch",{name:"Vis aktøren offentlig"})).not.toBeChecked();
  await screenshot(page,"7c-offentlig-synlighet.png");

  await search(page,"Saga Lund");
  await page.locator("[data-section=contacts]").getByRole("button",{name:/Velg telefonland/}).click();
  const phone = page.locator("[data-section=contacts]");
  await phone.getByLabel("Telefonland",{exact:true}).selectOption("NO");
  await expect(page.getByLabel("Søk oppføring",{exact:true})).toBeDisabled();
  await expect(phone.getByRole("checkbox",{name:/nummeret tilhører denne personen/})).toHaveCount(0);
  await expect(phone.getByRole("textbox",{name:"Telefon",exact:true})).toHaveValue("41234567");
  await expect(phone.getByText("+4741234567",{exact:true})).toBeVisible();
  await expect(page.getByLabel("Søk oppføring",{exact:true})).toBeEnabled();
  await screenshot(page,"7c-person-kontakter.png");

  const jpg = process.env.IMPORT_REVIEW_E2E_IMAGE;
  if (!jpg) throw new Error("Requires a synthetic JPEG");
  await search(page,"Bildeverkstedet");
  await page.getByRole("button",{name:"Velg aktørbilde",exact:true}).click();
  await page.getByLabel("Bildefil",{exact:true}).setInputFiles(jpg);
  await page.getByRole("button",{name:"Bearbeid opplastet bilde"}).click();
  await expect(page.getByText("Bildet er bearbeidet og klart for godkjenning.")).toBeVisible();
  await page.locator(".import-image-rights input").check();
  start=performance.now();
  await page.getByRole("button",{name:"Godkjenn bildevalget",exact:true}).click();
  await expect(page.getByText("Bildevalg lagret for kandidaten.")).toBeVisible();
  measurements.imageApproval=performance.now()-start;
  await expect(page.getByRole("img",{name:"Privat godkjent aktørbilde"})).toBeVisible();
  await screenshot(page,"7c-aktorbilde-godkjent.png");
  await section(page,"Aktørbilde");
  const imgSection=page.locator("[data-section=image]").getByRole("button",{name:"Aktørbilde",exact:true});
  await imgSection.click();
  await screenshot(page,"7c-aktorbilde-sammenfoldet.png");
  start=performance.now();
  await open(page,1);
  await search(page,"Bildeverkstedet");
  await expect(page.getByRole("img",{name:"Privat godkjent aktørbilde"})).toBeVisible();
  measurements.reopenApprovedImage=performance.now()-start;
  if (evidence) await writeFile(join(evidence,"browser-timing.json"),JSON.stringify({synthetic_only:true,measurements_ms:measurements},null,2));
});

test("7C: godkjenning returnerer fra avhengighet og faktisk bildeutsnitt overlever gjenåpning",async({page})=>{
  test.skip(!enabled,"Requires the dedicated 7C browser database and API");
  test.setTimeout(90_000);
  await page.setViewportSize({width:1366,height:768});
  await open(page,2);
  await page.getByLabel("Søk oppføring",{exact:true}).fill("Nordlys");
  await page.locator(".import-review-row").filter({has:page.getByText("Nordlys Verksted",{exact:true})}).click();
  const originalName=await page.locator(".import-review-profile h2").innerText();
  await section(page,"Identitet og matching");
  await page.getByRole("button",{name:"Opprett ny aktør",exact:true}).click();
  await expect(page.getByRole("button",{name:"Opprett ny aktør",exact:true})).toHaveAttribute("aria-pressed","true");
  await section(page,"Sted");
  const dependencyButton=page.getByRole("button",{name:"Åpne sted · Vik",exact:true});
  await dependencyButton.scrollIntoViewIfNeeded();
  await dependencyButton.evaluate(button=>button.addEventListener("click",()=>{
    document.documentElement.dataset.reviewScrollAtNavigation=String(button.closest(".import-review-candidate")!.scrollTop);
  },{once:true}));
  await dependencyButton.click();
  const originalScroll=Number(await page.locator("html").getAttribute("data-review-scroll-at-navigation"));
  await expect(page.getByRole("heading",{name:"Vik",exact:true})).toBeVisible();
  await section(page,"Sted");
  if(!await page.getByText("Stedet er valgt for denne kandidaten.",{exact:true}).isVisible()) {
    await chooseVik(page,originalName);
  }
  await expect(page.getByRole("button",{name:`Tilbake til ${originalName}`,exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Godkjenn og tilbake",exact:true}).click();
  await expect(page.getByRole("heading",{name:originalName,exact:true})).toBeVisible();
  await expect(page.getByLabel("Søk oppføring",{exact:true})).toHaveValue("Nordlys");
  await expect(dependencyButton).toBeFocused();
  const restoredScroll=await page.locator(".import-review-candidate").evaluate(el=>({top:el.scrollTop,max:el.scrollHeight-el.clientHeight}));
  expect(restoredScroll).toEqual({top:Math.min(originalScroll,restoredScroll.max),max:restoredScroll.max});
  await expect(page.getByRole("button",{name:"Sted",exact:true})).toHaveAttribute("aria-expanded","true");
  await screenshot(page,"7c-avhengighet-godkjent-tilbake.png");

  const jpg=process.env.IMPORT_REVIEW_E2E_IMAGE;
  if(!jpg)throw new Error("Requires a synthetic JPEG");
  await search(page,"Bildeverkstedet");
  await page.getByRole("button",{name:/^(Velg aktørbilde|Åpne bildevalg)$/}).click();
  await page.getByLabel("Bildefil",{exact:true}).setInputFiles(jpg);
  await page.getByLabel("Horisontalt fokus",{exact:true}).focus();
  await page.keyboard.press("Home");await page.keyboard.press("ArrowRight");
  await page.getByLabel("Zoom",{exact:true}).focus();
  for(let index=0;index<10;index++)await page.keyboard.press("ArrowRight");
  await expect(page.getByLabel("Horisontalt fokus",{exact:true})).toHaveValue("0.01");
  await expect(page.getByLabel("Zoom",{exact:true})).toHaveValue("1.1");
  const cropControls={image_kind:"photo",focus_x:Number(await page.getByLabel("Horisontalt fokus",{exact:true}).inputValue()),
    focus_y:Number(await page.getByLabel("Vertikalt fokus",{exact:true}).inputValue()),zoom:Number(await page.getByLabel("Zoom",{exact:true}).inputValue())};
  const preparedResponse=page.waitForResponse(response=>response.request().method()==="POST"&&/\/images\/\d+\/$/.test(response.url()));
  await page.getByRole("button",{name:"Bearbeid opplastet bilde",exact:true}).click();
  const prepared=await preparedResponse;
  expect(prepared.status()).toBe(201);
  const variants:Record<string,{width:number;height:number}>={};
  for(const label of ["Kvadrat","Liggende","Deling"]) {
    const preview=page.getByRole("img",{name:`Privat forhåndsvisning · ${label}`,exact:true});
    await preview.scrollIntoViewIfNeeded();
    variants[label]=await preview.evaluate(async(node:HTMLImageElement)=>{await node.decode();return {width:node.naturalWidth,height:node.naturalHeight};});
    expect(variants[label].width).toBeGreaterThan(0);expect(variants[label].height).toBeGreaterThan(0);
  }
  await page.locator(".import-image-rights input").check();
  const approvedResponse=page.waitForResponse(response=>response.request().method()==="POST"&&/\/images\/\d+\/approve\/$/.test(response.url()));
  await page.getByRole("button",{name:"Lagre bildevalg",exact:true}).click();
  expect((await approvedResponse).status()).toBe(200);
  const approvedImage=page.getByRole("img",{name:"Privat godkjent aktørbilde",exact:true});
  await expect(approvedImage).toBeVisible();
  const approvedUrl=await approvedImage.getAttribute("src");
  await open(page,2);
  await search(page,"Bildeverkstedet");
  await expect(approvedImage).toHaveAttribute("src",approvedUrl!);
  const reopened=await approvedImage.evaluate(async(node:HTMLImageElement)=>{await node.decode();return {width:node.naturalWidth,height:node.naturalHeight};});
  expect(reopened).toEqual(variants.Kvadrat);
  await screenshot(page,"7c-utsnitt-dekodet-gjenapnet.png");
  if(evidence)await writeFile(join(evidence,"review-extra-proof.json"),JSON.stringify({synthetic_only:true,runtime:url,
    job:jobIds[2],dependency_return:true,queue_context_preserved:true,crop_controls:cropControls,decoded_variants:variants,reopened},null,2));
});
