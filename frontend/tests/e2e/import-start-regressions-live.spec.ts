import {test, expect, type Page, type Request, type BrowserContext} from '@playwright/test';

// These tests may create jobs only in the explicitly enabled, isolated local fixture.
const live = process.env.IMPORT_V2_LIVE_E2E === 'synthetic-only';
const ownerFile = process.env.IMPORT_V2_OWNER_XLSX;
const api = '/api/tenants/1/import-v2/';
if (process.env.IMPORT_V2_LIVE_BASE_URL) test.use({baseURL: process.env.IMPORT_V2_LIVE_BASE_URL});

const csv = (name = 'synthetic.csv') => ({name, mimeType: 'text/csv',
  buffer: Buffer.from('name;phone;Region\nSynthetic start actor;12345678;Bodø\n')});

// Minimal, uncompressed OOXML fixture: no dependency on Excel or private input files.
function xlsx(name = 'synthetic.xlsx') {
  const entries: Record<string, string> = {
    '[Content_Types].xml': '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
    '_rels/.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
    'xl/workbook.xml': '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Synthetic" sheetId="1" r:id="rId1"/></sheets></workbook>',
    'xl/_rels/workbook.xml.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
    'xl/worksheets/sheet1.xml': '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>name</t></is></c><c r="B1" t="inlineStr"><is><t>Region</t></is></c></row><row r="2"><c r="A2" t="inlineStr"><is><t>Synthetic XLSX actor</t></is></c><c r="B2" t="inlineStr"><is><t>Bodø</t></is></c></row></sheetData></worksheet>',
  };
  const locals: Buffer[] = [], directory: Buffer[] = [];
  let offset = 0;
  for (const [path, text] of Object.entries(entries)) {
    const filename = Buffer.from(path), data = Buffer.from(text);
    let crc = 0xffffffff;
    for (const byte of data) {crc ^= byte; for (let bit = 0; bit < 8; bit++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);}
    crc = (crc ^ 0xffffffff) >>> 0;
    const local = Buffer.alloc(30), central = Buffer.alloc(46);
    local.writeUInt32LE(0x04034b50); local.writeUInt16LE(20, 4);
    local.writeUInt32LE(crc, 14); local.writeUInt32LE(data.length, 18); local.writeUInt32LE(data.length, 22); local.writeUInt16LE(filename.length, 26);
    central.writeUInt32LE(0x02014b50); central.writeUInt16LE(20, 4); central.writeUInt16LE(20, 6);
    central.writeUInt32LE(crc, 16); central.writeUInt32LE(data.length, 20); central.writeUInt32LE(data.length, 24); central.writeUInt16LE(filename.length, 28); central.writeUInt32LE(offset, 42);
    locals.push(local, filename, data); directory.push(central, filename);
    offset += local.length + filename.length + data.length;
  }
  const end = Buffer.alloc(22), central = Buffer.concat(directory);
  end.writeUInt32LE(0x06054b50); end.writeUInt16LE(Object.keys(entries).length, 8); end.writeUInt16LE(Object.keys(entries).length, 10);
  end.writeUInt32LE(central.length, 12); end.writeUInt32LE(offset, 16);
  return {name, mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', buffer: Buffer.concat([...locals, central, end])};
}

const nameField = (page: Page) => page.getByRole('textbox', {name: /^Jobbnavn/});
const office = (page: Page) => page.locator('.import-v2').getByRole('combobox', {name: /^Musikkontor/});
const reviewer = (page: Page) => page.getByRole('combobox', {name: /^Ansvarlig reviewer/});
const fileField = (page: Page) => page.getByLabel(/^Importfil/);
const submit = (page: Page) => page.getByRole('button', {name: 'Lagre og gå til mapping', exact: true});
const saved = (page: Page) => page.locator('.import-v2 .save-status');
const uniqueName = () => `Synthetic start ${crypto.randomUUID()}`;

async function login(page: Page) {
  await page.goto('/organizations');
  expect(['127.0.0.1', 'localhost', '[::1]']).toContain(new URL(page.url()).hostname);
  await page.getByRole('textbox', {name: 'Brukernavn'}).fill('place-synthetic');
  await page.getByLabel('Passord', {exact: true}).fill('synthetic-import-only');
  await page.getByRole('button', {name: 'Logg inn', exact: true}).click();
  await openNewJob(page);
}
async function openNewJob(page: Page) {
  await page.getByRole('link', {name:/^Import( 2\.0)?$/}).click();
  await expect(page.getByRole('heading', {name: 'Ny importjobb', exact: true})).toBeVisible();
  await page.getByRole('radio', {name: 'Egen CSV eller XLSX', exact: true}).check();
}
async function chooseOffice(page: Page) {await office(page).selectOption('1');}
async function chooseReviewer(page: Page) {await reviewer(page).selectOption('1');}
async function ready(page: Page, name = uniqueName()) {
  await nameField(page).fill(name); await chooseOffice(page); await chooseReviewer(page);
  await fileField(page).setInputFiles(csv()); return name;
}
async function storedJob(page: Page, name: string) {
  const response = await page.request.get(api + 'jobs/'); expect(response.ok()).toBeTruthy();
  const matching = (await response.json()).jobs.filter((job: {name: string}) => job.name === name);
  expect(matching).toHaveLength(1);
  const detail = await page.request.get(api + `jobs/${matching[0].id}/`); expect(detail.ok()).toBeTruthy();
  return detail.json();
}
function operation(request: Request) {
  const id = request.postDataBuffer()?.toString('latin1').match(/name="operation_id"\r\n\r\n([^\r\n]+)/)?.[1];
  expect(id).toMatch(/^[a-f0-9-]{36}$/); return id;
}

test.describe('Import start regressions / actual local API and isolated PG16', () => {
  test.skip(!live, 'Requires the explicitly enabled synthetic-only local runtime.');
  let auth: Awaited<ReturnType<BrowserContext['storageState']>>;
  test.beforeAll(async ({browser}, info) => {
    const baseURL = process.env.IMPORT_V2_LIVE_BASE_URL || info.project.use.baseURL;
    if (!baseURL || !['127.0.0.1', 'localhost', '[::1]'].includes(new URL(baseURL).hostname)) throw new Error('Expected loopback-only import fixture');
    const context = await browser.newContext({baseURL});
    try {await login(await context.newPage()); auth = await context.storageState();}
    finally {await context.close();}
  });
  test.beforeEach(async ({page, context}) => {
    // Each test has a clean browser context; reuse only the synthetic login cookie.
    await context.addCookies(auth.cookies); await page.goto('/organizations'); await openNewJob(page);
  });

  for (const filename of ['synthetic.xlsx', 'Øving – flere.punkt.XLSX']) {
    test(`file first suggests editable name and infers XLSX: ${filename}`, async ({page}) => {
      await fileField(page).setInputFiles(xlsx(filename));
      await expect(nameField(page)).toHaveValue(filename.replace(/\.xlsx$/i, ''));
      await expect(page.getByRole('combobox', {name: 'Filformat', exact: true})).toHaveValue('XLSX');
      const name = uniqueName(); await nameField(page).fill(name);
      await chooseOffice(page); await chooseReviewer(page); await submit(page).click();
      await expect(page.getByRole('heading', {name: 'Kontroller mapping', exact: true})).toBeVisible();
      const job = await storedJob(page, name);
      expect(job.source_format).toBe('XLSX'); expect(job.payload.settings.phone_country).toBe('');
      const source = await (await page.request.get(api + `jobs/${job.id}/source/`)).json();
      expect(source.sheets.Synthetic.rows_count).toBe(1);
      await page.reload(); await expect(page.getByRole('heading', {name: 'Kontroller mapping', exact: true})).toBeVisible();
    });
  }

  test('manual job name survives CSV/XLSX replacement and explicit clearing stays empty', async ({page}) => {
    const name = uniqueName(); await nameField(page).fill(name);
    await fileField(page).setInputFiles(csv('første.fil.csv'));
    await expect(nameField(page)).toHaveValue(name);
    await expect(page.getByRole('combobox', {name: 'Filformat', exact: true})).toHaveValue('CSV');
    await fileField(page).setInputFiles(xlsx('andre.xlsx'));
    await expect(nameField(page)).toHaveValue(name);
    await expect(page.getByRole('combobox', {name: 'Filformat', exact: true})).toHaveValue('XLSX');
    await nameField(page).fill(''); await fileField(page).setInputFiles(csv('tredje.csv'));
    await expect(nameField(page)).toHaveValue('');
    await chooseOffice(page); await chooseReviewer(page); await submit(page).click();
    await expect(page.getByText('Gi importjobben et navn', {exact: true}).first()).toBeVisible();
    await expect(nameField(page)).toBeFocused();
    expect(await fileField(page).evaluate((node: HTMLInputElement) => node.files?.[0]?.name)).toBe('tredje.csv');
  });

  test('deliberately clearing the suggested name prevents silent refilling', async ({page}) => {
    let posts = 0;
    page.on('request', request => {if (request.method() === 'POST' && request.url().endsWith(api + 'jobs/')) posts++;});
    await fileField(page).setInputFiles(xlsx('suggested.xlsx'));
    await expect(nameField(page)).toHaveValue('suggested');
    await nameField(page).fill(''); await fileField(page).setInputFiles(csv('replacement.csv'));
    await expect(nameField(page)).toHaveValue('');
    await chooseOffice(page); await chooseReviewer(page); await submit(page).click();
    await expect(page.getByRole('alert').first()).toContainText('Gi importjobben et navn');
    await expect(nameField(page)).toBeFocused(); expect(posts).toBe(0);
  });

  for (const missing of ['office', 'reviewer', 'file'] as const) {
    test(`missing ${missing} has a useful error, focus, and no upload`, async ({page}) => {
      let posts = 0; page.on('request', request => {if (request.method() === 'POST' && request.url().endsWith(api + 'jobs/')) posts++;});
      const name = uniqueName(); await nameField(page).fill(name);
      if (missing !== 'office') await chooseOffice(page);
      if (missing !== 'reviewer') await chooseReviewer(page);
      if (missing !== 'file') await fileField(page).setInputFiles(csv());
      await submit(page).click();
      const message = {office: 'Velg musikkontor', reviewer: 'Velg ansvarlig reviewer', file: 'Velg en importfil'}[missing];
      await expect(page.getByRole('alert').first()).toContainText(message);
      await expect({office: office(page), reviewer: reviewer(page), file: fileField(page)}[missing]).toBeFocused();
      await expect(nameField(page)).toHaveValue(name); expect(posts).toBe(0);
      if (missing !== 'file') expect(await fileField(page).evaluate((node: HTMLInputElement) => node.files?.[0]?.name)).toBe('synthetic.csv');
    });
  }

  test('invalid XLSX is rejected by the server and preserves all choices for correction', async ({page}) => {
    const name = await ready(page);
    await fileField(page).setInputFiles({name: 'broken.xlsx', mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', buffer: Buffer.from('not a ZIP or XLSX')});
    const response = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith(api + 'jobs/'));
    await submit(page).click(); expect((await response).status()).toBe(400);
    await expect(page.getByRole('alert').first()).toBeVisible();
    await expect(saved(page)).not.toHaveText('Lagret');
    await expect(nameField(page)).toHaveValue(name); await expect(office(page)).toHaveValue('1'); await expect(reviewer(page)).toHaveValue('1');
    expect(await fileField(page).evaluate((node: HTMLInputElement) => node.files?.[0]?.name)).toBe('broken.xlsx');
    await fileField(page).setInputFiles(xlsx()); await submit(page).click();
    await expect(page.getByRole('heading', {name: 'Kontroller mapping', exact: true})).toBeVisible();
    expect((await storedJob(page, name)).source_format).toBe('XLSX');
  });

  test('repeated click waits for acknowledgement and creates exactly one actual job', async ({page}) => {
    const name = await ready(page); let posts = 0, acknowledge!: () => void;
    const gate = new Promise<void>(resolve => {acknowledge = resolve;});
    await page.route('**/import-v2/jobs/', async route => {
      if (route.request().method() !== 'POST') return route.continue();
      posts++; const response = await route.fetch(); expect(response.status()).toBe(201);
      await gate; await route.fulfill({response});
    });
    try {
      // Native double activation while enabled; the second event must hit the in-flight guard.
      await submit(page).evaluate(node => {(node as HTMLButtonElement).click(); (node as HTMLButtonElement).click();});
      await expect.poll(() => posts).toBe(1); await expect(submit(page)).toBeDisabled();
      await expect(saved(page)).not.toHaveText('Lagret');
    } finally {acknowledge();}
    await expect(page.getByRole('heading', {name: 'Kontroller mapping', exact: true})).toBeVisible();
    expect(posts).toBe(1); await storedJob(page, name);
  });

  test('lost committed reply and unavailable read-back recover the same job', async ({page}) => {
    const name = await ready(page); let posts = 0;
    await page.route('**/import-v2/jobs/', async route => {
      if (route.request().method() !== 'POST') return route.continue();
      posts++; const response = await route.fetch(); expect(response.status()).toBe(201); await route.abort('failed');
    });
    await page.route('**/import-v2/create-read-back/', route => route.abort('failed'));
    await submit(page).click();
    await expect(page.getByRole('button', {name: 'Kontroller lagret status', exact: true})).toBeVisible();
    await expect(saved(page)).not.toHaveText('Lagret'); await expect(submit(page)).toBeDisabled();
    await page.unroute('**/import-v2/create-read-back/');
    await page.getByRole('button', {name: 'Kontroller lagret status', exact: true}).click();
    await expect(page.getByRole('heading', {name: 'Kontroller mapping', exact: true})).toBeVisible();
    expect(posts).toBe(1); await storedJob(page, name);
  });

  for (const editBeforeRetry of [false, true]) test(`retry after a lost uncommitted request ${editBeforeRetry ? 'uses a new operation for edited input' : 'preserves operation identity'}`, async ({page}) => {
    const name = await ready(page), operations: (string | undefined)[] = [];
    await page.route('**/import-v2/jobs/', async route => {
      if (route.request().method() !== 'POST') return route.continue();
      operations.push(operation(route.request()));
      if (operations.length === 1) return route.abort('failed');
      return route.continue();
    });
    await submit(page).click();
    await expect(page.getByRole('alert').first()).toContainText('ikke registrert');
    await expect(nameField(page)).toHaveValue(name); await expect(submit(page)).toBeEnabled();
    if (editBeforeRetry) await nameField(page).fill(name + ' edited');
    await submit(page).click();
    await expect(page.getByRole('heading', {name: 'Kontroller mapping', exact: true})).toBeVisible();
    expect(operations).toHaveLength(2);
    if (editBeforeRetry) expect(operations[1]).not.toBe(operations[0]);
    else expect(operations[1]).toBe(operations[0]);
    await storedJob(page, name + (editBeforeRetry ? ' edited' : ''));
  });

  test('drop validates exactly one file and preserves typed person channels on reload', async ({page}) => {
    const name = await ready(page);
    const file = "Navn;E-post;Telefon;Mobil;Hvor vil du delta?\nTestperson;test@example.org;+12025550143;22334455;Bodø";
    const drop = async (names: string[]) => {
      const dataTransfer = await page.evaluateHandle(({names, file}) => {
        const data = new DataTransfer();
        for (const filename of names) data.items.add(new File([file], filename));
        return data;
      }, {names, file});
      await page.locator('.import-file-area').dispatchEvent('drop', {dataTransfer});
      await dataTransfer.dispose();
    };
    await drop(['old.csv','new.csv']);
    await expect(page.getByRole('alert').first()).toContainText('Velg én fil om gangen');
    await drop(['invalid.txt']);
    await expect(page.getByRole('alert').first()).toContainText('CSV- eller XLSX-fil');
    await drop(['people.csv']);
    await expect(page.locator('.import-file-name')).toHaveText('people.csv');
    await expect(nameField(page)).toHaveValue(name);
    await submit(page).click();
    const profile = page.getByLabel(/Hva inneholder fanen/);
    await expect(profile).toHaveValue('');
    const next = page.getByRole('button',{name:'Bekreft mapping og fortsett'});
    await expect(next).toBeDisabled();
    await profile.selectOption('person');
    await expect(page.locator('.import-mapping-columns')).toContainText('1 person · 0 aktører');
    await next.click();
    await expect(page.locator('.import-rule-group')).toHaveCount(4);
    const job = await storedJob(page, name);
    expect(job.payload.mapping.CSV.ignored).toEqual(['Hvor vil du delta?']);
    expect(job.payload.candidates).toHaveLength(1);
    expect(job.payload.candidates[0].contacts.map((c: {contact_type:string}) => c.contact_type)).toEqual(['EMAIL','PHONE','PHONE']);
    await page.reload();
    await expect(profile).toHaveValue('person');
    await next.click();
    await expect(page.locator('.import-rule-group')).toHaveCount(4);
    expect((await storedJob(page, name)).revision).toBe(job.revision);
  });

  test('titleless rows stay separate until the editor confirms a linked revision', async ({page}) => {
    const name = await ready(page);
    const rows = Array.from({length:5}, (_, i) => `Scene ${i};Person ${i}`);
    await fileField(page).setInputFiles({name:'titleless.csv',mimeType:'text/csv',
      buffer:Buffer.from(['Aktør;Kontaktperson', ...rows].join('\n'))});
    await submit(page).click();
    const meaning = page.getByLabel(/Hva betyr hver rad/);
    const panel = page.locator('.import-mapping-columns');
    const next = page.getByRole('button', {name:'Bekreft mapping og fortsett'});
    await expect(meaning).toHaveValue('');
    await expect(next).toBeDisabled();
    await expect(panel).toContainText('Person 0 blir kontaktperson hos Scene 0.');
    await meaning.selectOption('independent');
    await expect(panel).toContainText('10 hovedkort');
    await expect(panel.getByRole('alert')).toContainText('Ingen koblinger');
    await next.click();
    await expect(page.locator('.import-rule-group')).toHaveCount(4);
    const before = await storedJob(page, name);
    await page.reload();
    await expect(meaning).toHaveValue('independent');
    await meaning.selectOption('linked');
    await expect(panel).toContainText('5 koblinger');
    await expect(panel).toContainText('5 hovedkort');
    await expect(panel).toContainText('Lagret nå');
    await page.getByRole('button', {name:'Bekreft ny revisjon og fortsett'}).click();
    await expect(page.locator('.import-rule-group')).toHaveCount(4);
    const after = await storedJob(page, name);
    expect(after.source_id).toBe(before.source_id);
    expect(after.revision).toBe(before.revision + 1);
    expect(after.summary.main_cards).toBe(5);
    await page.reload();
    await expect(meaning).toHaveValue('linked');
    await expect(panel).toContainText('5 hovedkort');
  });

  test('one actor can have two distinct contacts with the same name', async ({page}) => {
    const name = await ready(page);
    await fileField(page).setInputFiles({name:'names.csv',mimeType:'text/csv',
      buffer:Buffer.from('Aktør;Kontaktperson;Tittel\nScene;Ola;Leder\nScene;Ola;\n')});
    await submit(page).click();
    await page.getByLabel(/Hva betyr hver rad/).selectOption('linked');
    const next = page.getByRole('button', {name:'Bekreft mapping og fortsett'});
    const actor = page.getByLabel(/Scene · CSV · rad 2, 3/);
    const person = page.getByLabel(/Ola · CSV · rad 2, 3/);
    await actor.selectOption('same');
    await expect(next).toBeDisabled();
    await person.selectOption('different');
    await expect(page.locator('.import-mapping-columns')).toContainText('2 personer · 1 aktør · 2 koblinger');
    await next.click();
    await expect(page.locator('.import-rule-group')).toHaveCount(4);
    const job = await storedJob(page, name);
    expect(job.summary.main_cards).toBe(1);
    await page.reload();
    await expect(actor).toHaveValue('same');
    await expect(person).toHaveValue('different');
  });

  test('mixed phones and ambiguous places require explicit owners and reopen on the same rows', async ({page}) => {
    const name = await ready(page);
    await fileField(page).setInputFiles({name:'mixed.csv',mimeType:'text/csv',
      buffer:Buffer.from('Aktørnavn;Personnavn;Mobil / kontor;Distrikt\nScene A;Person A;12345678;Bodø\nScene B;Person B;22345678;Vik\n')});
    await submit(page).click();
    const next = page.getByRole('button',{name:'Bekreft mapping og fortsett'});
    await expect(next).toBeDisabled();
    const mobile = page.locator('.import-mapping-row summary').filter({hasText:'Mobil / kontor'});
    await page.getByLabel(/Hva betyr hver rad/).selectOption('linked');
    await mobile.click();
    await page.getByLabel('Tolk Mobil / kontor').selectOption('each');
    await page.getByLabel('Rad 2 · 12345678').selectOption('actor');
    await page.locator('.import-mapping-row summary').filter({hasText:'Distrikt'}).click();
    await page.getByLabel('Tolk Distrikt').selectOption('STEDER.original_place_value');
    await page.getByLabel('Hvem gjelder stedet?').selectOption('actor');
    await expect(next).toBeDisabled();
    await page.getByLabel('Rad 3 · 22345678').selectOption('person');
    await next.click();
    await expect(page.locator('.import-rule-group')).toHaveCount(4);
    await expect(page.locator('.import-rule-group[open]')).toHaveCount(0);
    const job = await storedJob(page, name);
    expect(job.payload.mapping.CSV.phone.owners).toEqual({2:'actor',3:'person'});
    expect(job.payload.mapping.CSV.place_owner).toBe('actor');
    expect(job.payload.mapping.CSV.link_rows).toBe(true);
    expect(job.summary.main_cards).toBe(2);
    await page.reload();
    await mobile.click();
    await expect(page.getByLabel(/Hva betyr hver rad/)).toHaveValue('linked');
    await expect(page.getByLabel('Rad 3 · 22345678')).toHaveValue('person');
    await next.click();
    await expect(page.locator('.import-rule-group')).toHaveCount(4);
    expect((await storedJob(page, name)).revision).toBe(job.revision);
  });

  test('exact authorized owner XLSX reaches mapping with the proposed name', async ({page}) => {
    test.skip(!ownerFile, 'Set IMPORT_V2_OWNER_XLSX explicitly for the authorized local owner-file check.');
    await fileField(page).setInputFiles(ownerFile!);
    await expect(nameField(page)).toHaveValue('Import-2.0-test');
    await expect(page.getByRole('combobox', {name: 'Filformat', exact: true})).toHaveValue('XLSX');
    await chooseOffice(page); await chooseReviewer(page);
    const response = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith(api + 'jobs/'));
    await submit(page).click(); const created = await response; expect(created.status()).toBe(201);
    const job = await created.json(); expect(job.payload.settings.name).toBe('Import-2.0-test'); expect(job.source_format).toBe('XLSX');
    await expect(page.getByRole('heading', {name: 'Kontroller mapping', exact: true})).toBeVisible();
    await page.reload(); await expect(page.getByRole('heading', {name: 'Kontroller mapping', exact: true})).toBeVisible();
    const persisted = await page.request.get(api + `jobs/${job.id}/`); expect(persisted.ok()).toBeTruthy();
    expect((await persisted.json()).source_id).toBe(job.source_id);
  });
});
