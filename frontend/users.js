// Administrator access to other users' profiles and customer order history
async function usersView(userId) {
  const lookup = lookupForm("User ID", "users");
  const message = el("p", { role: "status" }, userId ? "Loading user..." : "Look up a user by their ID.");
  view.replaceChildren(el("h2", {}, "Users"), lookup, message);
  if (!userId) return;

  try {
    const user = await api(`/users/${encodeURIComponent(userId)}`);
    if (!view.contains(message)) return;
    showUser(user);
    view.prepend(lookup);
    if (user.role !== "customer") return;

    const history = el("section", {}, el("h3", {}, "Order history"));
    view.append(history);
    try {
      const { orders } = await api(`/customers/${user.userId}/orders`);
      if (orders.length === 0) history.append(el("p", { className: "muted" }, "No orders yet."));
      for (const order of orders) {
        history.append(el("div", { className: "card" },
          el("a", { href: `#/manage-orders/${order.orderId}` }, `Order #${order.orderId} at ${order.restaurant_name}`),
          el("div", { className: "muted" }, `${order.status.replaceAll("_", " ")} · $${order.total.toFixed(2)}`),
        ));
      }
    } catch (err) {
      history.append(el("p", { className: "error", role: "alert" }, err.message));
    }
  } catch (err) {
    if (!view.contains(message)) return;
    if (err.status === 401) redirectToSignIn();
    else {
      message.className = "error";
      message.textContent = err.message;
    }
  }
}
