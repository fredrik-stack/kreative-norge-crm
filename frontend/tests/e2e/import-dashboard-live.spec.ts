import {spawn} from "node:child_process";
import {createHash} from "node:crypto";
import {readFile,unlink,writeFile} from "node:fs/promises";
import {once} from "node:events";
import {chromium,test,expect} from "@playwright/test";

const enabled=process.env.IMPORT_DASHBOARD_LIVE_E2E==="synthetic-only";

test("dashboard and private image choice survive worker restart and Editor reopen",async({browser})=>{
  test.skip(!enabled,"Requires the isolated live dashboard fixture");
  test.setTimeout(100_000);
  const python=process.env.IMPORT_ANALYSIS_TEST_PYTHON;
  const identity=process.env.IMPORT_ANALYSIS_TEST_DATABASE_IDENTITY;
  const image=process.env.IMPORT_DASHBOARD_TEST_IMAGE;
  if(!python||!identity||!image||process.env.DB_NAME!=="kn_7b_integrated")throw new Error("Expected isolated dashboard database");
  const evidence=process.env.IMPORT_DASHBOARD_EVIDENCE;
  const runWorker=(onceOnly:boolean)=>spawn(python,["manage.py","run_import_analysis_worker","--synthetic","--database-identity",identity,
    ...(onceOnly?["--once"]:[])],{cwd:"..",stdio:"ignore"});
  const chromeBeforeRestart=await chromium.launch();
  let auth,location,endpoint;
  try {
    const context=await chromeBeforeRestart.newContext({baseURL:"http://127.0.0.1:4173",viewport:{width:1366,height:768}});
    const page=await context.newPage();
    await page.goto("/organizations");
    await page.getByRole("textbox",{name:"Brukernavn"}).fill("place-synthetic");
    await page.getByLabel("Passord",{exact:true}).fill("synthetic-import-only");
    await page.getByRole("button",{name:"Logg inn",exact:true}).click();
    await page.getByRole("link",{name:/^Import( 2\.0)?$/}).click();
    await page.getByRole("textbox",{name:/^Jobbnavn/}).fill("Synthetic integrated analysis");
    await page.locator(".import-v2").getByRole("combobox",{name:/^Musikkontor/}).selectOption("1");
    await page.getByRole("combobox",{name:/^Ansvarlig reviewer/}).selectOption("1");
    await page.getByRole("radio",{name:"Egen CSV eller XLSX",exact:true}).check();
    await page.getByLabel(/^Importfil/).setInputFiles({name:"dashboard.csv",mimeType:"text/csv",
      buffer:Buffer.from("name\nSynthetic Alfa\nSynthetic Beta\nSynthetic Beta\n")});
    await page.getByRole("button",{name:"Lagre og gå til mapping"}).click();
    await page.getByLabel(/Hva inneholder fanen/).selectOption("actor");
    await page.getByRole("button",{name:"Bekreft mapping og fortsett"}).click();
    location=new URL(page.url());
    location.searchParams.set("step","analysis");
    const jobId=new URL(location).searchParams.get("job");
    endpoint=`/api/tenants/1/import-v2/jobs/${jobId}/analysis/`;
    let persisted=0;
    await page.route("**/analysis/",async route=>{
      if(route.request().method()!=="POST")return route.continue();
      expect((await route.fetch()).status()).toBe(202);
      persisted+=1;
      await route.abort("failed");
    });
    await page.getByRole("button",{name:"Start analyse",exact:true}).click();
    await expect(page.getByText("Venter på arbeid",{exact:true})).toBeVisible();
    expect(persisted).toBe(1);
    auth=await context.storageState();
  } finally {
    await chromeBeforeRestart.close();
  }
  expect(chromeBeforeRestart.isConnected()).toBe(false);
  expect((await once(runWorker(true),"exit"))[0]).toBe(0);
  const worker=runWorker(false);
  try{
    const reopened=await browser.newContext({baseURL:"http://127.0.0.1:4173",storageState:auth,viewport:{width:390,height:844}});
    await expect.poll(async()=>((await (await reopened.request.get(endpoint)).json()).analysis?.status),{timeout:45_000}).toBe("COMPLETED");
    const mobile=await reopened.newPage();
    await mobile.goto(location.toString());
    await expect(mobile.getByText(/Åpne denne siden på en datamaskin/)).toBeVisible();
    await mobile.setViewportSize({width:1024,height:768});
    await expect(mobile.getByText("Analysen er ferdig",{exact:true})).toBeVisible();
    await expect(mobile.getByText("Analysen oppdaterer ikke aktør- eller personprofilene. Importjobben og valgene dine lagres underveis.")).toBeVisible();
    await expect(mobile.getByRole("button",{name:"2 Trenger valg",exact:true})).toBeVisible();
    await expect(mobile.getByRole("heading",{name:"Behandlingsfremdrift"})).toBeVisible();
    await expect(mobile.getByRole("heading",{name:"Nylige jobber"})).toBeVisible();
    await expect(mobile.getByRole("region",{name:"Nylige jobber"}).getByText("Analysert",{exact:true})).toHaveCount(1);
    async function openImage(){
      await mobile.getByRole("button",{name:"1 Klare",exact:true}).click();
      await mobile.locator(".import-analysis-result summary").filter({hasText:"Synthetic Alfa"}).click();
      await mobile.getByRole("button",{name:"Forbered bilde"}).click();
    }
    const candidateRef="a".repeat(32);
    let previewRequests=0;
    await mobile.route("**/analysis/images/0/?*",async route=>{
      const result=await route.fetch();
      await route.fulfill({response:result,json:{...await result.json(),candidates:[
        {ref:candidateRef,provider:"OFFICIAL",domain:"synthetic.example"},
        {ref:"b".repeat(32),provider:"OFFICIAL",domain:"synthetic.example"},
      ]}});
    });
    await mobile.route("**/candidate-preview/**",async route=>{
      previewRequests+=1;
      expect(route.request().url()).toContain(candidateRef);
      await route.fulfill({path:image,contentType:"image/jpeg"});
    });
    await openImage();
    const candidate=mobile.getByRole("button",{name:"Velg treff 1 fra synthetic.example"});
    await expect(candidate).toBeVisible();
    await expect.poll(()=>previewRequests).toBe(1);
    await candidate.click();
    const candidateImage=mobile.getByRole("img",{name:"Bildekandidat fra synthetic.example"});
    await expect.poll(()=>candidateImage.evaluate(image=>(image as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
    expect(previewRequests).toBe(1);
    await candidate.click();
    await mobile.unroute("**/analysis/images/0/?*");
    await mobile.unroute("**/candidate-preview/**");
    await mobile.getByLabel("Bildefil",{exact:true}).setInputFiles(image);
    await mobile.getByRole("button",{name:"Bearbeid opplastet bilde"}).click();
    await expect(mobile.getByText("Bildet er bearbeidet og klart for godkjenning.")).toBeVisible();
    await mobile.getByLabel("Zoom",{exact:true}).press("ArrowRight");
    const saveImage=mobile.getByRole("button",{name:"Godkjenn bildevalget",exact:true});
    const refreshImage=mobile.getByRole("button",{name:"Hent lagret bildestatus"});
    const renderImage=mobile.getByRole("button",{name:"Bearbeid opplastet bilde"});
    await expect(saveImage).toHaveCount(0);
    const preparationPath="**/analysis/images/0/";
    await mobile.route(preparationPath,route=>route.abort("failed"),{times:1});
    await renderImage.click();
    await refreshImage.click();
    await expect(refreshImage).toHaveCount(0);
    await expect(saveImage).toHaveCount(0);
    await mobile.route(preparationPath,async route=>{
      const request=route.request();
      const command=request.postDataBuffer()?.toString().match(/name="command"\r\n\r\n([^\r\n]+)\r\n/)?.[1];
      if(!command)throw new Error("Expected the synthetic upload command");
      const csrf=(await request.allHeaders())["x-csrftoken"];
      const receipt=await reopened.request.post(request.url(),{headers:{"x-csrftoken":csrf},
        multipart:{command,file:{name:"synthetic-upload.jpeg",mimeType:"image/jpeg",buffer:await readFile(image)}},
      });
      expect(receipt.status(),await receipt.text()).toBe(201);
      await route.abort("failed");
    },{times:1});
    await renderImage.click();
    await refreshImage.click();
    await expect(saveImage).toBeVisible();
    await mobile.locator(".import-image-rights input").check();
    const approvalClock=performance.now();
    await mobile.getByRole("button",{name:"Godkjenn bildevalget"}).click();
    await expect(mobile.getByText("Bildevalg lagret for kandidaten.")).toBeVisible();
    await expect(mobile.getByRole("button",{name:"Vis alle kandidater"})).toBeEnabled();
    const clickToContinueMs=Math.round(performance.now()-approvalClock);
    expect(await mobile.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    if(evidence){
      await expect.poll(()=>mobile.locator(".import-image-previews img").evaluateAll(images=>images.every(img=>(img as HTMLImageElement).naturalWidth>0))).toBe(true);
      await mobile.evaluate(()=>scrollTo(0,0));
      await mobile.screenshot({path:`${evidence}/bildevalg-1024.png`,fullPage:true});
    }
    await mobile.reload();
    await openImage();
    await expect(mobile.getByText("Bildevalg lagret for kandidaten.")).toBeVisible();
    await mobile.getByRole("button",{name:"Vis alle kandidater"}).click();
    await expect(mobile.locator(".import-analysis-result")).toHaveCount(3);
    for(const [name,width,height] of [["mobil",390,844],["laptop",1366,768],["desktop",1440,1000]] as const){
      await mobile.setViewportSize({width,height});
      expect(await mobile.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
      if(evidence){await mobile.evaluate(()=>scrollTo(0,0));await mobile.screenshot({path:`${evidence}/integrert-${name}.png`,fullPage:true});}
    }
    const client=await reopened.newCDPSession(mobile);
    await client.send("DOM.enable");await client.send("CSS.enable");
    const root=await client.send("DOM.getDocument");
    const element=await client.send("DOM.querySelector",{nodeId:root.root.nodeId,selector:".import-analysis-card span"});
    const fonts=await client.send("CSS.getPlatformFontsForNode",{nodeId:element.nodeId});
    expect(fonts.fonts.length).toBeGreaterThan(0);
    const denyFixture=process.env.IMPORT_DASHBOARD_CHECKSUM_DENY_FIXTURE;
    let checksumDenyReplacement=false;
    if(denyFixture){
      const digest=createHash("sha256").update(await readFile(image)).digest("hex");
      await writeFile(denyFixture,digest,{flag:"wx",mode:0o600});
      try {
        await mobile.reload();
        await openImage();
        await expect(mobile.getByText("Det forrige bildevalget er sperret. Velg et annet bilde.")).toBeVisible();
        await expect(mobile.getByText("Bildevalg lagret for kandidaten.")).toHaveCount(0);
        await mobile.getByRole("button",{name:"Velg standardbilde"}).click();
        await mobile.getByRole("button",{name:"Godkjenn bildevalget",exact:true}).click();
        await expect(mobile.getByText("Bildevalg lagret for kandidaten.")).toBeVisible();
        await expect(mobile.getByText("Standardbilde",{exact:true})).toBeVisible();
        checksumDenyReplacement=true;
      } finally {
        await unlink(denyFixture);
      }
    }
    console.log(JSON.stringify({renderedFonts:fonts.fonts.map(font=>font.familyName),checkedViewports:[390,1366,1440],
      clickToContinueMs,previewRequests,checksumDenyReplacement,closedBrowserBeforeWorker:!chromeBeforeRestart.isConnected()}));
    await reopened.close();
  }finally{
    if(worker.exitCode===null){worker.kill("SIGTERM");await once(worker,"exit");}
  }
});
