// Hides the loading screen once the page has loaded.
// A 4-second failsafe means a slow asset can never trap visitors behind it.
export function initLoader() {
  const loader = document.getElementById("page-loader");
  if (!loader) return;

  let done = false;
  const hide = () => {
    if (done) return;
    done = true;
    loader.classList.add("is-hidden");
    setTimeout(() => loader.remove(), 700);
  };

  if (document.readyState === "complete") {
    hide();
  } else {
    window.addEventListener("load", hide, { once: true });
  }
  setTimeout(hide, 4000);
}