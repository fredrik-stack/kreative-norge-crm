import { expect, test } from "@playwright/test";
import { loginAsEditor, setupMockEditorApi } from "./mockEditorApi";

for (const width of [1366, 390]) test(`one person, separate public titles, scoped edit and search at ${width}`, async ({ page }) => {
  await page.setViewportSize({width, height: 844});
  const state = await setupMockEditorApi(page);
  const person = state.persons[0], first = state.organizations[0];
  const second = {...first, id:11, name:"Eksempelstudio"};
  state.organizations.push(second);
  const titles = ["Daglig leder", "Bookingansvarlig"];
  [first, second].forEach((actor, index) => state.organizationPeople.push({
    id:70 + index, tenant:1, organization:actor.id, person:person.id, status:"ACTIVE",
    title:titles[index], role:null, publish_person:true, created_at:"",
  }));
  await page.goto("/people"); await loginAsEditor(page);
  const search = page.getByRole("searchbox", {name:"Søk personer"});
  const row = page.locator(".person-results tr").filter({hasText:person.full_name});
  await search.fill(person.title!);
  await expect(row).toHaveCount(0);
  await search.fill("bookingansvarlig");
  await expect(row).toHaveCount(1);
  await expect(row.locator(".table-linked-items .result-secondary")).toHaveText(titles);
  const dialog = page.getByRole("dialog");
  for (const [i, actor] of [first,second].entries()) {
    await row.getByRole("button", {name: actor.name, exact:true}).click();
    await expect(dialog.locator(".editor-contact-card")).toContainText(titles[i]);
    await expect(dialog).not.toContainText(titles[1-i]);
    await page.keyboard.press("Escape");
  }
  await row.getByRole("button", {name:person.full_name}).click();
  await expect(dialog).toContainText(titles[0]);
  await expect(dialog).toContainText(titles[1]);
  await dialog.getByRole("button", {name:"Rediger"}).click();
  const form = page.getByRole("group", {name:first.name});
  await form.getByLabel("Tittel", {exact:true}).fill("Ny leder");
  const approval = form.getByRole("checkbox");
  await approval.check();
  await form.getByLabel("Rolle", {exact:true}).fill("Ledelse");
  await expect(approval).not.toBeChecked();
  await approval.check();
  const request = page.waitForRequest(req => req.method() === "PATCH" && req.url().includes("/persons/"));
  await page.getByRole("button", {name:"Lagre person"}).first().click();
  const payload = (await request).postDataJSON();
  expect(payload).not.toHaveProperty("title");
  expect(payload.relation_changes).toEqual([{id:70, organization:first.id, title:"Ny leder", previous_title:titles[0],
    previous_role:null, role:"Ledelse", confirmed_public:true}]);
  await expect(page.getByRole("status").filter({hasText:"Personskjema lagret"}).first()).toBeVisible();
  expect(state.organizationPeople.map(link => link.title)).toEqual(["Ny leder",titles[1]]);
  expect(state.persons).toHaveLength(1);
  expect(state.persons[0].title).toBe(person.title);
  await page.goto("/people");
  await search.fill("Ledelse");
  await expect(row.locator(".table-linked-items .result-secondary")).toHaveText(["Ny leder · Ledelse",titles[1]]);
});
