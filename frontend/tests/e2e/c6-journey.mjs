// Started only by crm.test_c6_journey against a temporary test database.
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
  let calls=0, delayed=mode==="defer";
  const writes=[];
  let release, waiting;
  const held=new Promise(r=>{release=r});
  const arrived=new Promise(r=>{waiting=r});
  page.on("request",req=>{
    if(req.method()==="PUT")writes.push(req.postDataJSON().command);
  });
  await page.route("**/review/0/?card=1*",async route=>{
    calls++;
    const response=await route.fetch();
    const data=await response.json();
    if(calls===1&&mode!=="ready"||delayed){
      delete data.card.research;
      data.card.research_status="PENDING";
    }else if(mode==="race"){
      waiting();
      await held;
    }
    await route.fulfill({response,json:data});
  });
  await page.goto(target);
  await open(page,"Kjerneopplysninger");
  const site=p=>p.getByLabel("Nettside",{exact:true});
  const mail=page.getByLabel("Offisiell e-post",{exact:true});
  const fill=button(["guard","preview","numeric"].includes(mode)?"Fyll inn 4 nye forslag":"Fyll inn 5 nye forslag");
  const approve=button("Godkjenn og gå videre");
  const row=i=>page.locator("button.import-review-row[data-ordinal='"+i+"']");
  const back=async()=>{
    await row(0).click();
    await expect(page.getByRole("heading",{name:"Fjordgløtt",exact:true})).toBeVisible();
  };
  const url="https://fjordglott.example/";
  const initial=["guard","ready"].includes(mode)?url:"";
  await expect(site(page)).toHaveValue(initial);
  const focus=mode==="preview"?page.getByLabel("Beskrivelse",{exact:true}):mail;
  await focus.focus();
  if(mode==="defer"||mode==="ready"){
    await button("Ta senere").click();
    await expect(page.getByRole("heading",{name:"Vestscenen",exact:true})).toBeVisible();
    delayed=false;
    await back();
    await expect(site(page)).toHaveValue("");
    await expect(fill).toBeVisible();
    expect(writes).toHaveLength(1);
  }else if(mode==="race"){
    await arrived;
    const sent=page.waitForRequest(r=>r.method()==="PUT");
    await approve.click();
    await sent;
    release();
    await expect(row(0)).toContainText("Godkjent");
    expect(writes[0].research).toBeUndefined();
  }else{
    await expect(fill).toBeVisible();
    await expect(focus).toBeFocused();
    await expect(site(page)).toHaveValue(initial);
    if(mode==="preview"){
      await expect(page.getByLabel("Beskrivelse",{exact:true})).toHaveValue("");
      await expect(page.getByText("Sjekk formuleringen").first()).toBeVisible();
      await fill.click();
      await expect(page.getByLabel("Beskrivelse",{exact:true})).toHaveValue("");
      expect(writes).toEqual([]);
    }else if(mode==="later"){
      await button("Ta senere").click();
      await expect(page.getByRole("heading",{name:"Vestscenen",exact:true})).toBeVisible();
      await back();
      await expect(site(page)).toHaveValue("");
    }else if(mode==="expiry"){
      await page.clock.setFixedTime(new Date(Date.now()+3*3600000));
      await fill.click();
      await expect(site(page)).toHaveValue("");
      await approve.click();
      await expect(page.getByText(/Forslagene har utløpt/).first()).toBeVisible();
      expect(writes).toEqual([]);
    }else{
      if(mode==="return"){
        await row(1).click();
        await expect(page.getByRole("heading",{name:"Vestscenen",exact:true})).toBeVisible();
        await back();
        const other=await context.newPage();
        await other.goto(target);
        await open(other,"Kjerneopplysninger");
        await expect(site(other)).toHaveValue(url);
        await expect(site(page)).toHaveValue(url);
        await other.close();
      }else await fill.click();
      await expect(fill).toHaveCount(0);
      expect(writes).toEqual([]);
      await expect(site(page)).toHaveValue(initial||url);
      await expect(mail).toHaveValue("");
      await open(page,"Sosiale lenker");
      await expect(button("Bruk profil")).toBeVisible();
      if(mode==="numeric"){
        const id="https://www.facebook.com/profile.php?id=123456789";
        const field=page.getByLabel("Facebook",{exact:true});
        await expect(field).toHaveValue("");
        await expect(page.getByRole("link",{name:id})).toHaveAttribute("href",id);
        await button("Bruk profil").click();
        await expect(field).toHaveValue(id);
        expect(writes).toEqual([]);
      }else await expect(page.getByLabel("Instagram",{exact:true})).toHaveValue("");
      if(mode==="fill"){
        await page.getByLabel("Ta med forslag til Facebook",{exact:true}).uncheck();
        await expect(page.getByRole("status").filter({hasText:/^Lagret$/})).toBeVisible();
        await row(1).click();
        await expect(page.getByRole("heading",{name:"Vestscenen",exact:true})).toBeVisible();
        await back();
        await expect(page.getByLabel("Facebook",{exact:true})).toHaveValue("");
      }
      if(mode!=="guard"){
        await approve.click();
        await expect(row(0)).toContainText("Godkjent");
        expect(writes.at(-1).research.fields.sort()).toEqual(
          ["website","description","category","phone",...(["return","numeric"].includes(mode)?["facebook_url"]:[])].sort());
        if(mode==="numeric"){
          expect(writes.at(-1).research.confirmed).toEqual(["facebook_url"]);
          await back();
          await open(page,"Sosiale lenker");
          await expect(page.getByRole("link",{name:"https://www.facebook.com/profile.php?id=123456789"})).toBeVisible();
        }
      }
    }
  }
  console.log("C6",mode,"ok");
} finally {
  await browser.close();
}
