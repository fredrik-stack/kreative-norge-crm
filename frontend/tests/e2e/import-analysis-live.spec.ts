import { spawn } from "node:child_process";
import { once } from "node:events";
import { test, expect } from "@playwright/test";

const enabled = process.env.IMPORT_ANALYSIS_LIVE_E2E === "synthetic-only";

test("durable basis check continues with Editor closed", async ({browser}) => {
  test.skip(!enabled, "Requires explicit isolated synthetic PostgreSQL and API");
  test.setTimeout(90_000);
  const python = process.env.IMPORT_ANALYSIS_TEST_PYTHON;
  const identity = process.env.IMPORT_ANALYSIS_TEST_DATABASE_IDENTITY;
  if (!python || !identity || process.env.DB_NAME !== "kn_7b_live_final") {
    throw new Error("Expected isolated analysis fixture");
  }
  const context = await browser.newContext({baseURL: "http://127.0.0.1:4173", viewport: {width: 1366, height: 768}});
  const page = await context.newPage();
  await page.goto("/organizations");
  await page.getByRole("textbox", {name: "Brukernavn"}).fill("place-synthetic");
  await page.getByLabel("Passord", {exact: true}).fill("synthetic-import-only");
  await page.getByRole("button", {name: "Logg inn", exact: true}).click();
  await page.getByRole("link", {name:/^Import( 2\.0)?$/}).click();
  await page.getByRole("textbox", {name: /^Jobbnavn/}).fill("Synthetic analysis recovery");
  await page.locator(".import-v2").getByRole("combobox", {name: /^Musikkontor/}).selectOption("1");
  await page.getByRole("combobox", {name: /^Ansvarlig reviewer/}).selectOption("1");
  await page.getByRole("radio", {name: "Egen CSV eller XLSX", exact: true}).check();
  const csv = "name\n" + Array.from({length: 100}, (_, index) => `Synthetic actor ${index}`).join("\n");
  await page.getByLabel(/^Importfil/).setInputFiles({
    name: "synthetic.csv", mimeType: "text/csv", buffer: Buffer.from(csv),
  });
  await page.getByRole("button", {name: "Lagre og gå til mapping"}).click();
  await page.getByLabel(/Hva inneholder fanen/).selectOption("actor");
  await page.getByRole("button", {name: "Bekreft mapping og fortsett"}).click();
  const location = page.url();
  const id = new URL(location).searchParams.get("job");
  const endpoint = `/api/tenants/1/import-v2/jobs/${id}/analysis/`;
  let committedStarts = 0;
  await page.route("**/analysis/", async route => {
    if (route.request().method() !== "POST") return route.continue();
    const response = await route.fetch();
    expect(response.status()).toBe(202);
    committedStarts++;
    await route.abort("failed");
  });
  await page.getByRole("button", {name: "Start grunnlagskontroll"}).click();
  await expect(page.getByText(/^Venter på arbeid/)).toBeVisible();
  expect(committedStarts).toBe(1);
  const storageState = await context.storageState();
  await context.close();

  const worker = spawn(python, ["manage.py", "run_import_analysis_worker", "--synthetic",
    "--database-identity", identity], {cwd: "..", stdio: "ignore"});
  try {
    const reopened = await browser.newContext({
      baseURL: "http://127.0.0.1:4173", storageState, viewport: {width: 390, height: 844},
    });
    // The new context polls server status without ever navigating to Editor while work runs.
    await expect.poll(async () => {
      const response = await reopened.request.get(endpoint);
      return (await response.json()).analysis?.completed;
    }, {timeout: 45_000}).toBe(100);

    const mobile = await reopened.newPage();
    await mobile.goto(location);
    await expect(mobile.getByText(/Åpne denne siden på en datamaskin/)).toBeVisible();
    await mobile.setViewportSize({width:1024,height:768});
    await expect(mobile.getByText(/^Grunnlagskontroll ferdig/)).toBeVisible();
    await expect(mobile.getByText(/100 av 100 kontrollert/)).toBeVisible();
    await expect(mobile.getByText(/Matching, berikelse og bildeforslag kommer/)).toBeVisible();
    expect(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await mobile.getByRole("button", {name: "Jobbregler", exact: true}).click();
    await mobile.getByRole("radio", {name: "Én datatype", exact: true}).click();
    await expect(mobile.getByRole("radio", {name: "Én datatype", exact: true})).toBeChecked();
    await expect(mobile.getByText(/^Grunnlaget er endret. Denne kjøringen er utdatert./)).toBeVisible();
    await reopened.close();
  } finally {
    if (worker.exitCode === null) {
      worker.kill("SIGTERM");
      await once(worker, "exit");
    }
  }
});
