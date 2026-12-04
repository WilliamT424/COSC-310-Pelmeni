async function getRevenueReport() {
    return api("/reports/revenue-by-restaurant");
}

async function getMostOrderedItemsReport() {
    return api("/reports/most-ordered-items");
}

async function getOrderStatusReport() {
    return api("/reports/orders-by-status");
}

function createReportTable(title, headers, rows) {
    const section = el("section", {className: "card report-section"});
    section.append(el("h3", {}, title));

    if (rows.length === 0) {
        section.append(el("p", { className: "muted" }, "No data available."));
        return section;
    }

    const table = el("table", {className: "report-table"});
    const headerRow = el("tr");

    for (const header of headers) {
        headerRow.append(el("th", { scope: "col" }, header));
    }

    const tableHead = el("thead", {}, headerRow);
    const tableBody = el("tbody");

    for (const row of rows) {
        const tableRow = el("tr");

        for (const value of row) {
            tableRow.append(
                el("td", {}, String(value))
            );
        }

        tableBody.append(tableRow);
    }

    table.append(tableHead, tableBody);
    section.append(table);

    return section;
}

function renderRevenueReport(data) {
    const rows = data.revenue_by_restaurant.map(
        restaurant => [
            restaurant.restaurant_id,
            restaurant.restaurant_name,
            `$${Number(restaurant.revenue).toFixed(2)}`
        ]
    );

    return createReportTable(
        "Revenue by Restaurant",
        ["Restaurant ID", "Restaurant", "Revenue"],
        rows
    );
}

function renderMostOrderedItemsReport(data) {
    const rows = data.most_ordered_items.map(
        (item, index) => [
            index + 1,
            item.restaurant_id,
            item.menu_id,
            item.name,
            item.quantity_ordered
        ]
    );

    return createReportTable(
        "Most-Ordered Menu Items",
        [
            "Rank",
            "Restaurant ID",
            "Menu ID",
            "Item",
            "Quantity"
        ],
        rows
    );
}

function renderOrderStatusReport(data) {
    const rows = Object.entries(data.order_counts).map(
        ([status, count]) => [
            status.replaceAll("_", " "),
            count
        ]
    );

    return createReportTable(
        "Orders by Status",
        ["Status", "Number of Orders"],
        rows
    );
}

function createReportSummary(revenueData, statusData) {
    const totalRevenue = revenueData.revenue_by_restaurant.reduce(
        (total, restaurant) => total + Number(restaurant.revenue),
        0
    );

    const totalOrders = Object.values(statusData.order_counts).reduce(
        (total, count) => total + count,
        0
    );

    const deliveredOrders = statusData.order_counts.delivered ?? 0;

    return el(
        "div",
        { className: "report-summary" },

        el("div", { className: "card report-stat" },
            el("p", { className: "muted" }, "Total Revenue"),
            el("h3", {}, `$${totalRevenue.toFixed(2)}`)
        ),

        el("div", { className: "card report-stat" },
            el("p", { className: "muted" }, "Total Orders"),
            el("h3", {}, String(totalOrders))
        ),

        el("div", { className: "card report-stat" },
            el("p", { className: "muted" }, "Delivered Orders"),
            el("h3", {}, String(deliveredOrders))
        )
    );
}

async function reportsView() {
    const container = el("section", {
        className: "reports-page"
    });

    const refreshButton = el(
        "button",
        { type: "button", onclick: reportsView },
        "Refresh Reports"
    );

    const heading = el(
        "div",
        { className: "reports-heading" },
        el("h2", {}, "Business Reports"),
        refreshButton
    );

    const content = el("div");

    content.append(
        el("p", { className: "muted" }, "Loading reports...")
    );

    container.append(heading, content);
    view.replaceChildren(container);

    refreshButton.disabled = true;

    try {
        const [revenue, items, statuses] = await Promise.all([
            getRevenueReport(),
            getMostOrderedItemsReport(),
            getOrderStatusReport()
        ]);

        if (!view.contains(container)) {
            return;
        }

        content.replaceChildren(
            createReportSummary(revenue, statuses),
            renderRevenueReport(revenue),
            renderMostOrderedItemsReport(items),
            renderOrderStatusReport(statuses)
        );

    } catch (err) {
        if (view.contains(container)) {
            content.replaceChildren(
                el("p", { className: "error" }, err.message)
            );
        }

    } finally {
        refreshButton.disabled = false;
    }
}