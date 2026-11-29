import {expect,test,type Page} from '@playwright/test';
import {setupMockEditorApi,loginAsEditor} from './mockEditorApi';
async function setup(page:Page,lost=false){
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
  await page.goto(`/organizations/${org.id}`);await loginAsEditor(page);await expect(page.getByRole('region',{name:'Bildeansvar'})).toContainText('Første kontor');return {counts:()=>({puts,reads})};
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
  await setup(page);await page.getByRole('textbox',{name:'Navn',exact:true}).fill('Unsaved name');await expect(page.getByRole('region',{name:'Bildeansvar'}).getByRole('combobox')).toBeDisabled();
});
