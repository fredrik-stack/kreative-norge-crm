import {expect,test,type Page} from '@playwright/test';
import {setupMockEditorApi,loginAsEditor} from './mockEditorApi';
async function setup(page:Page,lost=false,beforeOpen?:()=>Promise<void>){
  const fixture=await setupMockEditorApi(page);const org=fixture.organizations[0];let tenant=1,revision=1,puts=0,reads=0;
  const tags=[{id:501,name:'Felles musikk',slug:'felles',kind:'shared_editorial'}];const core={name:org.name,description:null,email:null,is_published:false};
  await page.route('**/api/tenants/1/editorial-tags/',r=>r.fulfill({json:{mode:'shared',enabled:true,profile_journey:true,can_create_shared:true,shared_catalog:tags}}));
  await page.route(`**/api/tenants/1/editorial-tags/organization/${org.id}/`,r=>r.fulfill({json:{shared:tags,internal:[],internal_catalog:[],revision:'a'.repeat(64),can_write_shared:true,can_write_internal:true}}));
  await page.route('**/api/tenants/1/managed-profiles/person/',r=>r.fulfill({json:[]}));
  await page.route('**/api/tenants/1/managed-profiles/organization/',r=>r.fulfill({json:[{id:org.id,...core,note:null,note_state:'absent',tags,internal_tags:[],image:null}]}));
  await page.route(`**/api/tenants/1/managed-profiles/organization/${org.id}/`,r=>r.fulfill({json:{core,note:{state:'absent',value:null,revision:0},revision:'a'.repeat(64),can_write_core:true,can_publish:true,can_write_private:true}}));
  await page.route(`**/api/tenants/1/image-home/${org.id}/`,async r=>{
    if(r.request().method()==='PUT'){
      puts++;const body=r.request().postDataJSON();expect(body.expected_revision.revision).toBe(revision);expect(body.confirmed).toBe(true);expect(body.target_assignment_id).toBe(22);tenant=2;revision++;
      if(lost){await r.abort('failed');return;}await r.fulfill({json:{organization_id:org.id,assignment_id:22,tenant_id:tenant,revision}});return;
    }
    await r.fulfill({json:{revision:{organization_id:org.id,assignment_id:tenant===1?11:22,tenant_id:tenant,revision},home_tenant_name:tenant===1?'Første kontor':'Andre kontor',targets:[{assignment_id:11,tenant_id:1,name:'Første kontor'},{assignment_id:22,tenant_id:2,name:'Andre kontor'}],can_write_private_image:tenant===1}});
  });
  await page.route(`**/api/tenants/1/image-home/${org.id}/read-back/`,async r=>{reads++;expect(r.request().postDataJSON().operation_id).toBeTruthy();await r.fulfill({json:{committed:true,current:true}});});
  await page.route(`**/api/tenants/1/managed-images/${org.id}/state/`,r=>r.fulfill({json:{expected_revision:0,active_selection:null,brave_search_enabled:false}}));
  await page.route(`**/api/tenants/1/managed-images/${org.id}/legacy-candidates/`,r=>r.fulfill({json:{candidates:[]}}));
  await beforeOpen?.();
  await page.goto(`/organizations/${org.id}`);await loginAsEditor(page);
  await expect(page.getByRole('region',{name:'Bildeansvar'})).not.toBeVisible();
  await page.locator('summary strong',{hasText:/^Bilde$/}).click();
  await page.getByText('Administrer bildeansvar',{exact:true}).click();
  await expect(page.getByRole('region',{name:'Bildeansvar'})).toContainText('Første kontor');return {counts:()=>({puts,reads})};
}
for(const width of [1280,390])test(`explicit image home transfer at ${width}px`,async({page})=>{
  await page.setViewportSize({width,height:900});const fixture=await setup(page);const region=page.getByRole('region',{name:'Bildeansvar'});const transfer=region.getByRole('button',{name:'Overfør bildeansvar',exact:true});await expect(transfer).toBeDisabled();
  await region.getByRole('combobox').selectOption('22');await expect(transfer).toBeDisabled();await region.getByRole('checkbox').check();await transfer.click();
  await expect(region).toContainText('Bildeansvaret er overført');await expect(region).toContainText('Ansvarlig Musikkontor: Andre kontor');expect(fixture.counts()).toEqual({puts:1,reads:0});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);await page.screenshot({path:`test-results/image-home-${width}.png`,fullPage:true});
});
test('home lost reply reads receipt without retry',async({page})=>{
  const fixture=await setup(page,true);const region=page.getByRole('region',{name:'Bildeansvar'});await region.getByRole('combobox').selectOption('22');await region.getByRole('checkbox').check();await region.getByRole('button',{name:'Overfør bildeansvar',exact:true}).click();await expect(region).toContainText('Bildeansvaret er overført');expect(fixture.counts()).toEqual({puts:1,reads:1});
});
test('dirty profile prevents separate home transfer',async({page})=>{
  await setup(page);
  await page.locator('summary').filter({hasText:'Internt notat'}).click();
  await page.getByRole('textbox',{name:'Privat notat'}).fill('Ulagret notat');
  await page.getByRole('button',{name:'Velg bilde', exact:true}).click();
  await expect(page.getByRole('heading',{name:'Aktørbilde', exact:true})).toBeFocused();
  await expect(page.getByRole('button',{name:'Last opp bilde', exact:true})).toBeEnabled();
  await expect(page.getByRole('textbox',{name:'Privat notat'})).toHaveValue('Ulagret notat');
  await page.getByRole('textbox',{name:'Navn',exact:true}).fill('Unsaved name');await expect(page.getByRole('region',{name:'Bildeansvar'}).getByRole('combobox')).toBeDisabled();
});

for (const width of [1280,390]) test(`same image confirmation uses managed namespace at ${width}px`,async({page})=>{
  const {readFileSync}=await import('node:fs');const image=readFileSync('tests/fixtures/editor-image-synthetic.png');
  let revision=0,ready=false,approvals=0,completions=0,receipts=0,pending=false;
  let finishApproval!:()=>void;const approvalGate=new Promise<void>(resolve=>finishApproval=resolve);
  await page.setViewportSize({width,height:900});
  const install=async()=>{
  await page.route('**/api/tenants/1/managed-profiles/organization/',r=>r.fulfill({json:[{id:10,name:'Kreativ Demo AS',note:null,tags:[],internal_tags:[],image:ready?{kind:'asset',square:{url:'/synthetic-managed-image.png'}}:null}]}));
  await page.route('**/synthetic-managed-image.png',r=>r.fulfill({contentType:'image/png',body:image}));
  await page.route('**/api/tenants/1/managed-images/10/**',async route=>{
    const action=new URL(route.request().url()).pathname.split('/').filter(Boolean).at(-1);
    if(action==='state'){await route.fulfill({json:{expected_revision:revision,brave_search_enabled:false,active_selection:revision?{id:1,revision,kind:'asset',alt_text:'Synthetic',public_credit:'',rendition_preview_ref:'active',variants:['square']}:null,image_use:{pending:revision>0&&!ready,ready},public_image:{enabled:true,kind:'system_fallback',reason:'organization_unpublished',image:null},editor_preview_image_url:ready?'/synthetic-managed-image.png':null,editor_preview_image_kind:ready?'asset':'system_fallback'}});return;}
    if(action==='legacy-candidates'){await route.fulfill({json:{candidates:[]}});return;}
    if(action==='upload-process'){await route.fulfill({json:{approval_ref:'synthetic-approval',rendition_preview_ref:'synthetic-preview',asset_id:1,rendition_set_id:1,variants:['square'],warnings:[],status:'created'}});return;}
    if(action==='rendition-preview'){await route.fulfill({contentType:'image/png',body:image});return;}
    if(action==='approve'){pending=true;if(width===1280)await approvalGate;approvals++;expect(route.request().headers()['x-image-operation-id']).toBeTruthy();revision=1;
      // Exercise exact commit read-back on mobile, never a second approval.
      if(width===390){await route.abort('failed');return;}await route.fulfill({json:{selection_id:1,revision,status:'active',event_id:1}});return;}
    if(action==='read-back'){receipts++;expect(route.request().postDataJSON().operation_id).toBeTruthy();await route.fulfill({json:{committed:true,current:true,result:{selection_id:1,revision,status:'active'}}});return;}
    if(action==='complete'){completions++;expect(route.request().headers()['x-image-operation-id']).toBeTruthy();ready=true;await route.fulfill({json:{release_id:'synthetic-release',revision}});return;}
    throw new Error(`Unexpected managed image action ${action}`);
  });};
  await page.route('**/synthetic-managed-image.png',r=>r.fulfill({contentType:'image/png',body:image}));
  const legacy:string[]=[];page.on('request',r=>{if(r.url().includes('/organizations/10/images/'))legacy.push(r.url());});
  await setup(page,false,install);await expect(page.getByRole('heading',{name:'Aktørbilde',exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Last opp bilde',exact:true}).click();
  await page.locator('input[type=file]').setInputFiles('tests/fixtures/editor-image-synthetic.png');
  await page.getByRole('button',{name:'Prosesser valgt bilde',exact:true}).click();
  await expect(page.getByLabel('Bearbeidet utsnitt').getByRole('img')).toHaveCount(1);
  await page.getByRole('checkbox',{name:/Jeg bekrefter.*rett/}).check();await page.getByRole('button',{name:'Bekreft og bruk bildet',exact:true}).click();
  if(width===1280){await expect.poll(()=>pending).toBe(true);await expect(page.getByRole('textbox',{name:'Navn',exact:true})).toBeDisabled();await expect(page.getByRole('region',{name:'Bildeansvar'}).getByRole('combobox')).toBeDisabled();await expect(page.getByRole('button',{name:'Lagre aktør',exact:true}).first()).toBeDisabled();finishApproval();}
  await expect(page.getByText('Bildet er bekreftet. Det blir offentlig når du publiserer aktøren.',{exact:true})).toBeVisible();
  await expect(page.locator('.managed-profiles .profile-image-entry .image-picker-trigger img.editor-card-thumb')).toHaveAttribute('src','/synthetic-managed-image.png');
  expect({approvals,completions,receipts}).toEqual({approvals:1,completions:1,receipts:width===390?1:0});expect(legacy).toEqual([]);
  await expect(page.getByRole('button',{name:'Ta bildet i bruk på PUBLIC',exact:true})).toHaveCount(0);
  await page.screenshot({path:`test-results/managed-image-${width}.png`,fullPage:true});
  const overflow=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,items:[...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>({tag:e.tagName,cls:e.className,right:e.getBoundingClientRect().right})).slice(0,15)}));
  expect(overflow.scroll,JSON.stringify(overflow)).toBeLessThanOrEqual(width+1);
});
