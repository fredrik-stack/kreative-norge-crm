import {expect,test,type Page} from "@playwright/test";

// Mount the actual editor workspace on local Vite, keeping every API request synthetic.
async function start(page:Page, delay=0) {
  const fields:Record<string,unknown>={};
  const commands:string[]=[];
  const row={ordinal:1,kind:"actor",status:"OPEN",group:"READY",revision:1,problems:[],decisions:{fields}};
  const detail={analysis_id:7,analysis_revision:4,source_id:"one",label:"Prøvescene",
    candidate:{key:"a",source_id:"one",type:"actor",fields:{name:"Prøvescene"},conflicts:{},contacts:[],refs:[],problems:[]},
    review:row,proposed_identity:"CREATE",crm_field_stamps:{},crm_link:null,matches:[],existing_contacts:[],sources:[],
    related_places:[],can_reuse_fields:[],card:{contacts:[],stamp:"c",image_revision:0}};
  await page.route("**/api/**",async route=>{
    const url=new URL(route.request().url());
    if(!url.pathname.includes("/review/"))return route.fulfill({status:404});
    if(url.pathname.endsWith("/review/"))return route.fulfill({json:{
      analysis_id:7,analysis_revision:4,total:1,offset:0,next_offset:null,previous_offset:null,previous:null,next:null,
      anchor:1,anchor_in_filter:true,focus:1,reviewed:0,approved:0,candidate_groups:{READY:1,NEEDS_CHOICE:0,BLOCKED:0,SKIPPED:0},
      rows:[{...row,label:detail.label,problem_count:0}] }});
    if(route.request().method()==="GET")return route.fulfill({json:detail});
    const {command,expected_revision}=route.request().postDataJSON();
    commands.push(command.mode??command.type);
    if(delay)await new Promise(done=>setTimeout(done,delay));
    if(expected_revision!==row.revision)return route.fulfill({status:409,json:{code:"STALE_REVISION"}});
    if(command.type==="FIELD"){
      if(command.mode==="VALUE"&&!/^[^@ ]+@[^@ ]+\.[^@ ]+$/.test(command.value.trim()))
        return route.fulfill({status:400,json:{code:"INVALID_REVIEW_COMMAND"}});
      fields[command.field]=command;
    }
    row.revision++;
    return route.fulfill({json:{...detail,committed:true,committed_revision:row.revision}});
  });
  await page.route("**/src/main.tsx*",async route=>{
    const response=await route.fetch();
    const script=(await response.text()).split("ReactDOM.createRoot")[0];
    await route.fulfill({response,body:script+`
      import {ImportReviewWorkspace,emptyReviewPosition} from "/src/components/ImportReviewWorkspace.tsx";
      ReactDOM.createRoot(document.getElementById("root")).render(React.createElement(ImportReviewWorkspace,{
        tenantId:1,jobId:1,revision:4,office:"Prøve",jobName:"Test",position:emptyReviewPosition(),
        context:{enabled:true,countries:["NO"]},register:()=>{},onBack:()=>{}}));`});
  });
  page.on("pageerror",error=>{throw error;});
  await page.goto("/");
  const core=page.getByRole("button",{name:"Kjerneopplysninger"});
  await core.click({timeout:7000});
  return {commands,core,input:page.locator('input[data-review-field="email"]')};
}

test("clear an autosaved official email and leave the card",async({page})=>{
  const {commands,input}=await start(page);
  await input.fill("editor@example.org");
  await expect(page.getByText("Lagret",{exact:true}).first()).toBeVisible();
  await input.selectText();
  await input.press("Backspace");
  await page.waitForTimeout(800);
  const later=page.getByRole("button",{name:"Ta senere"});
  expect({commands,editable:await input.isEditable(),focused:await input.evaluate(e=>document.activeElement===e),
    invalid:await input.getAttribute("aria-invalid"),later:await later.isEnabled()})
    .toEqual({commands:["VALUE","KEEP"],editable:true,focused:true,invalid:null,later:true});
  await later.click();
  await expect.poll(()=>commands.at(-1)).toBe("UNRESOLVED");
});

test("clear before, during and after a slow write, then approve once",async({page})=>{
  const {commands,input,core}=await start(page,850);
  await input.fill("a");
  await input.fill("   ");
  await expect(input).toHaveValue("");
  await page.waitForTimeout(550);
  expect(commands).toEqual([]);
  await page.context().grantPermissions(["clipboard-read","clipboard-write"]);
  await page.evaluate(()=>navigator.clipboard.writeText("scene@example.org"));
  await input.press("ControlOrMeta+v");
  await expect.poll(()=>commands).toEqual(["VALUE"]);
  await input.fill("");
  await core.click();
  await page.getByRole("button",{name:"Godkjenn og gå videre"}).click();
  await expect.poll(()=>commands).toEqual(["VALUE","KEEP","CARD"]);
  await core.click();
  await expect(input).toHaveValue("");
});

test("invalid address can be undone or explicitly put aside, never approved",async({page})=>{
  const {commands,input,core}=await start(page);
  await input.fill("first@example.org");
  await expect(page.getByText("Lagret",{exact:true}).first()).toBeVisible();
  await input.fill("no-address");
  await input.press("Tab");
  await core.click();
  await page.getByRole("button",{name:"Godkjenn og gå videre"}).click();
  await expect(input).toBeFocused();
  await expect(input).toHaveAttribute("aria-invalid","true");
  await page.getByRole("button",{name:"Angre endring",exact:true}).click();
  await expect(input).toHaveValue("first@example.org");
  await input.fill("invalid");
  await page.getByRole("button",{name:"Ta senere"}).click();
  await page.getByRole("button",{name:"Forkast endringen og gå videre"}).click();
  await expect.poll(()=>commands).toEqual(["VALUE","UNRESOLVED"]);
});

test("autosave never steals focus from a different edit",async({page})=>{
  const {input}=await start(page);
  await input.fill("unfinished");
  const other=page.locator('input[data-review-field="phone"]');
  await other.fill("123");
  await page.waitForTimeout(650);
  await expect(other).toBeFocused();
  await page.keyboard.type("4");
  await expect(other).toHaveValue("1234");
  await expect(input).toHaveValue("unfinished");
});
