import {expect,test,type Page} from "@playwright/test";

const enabled=process.env.IMPORT_SHEETS_E2E==="synthetic-only";
const root="/api/tenants/1/import-v2/";
const id="synthetic_Spreadsheet-id";
const link="https://docs.google.com/spreadsheets/d/"+id+"/edit?usp=sharing#gid=0";
const token="synthetic-google-authorization";
const email="synthetic-account@example.invalid";
const evidence=process.env.IMPORT_SHEETS_EVIDENCE;

test.beforeEach(async({page,baseURL})=>{
  test.skip(!enabled,"Explicit isolated DB and intercepted Google service only");
  if(baseURL!=="http://127.0.0.1:4284"||process.env.DB_NAME!=="kn_dec_ux_sheets")throw new Error("Unexpected server");
  await page.goto("/organizations");
  await page.getByRole("textbox",{name:"Brukernavn"}).fill("synthetic");
  await page.getByLabel("Passord",{exact:true}).fill("synthetic-import-only");
  await page.getByRole("button",{name:"Logg inn",exact:true}).click();
  await page.getByRole("link",{name:/^Import( 2.0)?$/}).click();
  await expect(page.getByRole("heading",{name:"Ny importjobb"})).toBeVisible();
});

type Tabs=Record<string,string[][]>;
async function fixture(page:Page,tabs:Tabs){
  const calls={metadata:0,values:0,profiles:0,writes:0,script:0,expired:false};
  const headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"authorization","Access-Control-Allow-Methods":"GET"};
  await page.route("https://accounts.google.com/gsi/client",route=>{
    calls.script++;
    return route.fulfill({contentType:"text/javascript",body:`
      window.google={accounts:{oauth2:{initTokenClient(options){
        if(options.scope!=="openid email https://www.googleapis.com/auth/spreadsheets.readonly"
          ||options.include_granted_scopes!==false||options.prompt!=="select_account")throw Error("Unexpected grant");
        return {requestAccessToken(){
          options.callback({access_token:"${token}",scope:options.scope,expires_in:3600});
        }};
      }}}};`});
  });
  await page.route("https://*.googleapis.com/**",route=>{
    const req=route.request();
    if(req.method()==="OPTIONS")return route.fulfill({status:204,headers});
    expect(req.method()).toBe("GET");
    expect(req.headers().authorization).toBe("Bearer "+token);
    const url=new URL(req.url());
    if(url.href==="https://openidconnect.googleapis.com/v1/userinfo"){
      calls.profiles++;return route.fulfill({json:{email},headers});
    }
    expect(url.hostname).toBe("sheets.googleapis.com");
    if(url.pathname==="/v4/spreadsheets/"+id){
      calls.metadata++;
      expect(url.searchParams.get("fields")).toContain("title");
      return route.fulfill({headers,json:{properties:{title:"Kulturkontakter"},sheets:Object.keys(tabs).map(title=>({properties:{title,sheetType:"GRID"}}))}});
    }
    expect(url.pathname).toBe("/v4/spreadsheets/"+id+"/values:batchGet");
    expect(url.searchParams.get("valueRenderOption")).toBe("FORMATTED_VALUE");
    const names=url.searchParams.getAll("ranges").map(range=>range.slice(1,-1).split("''").join("'"));
    expect(names).not.toContain("Uvalgte notater");
    calls.values++;
    if(calls.expired)return route.fulfill({headers,json:{},status:401});
    return route.fulfill({headers,json:{valueRanges:names.map(title=>({values:tabs[title]}))}});
  });
  await page.route("**/import-v2/jobs/",async route=>{
    const req=route.request();
    if(req.method()==="POST"){
      calls.writes++;
      const content=req.postData()??"";
      for(const excluded of [token,email,id,link,"Uvalgte notater"])expect(content).not.toContain(excluded);
      expect(content).toContain("GOOGLE_SHEET");
      expect(content).toContain('"version":1');
    }
    return route.continue();
  });
  await page.locator("#import-job-office").selectOption("1");
  await page.locator("#import-job-reviewer").selectOption("1");
  await page.getByRole("radio",{name:"Google Sheets",exact:true}).check();
  await page.getByRole("button",{name:"Koble til Google Sheets"}).click();
  await expect(page.getByText(email,{exact:true})).toBeVisible();
  await page.getByRole("textbox",{name:/Lenke til Google Sheets/}).fill(link);
  await page.getByRole("button",{name:"Hent faner"}).click();
  await expect(page.getByRole("heading",{name:"Kulturkontakter"})).toBeVisible();
  return calls;
}

test("selected formatted cells become a private custom copy and survive a revoked token and reload",async({page})=>{
  const calls=await fixture(page,{"Kontakter":[["Aktørnavn","Nettside"],["Fjordfestivalen","https://example.invalid"],[],["Scene Nord"]],
    "Uvalgte notater":[["A"],["Notater"]]});
  const tab=page.getByRole("checkbox",{name:/Kontakter/});
  await expect(tab).not.toBeChecked();
  await tab.check();
  expect(calls.values).toBe(0);
  await page.getByRole("button",{name:"Hent kopi av valgte faner"}).click();
  await expect(page.getByText(/2 datarader i kopien/)).toBeVisible();
  expect(calls.writes).toBe(0);
  for(const [width,height] of [[1366,768],[1440,900],[1920,1080],[390,844],[683,384]]){
    await page.setViewportSize({width,height});
    await page.evaluate(()=>window.scrollTo(0,0));
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    if(evidence)await page.screenshot({path:evidence+"/after-sheets-"+width+".png",fullPage:true});
  }
  await page.setViewportSize({width:1366,height:768});
  await expect(tab).toBeChecked();
  calls.expired=true;
  await page.getByRole("button",{name:"Hent ny kopi"}).click();
  await expect(page.getByText(/Tilgangen til Google er utløpt/)).toBeVisible();
  await expect(tab).toBeChecked();
  await expect(page.getByText(/2 datarader i kopien/)).toBeVisible();
  expect(calls.profiles).toEqual(1);
  await page.getByRole("button",{name:"Lagre og gå til mapping"}).click();
  await expect(page.getByRole("heading",{name:"Kontroller mapping"})).toBeVisible();
  const job=new URL(page.url()).searchParams.get("job");
  await page.reload();
  await expect(page.getByText(/Google Sheets · lagret kopi, versjon/)).toBeVisible();
  const source=await (await page.request.get(root+"jobs/"+job+"/source/")).json();
  expect(Object.keys(source.sheets)).toEqual(["Kontakter"]);
  expect(source.sheets.Kontakter.rows_count).toBe(2);
  expect(calls).toMatchObject({metadata:1,profiles:1,values:2,writes:1,script:1});
  expect(await page.evaluate(()=>JSON.stringify([localStorage,sessionStorage]))).not.toContain(token);
});

test("all four matching tabs use package review and the same copy after returning to the job",async({page})=>{
  const ctx=await (await page.request.get(root+"context/")).json();
  const tabs:Tabs=Object.fromEntries(Object.entries(ctx.contract.sheets as Record<string,string[]>).map(([title,fields])=>[title,[fields]]));
  tabs["AKTØRER"].push(["a","Nordlys scene"]);
  const calls=await fixture(page,tabs);
  for(const tab of await page.getByRole("checkbox").all())await tab.check();
  await page.getByRole("button",{name:"Hent kopi av valgte faner"}).click();
  await expect(page.getByText(/Kopien følger standardmalen/)).toBeVisible();
  await page.getByRole("button",{name:/Kilde og jobb/}).first().click();
  await expect(page.locator("#import-job-name")).toHaveValue("Kulturkontakter");
  await page.locator("#import-job-name").fill("Redigert navn");
  await page.getByRole("button",{name:"Fortsett til regneark og faner"}).click();
  await page.getByRole("button",{name:"Lagre og kontroller pakken"}).click();
  await expect(page.getByRole("heading",{name:"Kontroller importpakken"})).toBeVisible();
  await page.reload();
  await expect(page.getByText("Redigert navn")).toBeVisible();
  await expect(page.locator(".import-package-sheets li")).toHaveCount(4);
  expect(calls).toMatchObject({metadata:1,profiles:1,values:1,writes:1,script:1});
});
