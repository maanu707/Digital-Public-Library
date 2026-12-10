
document.addEventListener("DOMContentLoaded", function () {
    const searchInput = document.getElementById("searchInput");
    const bookCards = document.querySelectorAll(".book-card");

    if (!searchInput) {
        console.error("Search box not found!");
        return;
    }

    searchInput.addEventListener("input", function () {
        const searchText = searchInput.value.toLowerCase().trim();

        bookCards.forEach(function (card) {
            const title = card.querySelector("h3")?.textContent.toLowerCase() || "";
            const categoryText = Array.from(card.querySelectorAll("p"))
                .find(p => p.textContent.includes("Category:"))
                ?.textContent.toLowerCase() || "";

            const matches =
                title.includes(searchText) ||
                categoryText.includes(searchText);

            card.style.display = matches ? "" : "none";
        });
    });
});


// Exchange History Status Filters


// Exchange History Filters and Search

function filterExchanges(status, button) {
    document.querySelectorAll(".filter-btn").forEach(btn => {
        btn.classList.remove("active");
    });

    button.classList.add("active");

    applyExchangeFilters();
}

function searchExchanges() {
    applyExchangeFilters();
}

function applyExchangeFilters() {
    const searchInput = document.getElementById("exchangeSearch");
    const searchText = searchInput.value.toLowerCase().trim();

    const activeButton = document.querySelector(".filter-btn.active");
    const selectedStatus = activeButton.textContent.trim().toLowerCase();

    const cards = document.querySelectorAll(".exchange-history-card");

    cards.forEach(card => {
        const cardText = card.textContent.toLowerCase();

        const cardStatus = card.querySelector(
            ".exchange-status"
        ).textContent.trim().toLowerCase();

        const matchesSearch = cardText.includes(searchText);

        const matchesStatus =
            selectedStatus === "all" || cardStatus === selectedStatus;

        card.style.display =
            matchesSearch && matchesStatus ? "block" : "none";
    });
}





