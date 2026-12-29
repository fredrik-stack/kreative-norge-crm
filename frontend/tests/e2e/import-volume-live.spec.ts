import {test,expect,type Page} from "@playwright/test";
import {writeFile} from "node:fs/promises";
import {join} from "node:path";

const directory=process.env.IMPORT_VOLUME_DIR;
const enabled=process.env.IMPORT_VOLUME_E2E==="synthetic-only";
test.use({baseURL:"http://127.0.0.1:4286"});

async function approveLogo(page:Page,label:string){
  await page.getByRole("button",{name:"Velg aktørbilde"}).click();
  const logo=await page.evaluate(()=>{
    const canvas=document.createElement("canvas");
    canvas.width=1024;canvas.height=768;
    const ctx=canvas.getContext("2d")!;
    ctx.fillStyle="#174839";ctx.fillRect(0,0,1024,768);
    ctx.font="bold 300px sans-serif";ctx.fillStyle="white";ctx.fillText("KS",320,500);
    return canvas.toDataURL().split(",")[1];
  });
  await page.getByLabel("Bildetype",{exact:true}).selectOption("logo");
  await page.getByLabel("Bildefil",{exact:true}).setInputFiles({name:"logo.png",mimeType:"image/png",buffer:Buffer.from(logo,"base64")});
  await page.getByRole("button",{name:"Bearbeid opplastet bilde"}).click();
  await page.getByLabel("Alternativ tekst",{exact:true}).fill(label);
  await page.locator(".import-image-rights input").check();
  await page.getByRole("button",{name:/Lagre bildevalg|Godkjenn bildevalget/}).click();
  await expect(page.getByRole("img",{name:"Privat godkjent aktørbilde"})).toBeVisible();
}

for(const size of [100,500]) test(`full import of ${size} synthetic actors with the last logo`,async({page,baseURL})=>{
  test.skip(!enabled,"Requires the synthetic-only volume database, worker and fixture.");
  if(baseURL!=="http://127.0.0.1:4286"||process.env.DB_NAME!=="kn_dec_ux_perf"||!directory)throw Error("Unexpected volume environment");
  test.setTimeout(1200000);
  page.setDefaultTimeout(30000);
  const start=performance.now();
  const metrics:Record<string,number[]>={};
  const elapsed:Record<string,number>={};
  const step=(name:string)=>{elapsed[name]=Math.round(performance.now()-start);console.log(size,name,elapsed[name]);};
  page.on("requestfinished",req=>{
    if(!req.url().includes("/import-v2/jobs/"))return;
    const path=new URL(req.url()).pathname.split("/import-v2/")[1].replace(/\/\d+\//g,"/:id/");
    const key=req.method()+" "+path;
    (metrics[key]??=[]).push(Math.round(req.timing().responseEnd));
  });
  const label=(n:number)=>"Konsertscene "+size+" "+String(n).padStart(3,"0");
  await page.goto("/organizations");
  await page.getByRole("textbox",{name:"Brukernavn"}).fill("synthetic");
  await page.getByLabel("Passord",{exact:true}).fill("synthetic-import-only");
  await page.getByRole("button",{name:"Logg inn",exact:true}).click();
  await page.getByRole("link",{name:/^Import( 2\.0)?$/}).click();
  await page.locator("#import-job-office").selectOption("1");
  await page.locator("#import-job-reviewer").selectOption("1");
  await page.locator("#import-job-file").setInputFiles(join(directory,`volum-${size}.xlsx`));
  step("startUpload");
  await page.getByRole("button",{name:"Lagre og kontroller pakken"}).click();
  await page.getByRole("button",{name:"Fortsett til jobbregler"}).click();
  step("packageReady");
  await page.getByRole("button",{name:"Start analyse",exact:true}).click();
  step("workerStart");
  await page.getByRole("button",{name:"Start gjennomgang"}).click({timeout:120000});
  step("reviewStart");
  const approve=page.getByRole("button",{name:"Godkjenn og gå videre",exact:true});
  const heading=page.locator(".import-review-profile h2");
  for(let i=1;i<=size;i++){
    await expect(heading).toHaveText(label(i),{timeout:15000});
    if(i===size){
      step("logoStart");
      await approveLogo(page,label(i));
      step("logoAccepted");
    }
    const saved=page.waitForResponse(r=>r.request().method()==="PUT"&&new URL(r.url()).pathname.endsWith("/review/"+(i-1)+"/"));
    await approve.click();
    expect((await saved).status()).toBe(200);
    if(i%50===0||i===1)step("approved"+i);
  }
  await expect(page.getByText(size+" av "+size+" aktører gjennomgått",{exact:true})).toBeVisible({timeout:30000});
  await page.getByRole("button",{name:/Samlet sluttkontroll/}).click();
  step("finalStart");
  await expect(page.locator(".import-final-rows tbody tr")).toHaveCount(size,{timeout:120000});
  step("finalReady");
  await page.getByRole("button",{name:/Kontroller offentlige endringer/}).click();
  await expect(page.locator(".import-public-row")).toHaveCount(1);
  await page.getByRole("checkbox",{name:/Jeg har kontrollert/}).check();
  step("commitStart");
  await page.getByRole("button",{name:"Fullfør import"}).click();
  await expect(page.getByRole("heading",{name:"Importen er fullført"})).toBeVisible({timeout:180000});
  step("committed");
  await expect(page.getByRole("heading",{name:"Gjenstående arbeid"})).toHaveCount(0,{timeout:60000});
  await expect(page.getByRole("link",{name:"Last ned rapport"})).toBeVisible();
  step("reportAndLogo");
  await page.reload();
  await expect(page.locator("ul.import-result-list a[href^='/organizations/']")).toHaveCount(size,{timeout:30000});
  await expect(page.getByRole("link",{name:label(size),exact:true})).toBeVisible();
  step("reopened");
  expect(metrics["PUT jobs/:id/review/:id/"]).toHaveLength(size);
  expect(metrics["POST jobs/:id/final/"]).toHaveLength(1);
  await writeFile(join(directory,`volume-${size}.json`),JSON.stringify({elapsed,metrics}));
});

test("resume and cancel an inactive synthetic job in the real Editor",async({page,baseURL})=>{
  test.skip(!enabled||!process.env.IMPORT_VOLUME_NOTICE,"Create one inactive job with the fixture after the full runs.");
  if(baseURL!=="http://127.0.0.1:4286"||process.env.DB_NAME!=="kn_dec_ux_perf")throw Error("Unexpected test environment");
  const id=Number(process.env.IMPORT_VOLUME_NOTICE);
  let changes=0;
  page.on("request",request=>{
    if(request.method()==="POST"&&request.url().endsWith("/jobs/"+id+"/retention/"))changes++;
  });
  await page.goto("/organizations");
  await page.getByRole("textbox",{name:"Brukernavn"}).fill("synthetic");
  await page.getByLabel("Passord",{exact:true}).fill("synthetic-import-only");
  await page.getByRole("button",{name:"Logg inn",exact:true}).click();
  await page.getByRole("link",{name:/^Import( 2\.0)?$/}).click();
  await expect(page.locator(".import-expiry-notice")).toContainText("Sommermusikk");
  await page.getByRole("button",{name:"Importoversikt"}).click();
  await page.getByRole("button",{name:"Gjenoppta Sommermusikk"}).click();
  await expect(page.getByRole("button",{name:"Åpne Sommermusikk"})).toBeEnabled();
  await page.getByRole("button",{name:"Avbryt jobb Sommermusikk"}).click();
  await page.getByRole("button",{name:"Ja, avbryt jobb"}).click();
  await expect(page.getByText("Importjobben er avbrutt.")).toBeVisible();
  await page.goto("/import-v2?job="+id);
  await expect(page.getByRole("heading",{name:"Importjobben er avbrutt"})).toBeVisible();
  expect(changes).toEqual(2);
});
