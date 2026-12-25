import {test, expect, type Page} from "@playwright/test";
import {writeFile} from "node:fs/promises";
import {join} from "node:path";

const enabled = process.env.IMPORT_REVIEW_E2E === "synthetic-only";
const url = "http://127.0.0.1:4273";
const evidence = process.env.IMPORT_REVIEW_EVIDENCE;
const measurements: Record<string, number> = {};
const jobIds = {
  1: Number(process.env.IMPORT_REVIEW_E2E_JOB_100 ?? 1),
  2: Number(process.env.IMPORT_REVIEW_E2E_JOB_500 ?? 2),
};

async function open(page: Page, job: 1 | 2, step = "review") {
  await page.goto(`${url}/import-v2?job=${jobIds[job]}&step=${step}`);
  const name = page.getByRole("textbox", {name:"Brukernavn"});
  await Promise.race([name.waitFor(), page.getByRole("link",{name:"Import 2.0",exact:true}).waitFor()]);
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
  await page.getByLabel("Søk oppføring", {exact:true}).fill(name);
  const candidate=page.locator(".import-review-row").filter({has:page.getByText(name,{exact:true})});
  await expect(candidate).toHaveCount(1);
  await candidate.click();
  await expect(page.getByRole("heading", {name,exact:true})).toBeVisible();
}

test("7C: trippelpanel, 500-kandidatkjø, nabo over puljegrensen og tapt lagringssvar",async ({page})=>{
  test.skip(!enabled,"Requires the dedicated 7C browser database and API");
  test.setTimeout(75_000);
  await page.setViewportSize({width:1366,height:768});
  await open(page, 2, "analysis");
  await expect(page.getByRole("button",{name:"Start gjennomgang"})).toBeVisible();
  let start=performance.now();
  await page.getByRole("button",{name:"Start gjennomgang"}).click();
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
  let lostResponse=false;
  await page.route("**/review/49/",async route=>{
    if(route.request().method()!=="PUT") return route.continue();
    const response=await route.fetch();
    expect(response.status()).toBe(200);
    lostResponse=true;
    await route.abort("failed");
  },{times:1});
  start=performance.now();
  await page.getByRole("button",{name:"Godkjenn og neste",exact:true}).click();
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
  await expect(page.getByRole("heading",{name:"Nordlys Verksted",exact:true})).toBeVisible();
  await expect(page.getByRole("complementary",{name:"Matcher og kilder"})).toBeVisible();
  await screenshot(page,"7c-avklaringer-desktop.png");
  const website = page.locator("[data-section=sources]").getByRole("button",{name:/Velg riktig nettside/}).last();
  await website.click();
  await expect(page.locator("[data-section=sources]").getByRole("button",{name:"Velg riktig nettside",exact:true}).first()).toHaveAttribute("aria-expanded","true");
  let start=performance.now();
  await page.getByRole("button",{name:"https://nordlys.example.invalid",exact:true}).click();
  await expect(page.getByRole("status").filter({hasText:/^Lagret$/})).toBeVisible();
  measurements.fieldSave=performance.now()-start;
  await expect(page.getByRole("textbox",{name:"Nettside",exact:true})).toHaveValue("https://nordlys.example.invalid");
  await section(page,"Identitet og matching");
  await section(page,"Kjerneopplysninger");
  const title=page.getByRole("textbox",{name:"Navn",exact:true});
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
  await page.getByRole("button",{name:"Neste",exact:true}).click();
  await neighborRequested;
  const revisedName = `Nordlys Verksted – syntetisk navnevalg ${jobIds[1]}`;
  const revisedDescription = `Syntetisk beskrivelse i samme lagringspause ${jobIds[1]}.`;
  try {
    await title.fill(revisedName);
    await description.fill(revisedDescription);
    await expect(page.getByRole("button",{name:"Neste",exact:true})).toBeDisabled();
  } finally { releaseNeighbor(); }
  await expect(page.getByRole("status").filter({hasText:/^Lagret$/})).toBeVisible();
  await expect(page.getByRole("heading",{name:"Nordlys Verksted",exact:true})).toBeVisible();
  await open(page,1);
  await expect(page.getByRole("heading",{name:"Nordlys Verksted",exact:true})).toBeVisible();
  await section(page,"Identitet og matching");
  await section(page,"Kjerneopplysninger");
  await expect(title).toHaveValue(revisedName);
  await expect(description).toHaveValue(revisedDescription);
  await section(page,"Velg riktig nettside");
  await expect(page.getByRole("textbox",{name:"Nettside",exact:true})).toHaveValue("https://nordlys.example.invalid");
  await screenshot(page,"7c-identitet-kilder.png");
  await page.getByRole("button",{name:"Opprett ny aktør",exact:true}).click();
  await expect(page.getByRole("button",{name:"Opprett ny aktør",exact:true})).toHaveAttribute("aria-pressed","true");
  await section(page,"Sted");
  await page.getByRole("button",{name:"Åpne sted · Vik",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Vik",exact:true})).toBeVisible();
  await section(page,"Sted");
  await page.getByRole("button",{name:"Søk etter steder",exact:true}).click();
  await page.getByRole("button",{name:"Nytt felles sted",exact:true}).click();
  await page.getByRole("textbox",{name:"Region",exact:true}).fill("Nordland");
  await page.getByRole("textbox",{name:"Kommune",exact:true}).fill("Sortland");
  await expect(page.getByRole("button",{name:"Tilbake til opprinnelig kandidat",exact:true})).toBeDisabled();
  await page.getByRole("checkbox",{name:/Jeg bekrefter at stedet lagres/}).check();
  await page.getByRole("button",{name:"Opprett eller gjenbruk felles sted",exact:true}).click();
  await expect(page.getByText("Stedet er valgt for denne kandidaten.",{exact:true})).toBeVisible();
  await screenshot(page,"7c-stedsavklaring.png");
  await page.getByRole("button",{name:"Tilbake til opprinnelig kandidat",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Nordlys Verksted",exact:true})).toBeVisible();
  await section(page,"Offentlig synlighet");
  await expect(page.getByLabel("Offentlig aktør",{exact:true})).toHaveValue("false");
  await screenshot(page,"7c-offentlig-synlighet.png");

  await search(page,"Saga Lund");
  await page.locator("[data-section=contacts]").getByRole("button",{name:/Velg telefonland/}).click();
  const phone = page.locator("[data-section=contacts]");
  await phone.getByLabel("Telefonland",{exact:true}).selectOption("NO");
  await expect(page.getByLabel("Søk oppføring",{exact:true})).toBeDisabled();
  await phone.getByRole("checkbox",{name:/nummeret tilhører denne personen/}).check();
  await phone.getByRole("button",{name:"Bruk kontakt",exact:true}).first().click();
  await expect(phone.getByText(/41234567.*\+4741234567/)).toBeVisible();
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
