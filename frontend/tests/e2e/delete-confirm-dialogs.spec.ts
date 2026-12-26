import { expect, test } from "@playwright/test";
import { loginAsEditor, setupMockEditorApi } from "./mockEditorApi";

async function latestConfirmMessage(page: import("@playwright/test").Page): Promise<string> {
  const messages = await page.evaluate(
    () => (window as Window & { __confirmMessages?: string[] }).__confirmMessages ?? [],
  );
  return messages.at(-1) ?? "";
}

async function confirmMessageCount(page: import("@playwright/test").Page): Promise<number> {
  return await page.evaluate(
    () => ((window as Window & { __confirmMessages?: string[] }).__confirmMessages ?? []).length,
  );
}

async function clickUntilConfirmIncrements(
  page: import("@playwright/test").Page,
  click: () => Promise<void>,
  previousCount: number,
): Promise<number> {
  for (let attempt = 0; attempt < 6; attempt += 1) {
    await click();
    try {
      await page.waitForFunction(
        (prev) => ((window as Window & { __confirmMessages?: string[] }).__confirmMessages ?? []).length > prev,
        previousCount,
        { timeout: 2000 },
      );
      return await confirmMessageCount(page);
    } catch {
      await page.waitForTimeout(150);
    }
  }

  throw new Error("Confirm dialog was not triggered after retries");
}

test("shows confirm dialogs for deleting link and person", async ({ page }) => {
  await page.addInitScript(() => {
    (window as Window & { __confirmMessages?: string[] }).__confirmMessages = [];
    window.confirm = (message?: string) => {
      (window as Window & { __confirmMessages?: string[] }).__confirmMessages?.push(String(message ?? ""));
      return false;
    };
  });

  const state = await setupMockEditorApi(page, {
    organizationPeople: [
      {
        id: 30,
        tenant: 1,
        organization: 10,
        person: 20,
        status: "ACTIVE",
        publish_person: true,
        created_at: "2026-01-01T00:00:00Z",
      },
    ],
    personContacts: [
      {
        id: 40,
        tenant: 1,
        person: 20,
        type: "EMAIL",
        value: "ada@example.com",
        is_primary: true,
        is_public: true,
        created_at: "2026-01-01T00:00:00Z",
      },
    ],
    persons: [
      {
        id: 20,
        tenant: 1,
        full_name: "Ada Editor",
        title: "Manager",
        email: "ada@example.com",
        phone: "+4799999999",
        municipality: "Oslo",
        note: null,
        website_url: null,
        instagram_url: null,
        tiktok_url: null,
        linkedin_url: null,
        facebook_url: null,
        youtube_url: null,
        tags: [],
        categories: [],
        subcategories: [],
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
        contacts: [
          {
            id: 40,
            tenant: 1,
            person: 20,
            type: "EMAIL",
            value: "ada@example.com",
            is_primary: true,
            is_public: true,
            created_at: "2026-01-01T00:00:00Z",
          },
        ],
      },
    ],
  });

  state.tenants[0].current_user_role = "gruppeadmin";
  await page.goto("/organizations");
  await loginAsEditor(page);
  await page.locator(".editor-card-grid").getByRole("button", { name: "Kreativ Demo AS" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Rediger" }).click();

  const linkRow = page.locator(".link-row").filter({ hasText: "Ada Editor" }).first();
  let count = await confirmMessageCount(page);
  count = await clickUntilConfirmIncrements(page, async () => {
    await linkRow.getByRole("button", { name: "Fjern" }).dispatchEvent("click");
  }, count);
  expect(await latestConfirmMessage(page)).toContain("Fjerne koblingen");

  await expect(linkRow.getByText("Ada Editor")).toBeVisible();
  await expect(linkRow.getByText("Manager")).toBeVisible();

  await page.goto("/people");
  await page.getByRole("searchbox",{name:"Søk personer"}).fill("Ada");
  await page.getByRole("button", { name: "Ada Editor" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Rediger" }).click();
  await expect(page.getByLabel("Fullt navn")).toHaveValue("Ada Editor");
  count = await clickUntilConfirmIncrements(page, async () => {
    await page.evaluate(() => {
      const button = Array.from(document.querySelectorAll("button")).find(
        (candidate) => candidate.textContent?.trim() === "Slett person",
      );
      button?.click();
    });
  }, count);
  expect(await latestConfirmMessage(page)).toContain("Slette valgt person");

  await expect(page.getByLabel("Fullt navn")).toHaveValue("Ada Editor");
});
