import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "correct-horse-9";

async function register(page: Page) {
  const email = `e2e-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Display name").fill("E2E Tester");
  await page.getByRole("textbox", { name: "Email" }).fill(email);
  await page.getByRole("textbox", { name: "Password", exact: true }).fill(PASSWORD);
  const confirm = page.getByRole("textbox", { name: /confirm password/i });
  if (await confirm.count()) await confirm.fill(PASSWORD);
  await page.getByRole("button", { name: /create account/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  return email;
}

test("protected pages redirect to sign-in", async ({ page }) => {
  await page.goto("/quizzes");
  await expect(page).toHaveURL(/\/login\?next=%2Fquizzes/);
});

test("generate from a topic, review, publish, take and see results", async ({ page }) => {
  await register(page);
  await expect(page.getByRole("heading", { name: "No quizzes yet" })).toBeVisible();

  // Create quiz wizard.
  await page.getByRole("link", { name: "Create your first quiz" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByText("Enter a topic (at least 2 characters).")).toBeVisible();
  await page.getByRole("textbox", { name: "Topic" }).fill("The water cycle");
  await page.getByRole("button", { name: "Continue" }).click();

  await page.getByRole("spinbutton", { name: "Number of questions" }).fill("5");
  await page.getByLabel("Easy %").fill("60");
  await expect(page.getByText("Total: 130%")).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("alert").filter({ hasText: /must add up to 100/ })).toBeVisible();
  await page.getByRole("button", { name: "Balanced" }).click();
  await page.getByRole("button", { name: "Continue" }).click();

  await expect(page.getByRole("heading", { name: "Review and generate" })).toBeVisible();
  await page.getByRole("button", { name: "Generate quiz" }).click();

  // Progress page then automatic redirect to the review screen.
  await expect(page).toHaveURL(/\/quizzes\/[0-9a-f-]{36}$/, { timeout: 30_000 });
  await expect(page.getByText("Review AI-generated questions")).toBeVisible();
  await expect(page.getByRole("article")).toHaveCount(5);

  // Edit the first question's prompt.
  const first = page.getByRole("article").first();
  await first.getByRole("button", { name: "Edit" }).click();
  await first
    .getByRole("textbox", { name: "Question", exact: true })
    .fill("Which process turns water vapour into liquid water?");
  await first.getByRole("button", { name: "Save question" }).click();
  await expect(page.getByText("Which process turns water vapour into liquid water?")).toBeVisible();

  // Publish and take the quiz.
  await page.getByRole("button", { name: "Publish" }).click();
  await expect(page.getByText("Published. You can now take this quiz.")).toBeVisible();
  await page.getByRole("button", { name: "Take quiz" }).click();
  await expect(page).toHaveURL(/\/attempts\/[0-9a-f-]{36}$/);

  // Answer only the first question, then submit with unanswered ones.
  const firstQuestion = page.locator("section").first();
  const choice = firstQuestion.getByRole("radio").first();
  await choice.check();
  await expect(page.getByText("✓ Saved")).toBeVisible();
  await expect(page.getByText("1/5 answered")).toBeVisible();
  await page.getByRole("button", { name: "Submit now" }).click();
  await expect(page.getByText(/You have 4 unanswered questions/)).toBeVisible();
  await page.getByRole("button", { name: "Submit", exact: true }).click();

  await expect(page).toHaveURL(/\/attempts\/[0-9a-f-]{36}\/result$/);
  await expect(page.getByRole("heading", { name: "Answers and explanations" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Unanswered" })).toBeVisible();
  await page.getByRole("button", { name: "Unanswered" }).click();
  await expect(page.getByRole("article")).toHaveCount(4);

  // Dashboard and history reflect the attempt.
  await page.getByRole("link", { name: "Dashboard" }).click();
  await expect(page.getByText("Attempts completed")).toBeVisible();
  await page.getByRole("link", { name: "History" }).first().click();
  await expect(page.getByRole("table")).toContainText("Graded");
});

test("upload a document and generate a grounded quiz", async ({ page }) => {
  await register(page);
  await page.getByRole("link", { name: "Documents" }).click();
  const text =
    "# Volcanoes\n\nA volcano is an opening in the crust where molten rock escapes. Shield " +
    "volcanoes have gentle slopes built by fluid basaltic lava flows.\n\n# Earthquakes\n\n" +
    "Earthquakes occur when stress along faults is suddenly released, sending seismic waves " +
    "through the ground. Magnitude scales are logarithmic.\n";
  await page.locator('input[type="file"]').setInputFiles({
    name: "geology.txt",
    mimeType: "text/plain",
    buffer: Buffer.from(text),
  });
  await expect(page.getByText("geology.txt")).toBeVisible();
  await expect(page.getByText("Ready", { exact: true })).toBeVisible({ timeout: 20_000 });

  // Rejected upload shows an actionable message.
  await page.locator('input[type="file"]').setInputFiles({
    name: "malware.exe",
    mimeType: "application/octet-stream",
    buffer: Buffer.from("MZ"),
  });
  await expect(page.getByText(/Unsupported file type/)).toBeVisible();

  await page.getByRole("link", { name: "Generate quiz" }).click();
  await expect(page.getByText(/sections/)).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("spinbutton", { name: "Number of questions" }).fill("5");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Generate quiz" }).click();

  await expect(page).toHaveURL(/\/quizzes\/[0-9a-f-]{36}$/, { timeout: 30_000 });
  await expect(page.getByText("Source document:")).toBeVisible();
  await expect(page.getByText(/Source \(/).first()).toBeVisible();
});

test("theme can be switched on every screen and persists across reloads", async ({ page }) => {
  const html = page.locator("html");
  await page.emulateMedia({ colorScheme: "light" });

  // Landing page.
  await page.goto("/");
  await expect(html).not.toHaveClass(/\bdark\b/);
  await page.getByRole("radio", { name: "Dark" }).click();
  await expect(html).toHaveClass(/\bdark\b/);

  // Persisted, applied before hydration on the auth screens.
  await page.goto("/login");
  await expect(html).toHaveClass(/\bdark\b/);
  await expect(page.getByRole("radio", { name: "Dark" })).toHaveAttribute("aria-checked", "true");

  // Inside the app shell.
  await register(page);
  await expect(html).toHaveClass(/\bdark\b/);
  await page.getByRole("radio", { name: "Light" }).click();
  await expect(html).not.toHaveClass(/\bdark\b/);
  await page.reload();
  await expect(html).not.toHaveClass(/\bdark\b/);

  // "System" follows the OS setting.
  await page.getByRole("radio", { name: "System" }).click();
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(html).toHaveClass(/\bdark\b/);
});
