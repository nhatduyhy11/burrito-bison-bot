// Read-only lookup of the game's open views and the on-screen position of their nodes.
// Never calls game handlers, opens views, writes fields or sends packets: the caller clicks
// the returned point with a normal mouse event.
//
// Input:  {views: ["HangUpView", ...], nodes: [{view, name}, ...]}
// Output: {ready, popups, activity, bottom, views: {name: {open, settled}}, nodes: {"view/name": {...}}}
//   popups: visible menus stacked above the lobby, bottom to top.
//   activity: a visible battle, minigame, story or loading view, which must not be closed.
//   bottom: a page point near the bottom edge of the game, centred.
([views, nodes]) => {
  if (typeof window.__require !== "function" || typeof cc === "undefined") {
    return { ready: false, reason: "game not loaded" };
  }
  let ui;
  try {
    ui = window.__require("UIMgr").UIMgr.Ins;
  } catch (_) {
    ui = null;
  }
  if (!ui) return { ready: false, reason: "UI manager not ready" };

  const viewOf = (name) => {
    const view = ui.getView(name);
    return view && view.root && view.root.isValid && view.root.activeInHierarchy ? view : null;
  };

  // Depth-first like the game's own ResBase.getNode, but without filling its cache.
  const findNode = (node, name) => {
    if (node.name === name) return node;
    for (const child of node.children) {
      const found = findNode(child, name);
      if (found) return found;
    }
    return null;
  };

  // Inverse of cc.view.convertToLocationInView + _convertPointWithScale, which is how the
  // engine turns a mouse event into the point it hit-tests.
  const canvasRect = cc.game.canvas.getBoundingClientRect();
  const viewport = cc.view.getViewportRect();
  const dpr = cc.view.getDevicePixelRatio();
  const toPage = (node, x, y) => {
    let point = cc.v2(x, y);
    const camera = cc.Camera.findCamera(node);
    if (camera) point = camera.getWorldToScreenPoint(point);
    return {
      x: canvasRect.left + (point.x * cc.view.getScaleX() + viewport.x) / dpr,
      y: canvasRect.top + canvasRect.height - (point.y * cc.view.getScaleY() + viewport.y) / dpr,
    };
  };

  const isGrey = (node) =>
    node._components.some((component) => component.isGrey === true || component.interactable === false);

  // "node" is a node name; "node>prop" is the node behind a component property of that node.
  const resolve = (root, path) => {
    const [name, prop] = path.split(">");
    const node = findNode(root, name);
    if (!node || !prop) return node;
    const owner = node._components.find((component) => component[prop]);
    return owner ? owner[prop].node || owner[prop] : null;
  };

  const describe = (viewName, path) => {
    const view = viewOf(viewName);
    const node = view && resolve(view.root, path);
    if (!node) return { found: false, visible: false };
    if (!node.activeInHierarchy) return { found: true, visible: false };
    // Use the node's own content size: getBoundingBoxToWorld would add its children.
    const { width, height } = node.getContentSize();
    const { x: anchorX, y: anchorY } = node.getAnchorPoint();
    const center = node.convertToWorldSpaceAR(cc.v2((0.5 - anchorX) * width, (0.5 - anchorY) * height));
    const point = toPage(node, center.x, center.y);
    const inside =
      point.x >= canvasRect.left && point.x <= canvasRect.right &&
      point.y >= canvasRect.top && point.y <= canvasRect.bottom;
    return { found: true, visible: inside, grey: isGrey(node), x: point.x, y: point.y };
  };

  const { UILayerType } = window.__require("UILayerType");
  const layers = (...names) => names.map((name) => UILayerType[name]);
  const menuLayers = layers("FullScreen", "View");
  const activityLayers = layers("Battle", "Story", "ExtGame", "Loading");
  const popups = [];
  let activity = null;
  const store = ui._instanceStore;
  for (let i = 0; i < store.length; i++) {
    const { view, layerType } = store.getValueByIndex(i);
    if (view.name === "HangUpView" || !viewOf(view.name)) continue;
    if (menuLayers.includes(layerType)) popups.push(view.name);
    if (activityLayers.includes(layerType)) activity = view.name;
  }

  return {
    ready: true,
    popups,
    activity,
    bottom: { x: canvasRect.left + canvasRect.width / 2, y: canvasRect.top + canvasRect.height * 0.96 },
    views: Object.fromEntries(
      views.map((name) => {
        const view = viewOf(name);
        return [name, { open: !!view, settled: !!view && !view.isPlayAnimation }];
      })
    ),
    nodes: Object.fromEntries(nodes.map(([view, name]) => [`${view}/${name}`, describe(view, name)])),
  };
}
