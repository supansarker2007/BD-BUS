import { chromium } from 'playwright';
import { gunzipSync } from 'node:zlib';

const base = 'http://127.0.0.1:4173';
const manifestResponse = await fetch(base + '/map-data/manifest.json');
if (!manifestResponse.ok) throw new Error('Map manifest HTTP ' + manifestResponse.status);
const manifest = await manifestResponse.json();
const dhaka = '476_1808';
async function readGzip(path) {
  const response = await fetch(base + path, { signal: AbortSignal.timeout(20000) });
  if (!response.ok) throw new Error(path + ' HTTP ' + response.status);
  return JSON.parse(gunzipSync(Buffer.from(await response.arrayBuffer())).toString('utf8'));
}
const roadTile = await readGzip('/map-data/' + dhaka + '.json.gz');
const buildingParts = Number(manifest.buildingParts?.[dhaka] || 1);
const buildings = [];
for (let i = 0; i < buildingParts; i++) {
  const suffix = buildingParts > 1 ? '_part' + i : '';
  const part = await readGzip('/map-data/buildings/' + dhaka + suffix + '.json.gz');
  if (!Array.isArray(part)) throw new Error('Invalid compact building part');
  buildings.push(...part);
}
const pois = await readGzip('/map-data/poi/' + dhaka + '.json.gz');
const landcover = await readGzip('/map-data/landcover/' + dhaka + '.json.gz');
if (!roadTile.length || !buildings.length || !Array.isArray(pois) || !landcover || !Array.isArray(landcover.p)) {
  throw new Error('Dhaka real OSM roadside layers are missing or malformed');
}
const poiCounts = {};
for (const p of pois) { const type = p.t?.type || 'unknown'; poiCounts[type] = (poiCounts[type] || 0) + 1; }
const tileResults = {
  roads: roadTile.length,
  buildings: buildings.length,
  buildingParts,
  pois: pois.length,
  poiTypes: poiCounts,
  landcoverPolygons: landcover.p.length,
  trees: (landcover.t || []).length,
  treeRows: (landcover.tr || []).length,
  maxBuildingGeometryPairs: Math.max(0, ...buildings.map(b => (b.g || []).length / 2))
};
if (buildings.some(b => !Array.isArray(b.g) || !b.t?.building) || pois.some(p => !Number.isFinite(p.lat) || !Number.isFinite(p.lon))) {
  throw new Error('Dhaka OSM feature schema validation failed');
}

const browser = await chromium.launch({
  headless: true,
  args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-webgl']
});
const page = await browser.newPage({
  viewport: { width: 869, height: 400 },
  deviceScaleFactor: 1,
  isMobile: true,
  hasTouch: true
});
const pageErrors = [];
page.on('pageerror', error => pageErrors.push(error.message));
try {
  await page.goto(base + '/', { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.locator('#go').click();
  await page.waitForFunction(() => {
    const el = document.querySelector('#mapArea');
    return el && /drawn road sections/i.test(el.textContent || '');
  }, null, { timeout: 120000, polling: 250 });
  if (pageErrors.length) throw new Error('Browser page errors: ' + pageErrors.join(' | '));
  await page.waitForFunction(() => {
    const d = window.__BD_MAP_DIAGNOSTICS;
    return d && ['buildingCount','poiCount','fuelCount','restaurantCount','shopCount','treeCount','tollCount','landcoverCount'].every(k => Number.isFinite(d[k]));
  }, null, { timeout: 60000, polling: 250 });
  await page.waitForFunction(() => {
    const d = window.__BD_MAP_DIAGNOSTICS;
    return d && Number.isFinite(d.buildingBuildMs) && Number.isFinite(d.roadColliderViolations);
  }, null, { timeout: 90000, polling: 250 });
  const buildDiagnostics = await page.evaluate(() => window.__BD_MAP_DIAGNOSTICS || null);
  if (buildDiagnostics.buildingBuildMs > 12000) {
    throw new Error('Dhaka roadside buildings exceeded 12s build budget: ' + buildDiagnostics.buildingBuildMs + 'ms');
  }
  if (buildDiagnostics.roadColliderViolations !== 0) {
    throw new Error('POI/tree collider centres overlap road clearance: ' + buildDiagnostics.roadColliderViolations);
  }
  const result = await page.locator('#mapArea').textContent();
  const diagnostics = await page.evaluate(() => window.__BD_MAP_DIAGNOSTICS || null);
  if (!diagnostics || diagnostics.terrainSamples < 2 || diagnostics.roadSegments < 1) {
    throw new Error('Terrain-draped road geometry diagnostics missing: ' + JSON.stringify(diagnostics));
  }
  console.log(JSON.stringify({
    viewport: '869x400 landscape mobile',
    orientationOverlay: await page.locator('#rotate').evaluate(el => getComputedStyle(el).display),
    directTileChecks: tileResults,
    mapStatus: result,
    terrainDraping: { sampledVertices: diagnostics.terrainSamples, roadSegments: diagnostics.roadSegments },
    bridges: { spans: diagnostics.bridgeCount, supports: diagnostics.bridgeSupportCount },
    roadsideDiagnostics: diagnostics,
    roadsideBuildMs: buildDiagnostics.buildingBuildMs,
    roadColliderViolations: buildDiagnostics.roadColliderViolations,
    movedPoiCount: buildDiagnostics.movedPoiCount,
    skippedSyntheticPoiCount: buildDiagnostics.skippedSyntheticPoiCount,
    movedTreeCount: buildDiagnostics.movedTreeCount,
    dhakaOsmTile: tileResults,
    pageErrors
  }));
} finally {
  await browser.close();
}
