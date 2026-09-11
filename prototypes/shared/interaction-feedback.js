(function installFoodCookMotion() {
  const root = document.getElementById('prototype');
  let activePress = null;
  let edgePreviewGesture = null;
  let pendingDirection = null;
  let lastViewKey = null;
  let activeToast = null;

  const ignoredPressTargets = [
    '.top-flow-edge',
    '.edge-trigger',
    '.source-flow-trigger',
    '.source-flow-close',
    '.pull-zone',
    '[data-drag-type]',
    '[data-measure-cross]'
  ];

  function interactiveTarget(target) {
    return target?.closest?.('button:not(:disabled), a[href], [role="button"]') || null;
  }

  function shouldIgnore(target) {
    return ignoredPressTargets.some(selector => target.matches?.(selector) || target.closest?.(selector));
  }

  function addRipple(target, event) {
    if (!document.body || shouldIgnore(target)) return;
    const ripple = document.createElement('span');
    ripple.className = `motion-ripple${target.matches?.('.primary, .danger') ? ' light' : ''}`;
    ripple.style.left = `${event.clientX}px`;
    ripple.style.top = `${event.clientY}px`;
    document.body.appendChild(ripple);
    window.setTimeout(() => ripple.remove(), 520);
  }

  function notify(message) {
    const text = String(message || '').trim();
    if (!text || !document.body) return;
    activeToast?.remove();
    const toast = document.createElement('div');
    toast.className = 'motion-toast';
    toast.setAttribute('role', 'status');
    toast.setAttribute('aria-live', 'polite');
    toast.textContent = text;
    document.body.appendChild(toast);
    activeToast = toast;
    window.setTimeout(() => {
      if (!toast.isConnected) return;
      toast.classList.add('leaving');
      window.setTimeout(() => {
        if (toast.isConnected) toast.remove();
        if (activeToast === toast) activeToast = null;
      }, 180);
    }, 2300);
  }

  function clearPress(pointerId) {
    if (!activePress || activePress.pointerId !== pointerId) return;
    activePress.target.classList.remove('motion-pressing');
    activePress = null;
  }

  function edgeFrameAtPoint(clientX, clientY) {
    if (!root) return null;
    const frame = root.querySelector('.app-frame') || root;
    const rect = frame.getBoundingClientRect();
    if (clientX < rect.left || clientX > rect.right || clientY < rect.top || clientY > rect.bottom) return null;
    if (clientX - rect.left <= 28) return { frame, edge: 'left' };
    if (rect.right - clientX <= 28) return { frame, edge: 'right' };
    return null;
  }

  function clearEdgePreview(pointerId) {
    if (!edgePreviewGesture || edgePreviewGesture.pointerId !== pointerId) return;
    const indicator = edgePreviewGesture.indicator;
    edgePreviewGesture = null;
    if (!indicator) return;
    indicator.classList.add('leaving');
    window.setTimeout(() => indicator.remove(), 220);
  }

  document.addEventListener('pointerdown', event => {
    if (event.button !== 0) return;
    const target = interactiveTarget(event.target);
    if (!target || shouldIgnore(target)) return;
    target.classList.add('motion-pressing');
    activePress = { pointerId: event.pointerId, target };
    addRipple(target, event);
  }, { capture: true });

  document.addEventListener('pointerup', event => clearPress(event.pointerId), { capture: true });
  document.addEventListener('pointercancel', event => clearPress(event.pointerId), { capture: true });

  document.addEventListener('pointerdown', event => {
    if (!root || event.button !== 0 || event.target.closest?.('input, textarea, select, button, a, label')) return;
    const hit = edgeFrameAtPoint(event.clientX, event.clientY);
    if (!hit) return;
    edgePreviewGesture = { pointerId: event.pointerId, edge: hit.edge, frame: hit.frame, startX: event.clientX, startY: event.clientY, indicator: null };
  }, { capture: true });

  document.addEventListener('pointermove', event => {
    if (!edgePreviewGesture || edgePreviewGesture.pointerId !== event.pointerId) return;
    const dx = event.clientX - edgePreviewGesture.startX;
    const dy = event.clientY - edgePreviewGesture.startY;
    if (Math.abs(dx) < 8 || Math.abs(dx) <= Math.abs(dy)) return;
    const validDirection = (edgePreviewGesture.edge === 'left' && dx > 0) || (edgePreviewGesture.edge === 'right' && dx < 0);
    if (!validDirection) return;
    if (!edgePreviewGesture.indicator) {
      const indicator = document.createElement('span');
      indicator.className = `motion-edge-indicator ${edgePreviewGesture.edge}`;
      document.body.appendChild(indicator);
      edgePreviewGesture.indicator = indicator;
    }
    edgePreviewGesture.indicator.style.setProperty('--edge-y', `${Math.max(36, Math.min(window.innerHeight - 36, event.clientY))}px`);
    edgePreviewGesture.indicator.style.setProperty('--edge-width', `${4 + Math.min(1, Math.abs(dx) / 72) * 22}px`);
  }, { capture: true, passive: false });

  document.addEventListener('pointerup', event => clearEdgePreview(event.pointerId), { capture: true });
  document.addEventListener('pointercancel', event => clearEdgePreview(event.pointerId), { capture: true });

  document.addEventListener('click', event => {
    const target = interactiveTarget(event.target);
    if (!target) return;
    const action = target.dataset?.action || '';
    const nextActions = [
      'start-eat-flow', 'goto-direction', 'goto-recommendations', 'select-recipe',
      'confirm-discovered-recipe', 'start-cook', 'next-cook-step', 'enter-remix', 'enter-tutorial',
      'choose-direction', 'choose-recipe', 'choose-intent', 'choose-create-source', 'choose-recent',
      'start-remix-cook', 'next-step', 'go-to-save', 'go-flow', 'save-next', 'add-next-flow-step',
      'finish-flow', 'view-draft', 'start-cooking', 'complete-step', 'complete-cooking-step',
      'confirm-insert'
    ];
    const previousActions = [
      'back', 'back-canvas', 'previous', 'cooking-previous', 'return-paused', 'return-complete',
      'leave-cooking', 'return-to-innovation', 'exit-review', 'go-object-canvas'
    ];
    if (nextActions.includes(action)) pendingDirection = 'next';
    if (previousActions.includes(action)) pendingDirection = 'previous';
    target.classList.remove('motion-activated');
    window.requestAnimationFrame(() => {
      if (!target.isConnected) return;
      target.classList.add('motion-activated');
      window.setTimeout(() => target.classList.remove('motion-activated'), 420);
    });
  }, { capture: true });

  function viewForRoot() {
    if (!root) return null;
    return root.querySelector('.app-frame') || root.querySelector('.content') || root.firstElementChild;
  }

  function animateView() {
    const view = viewForRoot();
    if (!view) return;
    const viewKey = view.dataset.motionScreen || view.className || view.tagName;
    const direction = pendingDirection;
    const shouldAnimate = lastViewKey === null || viewKey !== lastViewKey || Boolean(direction);
    lastViewKey = viewKey;
    pendingDirection = null;
    if (!shouldAnimate) return;
    view.classList.remove('motion-view-enter', 'motion-view-next', 'motion-view-previous', 'motion-view-fade');
    view.classList.add('motion-view-enter', direction ? `motion-view-${direction}` : 'motion-view-fade');
    window.setTimeout(() => {
      if (view.isConnected) view.classList.remove('motion-view-enter', 'motion-view-next', 'motion-view-previous', 'motion-view-fade');
    }, 460);
  }

  if (root) {
    new MutationObserver(animateView).observe(root, { childList: true });
    window.requestAnimationFrame(animateView);
  }

  window.FoodCookMotion = Object.freeze({
    setDirection(direction) {
      pendingDirection = direction === 'previous' ? 'previous' : direction === 'next' ? 'next' : null;
    },
    animateView,
    notify
  });
})();
