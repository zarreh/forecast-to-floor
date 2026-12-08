// Tighten diagram spacing so wide diagrams stay legible when fitted to the page column.
// Material calls mermaid.initialize() itself (with its theme CSS); wrap it to add our options.
(function () {
  if (typeof mermaid === "undefined" || !mermaid.initialize) return;
  const initialize = mermaid.initialize.bind(mermaid);
  mermaid.initialize = function (config) {
    const cfg = config || {};
    return initialize(
      Object.assign({}, cfg, {
        flowchart: { htmlLabels: true, curve: "basis", nodeSpacing: 26, rankSpacing: 34, padding: 8 },
        sequence: Object.assign({}, cfg.sequence, {
          actorMargin: 24,
          boxMargin: 6,
          messageMargin: 28,
          width: 118,
          wrap: true,
          mirrorActors: false,
        }),
        er: { layoutDirection: "TB", minEntityWidth: 90, entityPadding: 8, fontSize: 13 },
      }),
    );
  };
})();
