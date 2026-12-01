// intentmodel.org — small conveniences. Every page reads fully without this file.
(() => {
  const root = document.documentElement;

  // Light and dark: follow the system until the reader chooses.
  const toggle = document.querySelector('[data-theme-toggle]');
  if (toggle) {
    toggle.addEventListener('click', () => {
      const systemDark = matchMedia('(prefers-color-scheme: dark)').matches;
      const now = root.dataset.theme || (systemDark ? 'dark' : 'light');
      const next = now === 'dark' ? 'light' : 'dark';
      root.dataset.theme = next;
      try {
        localStorage.setItem('theme', next);
      } catch (e) {
        /* the choice then lasts for this page only */
      }
    });
  }

  // Copy buttons, and one on every block of code.
  const copy = async (button, text) => {
    const label = button.textContent;
    try {
      await navigator.clipboard.writeText(text);
      button.textContent = 'Copied';
    } catch (e) {
      button.textContent = 'Press Ctrl+C';
    }
    setTimeout(() => {
      button.textContent = label;
    }, 1600);
  };
  document.querySelectorAll('.prose pre.code').forEach((pre) => {
    const holder = document.createElement('div');
    holder.className = 'code-holder';
    pre.parentNode.insertBefore(holder, pre);
    holder.appendChild(pre);
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'copy';
    button.textContent = 'Copy';
    button.dataset.copyFrom = '1';
    holder.appendChild(button);
  });
  document.addEventListener('click', (event) => {
    const button = event.target.closest('.copy');
    if (!button) return;
    if (button.dataset.copy) copy(button, button.dataset.copy);
    else if (button.dataset.copyFrom) copy(button, button.parentNode.querySelector('pre').innerText);
  });

  // Tabs on the landing page.
  document.querySelectorAll('[role="tablist"]').forEach((list) => {
    const tabs = [...list.querySelectorAll('[role="tab"]')];
    const select = (tab, focus) => {
      tabs.forEach((t) => {
        const on = t === tab;
        t.setAttribute('aria-selected', String(on));
        t.tabIndex = on ? 0 : -1;
        const panel = document.getElementById(t.getAttribute('aria-controls'));
        if (panel) panel.hidden = !on;
      });
      if (focus) tab.focus();
    };
    tabs.forEach((tab, i) => {
      tab.addEventListener('click', () => select(tab));
      tab.addEventListener('keydown', (event) => {
        const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
        if (!step) return;
        event.preventDefault();
        select(tabs[(i + step + tabs.length) % tabs.length], true);
      });
    });
  });

  // The contents list: folded away on a narrow screen, and it follows the reading position.
  const fold = document.querySelector('.side-fold');
  if (fold && matchMedia('(max-width: 980px)').matches) fold.open = false;

  const toc = document.querySelector('.toc:not(.outline)');
  if (toc && 'IntersectionObserver' in window) {
    const links = new Map();
    toc.querySelectorAll('a[href^="#"]').forEach((a) => links.set(decodeURIComponent(a.getAttribute('href').slice(1)), a));
    const headings = [...links.keys()].map((id) => document.getElementById(id)).filter(Boolean);
    let current = null;
    const mark = () => {
      const line = 120;
      let best = headings[0];
      for (const h of headings) {
        if (h.getBoundingClientRect().top <= line) best = h;
        else break;
      }
      const link = best && links.get(best.id);
      if (!link || link === current) return;
      if (current) current.classList.remove('current');
      toc.querySelectorAll('li.open').forEach((li) => li.classList.remove('open'));
      link.classList.add('current');
      current = link;
      let li = link.closest('li');
      while (li) {
        li.classList.add('open');
        li = li.parentNode.closest('li');
      }
      if (matchMedia('(min-width: 981px)').matches) link.scrollIntoView({ block: 'nearest' });
    };
    let waiting = false;
    addEventListener(
      'scroll',
      () => {
        if (waiting) return;
        waiting = true;
        requestAnimationFrame(() => {
          waiting = false;
          mark();
        });
      },
      { passive: true },
    );
    mark();
  }
})();
