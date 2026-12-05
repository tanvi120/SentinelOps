import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { setApiKey } from "../api/client";
import { installFakeBackend } from "./fakeBackend";
import routerPkg from "../../node_modules/react-router/package.json?raw";
import routerDomPkg from "../../node_modules/react-router-dom/package.json?raw";

function Where() {
  const loc = useLocation();
  return <div data-testid="where">{loc.pathname}</div>;
}

function renderApp(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <App />
        <Where />
      </AuthProvider>
    </MemoryRouter>,
  );
}

async function login(key: string) {
  const user = userEvent.setup();
  await user.type(await screen.findByPlaceholderText("Enter your X-API-Key"), key);
  await user.click(screen.getByRole("button", { name: /sign in|log in|continue|connect/i }));
  return user;
}

const where = () => screen.getByTestId("where").textContent;

let backend: ReturnType<typeof installFakeBackend>;
beforeEach(() => {
  backend = installFakeBackend();
});

describe("patched router dependency", () => {
  it("runs react-router / react-router-dom >= 7.18.3 (fixes GHSA-x8j4-g9rr-8j87 and related advisories)", () => {
    for (const [name, raw] of [["react-router", routerPkg], ["react-router-dom", routerDomPkg]]) {
      const { version } = JSON.parse(raw);
      const [major, minor, patch] = version.split(".").map(Number);
      const patched = major > 7 || (major === 7 && (minor > 18 || (minor === 18 && patch >= 3)));
      expect(patched, `${name}@${version}`).toBe(true);
    }
  });
});

describe("authentication gate", () => {
  it("shows the login form and makes no API call when unauthenticated", async () => {
    renderApp("/incidents");
    expect(await screen.findByPlaceholderText("Enter your X-API-Key")).toBeInTheDocument();
    expect(screen.queryByText("Checkout API down")).not.toBeInTheDocument();
    expect(backend.calls).toHaveLength(0);
  });

  it("rejects an invalid key and stays on the login form", async () => {
    renderApp("/");
    await login("wrong-key");
    expect(await screen.findByText(/invalid api key/i)).toBeInTheDocument();
    expect(screen.getByPlaceholderText("Enter your X-API-Key")).toBeInTheDocument();
    expect(sessionStorage.getItem("sentinelops.apiKey")).toBeNull();
  });

  it.each([
    ["admin-key", "ADMIN"],
    ["operator-key", "OPERATOR"],
    ["viewer-key", "VIEWER"],
  ])("logs in with %s and detects role %s", async (key, role) => {
    renderApp("/");
    await login(key);
    expect(await screen.findByRole("heading", { name: "Overview" })).toBeInTheDocument();
    expect(await screen.findByText(role)).toBeInTheDocument();
  });

  it("keeps a deep link through login (protected route preserved)", async () => {
    renderApp("/incidents/INC-1");
    expect(where()).toBe("/incidents/INC-1");
    await login("viewer-key");
    expect(await screen.findByText("Checkout API down")).toBeInTheDocument();
    expect(where()).toBe("/incidents/INC-1");
  });

  it("logout returns to login, clears the stored key and re-protects routes", async () => {
    renderApp("/");
    const user = await login("operator-key");
    await screen.findByRole("heading", { name: "Overview" });
    expect(sessionStorage.getItem("sentinelops.apiKey")).toBe("operator-key");

    await user.click(screen.getByRole("button", { name: /sign out|log out|logout/i }));

    expect(await screen.findByPlaceholderText("Enter your X-API-Key")).toBeInTheDocument();
    expect(sessionStorage.getItem("sentinelops.apiKey")).toBeNull();
    expect(screen.queryByRole("heading", { name: "Overview" })).not.toBeInTheDocument();
  });

  it("restores a session from sessionStorage by re-validating the key", async () => {
    setApiKey("admin-key");
    renderApp("/applications");
    expect(await screen.findByRole("heading", { name: "Monitored applications" })).toBeInTheDocument();
    expect(backend.calls.some((c) => c.url === "/api/dashboard/overview" && c.key === "admin-key")).toBe(true);
  });

  it("ends the session when the backend later rejects the key (401)", async () => {
    renderApp("/");
    await login("viewer-key");
    await screen.findByRole("heading", { name: "Overview" });

    backend.state.rejectAll = true;
    const user = userEvent.setup();
    await user.click(screen.getByRole("link", { name: /incidents/i }));

    expect(await screen.findByText(/session ended/i)).toBeInTheDocument();
    expect(screen.getByPlaceholderText("Enter your X-API-Key")).toBeInTheDocument();
  });
});

describe("navigation and redirects", () => {
  it("navigates sidebar -> incidents list -> incident detail -> back", async () => {
    renderApp("/");
    const user = await login("viewer-key");
    await screen.findByRole("heading", { name: "Overview" });

    await user.click(screen.getByRole("link", { name: /incidents/i }));
    expect(await screen.findByRole("heading", { name: "Incidents" })).toBeInTheDocument();
    expect(where()).toBe("/incidents");

    await user.click(await screen.findByRole("link", { name: "Checkout API down" }));
    expect(await screen.findByRole("tab", { name: /recovery/i })).toBeInTheDocument();
    expect(where()).toBe("/incidents/INC-1");

    await user.click(screen.getAllByRole("link", { name: /incidents/i }).find((a) => a.getAttribute("href") === "/incidents")!);
    expect(await screen.findByRole("heading", { name: "Incidents" })).toBeInTheDocument();
  });

  it("highlights only the exact Overview link on /", async () => {
    renderApp("/");
    await login("viewer-key");
    await screen.findByRole("heading", { name: "Overview" });
    const overview = screen.getByRole("link", { name: /overview/i });
    expect(overview).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: /incidents/i })).not.toHaveAttribute("aria-current");
  });

  it("matches routes with a trailing slash", async () => {
    setApiKey("viewer-key");
    renderApp("/incidents/");
    expect(await screen.findByRole("heading", { name: "Incidents" })).toBeInTheDocument();
  });

  it.each(["/does-not-exist", "/incidents/INC-1/extra/segments", "/%09evil", "/\\evil.example", "//evil.example"])(
    "redirects unknown path %s to the overview without leaving the app",
    async (path) => {
      setApiKey("viewer-key");
      renderApp(path);
      expect(await screen.findByRole("heading", { name: "Overview" })).toBeInTheDocument();
      expect(where()).toBe("/");
    },
  );

  it("shows a clear error and a way back for an unknown incident id", async () => {
    setApiKey("viewer-key");
    renderApp("/incidents/NOPE");
    expect(await screen.findByText(/incident not found/i)).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /incidents/i }).some((a) => a.getAttribute("href") === "/incidents")).toBe(true);
  });

  it("does not crash on a very long pathological path (ReDoS regression guard)", async () => {
    setApiKey("viewer-key");
    const started = Date.now();
    renderApp("/incidents" + "/".repeat(20000) + "x");
    expect(await screen.findByRole("heading", { name: "Overview" })).toBeInTheDocument();
    expect(Date.now() - started).toBeLessThan(5000);
  });
});

describe("role-based access", () => {
  async function appsPage(key: string) {
    setApiKey(key);
    renderApp("/applications");
    await screen.findByRole("heading", { name: "Monitored applications" });
    await screen.findByText("checkout");
  }

  it("VIEWER: applications are read-only", async () => {
    await appsPage("viewer-key");
    expect(screen.getByRole("button", { name: /add application/i })).toBeDisabled();
    expect(screen.getByText(/VIEWER role/i)).toBeInTheDocument();
    expect(screen.getByTitle("Edit")).toBeDisabled();
    expect(screen.getByTitle("Requires ADMIN role")).toBeDisabled();
  });

  it("OPERATOR: can add/edit but not delete", async () => {
    await appsPage("operator-key");
    expect(screen.getByRole("button", { name: /add application/i })).toBeEnabled();
    expect(screen.getByTitle("Edit")).toBeEnabled();
    expect(screen.getByTitle("Requires ADMIN role")).toBeDisabled();
  });

  it("ADMIN: can delete", async () => {
    await appsPage("admin-key");
    expect(screen.getByTitle("Delete")).toBeEnabled();
  });

  it.each([
    ["viewer-key", false],
    ["operator-key", true],
    ["admin-key", true],
  ])("recovery tab (%s): verify button enabled=%s, and an empty history is not an error", async (key, enabled) => {
    setApiKey(key);
    renderApp("/incidents/INC-1");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("tab", { name: /recovery/i }));

    expect(await screen.findByText("No recovery records")).toBeInTheDocument();
    const button = screen.getByRole("button", { name: /verify recovery/i });
    if (enabled) expect(button).toBeEnabled();
    else expect(button).toBeDisabled();
    expect(screen.queryByText(/request failed|not found/i)).not.toBeInTheDocument();
    await waitFor(() =>
      expect(backend.calls.some((c) => c.url === "/api/recovery/INC-1" && c.method === "get")).toBe(true),
    );
  });

  it("never offers RESOLVED as a manual status (resolution only via recovery verification)", async () => {
    setApiKey("operator-key");
    renderApp("/incidents/INC-1");
    const select = await screen.findByLabelText("New status");
    const options = within(select).getAllByRole("option").map((o) => o.textContent);
    expect(options).not.toContain("RESOLVED");
  });
});