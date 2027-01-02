// Started only by crm.test_c4_journey against a temporary test database.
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
const text=p=>p.getByRole("textbox",{name:"Beskrivelse",exact:true});
try {
  await page.goto(target);
  await page.getByRole("textbox",{name:"Brukernavn"}).fill("place-synthetic");
  await page.getByLabel("Passord",{exact:true}).fill("synthetic-import-only");
  await button("Logg inn").click();
  await expect(page.getByRole("link",{name:"Import 2.0",exact:true})).toBeVisible();
  await page.goto(target);
  for (const name of ["Kjerneopplysninger","Sosiale lenker","Kategorier og tags"])await open(page,name);
  const offered=mode==="reject"?"":mode==="review"?"Fjordgløtt arrangerer konserter jevnlig.":"Fjordgløtt arrangerer konserter hele året.";
  await expect(text(page)).toHaveValue(offered);
  if(offered)await expect(page.getByText("KI-forslag",{exact:true}).first()).toBeVisible();
  if(mode==="review"){
    await expect(page.getByText("Sjekk formuleringen",{exact:true})).toBeVisible();
    await text(page).focus();
    await expect(page.getByLabel("Ta med forslag til Beskrivelse",{exact:true})).not.toBeChecked();
  }
  await expect(page.getByRole("link",{name:/Åpne kilde/}).first()).toHaveAttribute("href",/^https:\/\//);
  await expect(button("Bruk profil")).toHaveCount(1);
  await expect(button("Bruk e-post")).toHaveCount(2);
  await expect(button("Bruk underkategori")).toHaveCount(2);
  const chosen=mode==="choose" || mode==="correct";
  if(chosen){
    await button("Bruk profil").click();
    await button("Bruk e-post").nth(1).click();
    if(mode==="correct"){
      const email=page.getByLabel("Offisiell e-post",{exact:true});
      await expect(email).toHaveValue("post@fjordglott.example");
      await email.fill("kontakt@fjordglott.example");
      await email.blur();
      await expect(page.getByRole("status").filter({hasText:/^Lagret$/})).toBeVisible();
    }
    await button("Bruk underkategori").first().click();
    await text(page).fill("Fjordgløtt arrangerer konserter.");
    await text(page).blur();
    await expect(page.getByRole("status").filter({hasText:/^Lagret$/})).toBeVisible();
    await page.getByLabel("Ta med forslag til Facebook",{exact:true}).uncheck();
  }
  await button("Godkjenn og gå videre").click();
  await expect(page.getByText(/Aktør · Godkjent/).first()).toBeVisible();
  console.log("EXPIRE");
  const reply=await new Promise(resolve=>process.stdin.once("data",resolve));
  if(reply.toString().trim()!=="CLOSED")throw Error("expiry missing");
  process.stdin.pause();
  const second=await context.newPage();
  await second.goto(target);
  await expect(second.getByText(/Aktør · Godkjent/).first()).toBeVisible();
  await open(second,"Kjerneopplysninger");
  await expect(text(second)).toHaveValue(chosen?"Fjordgløtt arrangerer konserter.":mode==="default"?offered:"");
  for(const name of ["Sosiale lenker","Kategorier og tags"])await open(second,name);
  for(const [label,value] of Object.entries({
    "Offisiell e-post":mode==="correct"?"kontakt@fjordglott.example":chosen?"post@fjordglott.example":"",
    Nettside:"https://fjordglott.example/", Telefon:"+4722000000",
    Facebook:chosen?"":"https://facebook.com/fjordglott",
    Instagram:chosen?"https://instagram.com/fjordglott":"",
    Hovedkategori:"musikk", Underkategori:chosen?"Konsertarrangører":""
  })) await expect(second.getByLabel(label,{exact:true})).toHaveValue(value);
  console.log("C4",mode,"ok");
} catch(e) {
  console.log((await page.locator("body").innerText()).slice(-1800));
  throw e;
} finally {
  await browser.close();
}
