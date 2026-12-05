// Sign in, registration and account management ------------------------------

// Shown once on the next sign-in page, e.g. after a session expires
let loginNotice = "";
let loginEmail = "";

function goToLogin(notice = "", email = "") {
  loginNotice = notice;
  loginEmail = email;
  if (location.hash === "#/login") loginView();
  else location.hash = "#/login";
}

// For failed account requests: api() has already discarded a rejected token
function leaveIfSignedOut(err) {
  if (err.status !== 401) return false;
  goToLogin("Your session expired. Sign in again.");
  return true;
}

function loginView() {
  if (PelmeniAuth.isLoggedIn()) {
    location.hash = "#/account";
    return;
  }

  const message = el("p", { className: "error", role: "alert" });
  const button = el("button", { type: "submit" }, "Login");
  const form = el("form", { className: "edit" },
    field("Email", "email", "email", loginEmail, { required: true, autocomplete: "username" }),
    field("Password", "password", "password", "", { required: true, autocomplete: "current-password" }),
    button,
    message,
  );
  view.replaceChildren(
    el("h2", {}, "Welcome back!"),
    ...(loginNotice ? [el("p", { role: "status" }, loginNotice)] : []),
    form,
    el("p", {}, "New here? ", el("a", { href: "#/register" }, "Create an account")),
  );
  loginNotice = "";
  loginEmail = "";

  form.addEventListener("submit", async e => {
    e.preventDefault();
    message.textContent = "";
    button.disabled = true;
    try {
      const session = await api("/auth/login", jsonRequest("POST", Object.fromEntries(new FormData(form))));
      PelmeniAuth.setToken(session.access_token);
      if (view.contains(form)) location.hash = "#/account";
    } catch (err) {
      message.textContent = err.message;
    } finally {
      button.disabled = false;
    }
  });
}

function registerView() {
  if (PelmeniAuth.isLoggedIn()) {
    location.hash = "#/account";
    return;
  }

  const message = el("p", { className: "error", role: "alert" });
  const form = el("form", { className: "edit" },
    field("Name", "name", "text", "", { required: true }),
    field("Email", "email", "email", "", { required: true }),
    field("Password", "password", "password", "", { required: true, minLength: 8, autocomplete: "new-password" }),
    field("Street", "street", "text", "", { required: true }),
    field("City", "city", "text", "", { required: true }),
    field("Province", "province", "text", "", { required: true }),
    field("Postal code", "postal_code", "text", "", { required: true }),
    field("Country", "country", "text", "", { required: true }),
    el("button", { type: "submit" }, "Create account"),
    message,
  );
  view.replaceChildren(el("h2", {}, "Create an account"), form);

  form.addEventListener("submit", async e => {
    e.preventDefault();
    try {
      const saved = await api("/customers", jsonRequest("POST", Object.fromEntries(new FormData(form))));
      if (view.contains(form)) goToLogin("Account created. Sign in to continue.", saved.email);
    } catch (err) {
      message.textContent = err.message;
    }
  });
}

function editableCustomerField(customerId, label, key, value, type = "text") {
  const display = el("span", { className: "account-value" }, value || "—");
  const editButton = el("button", {
    type: "button",
    className: "edit-icon",
    title: `Edit ${label.toLowerCase()}`,
    ariaLabel: `Edit ${label.toLowerCase()}`,
  }, "✎");
  const input = el("input", { name: key, type, value: value ?? "", required: true, ariaLabel: label });
  const message = el("span", { className: "error", role: "alert" });
  const cancelButton = el("button", { type: "button", className: "secondary" }, "Cancel");
  const editor = el("form", { className: "inline-editor", hidden: true },
    input,
    el("button", { type: "submit" }, "Save"),
    cancelButton,
    message,
  );

  function setEditing(editing) {
    display.hidden = editing;
    editButton.hidden = editing;
    editor.hidden = !editing;
  }

  editButton.addEventListener("click", () => {
    setEditing(true);
    input.focus();
  });
  cancelButton.addEventListener("click", () => {
    input.value = value ?? "";
    message.textContent = "";
    setEditing(false);
  });
  editor.addEventListener("submit", async e => {
    e.preventDefault();
    try {
      await api(`/customers/${customerId}`, jsonRequest("PATCH", { [key]: input.value }));
      if (view.contains(editor)) await route();
    } catch (err) {
      if (view.contains(editor) && leaveIfSignedOut(err)) return;
      message.textContent = err.message;
    }
  });

  return el("div", { className: "account-field" },
    el("span", { className: "account-label" }, `${label}:`), display, editButton, editor,
  );
}

function showAccount(customer) {
  const id = customer.customerId;
  const address = customer.deliveryAddress;
  const profile = el("section", { className: "account-details" },
    editableCustomerField(id, "Name", "name", customer.name),
    editableCustomerField(id, "Email", "email", customer.email, "email"),
    el("h4", {}, "Delivery address"),
    editableCustomerField(id, "Street", "street", address.street),
    editableCustomerField(id, "City", "city", address.city),
    editableCustomerField(id, "Province", "province", address.province),
    editableCustomerField(id, "Postal code", "postal_code", address.postal_code),
    editableCustomerField(id, "Country", "country", address.country),
  );
  const message = el("p", { className: "error", role: "alert" });
  const deactivateButton = el("button", { type: "button" }, "Deactivate account");
  deactivateButton.addEventListener("click", async () => {
    if (!confirm("Deactivate your account? You will not be able to sign in again.")) return;
    try {
      await api(`/customers/${id}/deactivate`, { method: "PATCH" });
      PelmeniAuth.logout();
      goToLogin("Your account was deactivated.");
    } catch (err) {
      if (view.contains(deactivateButton) && leaveIfSignedOut(err)) return;
      message.textContent = err.message;
    }
  });

  view.replaceChildren(
    el("h2", {}, `My Account #${id}`),
    el("h3", {}, "Profile"),
    profile,
    el("div", { className: "account-links" },
      el("a", { href: "#/" }, "Browse restaurants"),
      el("a", { href: "#/orders" }, "My Orders"),
    ),
    el("div", { className: "customer-actions" }, deactivateButton),
    message,
  );
}

async function accountView() {
  if (!PelmeniAuth.isLoggedIn()) {
    location.hash = "#/login";
    return;
  }

  view.replaceChildren(el("p", {}, "Loading account..."));
  const requestedHash = location.hash;
  try {
    const customerId = await getCustomerId();
    const customer = await api(`/customers/${customerId}`);
    if (location.hash === requestedHash && PelmeniAuth.isLoggedIn()) showAccount(customer);
  } catch (err) {
    if (location.hash !== requestedHash) return;
    if (!leaveIfSignedOut(err)) throw err;
  }
}

// Navigation ------------------------------------------------------------------

function updateAuthNavigation() {
  const loggedIn = PelmeniAuth.isLoggedIn();
  document.getElementById("login-link").hidden = loggedIn;
  document.getElementById("register-link").hidden = loggedIn;
  document.getElementById("account-link").hidden = !loggedIn;
  document.getElementById("logout-button").hidden = !loggedIn;
}

function logoutUser() {
  PelmeniAuth.logout();
  // Return to the restaurant list
  if (location.hash === "#/") route();
  else location.hash = "#/";
}

document.getElementById("logout-button").addEventListener("click", logoutUser);
window.addEventListener("authchange", updateAuthNavigation);
updateAuthNavigation();
