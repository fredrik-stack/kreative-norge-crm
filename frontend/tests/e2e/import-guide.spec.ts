import {expect, test} from "@playwright/test";
import {setupMockEditorApi} from "./mockEditorApi";

test("shared Import guide, country search and precise first missing value keep a selected file", async ({page}) => {
  await setupMockEditorApi(page, {authenticated:true});
  await page.route("**/places/context/",r=>r.fulfill({json:{enabled:false}}));
  await page.route("**/api/tenants/1/editorial-tags/",r=>r.fulfill({json:{mode:"shared",enabled:true,profile_journey:true,shared_catalog:[]}}));
  await page.route("**/import-v2/context/",r=>r.fulfill({json:{
    enabled:true, reviewers:[{id:1,name:"Test"}],countries:["CA","SE","NL","NO","GB","DK","US","FI","DE"],
    calling_codes:{NO:47,SE:46,DK:45,FI:358,GB:44,DE:49,NL:31,US:1,CA:1},contract:{},
  }}));
  let posted = false;
  await page.route("**/import-v2/jobs/",async r=>{
    if(r.request().method()==="GET")return r.fulfill({json:{jobs:[]}});
    const body=r.request().postDataBuffer()!.toString("latin1");
    expect(body).toContain("synthetic.xlsx");
    expect(body).toContain("XLSX");
    posted=true;
    return r.fulfill({status:400,json:{code:"INVALID_XLSX"}});
  });
  await page.goto("/import");
  const guide = page.getByRole("button",{name:"Slik bruker du importpakken"});
  const job = page.getByRole("textbox",{name:/^Jobbnavn/});
  await job.fill("Behold");
  await guide.click();
  await expect(page.getByRole("dialog").getByRole("listitem")).toHaveCount(5);
  await page.keyboard.press("Escape");
  await expect(guide).toBeFocused();
  await expect(job).toHaveValue("Behold");
  const country = page.getByRole("combobox",{name:"Land for nasjonale telefonnumre"});
  await expect(country).toHaveValue("");
  expect((await country.locator("option").allTextContents()).slice(0,7)).toEqual([
    "Velg land","Norge (+47)","Sverige (+46)","Danmark (+45)","Finland (+358)","Tyskland (+49)","Storbritannia (+44)",
  ]);
  await country.selectOption("search");
  const search = page.getByRole("searchbox",{name:/Søk etter land/});
  for(const term of ["NL","+31","Nederland"]){
    await search.fill(term);
    await expect(country.locator("option").last()).toHaveText("Nederland (+31)");
  }
  await country.selectOption("NL");
  await country.selectOption("search");
  await search.fill("+1");
  await expect(country.locator("option").filter({hasText:"(+1)"})).toHaveCount(2);
  await country.selectOption("");
  await expect(country).toHaveValue("");
  await page.getByRole("radio",{name:"Egen CSV eller XLSX"}).check();
  await page.getByLabel(/^Importfil/).setInputFiles({name:"synthetic.xlsx",mimeType:"application/octet-stream",buffer:Buffer.from("invalid")});
  await job.fill("");
  await page.getByRole("button",{name:"Lagre og gå til mapping"}).click();
  await expect(job).toBeFocused();
  await expect(page.getByText("Gi importjobben et navn",{exact:true})).toBeVisible();
  expect(posted).toBe(false);
  await job.fill("Valgt fil");
  await page.locator("#import-job-office").selectOption("1");
  await page.locator("#import-job-reviewer").selectOption("1");
  await page.getByRole("radio",{name:"Kreative Norge-importpakke"}).check();
  await page.getByRole("radio",{name:"Egen CSV eller XLSX"}).check();
  await page.getByRole("button",{name:"Lagre og gå til mapping"}).click();
  await expect(page.locator("#import-job-file")).toBeFocused();
  await expect(page.getByText("synthetic.xlsx")).toBeVisible();
  await expect(job).toHaveValue("Valgt fil");
  expect(posted).toBe(true);
});
