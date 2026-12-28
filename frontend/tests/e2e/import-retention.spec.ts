import {expect,test,type Page} from "@playwright/test";
import {setupMockEditorApi,loginAsEditor} from "./mockEditorApi";

const warning="2027-01-25T11:30:00Z";
const draft={id:12,name:"Eldre utkast",status:"DRAFT",delete_after:warning,revision:6,is_owner:true};
const active={...draft,id:13,name:"Åpen jobb",delete_after:null};
type Job=Omit<typeof draft,"delete_after">&{delete_after:string|null};

async function open(page:Page,jobs:Job[],path="/import"){
  await setupMockEditorApi(page);
  await page.route("**/places/context/",r=>r.fulfill({json:{enabled:false}}));
  await page.route("**/api/tenants/1/editorial-tags/",r=>r.fulfill({json:{mode:"shared",enabled:true,profile_journey:true,shared_catalog:[]}}));
  await page.route("**/managed-profiles/*/",r=>r.fulfill({json:[]}));
  await page.route("**/import-v2/context/",r=>r.fulfill({json:{enabled:true,reviewers:[{id:1,name:"Test"}],countries:["NO"],contract:{}}}));
  await page.route("**/import-v2/jobs/",r=>r.fulfill({json:{jobs}}));
  await page.goto(path);
  await loginAsEditor(page);
}

test("owner sees the first deadline, explicitly resumes and confirms cancellation only once",async({page})=>{
  const jobs:Job[]=[{...draft},{...active},{...draft,id:14,name:"En annens jobb",is_owner:false},
    {...draft,id:15,name:"Ferdig jobb",status:"COMPLETED"},{...draft,id:16,name:"Avbrutt jobb",status:"CANCELLED"}];
  let writes=0;
  await page.route("**/import-v2/jobs/*/retention/",async r=>{
    const req=r.request();
    writes++;
    expect(req.method()).toBe("POST");
    expect(req.url()).toContain("/jobs/12/retention/");
    expect(req.postDataJSON()).toEqual({action:writes===1?"resume":"cancel",expected_revision:6});
    if(writes===1){
      jobs[0].delete_after=null;
      return r.fulfill({json:{status:"DRAFT"}});
    }
    jobs[0].status="CANCELLED";
    return r.abort("failed");
  });
  await open(page,jobs);
  const notice=page.locator(".import-expiry-notice");
  await expect(notice).toContainText("Én jobb har vært inaktiv i 90 dager");
  await expect(notice).toContainText("25. januar 2027");
  await page.getByRole("button",{name:"Importoversikt"}).click();
  await expect(page.getByRole("button",{name:/^Gjenoppta/})).toHaveCount(1);
  await expect(page.getByRole("button",{name:/^Avbryt jobb/})).toHaveCount(2);
  await expect(page.getByRole("button",{name:"Åpne Avbrutt jobb"})).toHaveCount(0);
  await expect(page.getByRole("button",{name:"Åpne Eldre utkast"})).toHaveCount(0);
  expect(writes).toBe(0);
  await page.getByRole("button",{name:"Gjenoppta Eldre utkast"}).click();
  await expect(page.getByRole("button",{name:"Åpne Eldre utkast"})).toBeEnabled();
  await page.getByRole("button",{name:"Ny importjobb"}).click();
  await expect(notice).toHaveCount(0);
  await page.getByRole("button",{name:"Importoversikt"}).click();
  const cancel=page.getByRole("button",{name:"Avbryt jobb Eldre utkast"});
  await cancel.click();
  const dialog=page.getByRole("dialog",{name:/Avbryte «Eldre utkast»/});
  await expect(dialog).toContainText("30 dager");
  await expect(dialog.getByRole("button",{name:"Behold jobben"})).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(dialog).not.toBeVisible();
  expect(writes).toBe(1);
  await cancel.click();
  await dialog.getByRole("button",{name:"Ja, avbryt jobb"}).click();
  await expect(page.getByText("Importjobben er avbrutt.")).toBeVisible();
  await expect(cancel).toHaveCount(0);
  await expect(page.getByRole("button",{name:"Åpne Eldre utkast"})).toHaveCount(0);
  expect(writes).toBe(2);
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("a changed revision is re-read and an unconfirmed job stays available",async({page})=>{
  let writes=0;
  const jobs=[{...active}];
  await page.route("**/import-v2/jobs/13/retention/",async route=>{
    jobs[0].revision++;
    writes++;
    return route.fulfill({status:409,json:{code:"STALE_REVISION"}});
  });
  await open(page,jobs);
  await expect(page.locator(".import-expiry-notice")).toHaveCount(0);
  await page.getByRole("button",{name:"Importoversikt"}).click();
  await page.getByRole("button",{name:"Avbryt jobb Åpen jobb"}).click();
  await page.getByRole("button",{name:"Ja, avbryt jobb"}).click();
  await expect(page.getByText(/Endringen kunne ikke bekreftes/)).toBeVisible();
  await expect(page.getByRole("button",{name:"Åpne Åpen jobb"})).toBeEnabled();
  expect(writes).toBe(1);
});

test("a direct route to a cancelled job cannot load source data or restart",async({page})=>{
  let requests=0;
  await page.route("**/jobs/12/*/",route=>{requests++;return route.abort();});
  await page.route("**/import-v2/jobs/12/",route=>route.fulfill({json:{id:12,status:"CANCELLED"}}));
  await open(page,[],"/import?job=12&step=review");
  await expect(page.getByRole("heading",{name:"Importjobben er avbrutt"})).toBeVisible();
  await expect(page.getByRole("button",{name:/Gjenoppta|Fortsett/})).toHaveCount(0);
  await page.getByRole("button",{name:"Ny importjobb"}).click();
  await expect(page.getByRole("heading",{name:"Ny importjobb"})).toBeVisible();
  expect(requests).toBe(0);
});

test("shared mobile links stay closed, desktop draft survives rotation",async ({page})=>{
  let jobs=0;
  page.on("request",req=>{if(req.url().includes("/import-v2/jobs/")) jobs++;});
  await page.setViewportSize({width:844,height:390});
  await open(page,[]);
  const hint=page.getByText(/Åpne denne siden på en datamaskin/);
  await expect(hint).toBeVisible();
  const menu=page.getByRole("navigation");
  await expect(menu.locator("a,button")).toHaveText(["Aktører","Personer","Kart"]);
  for (const path of ["/forvaltning","/access","/export","/import-v2","/import-export","/%69mport/","/import"]) {
    await page.goto(path);
    await expect(hint).toBeVisible();
    await expect(page.locator(".import-v2")).toHaveCount(0);
  }
  await page.reload();await expect(hint).toBeVisible();
  await menu.getByText("Aktører").click();
  await expect(hint).toHaveCount(0);
  await page.goBack();await expect(hint).toBeVisible();
  expect(jobs).toBe(0);
  await page.setViewportSize({width:1024,height:768});
  const job=page.getByRole("textbox",{name:/^Jobbnavn/});
  await job.fill("Ulagret");
  await page.getByRole("button",{name:"Slik bruker du importpakken"}).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.setViewportSize({width:390,height:844});
  await expect(hint).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(job).toHaveCount(0);
  await page.setViewportSize({width:901,height:768});
  await expect(job).toHaveValue("Ulagret");
});
