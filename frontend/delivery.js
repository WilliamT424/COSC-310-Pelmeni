async function deliveryView(orderId) {
  if (!PelmeniAuth.isLoggedIn()) {
    redirectToSignIn();
    return;
  }

  const manager = isManager();
  const heading = el("h2", { tabIndex: -1 }, orderId ? `Delivery for order #${orderId}` : "Deliveries");
  const status = el("p", { role: "status" });
  const error = el("p", { className: "error", role: "alert" });
  const content = el("div");
  const page = el("section", {},
    heading,
    ...(orderId ? [el("p", {}, el("a", { href: "#/delivery" }, "All deliveries"))] : []),
    status, error, content,
  );
  view.replaceChildren(page);
  heading.focus();

  async function load(success = "") {
    status.textContent = "Loading delivery information...";
    error.textContent = "";
    content.replaceChildren();
    try {
      if (orderId) {
        await loadDelivery(orderId);
      } else {
        const orders = manager ? await api("/deliveries") : (await getCustomerOrders()).orders;
        const list = el("ul", {});
        for (const order of [...orders].reverse()) {
          list.append(el("li", {},
            el("a", { href: `#/delivery/${order.orderId}` }, `Order #${order.orderId} at ${order.restaurant_name}`),
            ` (${order.status.replaceAll("_", " ")})`,
          ));
        }
        content.append(orders.length ? list : el("p", {}, manager ? "There are no orders ready for delivery yet." : "You haven't placed any orders yet."));
      }
      status.textContent = success;
    } catch (err) {
      if (!view.contains(page)) return;
      if (err.status === 401) {
        redirectToSignIn();
        return;
      }
      status.textContent = success;
      error.textContent = err.message;
      content.append(el("button", { type: "button", onclick: () => load() }, "Retry"));
    }
  }

  async function loadDelivery(id) {
    const order = manager
      ? (await api(`/deliveries?order_id=${encodeURIComponent(id)}`))[0]
      : await api(`/orders/${id}`);
    if (!view.contains(page)) return;
    const path = `/orders/${id}/delivery`;
    let delivery;
    try {
      delivery = await api(path);
    } catch (err) {
      if (err.status !== 404) throw err;
    }
    if (!view.contains(page)) return;

    const refresh = el("button", { type: "button", onclick: () => { heading.focus(); load(); } }, "Refresh delivery");
    const controls = el("fieldset", { className: "delivery-controls" },
      el("legend", {}, "Delivery actions"),
    );
    async function update(endpoint, options, success) {
      if (controls.disabled) return;
      controls.disabled = true;
      refresh.disabled = true;
      error.textContent = "";
      status.textContent = "Saving delivery...";
      try {
        await api(endpoint, options);
        if (view.contains(page)) {
          heading.focus();
          await load(success);
        }
      } catch (err) {
        if (!view.contains(page)) return;
        if (err.status === 401) {
          redirectToSignIn();
          return;
        }
        status.textContent = "";
        error.textContent = err.message;
      } finally {
        controls.disabled = false;
        refresh.disabled = false;
      }
    }

    content.append(
      el("p", {}, order.restaurant_name),
      el("p", {}, `Order status: ${order.status.replaceAll("_", " ")}`),
      el("p", {}, delivery ? `Delivery status: ${delivery.status.replaceAll("_", " ")}` : "No delivery has been created."),
    );
    if (delivery?.driver_id != null) content.append(el("p", {}, `Driver ID: ${delivery.driver_id}`));

    if (!manager) {
      content.append(refresh);
      return;
    }

    if (!delivery && order.status === "ready") {
      controls.append(el("button", {
        type: "button",
        onclick: () => update(path, { method: "POST" }, "Delivery created."),
      }, "Create delivery"));
    } else if (order.status === "ready" && ["pending", "assigned"].includes(delivery?.status)) {
      const form = el("form", { className: "edit" },
        field("Driver ID", "driver_id", "number", delivery.driver_id ?? "", { required: true, min: 1, step: 1 }),
        el("button", { type: "submit" }, delivery.driver_id == null ? "Assign driver" : "Change driver"),
      );
      form.addEventListener("submit", event => {
        event.preventDefault();
        const driverId = Number(new FormData(form).get("driver_id"));
        update(`${path}/driver`, jsonRequest("PATCH", { driver_id: driverId }), "Driver saved.");
      });
      controls.append(form);
      if (delivery.status === "assigned" && delivery.driver_id != null) {
        controls.append(el("button", {
          type: "button",
          onclick: () => update(`${path}/status`, jsonRequest("PATCH", { status: "out_for_delivery" }), "Delivery dispatched."),
        }, "Dispatch delivery"));
      }
    } else if (order.status === "out_for_delivery" && delivery?.status === "out_for_delivery") {
      controls.append(el("button", {
        type: "button",
        onclick: () => update(`${path}/complete`, { method: "POST" }, "Delivery completed."),
      }, "Complete delivery"));
    } else if (!delivery && ["pending", "confirmed", "preparing"].includes(order.status)) {
      content.append(el("p", {}, "You can create a delivery once the order is ready."));
    }

    if (controls.childElementCount > 1) content.append(controls);
    content.append(refresh);
  }

  await load();
}
