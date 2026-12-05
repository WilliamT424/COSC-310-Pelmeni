// Sign in, registration and account management ------------------------------

let signInDestination = "#/account";
let registeredEmail = "";
let signInMessage = "";
let currentUser = null; // the /auth/me response; null until loaded or when signed out

// These only decide what to show. The backend enforces every permission itself.
function isAdmin() {
  return currentUser?.role === "admin";
}

function isManager() {
  return isAdmin() || currentUser?.role === "restaurant-owner";
}

function canManageRestaurant(restaurantId) {
  return isAdmin() ||
    (currentUser?.role === "restaurant-owner" && currentUser.restaurant_id === Number(restaurantId));
}

function customerRegistrationForm() {
  const message = el("p", { className: "error", role: "alert" });
  const submit = el("button", { type: "submit" }, "Create account");
  const form = el("form", { className: "edit" },
    field("Name", "name", "text", "", { required: true }),
    field("Email", "email", "email", "", { required: true }),
    field("Password", "password", "password", "", { required: true, minLength: 8, autocomplete: "new-password" }),
    field("Street", "street", "text", "", { required: true }),
    field("City", "city", "text", "", { required: true }),
    field("Province", "province", "text", "", { required: true }),
    field("Postal code", "postal_code", "text", "", { required: true }),
    field("Country", "country", "text", "", { required: true }),
    submit,
    message,
  );
  form.addEventListener("submit", async e => {
    e.preventDefault();
    submit.disabled = true;
    message.textContent = "";
    try {
      const saved = await api("/users", jsonRequest("POST", Object.fromEntries(new FormData(form))));
      if (view.contains(form)) {
        registeredEmail = saved.email;
        location.hash = "#/login";
      }
    } catch (err) {
      message.textContent = err.message;
    } finally {
      submit.disabled = false;
    }
  });
  return form;
}

function editableUserField(userId, label, key, value, type = "text") {
  const display = el("span", { className: "account-value" }, value || "—");
  const editButton = el("button", {
    type: "button",
    className: "edit-icon",
    title: `Edit ${label.toLowerCase()}`,
    "aria-label": `Edit ${label.toLowerCase()}`,
  }, "✎");
  const input = el("input", {
    name: key, type, value: value ?? "", required: true,
    "aria-label": label,
  });
  const message = el("span", { className: "error", role: "alert" });
  const cancelButton = el("button", { type: "button", className: "secondary" }, "Cancel");
  const editor = el("form", { className: "inline-editor", hidden: true },
    input,
    el("button", { type: "submit" }, "Save"),
    cancelButton,
    message,
  );

  editButton.addEventListener("click", () => {
    display.hidden = true;
    editButton.hidden = true;
    editor.hidden = false;
    input.focus();
  });
  cancelButton.addEventListener("click", () => {
    input.value = value ?? "";
    message.textContent = "";
    editor.hidden = true;
    display.hidden = false;
    editButton.hidden = false;
    editButton.focus();
  });
  editor.addEventListener("submit", async e => {
    e.preventDefault();
    try {
      await api(`/users/${userId}`, jsonRequest("PATCH", { [key]: input.value }));
      if (view.contains(editor)) await route();
    } catch (err) {
      if (err.status === 401 && view.contains(editor)) {
        redirectToSignIn();
        return;
      }
      message.textContent = err.message;
    }
  });

  return el("div", { className: "account-field" },
    el("span", { className: "account-label" }, `${label}:`), display, editButton, editor,
  );
}

// Renders your own account, or (for admins) another user's profile
function showUser(user) {
  const id = user.userId;
  const isSelf = id === currentUser?.userId;
  const address = user.deliveryAddress;
  const profile = el("section", { className: "account-details" },
    editableUserField(id, "Name", "name", user.name),
    editableUserField(id, "Email", "email", user.email, "email"),
    el("div", { className: "account-field" },
      el("span", { className: "account-label" }, "Role:"),
      el("span", { className: "account-value" }, user.role),
    ),
  );

  if (user.role === "customer") {
    profile.append(
      el("h4", {}, "Delivery address"),
      editableUserField(id, "Street", "street", address.street),
      editableUserField(id, "City", "city", address.city),
      editableUserField(id, "Province", "province", address.province),
      editableUserField(id, "Postal code", "postal_code", address.postal_code),
      editableUserField(id, "Country", "country", address.country),
    );
  } else if (user.role === "restaurant-owner") {
    profile.append(el("div", { className: "account-field" },
      el("span", { className: "account-label" }, "Restaurant:"),
      el("a", { className: "account-value", href: `#/restaurant/${user.restaurant_id}` }, `#${user.restaurant_id}`),
    ));
  }

  const statusText = el("p", { className: user.status ? "ok" : "muted" },
    user.status ? "Account active" : "Account deactivated");
  const actions = [];
  if (user.status) {
    const deactivateButton = el("button", { type: "button" }, "Deactivate account");
    deactivateButton.addEventListener("click", async () => {
      if (!confirm(isSelf ? "Deactivate your account?" : `Deactivate ${user.name}'s account?`)) return;
      deactivateButton.disabled = true;
      const token = PelmeniAuth.getToken();
      try {
        await api(`/users/${id}/deactivate`, { method: "POST" });
        if (!isSelf) {
          if (view.contains(deactivateButton)) await route();
          return;
        }
        if (token === PelmeniAuth.getToken()) PelmeniAuth.logout();
        if (view.contains(deactivateButton)) {
          signInMessage = "Your account was deactivated.";
          location.replace("#/login");
        }
      } catch (err) {
        if (err.status === 401 && view.contains(deactivateButton)) {
          redirectToSignIn();
          return;
        }
        statusText.className = "error";
        statusText.textContent = err.message;
      } finally {
        deactivateButton.disabled = false;
      }
    });
    actions.push(deactivateButton);
  }
  view.replaceChildren(
    el("h2", {}, isSelf ? "My Account" : `User #${id}`),
    statusText,
    profile,
    el("div", { className: "customer-actions" }, ...actions),
  );
}

function redirectToSignIn() {
  signInDestination = location.hash || "#/";
  location.hash = "#/login";
}

function updateAuthNavigation() {
  const loggedIn = PelmeniAuth.isLoggedIn();
  document.getElementById("login-link").hidden = loggedIn;
  document.getElementById("customer-link").hidden = loggedIn;
  document.getElementById("account-link").hidden = !loggedIn;
  document.getElementById("logout-button").hidden = !loggedIn;
  document.getElementById("orders-link").hidden = currentUser?.role !== "customer";
  document.getElementById("delivery-link").hidden = currentUser === null;
  document.getElementById("manage-orders-link").hidden = !isManager();
  document.getElementById("reports-link").hidden = !isManager();
  document.getElementById("add-restaurant-link").hidden = !isAdmin();
  document.getElementById("users-link").hidden = !isAdmin();

  const ownRestaurant = document.getElementById("my-restaurant-link");
  ownRestaurant.hidden = currentUser?.role !== "restaurant-owner";
  if (!ownRestaurant.hidden) ownRestaurant.href = `#/restaurant/${currentUser.restaurant_id}`;
}

function registrationView() {
  if (PelmeniAuth.isLoggedIn()) {
    location.replace("#/account");
    return;
  }
  view.replaceChildren(
    el("h2", {}, "Create an account"),
    customerRegistrationForm(),
    el("p", {}, el("a", { href: "#/login" }, "Already have an account? Sign in")),
  );
}

function loginView() {
  if (PelmeniAuth.isLoggedIn()) {
    location.replace("#/account");
    return;
  }

  const email = registeredEmail;
  const notice = signInMessage;
  registeredEmail = "";
  signInMessage = "";
  const message = el("p", { className: "error", role: "alert" });
  const submit = el("button", { type: "submit" }, "Sign in");
  const form = el("form", { className: "edit" },
    field("Email", "email", "email", email, { required: true, autocomplete: "username" }),
    field("Password", "password", "password", "", { required: true, autocomplete: "current-password" }),
    submit,
    message,
  );
  view.replaceChildren(
    el("h2", {}, "Sign in"),
    ...(email || notice ? [el("p", { role: "status" }, notice || "Account created. Sign in to continue.")] : []),
    form,
    el("p", {}, el("a", { href: "#/register" }, "Create an account")),
  );

  form.addEventListener("submit", async event => {
    event.preventDefault();
    const credentials = new FormData(form);
    submit.disabled = true;
    message.textContent = "";
    try {
      await PelmeniAuth.login(credentials.get("email"), credentials.get("password"));
      const destination = signInDestination;
      signInDestination = "#/account";
      if (view.contains(form)) location.hash = destination;
    } catch (err) {
      message.textContent = err.message;
    } finally {
      submit.disabled = false;
    }
  });
}

async function accountView() {
  if (!PelmeniAuth.isLoggedIn()) {
    redirectToSignIn();
    return;
  }
  const message = el("p", { role: "status" }, "Loading your account...");
  view.replaceChildren(el("h2", {}, "My Account"), message);
  try {
    const account = await PelmeniAuth.getCurrentUser();
    if (!view.contains(message)) return;

    const user = await api(`/users/${account.userId}`);
    if (view.contains(message)) showUser(user);
  } catch (err) {
    if (!view.contains(message)) return;
    if (err.status === 401) redirectToSignIn();
    else showError(err);
  }
}

document.getElementById("logout-button").addEventListener("click", () => {
  PelmeniAuth.logout();
  signInDestination = "#/account";
  if (location.hash === "#/") route();
  else location.hash = "#/";
});
window.addEventListener("authchange", () => {
  currentUser = null;
  updateAuthNavigation();
});
updateAuthNavigation();
