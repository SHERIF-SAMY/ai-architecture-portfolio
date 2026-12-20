const { chromium } = require('playwright');
const fs = require('fs'); const path = require('path');
(async () => {
  const [inp, out] = process.argv.slice(2);
  const xml = fs.readFileSync(inp, 'utf8');
  const mx = process.env.MXGRAPH_DIR || path.join(process.cwd(), 'node_modules/mxgraph/javascript');
  const browser = await chromium.launch();
  const page = await browser.newPage({ deviceScaleFactor: 2, viewport: { width: 2400, height: 1600 } });
  await page.setContent(`<html><head><script>var mxBasePath='file://${mx}/src';var mxLoadResources=false;var mxLoadStylesheets=false;</script>
  <script src="file://${mx}/mxClient.js"></script><style>body{margin:0;background:#fff;font-family:Helvetica,Arial,sans-serif}</style></head><body><div id="g"></div></body></html>`);
  await page.addScriptTag({ path: `${mx}/mxClient.js` });
  const size = await page.evaluate((xml) => {
    const doc = mxUtils.parseXml(xml);
    const model = doc.getElementsByTagName('mxGraphModel')[0];
    const c = document.getElementById('g');
    const graph = new mxGraph(c); graph.setHtmlLabels(true); graph.foldingEnabled = false;
    new mxCodec(model.ownerDocument).decode(model, graph.getModel());
    const b = graph.getGraphBounds();
    graph.view.setTranslate(-b.x + 20, -b.y + 20);
    c.style.width = (b.width + 40) + 'px'; c.style.height = (b.height + 40) + 'px';
    return { w: Math.ceil(b.width + 40), h: Math.ceil(b.height + 40) };
  }, xml);
  await page.setViewportSize({ width: size.w, height: size.h });
  await page.waitForTimeout(300);
  await page.screenshot({ path: out, clip: { x: 0, y: 0, width: size.w, height: size.h } });
  await browser.close();
  console.log('ok', out, size);
})();
