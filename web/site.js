const menu = document.querySelector(".chapter-menu");
const desktop = window.matchMedia("(min-width: 1001px)");
const updateMenu = () => { if (menu) menu.open = desktop.matches; };
desktop.addEventListener("change", updateMenu);
updateMenu();

document.querySelectorAll("pre").forEach((pre) => {
  const code = pre.querySelector("code");
  if (!code) return;
  const button = document.createElement("button");
  button.type = "button";
  button.className = "copy";
  button.textContent = "Copy example";
  button.setAttribute("aria-label", "Copy code example");
  pre.prepend(button);
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = "Copied";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      button.textContent = "Selected: Ctrl+C";
    }
    window.setTimeout(() => { button.textContent = "Copy example"; }, 2500);
  });
});

const search = document.getElementById("site-search");
const results = document.getElementById("search-results");
const status = document.getElementById("search-status");
const updateSearch = () => {
  const query = search.value.trim().toLowerCase();
  results.replaceChildren();
  if (!query) {
    results.hidden = true;
    status.textContent = "Search stays in your browser. No queries are sent anywhere.";
    return;
  }
  const words = query.split(/\s+/);
  const matches = (window.SEARCH_INDEX || []).filter((entry) => {
    const text = `${entry.title} ${entry.text}`.toLowerCase();
    return words.every((word) => text.includes(word));
  });
  for (const match of matches.slice(0, 12)) {
    const li = document.createElement("li");
    const link = document.createElement("a");
    link.href = match.url;
    link.textContent = match.title;
    li.append(link);
    results.append(li);
  }
  results.hidden = matches.length === 0;
  status.textContent = `${matches.length} matching chapters${matches.length > 12 ? "; first 12 shown" : ""}.`;
};
search.addEventListener("input", updateSearch);
updateSearch();

if (new URLSearchParams(location.search).has("validate")) {
  window.addEventListener("load", () => {
    search.value = "community";
    updateSearch();
    const hasMatches = results.children.length > 0;
    search.value = "__no_matching_jumpstart_content__";
    updateSearch();
    const hasNoMatches = results.hidden && results.children.length === 0;
    search.value = "";
    updateSearch();
    const report = {
      viewportWidth: innerWidth,
      documentWidth: document.documentElement.scrollWidth,
      headingCount: document.querySelectorAll("h1").length,
      searchWorks: hasMatches && hasNoMatches && results.hidden,
    };
    const marker = document.createElement("pre");
    marker.id = "documentation-layout-validation";
    marker.hidden = true;
    marker.textContent = JSON.stringify(report);
    document.body.append(marker);
  });
}
