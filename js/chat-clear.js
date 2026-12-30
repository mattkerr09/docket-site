(() => {
  const hostId = 'kc-agent-host';
  const clear = 'data-chat-clear';
  const guardLauncher = !document.currentScript?.hasAttribute('data-footer-only');
  const style = document.createElement('style');
  style.textContent = `
    footer [data-chat-open] { grid-column: 1/-1; justify-self: start; min-height: 44px; text-decoration: underline }
    footer [data-chat-open]:focus-visible { outline-color: var(--brand) }
  `;
  if (guardLauncher) {
    // Hide the launcher until it has been measured. Its box stays measurable,
    // and a hidden launcher cannot be focused or tapped.
    style.textContent += `#${hostId}:not([${clear}]) { visibility: hidden !important }`;
  }
  document.head.append(style);

  const footer = document.querySelector('footer .wrap');
  const footerButton = footer && document.createElement('button');
  if (footerButton) {
    footerButton.type = 'button';
    footerButton.dataset.chatOpen = '';
    footerButton.hidden = true;
    footerButton.textContent = 'Ask a question';
    footer.append(footerButton);
  }

  const protectedElements = 'th,td,a[href],button,summary,input,select,textarea,[role="button"],[role="link"],'
    + '[data-kc-cta],.checkout-price,[data-checkout-price],[data-offer-copy],[data-checkout-time],'
    + 'img,video[controls],svg text';
  const phone = matchMedia('(max-width: 640px)');
  const range = document.createRange();
  let host, launcher, panel, scheduled = false;

  function rendered(element) {
    if (getComputedStyle(element).visibility !== 'visible') return false;
    // Some engines return boxes for text in the collapsed part of <details>.
    for (let details = element.closest('details:not([open])'); details;
      details = details.parentElement.closest('details:not([open])')) {
      if (!details.querySelector(':scope > summary')?.contains(element)) return false;
    }
    return true;
  }

  function overlapsPage(pill) {
    // Allow for the launcher rising 2px on hover.
    const hits = box => box.width > 0 && box.height > 0 && box.left < pill.right && box.right > pill.left
      && box.top < pill.bottom && box.bottom > pill.top - 2;
    if (phone.matches) {
      const buy = document.querySelector('.buy-block .buy-btn');
      const box = buy?.getBoundingClientRect();
      if (box?.width && box.bottom > pill.top - 2) return true;
    }

    for (const element of document.querySelectorAll(protectedElements)) {
      if (host.contains(element)) continue;
      for (const box of element.getClientRects()) {
        if (hits(box) && rendered(element)) return true;
      }
    }
    const text = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node; (node = text.nextNode());) {
      const parent = node.parentElement;
      if (!parent || !node.data.trim() || parent.matches('script,style,noscript,template') || host.contains(parent)) continue;
      range.selectNodeContents(node);
      for (const line of range.getClientRects()) {
        if (hits(line) && rendered(parent)) return true;
      }
    }
    return false;
  }

  function measure() {
    scheduled = false;
    const currentHost = document.getElementById(hostId);
    if (host !== currentHost || (currentHost && !launcher)) {
      if (launcher) size.unobserve(launcher);
      widget.disconnect();
      host = currentHost;
      const root = host?.shadowRoot || host;
      launcher = root?.querySelector('[part~="button"]') || root?.querySelector('button');
      panel = root?.querySelector('[role="dialog"]');
      if (launcher) size.observe(launcher);
      if (root) widget.observe(root, {subtree: true, childList: true, attributes: true, attributeFilter: ['hidden']});
      const hideFooterButton = !launcher;
      if (footerButton && footerButton.hidden !== hideFooterButton) footerButton.hidden = hideFooterButton;
    }
    if (!guardLauncher || !launcher) return;
    const pill = launcher.getBoundingClientRect();
    host.toggleAttribute(clear, (panel && !panel.hidden) || (pill.width > 0 && !overlapsPage(pill)));
  }

  function queue() {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(measure);
  }

  const widget = new MutationObserver(queue);
  const size = new ResizeObserver(queue);
  footerButton?.addEventListener('click', () => {
    if (!panel || panel.hidden) launcher?.click();
  });
  size.observe(document.body);
  new MutationObserver(changes => {
    if (changes.some(change => change.target !== host && !host?.contains(change.target))) queue();
  }).observe(document.documentElement, {subtree: true, childList: true, characterData: true, attributes: true});
  window.addEventListener('scroll', queue, {passive: true, capture: true});
  window.addEventListener('resize', queue);
  window.addEventListener('pageshow', queue);
  window.visualViewport?.addEventListener('resize', queue);
  window.visualViewport?.addEventListener('scroll', queue);
  document.addEventListener('load', queue, true);
  document.fonts?.addEventListener('loadingdone', queue);
  queue();
})();
