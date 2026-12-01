import { test, expect } from "@playwright/test";

test.describe("Table of contents with numeric headings", () => {
  let errors;

  test.beforeEach(async ({ page }) => {
    errors = [];
    page.on("pageerror", (err) => errors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });
    await page.goto("/js/tests/fixtures/toc/numeric-headings.html");
    await page.waitForFunction(
      () => document.documentElement.dataset.nbprintPaged === "done",
    );
  });

  test("renders without errors", async ({ page }) => {
    expect(errors).toEqual([]);
    expect(await page.locator(".pagedjs_page").count()).toBeGreaterThan(1);
  });

  test("lists every heading", async ({ page }) => {
    const entries = await page
      .locator("#list-toc-generated .toc-element > a:first-child")
      .allTextContents();
    expect(entries).toEqual(["2024", "1", "3.5", "Outlook"]);
  });

  test("shows the page number of each heading", async ({ page }) => {
    // paged.js resolves target-counter() by tagging each link with a
    // data-target-counter-* attribute and adding a rule that resets the
    // counter to the target's page number.
    const pairs = await page.evaluate(() => {
      const rules = [...document.styleSheets].flatMap((sheet) => {
        try {
          return [...sheet.cssRules].map((rule) => rule.cssText);
        } catch {
          return [];
        }
      });
      return [
        ...document.querySelectorAll(
          "#list-toc-generated .toc-element > a:first-child",
        ),
      ].map((a) => {
        const attr = [...a.attributes].find((at) =>
          at.name.startsWith("data-target-counter-"),
        );
        const rule = attr && rules.find((r) => r.includes(`="${attr.value}"]`));
        const heading = document.querySelector(
          `[data-id="${a.getAttribute("href").slice(1)}"]`,
        );
        return {
          shown: rule?.match(/counter-reset: \S+ (\d+)/)?.[1],
          actual: heading?.closest(".pagedjs_page")?.dataset.pageNumber,
        };
      });
    });
    expect(pairs).toHaveLength(4);
    for (const { shown, actual } of pairs) {
      expect(actual).toBeDefined();
      expect(shown).toBe(actual);
    }
  });
});
