import {expect,test} from '@playwright/test';
import {setupMockEditorApi,loginAsEditor} from './mockEditorApi';

test('one managed import entry, read-only history with no new jobs, independent export', async ({page})=>{
  await setupMockEditorApi(page);
  const legacy:string[]=[];
  page.on('request',request=>{if(/\/(import|export)-jobs\//.test(request.url()))legacy.push(request.url());});
  await page.route("**/places/context/",r=>r.fulfill({json:{enabled:false}}));
  await page.route('**/api/tenants/1/editorial-tags/',r=>r.fulfill({json:{mode:'shared',enabled:true,profile_journey:true,shared_catalog:[]}}));
  await page.route('**/managed-profiles/*/',r=>r.fulfill({json:[]}));
  await page.route('**/import-v2/context/',r=>r.fulfill({json:{enabled:true,reviewers:[{id:1,name:'Test'}],countries:['NO'],contract:{}}}));
  await page.route('**/import-v2/jobs/',r=>r.fulfill({json:{jobs:[]}}));
  await page.route('**/import-v2/history/',r=>r.fulfill({json:[{id:7,name:'Før.csv',status:'UPLOADED',row_count:1,
      created_at:'2026-01-01',updated_at:'2026-01-02',source_available:false}]}));
  await page.route('**/import-v2/history/7/**',r=>r.fulfill({json:{summary:{},rows:[],next:null}}));
  await page.route('**/managed-export-jobs/',r=>r.fulfill({json:[]}));
  await page.goto('/import-v2?office=1');
  await loginAsEditor(page);
  await expect(page).toHaveURL(/\/import\?office=1$/);
  await expect(page.getByRole('link',{name:/^Import/})).toHaveCount(1);
  await expect(page.getByRole('link',{name:'Import',exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Importoversikt'}).click();
  await expect(page.getByText('Før.csv',{exact:false})).toHaveCount(0);
  await page.getByText('Tidligere importhistorikk').click();
  await page.getByText(/Før.csv/).click();
  await expect(page.getByText('Kildefilen er ikke tilgjengelig.')).toBeVisible();
  await expect(page.getByRole('link',{name:/Last ned avvik/})).toBeVisible();
  await expect(page.getByRole('button',{name:'Fortsett'})).toHaveCount(0);
  await page.getByRole('link',{name:'Eksport',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Eksportjobber'})).toBeVisible();
  await page.goto('/import-export');
  await expect(page).toHaveURL(/\/import$/);
  expect(legacy).toEqual([]);
});
