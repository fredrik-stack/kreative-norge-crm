import {expect,test} from "@playwright/test";

for (const mobile of [false,true]) test.describe(mobile ? "Mobile image rights" : "Laptop image rights",()=>{
  test.use({viewport:mobile?{width:390,height:844}:{width:1366,height:768},hasTouch:mobile,isMobile:mobile});
  test("the full label and keyboard opt into approval of a prepared square",async({page})=>{
    const text="Jeg bekrefter at jeg har rett til å bruke dette egenproduserte prøvebildet i alle de aktuelle visningene.";
    const prepared={id:1,ordinal:0,kind:"UPLOAD",rendition_set_id:2,status:"PREPARED",operation_id:"test"};
    const png=await page.evaluate(()=>{
      const canvas=document.createElement("canvas");
      canvas.width=canvas.height=512;
      canvas.getContext("2d")!.fillRect(64,64,384,384);
      return canvas.toDataURL().split(",")[1];
    });
    await page.route("**/api/**",route=>{
      const path=new URL(route.request().url()).pathname;
      if(path.endsWith("/preview/1/square/"))
        return route.fulfill({contentType:"image/png",body:Buffer.from(png,"base64")});
      if(!path.endsWith("/analysis/images/0/")||route.request().method()!=="GET")
        return route.fulfill({status:404});
      return route.fulfill({json:{image:null,revision:0,rights_text:text,prepared,candidates:[],network_available:false}});
    });
    // Exercise the actual panel in the Import CSS cascade, without opening a real job.
    await page.route("**/src/main.tsx*",async route=>{
      const response=await route.fetch();
      const imports=(await response.text()).split("ReactDOM.createRoot")[0];
      await route.fulfill({response,body:imports+`
        import {ImportPrivateImagePanel} from "/src/components/ImportPrivateImagePanel.tsx";
        const root=document.getElementById("root");
        root.className="compact-editor import-v2 import-review import-review-column";
        root.style.maxWidth="515px";
        ReactDOM.createRoot(root).render(React.createElement(ImportPrivateImagePanel,
          {tenantId:1,jobId:1,revision:1,ordinal:0,organizationId:null}));`});
    });
    await page.goto("/");
    const checkbox=page.getByRole("checkbox",{name:text});
    const label=page.getByText(text,{exact:true});
    const approve=page.getByRole("button",{name:"Godkjenn bildevalget"});
    await expect(checkbox).not.toBeChecked();
    await expect(approve).toBeDisabled();
    const box=await checkbox.boundingBox();
    expect(box).toMatchObject({width:24,height:24});
    const target=await label.boundingBox();
    expect(target!.height).toBeGreaterThanOrEqual(44);
    expect(target!.width).toBeGreaterThanOrEqual(44);
    const toggle=mobile?label.tap.bind(label):label.click.bind(label);
    await toggle({position:{x:41,y:41}});
    await expect(checkbox).toBeChecked();
    await expect(approve).toBeEnabled();
    await toggle();
    await expect(checkbox).not.toBeChecked();
    await expect(approve).toBeDisabled();
    await page.getByLabel("Kreditering").press("Tab");
    await expect(checkbox).toBeFocused();
    await expect(checkbox).toHaveCSS("outline-style","solid");
    await checkbox.press("Space");
    await expect(checkbox).toBeChecked();
    await expect(approve).toBeEnabled();
  });
});
