// Order status changes. Customers may only cancel; owners and admins move orders
// up to "ready", after which the delivery endpoints take over.
const MANAGER_TRANSITIONS = {
  pending: ["confirmed", "cancelled"],
  confirmed: ["preparing", "cancelled"],
  preparing: ["ready"],
};

const STATUS_ACTIONS = {
  confirmed: "Confirm order",
  preparing: "Start preparing",
  ready: "Mark as ready",
  cancelled: "Cancel order",
};

function canCancel(order) {
  return order.status === "pending" || order.status === "confirmed";
}

function statusButton(orderId, newStatus, onDone) {
  const button = el("button", { type: "button" }, STATUS_ACTIONS[newStatus]);
  button.addEventListener("click", async () => {
    if (newStatus === "cancelled" && !confirm(`Cancel order #${orderId}?`)) return;
    button.disabled = true;
    const requestedHash = location.hash;
    try {
      await api(`/orders/${orderId}/status?new_status=${newStatus}`, { method: "PATCH" });
      if (requestedHash === location.hash) await onDone();
    } catch (err) {
      if (err.status === 401) redirectToSignIn();
      else alert(err.message);
    } finally {
      button.disabled = false;
    }
  });
  return button;
}

function lookupForm(label, page) {
  const form = el("form", { className: "filters" },
    field(label, "id", "number", "", { required: true, min: 1, step: 1 }),
    el("button", { type: "submit" }, "Look up"),
  );
  form.addEventListener("submit", event => {
    event.preventDefault();
    const hash = `#/${page}/${new FormData(form).get("id")}`;
    if (location.hash === hash) route();
    else location.hash = hash;
  });
  return form;
}

async function manageOrdersView(orderId) {
  const content = el("div");
  view.replaceChildren(el("h2", {}, "Manage Orders"), lookupForm("Order ID", "manage-orders"), content);
  if (!orderId) {
    content.append(el("p", { className: "muted" },
      isAdmin() ? "Look up any order by its ID." : "Look up one of your restaurant's orders by its ID."));
    return;
  }

  content.append(el("p", {}, "Loading order..."));
  try {
    const order = await api(`/orders/${encodeURIComponent(orderId)}`);
    if (!view.contains(content)) return;
    const actions = (MANAGER_TRANSITIONS[order.status] ?? [])
      .map(status => statusButton(order.orderId, status, () => manageOrdersView(orderId)));
    const hasDelivery = ["ready", "out_for_delivery", "delivered"].includes(order.status);
    content.replaceChildren(el("div", { className: "card" },
      el("h3", {}, `Order #${order.orderId} at ${order.restaurant_name}`),
      el("p", {}, `Status: ${order.status.replaceAll("_", " ")}`),
      el("ul", {}, ...order.items.map(item => el("li", {}, `${item.quantity} × ${item.name}`))),
      el("p", {}, `Total: $${order.total.toFixed(2)}`),
      el("div", { className: "customer-actions" }, ...actions),
      ...(hasDelivery ? [el("a", { href: `#/delivery/${order.orderId}` }, "Manage delivery")] : []),
    ));
  } catch (err) {
    if (!view.contains(content)) return;
    if (err.status === 401) redirectToSignIn();
    else content.replaceChildren(el("p", { className: "error", role: "alert" }, err.message));
  }
}
