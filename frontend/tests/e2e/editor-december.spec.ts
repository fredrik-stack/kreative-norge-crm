import { expect, test, type Page } from "@playwright/test";
import { loginAsEditor, setupMockEditorApi } from "./mockEditorApi";

async function setup(page: Page) {
  const state = await setupMockEditorApi(page);
  await page.route("**/api/tenants/1/places/context/", route => route.fulfill({ json: { enabled: false } }));
  await page.route("**/api/tenants/1/import-v2/context/", route => route.fulfill({ json: { enabled: false } }));
  await page.route("**/api/tenants/1/internal-tags/", route => route.fulfill({ json: [] }));
  const actor = state.organizations[0], person = state.persons[0];
  actor.note = "Privat testmerknad";
  actor.description = "Åpen tekst. ".repeat(90);
  actor.categories = [state.categories[0]];
  actor.tags = [state.tags[0]];
  actor.internal_tags = [{ id: 51, name: "Årlig møte", slug: "arlig-mote" }];
  actor.active_people = [{ id: 70, person: { id: person.id, full_name: person.full_name }, status: "ACTIVE", publish_person: false }];
  state.organizationPeople.push({ id: 70, tenant: 1, organization: actor.id, person: person.id, status: "ACTIVE", publish_person: false, created_at: "" });
  person.email = "nr1@example.invalid";
  person.phone = "+4700000001";
  person.phone_dial_uri = "tel:+4700000001";
  person.contacts = ["+4700000002", "nr2@example.invalid", "+4700000001", "nr1@example.invalid"].map((value, i) => ({
    id: 40 + i, tenant: 1, person: person.id, type: value.startsWith("+") ? "PHONE" : "EMAIL", value,
    phone_region_used: null, phone_dial_uri: value.startsWith("+") ? `tel:${value}` : null,
    phone_country_calling_code_hint: null, is_primary: i >= 2, is_public: i === 2, created_at: "",
  }));
  return { actor, person, state };
}

for (const width of [1366, 390]) test(`linked actor keeps Personer, complete sorted channels, focus and scroll at ${width}`, async ({page}, info) => {
  await page.setViewportSize({ width, height: width === 390 ? 844 : 768 });
  const { actor, person, state } = await setup(page);
  state.persons.unshift(...Array.from({ length: 16 }, (_, i) => ({ ...person, id: 100 + i, full_name: "Testperson " + i, contacts: [] })));
  await page.goto("/people"); await loginAsEditor(page);
  const search = page.getByRole("searchbox", { name: "Søk personer" });
  await search.fill("Manager");
  const row = page.locator(".person-results tr").filter({ hasText: person.full_name });
  const expected = ["nr1@example.invalid", "nr2@example.invalid", "+4700000001", "+4700000002"];
  await expect(row.locator(".contact-channels a")).toHaveText(expected);
  await expect(row.locator(".contact-channels svg")).toHaveCount(4);
  const opener = row.getByRole("button", { name: actor.name, exact: true });
  const dialog = page.getByRole("dialog", { name: actor.name, exact: true });
  for (const mode of ["x", "escape", "back", "outside"]) {
    await opener.scrollIntoViewIfNeeded();
    const top = await page.evaluate(() => scrollY);
    await opener.click();
    await expect(page).toHaveURL(/\/people\?openOrg=10$/);
    await expect(dialog).toBeFocused();
    await expect(dialog.locator(".contact-channels a")).toHaveText(expected);
    await expect(dialog.locator(".contact-channels a").last()).toHaveAttribute("href","tel:+4700000002");
    await expect(dialog.getByRole("heading", { name: "Beskrivelse" })).toBeVisible();
    await expect(dialog.getByText(actor.note!, { exact: true })).toBeVisible();
    await dialog.getByRole("button", { name: "Vis mer" }).click();
    await expect(dialog.getByRole("button", { name: "Vis mindre" })).toBeVisible();
    if (mode === "x") {
      await dialog.getByRole("button", { name: "Vis mindre" }).click();
      await page.screenshot({ path: info.outputPath("actor-card.png") });
      await dialog.locator(".close-card").click();
    } else if (mode === "escape") await page.keyboard.press("Escape");
    else if (mode === "back") await page.goBack();
    else await page.mouse.click(3, 3);
    await expect(page).toHaveURL(/\/people$/);
    await expect(opener).toBeFocused();
    await expect(search).toHaveValue("Manager");
    expect(await page.evaluate(() => scrollY)).toBe(top);
  }
  await row.getByRole("button", { name: person.full_name }).click();
  const personCard = page.getByRole("dialog", { name: person.full_name });
  await expect(personCard.locator(".contact-channels a")).toHaveText(expected);
  const linked = personCard.getByRole("button", { name: actor.name });
  await linked.click();
  await expect(dialog).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(linked).toBeFocused();
});

test("direct actor link works on Personer after sign in without older history", async ({ page }) => {
  const { actor } = await setup(page);
  await page.goto("/people?openOrg=10"); await loginAsEditor(page);
  await expect(page.getByRole("dialog", { name: actor.name })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(/\/people$/);
});

for (const width of [1440, 1366, 390, 389, 320]) test(`typed tags and compact category counters at ${width}`,async({page}, info)=>{
  const { actor, state } = await setup(page);
  await page.setViewportSize({width, height:900});
  actor.name = "Nordlys internasjonale kulturfestival for hele landsdelen";
  actor.tags = Array.from({length:4}, (_,i)=>({...state.tags[0],id:300+i,name:"Internasjonal kultur "+i}));
  actor.internal_tags = Array.from({length:4}, (_,i)=>({id:51+i,name:"Årlig møte med representant "+i,slug:"mote-"+i}));
  actor.categories = Array.from({length:4}, (_,i)=>({...state.categories[0],id:100+i,name:"Musikk "+i}));
  actor.subcategories = Array.from({length:4}, (_,i)=>({...state.subcategories[0],id:200+i,name:"Samarbeid "+i}));
  state.organizations.push({...actor, id:11,name:"Ikke merket",internal_tags:[]});
  await page.goto("/organizations"); await loginAsEditor(page);
  await expect(page.locator(".editor-brand")).toHaveCSS("color","rgb(1, 121, 84)");
  await expect(page.locator(".nav-link.active")).toHaveCSS("color","rgb(1, 121, 84)");
  const search = page.getByRole("searchbox", { name:"Søk aktører" });
  await search.fill(" A\u030ArLig   MØTE ");
  await page.getByLabel("Hovedkategori", {exact:true}).selectOption("musikk");
  const card = page.locator(".editor-card-grid article");
  await expect(card).toHaveCount(1);
  for (const kind of ["category","subcategory","tag","internal-tag"]) {
    const slot = card.locator(".card-fit-"+kind);
    await expect(slot.locator("> .mini-pill").first()).toBeVisible();
    const visible = await slot.locator("> .mini-pill").count();
    await expect(slot.locator(".tag-count")).toHaveText(`+${4-visible}`);
    const clipped = await slot.evaluate(el=>Array.from(el.children)
      .filter(x=>!x.classList.contains('card-tags-probe')).flatMap(x=>{
        const a=el.getBoundingClientRect(), b=x.getBoundingClientRect();
        const fits = b.width > 22 && b.top>=a.top-.5 && b.bottom<=a.bottom+.5 && b.right<=a.right+.5;
        return fits ? [] : [{item:x.className, slot:[a.width,a.height], size:[b.width,b.height], offset:[b.left-a.left,b.top-a.top]}];
      }));
    expect(clipped, kind).toEqual([]);
  }
  await page.screenshot({path:info.outputPath("typed-tags.png")});
  await card.locator(".card-fit-internal-tag .tag-count").click();
  await expect(page.getByRole("dialog").locator(".mini-pill.internal-tag")).toHaveCount(4);
  await page.keyboard.press("Escape");
  await page.locator(".editor-brand").click();
  await expect(search).toHaveValue("");
  await expect(card).toHaveCount(2);
});

test("wordmark waits for accepted navigation, ordinary return keeps active filters",async({page})=>{
  const { actor } = await setup(page);
  await page.goto("/organizations"); await loginAsEditor(page);
  const search = page.getByRole("searchbox", {name:"Søk aktører"});
  await search.fill("Årlig");
  await page.getByRole("textbox", {name:"Søk tag"}).fill("Etablert");
  await page.getByLabel("Hovedkategori", {exact:true}).selectOption("musikk");
  const home = page.locator(".editor-brand");
  for (const action of ["stay","discard"]) {
    await page.getByRole("button",{name:actor.name,exact:true}).click();
    await page.getByRole("dialog").getByRole("button",{name:"Rediger",exact:true}).click();
    const name = page.getByLabel("Navn *", {exact:true});
    await name.fill("Ulagret navn");
    await home.click();
    if (action === "stay") {
      await page.getByRole("button",{name:"Bli her"}).click();
      await expect(name).toHaveValue("Ulagret navn");
      await name.fill(actor.name);
      await page.getByRole("button",{name:"← Til aktøroversikt"}).click();
      await expect(search).toHaveValue("Årlig");
    } else {
      await page.getByRole("button",{name:"Forlat uten å lagre"}).click();
      await expect(search).toHaveValue("");
      await expect(page.getByRole("textbox",{name:"Søk tag"})).toHaveValue("");
      await expect(page.getByLabel("Hovedkategori",{exact:true})).toHaveValue("");
      await expect(page.getByLabel("Aktivt Musikkontor")).toHaveValue("1");
    }
  }
});

test("BRREG applies explicit choices only and ignores late replies on new and existing actor",async({page},info)=>{
  await setup(page);
  let release!: () => void;
  const gate = new Promise<void>(resolve=>{ release=resolve; });
  let calls = 0;
  const row = {name:"REGISTERNAVN AS", org_number:"974760673",unit_type:"underenhet",municipalities:"NYTT STED"};
  await page.route("**/api/tenants/1/organizations/brreg/",async route=>{
    calls++;
    if(calls === 1) await gate;
    if(calls === 3) return route.fulfill({status:502,json:{detail:"Registeret svarer ikke."}});
    await route.fulfill({json:{candidates:[row]}});
  });
  await page.goto("/organizations"); await loginAsEditor(page);
  await page.getByRole("button",{name:"Ny aktør",exact:true}).click();
  const name = page.getByLabel("Navn *",{exact:true});
  const number = page.getByLabel("Org.nr",{exact:true});
  const button = page.getByRole("button",{name:"Hent fra BRREG"});
  await name.fill("Tidlig");
  await button.click();
  await expect.poll(()=>calls).toBe(1);
  await name.fill("Mitt navn");
  release();
  const req = page.waitForRequest(r=>r.url().endsWith("brreg/"));
  await button.click();
  expect((await req).postDataJSON()).toEqual({name:"Mitt navn"});
  await expect(number).toHaveValue("");
  await page.getByRole("radio",{name:/REGISTERNAVN/}).check();
  await page.getByRole("checkbox",{name:/Org.nr/}).check();
  await page.screenshot({path:info.outputPath("brreg.png")});
  await page.getByRole("button",{name:"Bruk valgte felt"}).click();
  await expect(name).toHaveValue("Mitt navn");
  await expect(number).toHaveValue(row.org_number);
  await expect(page.getByLabel("Kommune(r)",{exact:true})).toHaveValue("");
  await page.getByRole("button",{name:"Opprett aktør",exact:true}).first().click();
  await expect(page).toHaveURL(/\/organizations\/11$/);
  await page.reload();
  await expect(number).toHaveValue(row.org_number);
  await button.click();
  await expect(page.getByText("Registeret svarer ikke.")).toBeVisible();
  const byNumber = page.waitForRequest(r=>r.url().endsWith("brreg/"));
  await button.click();
  expect((await byNumber).postDataJSON()).toEqual({org_number:row.org_number});
  await page.getByRole("checkbox",{name:/Kommune/}).check();
  await page.getByRole("button",{name:"Bruk valgte felt"}).click();
  await expect(page.getByLabel("Kommune(r)",{exact:true})).toHaveValue(row.municipalities);
  await expect(name).toHaveValue("Mitt navn");
});

test("failed office switch never exposes previous private results, search or suggestions", async ({ page }) => {
  const { state, actor } = await setup(page);
  state.tenants.push({ ...state.tenants[0], id: 2, name: "Andre kontor", slug: "andre" });
  for (const path of ["persons", "tags", "organization-people", "internal-tags"]) {
    await page.route(`**/api/tenants/2/${path}/`, route => route.fulfill({ json: [] }));
  }
  await page.route("**/api/tenants/2/organizations/", route => route.fulfill({ status: 503, json: { detail: "Utilgjengelig" } }));
  await page.goto("/organizations"); await loginAsEditor(page);
  const search = page.getByRole("searchbox", { name: "Søk aktører" });
  const tags = page.getByRole("textbox", { name: "Søk tag", exact: true });
  await search.fill("Årlig");
  await tags.fill("Årlig møte");
  await expect(page.locator(".editor-card-grid article")).toHaveCount(1);
  const failed = page.waitForResponse(r => r.url().endsWith("/tenants/2/organizations/"));
  await page.getByLabel("Aktivt Musikkontor").selectOption("2");
  await (await failed).finished();
  await expect(search).toHaveValue("");
  await expect(tags).toHaveValue("");
  await expect(page.getByText(actor.name, { exact: true })).toHaveCount(0);
  await expect(page.locator(".editor-card-grid article")).toHaveCount(0);
  await expect(tags).toBeDisabled();
  await expect(page.getByText("0 synlige", { exact: true })).toBeVisible();
  await expect(page.getByRole("listbox", { name: "Tag-forslag" })).toHaveCount(0);
});

test("Aktører returns from the second actor to the person, then the first actor", async ({page}) => {
  const { actor, person, state } = await setup(page);
  person.email = "legacy@example.invalid";
  person.phone = "+4700000088";
  const other = { ...actor, id: 11, name: "Annen aktør" };
  state.organizations.push(other);
  state.organizationPeople.push({...state.organizationPeople[0], id: 71, organization: other.id});
  await page.setViewportSize({width:390, height:720});
  await page.goto("/organizations"); await loginAsEditor(page);
  const first = page.getByRole("button", { name: actor.name, exact:true });
  await first.click();
  const card = page.getByRole("dialog");
  await expect(card.getByRole("link",{name:person.email})).toBeVisible();
  await expect(card.getByText(person.phone,{exact:true})).toBeVisible();
  await expect(card.getByRole("link",{name:person.phone})).toHaveCount(0);
  const linkedPerson = card.getByRole("button", { name: person.full_name });
  await linkedPerson.click();
  const next = card.getByRole("button", { name: other.name });
  for (const mode of ["x", "escape", "outside", "back"]) {
    await next.scrollIntoViewIfNeeded();
    const top = await card.evaluate(el => el.scrollTop);
    await next.click();
    await expect(card).toHaveAccessibleName(other.name);
    if (mode === "x") await card.locator(".close-card").click();
    else if (mode === "escape") await page.keyboard.press("Escape");
    else if (mode === "outside") await page.mouse.click(3, 3);
    else await page.goBack();
    await expect(next).toBeFocused();
    expect(await card.evaluate(el=>el.scrollTop)).toBe(top);
  }
  await page.keyboard.press("Escape");
  await expect(linkedPerson).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(first).toBeFocused();
  await expect(page).toHaveURL(/\/organizations$/);
});
