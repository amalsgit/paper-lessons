// Opens pages in headless Chromium and reports problems as JSON: {"path": ["problem", ...]}.
// Usage: node scripts/check_pages.cjs lesson|demo file1.html [file2.html ...]
const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const [kind, ...files] = process.argv.slice(2);
  const browser = await chromium.launch();
  const out = {};
  for (const f of files) {
    const problems = [];
    for (const width of [1100, 380]) {
      const page = await browser.newPage({ viewport: { width, height: 800 } });
      // Fonts and other outside files are blocked here, so missing-file noise isn't counted.
      await page.route(/^https?:/, r => r.abort());
      page.on('pageerror', e => problems.push(`script error (${width}px): ${e.message}`));
      page.on('console', m => {
        if (m.type() === 'error' && !/Failed to load resource|net::ERR/.test(m.text())) problems.push(`console error (${width}px): ${m.text()}`);
      });
      try {
        await page.goto('file://' + path.resolve(f), { waitUntil: 'load', timeout: 20000 });
        await page.waitForTimeout(1200);
        const r = await page.evaluate(() => ({
          text: document.body ? document.body.innerText.trim().length : 0,
          overflow: document.documentElement.scrollWidth - window.innerWidth,
          drawings: document.querySelectorAll('canvas,svg').length,
          controls: document.querySelectorAll('input,button,select').length,
          tiny: (() => { // visible text drawn smaller than 11px (SVG text included), e.g. a shrunken diagram
            const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n = 0, node;
            while ((node = w.nextNode())) {
              if (!node.textContent.trim()) continue;
              const r = document.createRange(); r.selectNodeContents(node);
              const b = r.getBoundingClientRect();
              if (b.width && b.height && b.height < 11) n++;
            }
            return n;
          })(),
          painted: [...document.querySelectorAll('canvas')].some(c => {
            try {
              const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
              for (let i = 3; i < d.length; i += 4 * 97) if (d[i]) return true;
            } catch (e) { return true; }
            return false;
          }),
        }));
        if (kind === 'lesson' && r.text < 500) problems.push(`page is nearly empty at ${width}px`);
        if (r.overflow > 4) problems.push(`page is ${r.overflow}px wider than a ${width}px screen`);
        if (kind === 'demo') {
          if (!r.drawings) problems.push('demo has no canvas or svg drawing');
          if (!r.controls) problems.push('demo has no controls');
          if (width < 600 && r.tiny > 3) problems.push(`on a ${width}px phone, ${r.tiny} text labels are smaller than 11px: stack the layout vertically instead of shrinking the diagram`);
          if (r.drawings && !r.painted && (await page.$$('svg')).length === 0) problems.push('canvas stays blank');
          // Move every slider once, to catch errors in the update code.
          for (const s of await page.$$('input[type=range]')) {
            await s.evaluate(el => { el.value = el.max || 100; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); });
          }
          for (const b of (await page.$$('button')).slice(0, 4)) await b.click({ timeout: 2000 }).catch(() => {});
          await page.waitForTimeout(400);
        }
      } catch (e) {
        problems.push(`could not open (${width}px): ${e.message.split('\n')[0]}`);
      }
      await page.close();
    }
    out[f] = [...new Set(problems)];
  }
  await browser.close();
  process.stdout.write(JSON.stringify(out));
})();
