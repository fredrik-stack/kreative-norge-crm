// Started only by crm.test_c5_categories against a temporary test database.
import {chromium, expect} from "@playwright/test";
import {resolve} from "node:path";
const [origin, job, mode] = process.argv.slice(2);
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(origin) || !/^\d+$/.test(job)) throw Error("local tests only");
const browser = await chromium.launch();
const context = await browser.newContext({serviceWorkers:"block"});
context.setDefaultTimeout(6000);
const target = origin + "/import-v2?job="+job+"&step=review";
await context.route("**/*", route => {
  const url = new URL(route.request().url());
  if (url.origin !== origin) return route.abort();
  if (url.pathname.startsWith("/api/")) return route.continue();
  if (url.pathname==="/import-v2"||url.pathname==="/") return route.fulfill({path:resolve("frontend/dist/index.html")});
  if (/^\/assets\/[\w.-]+$/.test(url.pathname)) return route.fulfill({path:resolve("frontend/dist"+url.pathname)});
  return route.abort();
});
const page = await context.newPage();
page.on("response",r=>{if(r.status()>=400) console.log(r.status(),new URL(r.url()).pathname)});
page.on("pageerror",e=>console.log(e.message));
const button=(name,p=page)=>p.getByRole("button",{name,exact:true});
async function open(p,name) {
  const b=button(name,p);
  if(await b.getAttribute("aria-expanded")!=="true")await b.click();
}

try {
  await page.goto(target);
  await page.getByRole("textbox",{name:"Brukernavn"}).fill("place-synthetic");
  await page.getByLabel("Passord",{exact:true}).fill("synthetic-import-only");
  await button("Logg inn").click();
  await expect(page.getByRole("link",{name:"Import 2.0",exact:true})).toBeVisible();
  await page.goto(target);
  await open(page,"Kategorier og tags");
  const field=(p,k)=>p.getByLabel(k,{exact:true});
  const parent=field(page,"Hovedkategori"), child=field(page,"Underkategori");
  const optional=["pair","skip","switch"].includes(mode);
  if(optional){
    await expect(parent).toHaveValue("");
    await expect(page.getByText(/Kunst & Design \/ Grafisk design/).first()).toBeVisible();
    const use=button("Bruk forslag");
    await use.focus();
    await expect(parent).toHaveValue("");
    if(mode!=="skip"){
      await use.click();
      await expect(parent).toHaveValue("kunst-design");
      await expect(child).toHaveValue("Grafisk design");
      if(mode==="switch"){
        await page.getByLabel("Ta med forslag til Underkategori",{exact:true}).uncheck();
        await parent.selectOption("film");
        await expect(parent).toHaveValue("film");
        await expect(child).toHaveValue("");
      }
    }
  }
  if(mode==="child"){
    await expect(parent).toHaveValue("musikk");
    await expect(child).toHaveValue("");
    await button("Bruk forslag").click();
  }
  const wanted=["child","omit_child"].includes(mode)?"musikk":mode==="skip"?"":mode==="pair"?"kunst-design":mode==="empty"?"kreativ-teknologi":"film";
  const detail=mode==="child"?"Artister & Band":mode==="pair"?"Grafisk design":mode==="film"?"Filmlyd":"";
  await expect(parent).toHaveValue(wanted);
  await expect(child).toHaveValue(detail);
  await button("Godkjenn og gå videre").click();
  await expect(page.getByText(/Aktør · Godkjent/).first()).toBeVisible();
  const second=await context.newPage();
  await second.goto(target);
  await expect(second.getByText(/Aktør · Godkjent/).first()).toBeVisible();
  await open(second,"Kategorier og tags");
  await expect(field(second,"Hovedkategori")).toHaveValue(wanted);
  await expect(field(second,"Underkategori")).toHaveValue(detail);
  console.log("C5",mode,"ok");
} catch(e) {
  console.log((await page.locator("body").innerText()).slice(-1800));
  throw e;
} finally {
  await browser.close();
}
