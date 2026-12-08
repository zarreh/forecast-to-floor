// Click a figure to view it at full size in a lightbox; Esc or a click closes it.
document$.subscribe(({ body }) => {
  body.querySelectorAll("figure.fig img, figure.screen img").forEach((img) => {
    if (img.dataset.zoom) return;
    img.dataset.zoom = "1";
    img.addEventListener("click", () => {
      const box = document.createElement("div");
      box.className = "f2f-lightbox";
      const big = document.createElement("img");
      big.src = img.currentSrc || img.src;
      big.alt = img.alt;
      box.appendChild(big);
      const close = () => {
        box.remove();
        document.removeEventListener("keydown", onKey);
      };
      const onKey = (e) => e.key === "Escape" && close();
      box.addEventListener("click", close);
      document.addEventListener("keydown", onKey);
      document.body.appendChild(box);
    });
  });
});
