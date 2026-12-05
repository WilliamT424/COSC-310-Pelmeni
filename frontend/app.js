const view = document.getElementById("view");
const userTokenKey = "pelmeniUserToken";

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

// Small helpers -------------------------------------------------------------
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "role" || key.startsWith("aria-")) node.setAttribute(key, value);
    else node[key] = value;
  }
  for (const child of children) {
    node.append(child);
  }
  return node;
}

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});

  const token = PelmeniAuth.getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
   const response = await fetch(path, {
     ...options,
     headers
   });
  
  if (!response.ok) {
    if (response.status === 401 && token && token === PelmeniAuth.getToken()) PelmeniAuth.logout();
    let detail = response.statusText;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) detail = body.detail.map(d => d.msg).join(", ");
    } catch (_) { /* non-JSON error body */ }
    const error = new Error(`${response.status}: ${detail}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function showError(err) {
  view.replaceChildren(el("p", { className: "error" }, err.message));
}

function field(label, name, type = "text", value = "", extra = {}) {
  return el("label", {}, label, el("input", { name, type, value, ...extra }));
}

// Restaurant list + search/filter -------------------------------------------
async function listView() {
  const form = el("form", { className: "filters" },
    field("Name", "name"),
    field("Cuisine", "cuisine"),
    field("Min rating (0-5)", "min_rating", "number", "", { min: 0, max: 5 }),
    field("Max delivery (min)", "max_delivery_time", "number", "", { min: 0 }),
    el("button", { type: "submit" }, "Search"),
    el("button", { type: "button", onclick: () => { form.reset(); load(); } }, "Clear"),
  );
  const results = el("div");
  view.replaceChildren(el("h2", {}, "Restaurants"), form, results);

  async function load() {
    const params = new URLSearchParams();
    for (const [key, value] of new FormData(form)) {
      if (value !== "") params.set(key, value);
    }
    try {
      const data = await api(`/restaurants/search?${params}`);
      if (data.restaurants.length === 0) {
        results.replaceChildren(el("p", { className: "muted" }, "No restaurants match."));
        return;
      }
      results.replaceChildren(...data.restaurants.map(r =>
        el("div", { className: "card" },
          el("a", { href: `#/restaurant/${r.id}` }, r.name),
          el("div", { className: "muted" }, `${r.cuisine} · rating ${r.rating} · ${r.deliveryTime} min`),
        )));
    } catch (err) {
      results.replaceChildren(el("p", { className: "error" }, err.message));
    }
  }

  form.addEventListener("submit", e => { e.preventDefault(); load(); });
  load();
}

// Restaurant details, menus and items ---------------------------------------
async function detailView(id) {
  const restaurant = await api(`/restaurants/${id}`);
  const menusBox = el("div");
  view.replaceChildren(
    el("h2", {}, restaurant.name),
    el("p", { className: "muted" },
      `${restaurant.cuisine} · rating ${restaurant.rating} · ${restaurant.deliveryTime} min delivery`),
    ...(canManageRestaurant(id)
      ? [el("p", {}, el("a", { href: `#/restaurant/${id}/edit` }, "Edit restaurant"))]
      : []),
    ...(isManager() ? [] : [el("p", {}, el("a", { href: `#/cart/${id}` }, "View My Cart"))]),
    el("h3", {}, "Menu"),
    menusBox,
  );

  let menus = [];
  try {
    menus = await api(`/restaurants/${id}/menus`);
  } catch (err) {
    menusBox.append(el("p", { className: "muted" }, "No menu available."));
    return;
  }
  for (const menu of menus) {
    const list = el("div");
    const addForm = itemForm(null, async data => {
      await api(`/restaurants/${id}/menus/${menu.id}/items`, jsonRequest("POST", data));
      detailView(id);
    });
    menusBox.append(el("h4", {}, menu.name), list);
    if (canManageRestaurant(id)) menusBox.append(el("details", {}, el("summary", {}, "Add item"), addForm));
    try {
      // Items come from the dedicated menu-items endpoint
      const items = await api(`/restaurants/${id}/menus/${menu.id}/items`);
      list.replaceChildren(...items.map(item => itemCard(id, menu.id, item)));
    } catch (err) {
      list.append(el("p", { className: "error" }, err.message));
    }
  }
}

function jsonRequest(method, body) {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

// Cart API functions --------------------------------------------------------

async function getCustomerId() {
  const user = await PelmeniAuth.getCurrentUser();
  return user.userId;
}

async function getCart(restaurantId) {
  const customerId = await getCustomerId();

  return api(
    `/customers/${customerId}/cart?restaurant_id=${restaurantId}`
  );
}

async function createOrGetCart(restaurantId) {
  const customerId = await getCustomerId();

  return api(
    `/customers/${customerId}/cart?restaurant_id=${restaurantId}`,
    { method: "POST" }
  );
}

async function addToCart(restaurantId, menuId, menuItemId, quantity = 1) {
  const customerId = await getCustomerId();

  return api(
    `/customers/${customerId}/cart/items`,
    jsonRequest("POST", {
      restaurant_id: restaurantId,
      menu_id: menuId,
      menu_item_id: menuItemId,
      quantity: quantity
    })
  );
}

async function updateCartItem(restaurantId, menuId, menuItemId, quantity) {
  const customerId = await getCustomerId();

  return api(
    `/customers/${customerId}/cart/items/${menuItemId}?restaurant_id=${restaurantId}&menu_id=${menuId}`,
    jsonRequest("PATCH", { quantity })
  );
}

async function removeCartItem(restaurantId, menuId, menuItemId) {
  const customerId = await getCustomerId();

  return api(
    `/customers/${customerId}/cart/items/${menuItemId}?restaurant_id=${restaurantId}&menu_id=${menuId}`,
    { method: "DELETE" }
  );
}

async function clearCart(restaurantId) {
  const customerId = await getCustomerId();

  return api(
    `/customers/${customerId}/cart?restaurant_id=${restaurantId}`,
    { method: "DELETE" }
  );
}

async function checkoutCart(restaurantId) {
  const customerId = await getCustomerId();

  return api(
    `/customers/${customerId}/checkout?restaurant_id=${restaurantId}`,
    { method: "POST" }
  );
}

async function getCustomerOrders() {
  const customerId = await getCustomerId();
  return api(`/customers/${customerId}/orders`);
}

function itemCard(restaurantId, menuId, item) {
  const card = el("div", { className: "card" },
    el("span", { className: item.available ? "" : "unavailable" }, `${item.name} — $${item.price.toFixed(2)}`),
    el("div", { className: "muted" }, item.description + (item.available ? "" : " (unavailable)")),
  );

  if (item.available && !isManager()) {
    const addButton = el("button", { type: "button" }, "Add to Cart");

    addButton.addEventListener("click", async () => {
      if (!PelmeniAuth.isLoggedIn()) {
        redirectToSignIn();
        return;
      }

      addButton.disabled = true;
      addButton.textContent = "Adding...";

      try {
        await createOrGetCart(restaurantId);
        await addToCart(restaurantId, menuId, item.id, 1);

        addButton.textContent = "Added ✓";
      } catch (err) {
        addButton.textContent = "Add to Cart";
        alert(err.message);
      } finally {
        addButton.disabled = false;
      }
    });

    card.append(addButton);
  }
  const editForm = itemForm(item, async data => {
    await api(`/restaurants/${restaurantId}/menus/${menuId}/items/${item.id}`, jsonRequest("PATCH", data));
    detailView(restaurantId);
  });
  if (canManageRestaurant(restaurantId)) card.append(el("details", {}, el("summary", {}, "Edit"), editForm));
  return card;
}

// Shared add/edit form for a menu item; onSave(data) may throw, which is shown inline
function itemForm(item, onSave) {
  const message = el("p", { className: "error" });
  const available = el("input", { name: "available", type: "checkbox", checked: item?.available ?? true });
  const form = el("form", { className: "edit" },
    field("Name", "name", "text", item?.name ?? "", { required: true }),
    field("Description", "description", "text", item?.description ?? ""),
    field("Price", "price", "number", item?.price ?? "", { required: true, min: 0, step: "0.01" }),
    el("label", {}, "Available", available),
    el("button", { type: "submit" }, item ? "Save item" : "Add item"),
    message,
  );
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const values = Object.fromEntries(new FormData(form));
    try {
      await onSave({
        name: values.name,
        description: values.description,
        price: Number(values.price),
        available: available.checked,
      });
    } catch (err) {
      message.textContent = err.message;
    }
  });
  return form;
}

// Cart page ----------------------------------------------------------------

async function cartView(restaurantId) {
  if (!PelmeniAuth.isLoggedIn()) {
    redirectToSignIn();
    return;
  }

  const container = el("section");
  container.append(el("h2", {}, "My Cart"));

  view.replaceChildren(container);

  try {
    let cart = await getCart(restaurantId);

    function renderCart() {
      const itemsBox = el("div");

      if (!cart.items || cart.items.length === 0) {
        itemsBox.append(el("p", { className: "muted" }, "Your cart is empty."));
      } else {
        for (const item of cart.items) {
          const itemBox = el("div", { className: "card" });

          itemBox.append(
            el("h3", {}, item.name),
            el("p", {}, `$${item.price.toFixed(2)} each`),
            el("p", {}, `Quantity: ${item.quantity}`),
            el("p", {}, `Item total: $${(item.price * item.quantity).toFixed(2)}`)
          );

          const quantityInput = el("input", {
            type: "number",
            min: 1,
            value: item.quantity
          });

          const updateButton = el("button", { type: "button" }, "Update quantity");

          updateButton.addEventListener("click", async () => {
            const quantity = Number(quantityInput.value);

            if (!Number.isInteger(quantity) || quantity < 1) {
              alert("Quantity must be at least 1.");
              return;
            }

            try {
              cart = await updateCartItem(
                restaurantId,
                item.menu_id,
                item.menu_item_id,
                quantity
              );

              renderCart();
            } catch (err) {
              alert(err.message);
            }
          });

          const removeButton = el("button", { type: "button" }, "Remove");

          removeButton.addEventListener("click", async () => {
            try {
              cart = await removeCartItem(
                restaurantId,
                item.menu_id,
                item.menu_item_id
              );

              renderCart();
            } catch (err) {
              alert(err.message);
            }
          });

          itemBox.append(quantityInput, updateButton, removeButton);
          itemsBox.append(itemBox);
        }
      }

      const totals = el("section", { className: "card" },
        el("h3", {}, "Order Summary"),
        el("p", {}, `Subtotal: $${cart.subtotal.toFixed(2)}`),
        el("p", {}, `Total: $${cart.total.toFixed(2)}`)
      );

      const clearButton = el("button", { type: "button" }, "Clear Cart");

      clearButton.addEventListener("click", async () => {
        if (!confirm("Are you sure you want to clear your cart?")) return;

        try {
          cart = await clearCart(restaurantId);
          renderCart();
        } catch (err) {
          alert(err.message);
        }
      });

      const checkoutButton = el("button", { type: "button" }, "Checkout");

      checkoutButton.addEventListener("click", async () => {
        if (!confirm("Place your order?")) return;

        try {
          const order = await checkoutCart(restaurantId);
          alert("Order placed successfully!");
          location.hash = "#/orders";
        } catch (err) {
          alert(err.message);
        }
      });      

      container.replaceChildren(
        el("h2", {}, "My Cart"),
        itemsBox,
        ...(cart.items?.length ? [totals, clearButton, checkoutButton] : [])
      );
    }

    renderCart();

  } catch (err) {
    container.append(el("p", { className: "error" }, err.message));
  }
}

// Orders page ----------------------------------------------------------------

async function ordersView() {
  if (!PelmeniAuth.isLoggedIn()) {
    location.hash = "#/login";
    return;
  }

  const container = el("section");
  view.replaceChildren(
    el("h2", {}, "My Orders"),
    el("p", {}, "Loading orders...")
  );

  try {
    const data = await getCustomerOrders();
    const orders = data.orders || [];

    if (orders.length === 0) {
      container.append(
        el("h2", {}, "My Orders"),
        el("p", { className: "muted" }, "You haven't placed any orders yet.")
      );
    } else {
      container.append(el("h2", {}, "My Orders"));

      for (const order of orders) {
        const orderCard = el("div", { className: "card" });

        orderCard.append(
          el("h3", {}, `Order #${order.orderId}`),
          el("p", {}, `Status: ${order.status}`),
          el("p", {}, `Total: $${order.total.toFixed(2)}`)
        );

                const placedDate = order.created_at
          ? new Date(order.created_at).toLocaleString("en-CA", {
              month: "short",
              day: "numeric",
              year: "numeric",
              hour: "numeric",
              minute: "2-digit"
            })
          : "N/A";

        orderCard.append(
          el("p", {}, `Placed: ${placedDate}`)
        );

        if (canCancel(order)) {
          orderCard.append(statusButton(order.orderId, "cancelled", ordersView));
        }

        container.append(orderCard);
      }
    }

    view.replaceChildren(container);

  } catch (err) {
    view.replaceChildren(
      el("h2", {}, "My Orders"),
      el("p", { className: "error" }, err.message)
    );
  }
}

// Create / update restaurant ------------------------------------------------
async function formView(id) {
  const existing = id ? await api(`/restaurants/${id}`) : null;
  const message = el("p");
  const form = el("form", { className: "edit" },
    field("Name", "name", "text", existing?.name ?? "", { required: true }),
    field("Cuisine", "cuisine", "text", existing?.cuisine ?? "", { required: true }),
    field("Rating (0-5)", "rating", "number", existing?.rating ?? "", { required: true, min: 0, max: 5, step: "any" }),
    field("Delivery time (min)", "deliveryTime", "number", existing?.deliveryTime ?? "", { required: true, min: 0 }),
    el("button", { type: "submit" }, existing ? "Save changes" : "Create restaurant"),
  );
  view.replaceChildren(el("h2", {}, existing ? `Edit ${existing.name}` : "Add restaurant"), form, message);

  form.addEventListener("submit", async e => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(form));
    data.rating = Number(data.rating);
    data.deliveryTime = Number(data.deliveryTime);
    try {
      let saved;
      if (existing) {
        saved = await api(`/restaurants/${id}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        });
      } else {
        // The server assigns the id
        saved = await api("/restaurants", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        });
      }
      location.hash = `#/restaurant/${saved.id}`;
    } catch (err) {
      message.className = "error";
      message.textContent = err.message;
    }
  });
}

// Customer registration and account management ------------------------------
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
    el("p", {}, el("a", { href: "#/customers" }, "Create an account")),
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

// Router --------------------------------------------------------------------

// Returns why the signed-in user may not open this page, or null if they may
function accessError([page, id, action]) {
  if (page === "new" || page === "users") {
    return isAdmin() ? null : "This page requires an administrator account.";
  }
  if (page === "reports" || page === "manage-orders") {
    return isManager() ? null : "This page requires a restaurant owner or administrator account.";
  }
  if (page === "restaurant" && action === "edit") {
    return canManageRestaurant(id) ? null : "You can only edit a restaurant you manage.";
  }
  if (page === "cart" || page === "orders") {
    return currentUser?.role === "customer" ? null : "This page requires a customer account.";
  }
  return null;
}

function requiresSignIn([page, , action]) {
  return ["new", "users", "reports", "manage-orders", "cart", "orders"].includes(page) ||
    (page === "restaurant" && action === "edit");
}

async function route() {
  const requestedHash = location.hash;
  const token = PelmeniAuth.getToken();
  const parts = requestedHash.replace(/^#\//, "").split("/").filter(Boolean);
  try {
    if (token && currentUser === null) {
      try {
        const user = await PelmeniAuth.getCurrentUser();
        if (token !== PelmeniAuth.getToken() || requestedHash !== location.hash) return;
        currentUser = user;
        updateAuthNavigation();
      } catch (err) {
        if (err.status !== 401) throw err;
        if (requestedHash !== location.hash) return;
      }
    }
    if (requiresSignIn(parts) && !PelmeniAuth.isLoggedIn()) {
      redirectToSignIn();
      return;
    }
    const denied = accessError(parts);
    if (denied) {
      view.replaceChildren(el("h2", {}, "Access denied"), el("p", { role: "alert" }, denied));
      return;
    }
    if (parts.length === 0) await listView();
    else if (parts[0] === "new") await formView(null);
    else if (parts[0] === "customers") registrationView();
    else if (parts[0] === "restaurant" && parts[2] === "edit") await formView(parts[1]);
    else if (parts[0] === "restaurant") await detailView(parts[1]);
    else if (parts[0] === "login") loginView();
    else if (parts[0] === "account") await accountView();
    else if (parts[0] === "cart") await cartView(parts[1]);
    else if (parts[0] === "orders") await ordersView();
    else if (parts[0] === "delivery") await deliveryView(parts[1]);
    else if (parts[0] === "reports") await reportsView();
    else if (parts[0] === "manage-orders") await manageOrdersView(parts[1]);
    else if (parts[0] === "users") await usersView(parts[1]);
    else view.replaceChildren(el("p", {}, "Page not found."));
  } catch (err) {
    if (requestedHash === location.hash) showError(err);
  }
}

window.addEventListener("hashchange", route);
route();

