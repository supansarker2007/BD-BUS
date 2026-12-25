#!/usr/bin/env node
/**
 * Convert a licensed Bangladesh road GeoJSON extract into compact, streamed
 * BD BUS chunks. No network access and no third-party packages are required.
 *
 * Usage:
 *   node tools/compile-road-geojson.mjs input.geojson output-dir N1
 *
 * The input must be WGS84 GeoJSON (longitude, latitude). The compiler only
 * selects features whose attributes explicitly contain the requested road ref.
 * It never connects separate features or invents missing road geometry.
 */
import fs from 'node:fs/promises';
import path from 'node:path';
import zlib from 'node:zlib';
import { promisify } from 'node:util';
import { createHash } from 'node:crypto';

const gzip = promisify(zlib.gzip);
const [inputPath, outputDir, requestedRef = 'N1'] = process.argv.slice(2);
if (!inputPath || !outputDir) {
  console.error('Usage: node tools/compile-road-geojson.mjs input.geojson output-dir [road-ref]');
  process.exit(2);
}

const CHUNK_LENGTH_M = 3000;
const QUANTIZATION_M = 1;
const refPattern = new RegExp('(^|[^A-Z0-9])' + requestedRef.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '([^A-Z0-9]|$)', 'i');
const source = JSON.parse(await fs.readFile(inputPath, 'utf8'));
if (source.type !== 'FeatureCollection' || !Array.isArray(source.features)) {
  throw new Error('Input must be a GeoJSON FeatureCollection.');
}
if (source.crs && !JSON.stringify(source.crs).includes('4326')) {
  throw new Error('Only WGS84/EPSG:4326 GeoJSON is accepted.');
}

function hasRequestedRef(properties = {}) {
  return Object.values(properties).some(value => typeof value === 'string' && refPattern.test(value));
}
function haversine(a, b) {
  const rad = Math.PI / 180, R = 6371008.8;
  const p1 = a[1] * rad, p2 = b[1] * rad;
  const dp = (b[1] - a[1]) * rad, dl = (b[0] - a[0]) * rad;
  const h = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}
function interpolate(a, b, t) {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
}
function splitLine(coords, maxLength) {
  if (!Array.isArray(coords) || coords.length < 2) return [];
  const chunks = [];
  let current = [coords[0]], currentLength = 0;
  for (let i = 1; i < coords.length; i++) {
    let start = coords[i - 1], end = coords[i], remaining = haversine(start, end);
    if (!Number.isFinite(remaining) || remaining <= 0) continue;
    while (remaining > 0) {
      const room = maxLength - currentLength;
      const take = Math.min(room, remaining);
      const next = interpolate(start, end, take / remaining);
      current.push(next);
      currentLength += take;
      remaining -= take;
      start = next;
      if (currentLength >= maxLength - 0.001 && current.length >= 2) {
        chunks.push(current);
        current = [start];
        currentLength = 0;
      }
    }
  }
  if (current.length >= 2) chunks.push(current);
  return chunks;
}
function toLocalMeters(coords) {
  const origin = coords[0], latRad = origin[1] * Math.PI / 180;
  const xy = coords.map(([lon, lat]) => [
    Math.round(((lon - origin[0]) * 111320 * Math.cos(latRad)) / QUANTIZATION_M) * QUANTIZATION_M,
    Math.round(((lat - origin[1]) * 110574) / QUANTIZATION_M) * QUANTIZATION_M
  ]);
  return { originLonLat: origin, xyMeters: xy };
}
function safeProperties(properties = {}) {
  const allowed = ['bridge','layer','tunnel','covered','bridge:name','highway','surface','lanes','width','oneway','ref','name','maxspeed','junction','access'];
  const result = {};
  for (const key of allowed) if (properties[key] !== undefined && properties[key] !== null) result[key] = properties[key];
  return result;
}

const compiled = [];
let matchedFeatures = 0;
for (let featureIndex = 0; featureIndex < source.features.length; featureIndex++) {
  const feature = source.features[featureIndex];
  if (!hasRequestedRef(feature.properties)) continue;
  const props = feature.properties || {};
  const highway = props.highway;
  if (['footway','pedestrian','steps'].includes(highway)) {
    const bridge = props.bridge != null && !['','no','0','false'].includes(String(props.bridge).toLowerCase());
    const layer = Number(props.layer || 0);
    if (!bridge && !(Number.isFinite(layer) && layer >= 1)) continue;
  }
  const geometry = feature.geometry;
  if (!geometry) continue;
  const lines = geometry.type === 'LineString' ? [geometry.coordinates]
    : geometry.type === 'MultiLineString' ? geometry.coordinates : [];
  if (!lines.length) continue;
  matchedFeatures++;
  for (let partIndex = 0; partIndex < lines.length; partIndex++) {
    const chunks = splitLine(lines[partIndex], CHUNK_LENGTH_M);
    for (let chunkIndex = 0; chunkIndex < chunks.length; chunkIndex++) {
      const local = toLocalMeters(chunks[chunkIndex]);
      compiled.push({
        id: `${requestedRef}-f${featureIndex}-p${partIndex}-c${chunkIndex}`,
        routeRef: requestedRef,
        sourceFeatureId: feature.id ?? featureIndex,
        chunkLengthTargetM: CHUNK_LENGTH_M,
        quantizationM: QUANTIZATION_M,
        ...local,
        attributes: safeProperties(feature.properties)
      });
    }
  }
}
if (!compiled.length) {
  throw new Error(`No LineString/MultiLineString features explicitly matched ${requestedRef}. Check source attributes; no fallback geometry was generated.`);
}
await fs.mkdir(outputDir, { recursive: true });
const manifest = {
  schemaVersion: 1,
  routeRef: requestedRef,
  sourceFormat: 'GeoJSON FeatureCollection',
  sourceCrs: 'EPSG:4326',
  geometryStatus: 'imported-from-user-supplied-source-awaiting-validation',
  compiler: 'BD BUS GeoJSON chunk compiler',
  chunkLengthTargetM: CHUNK_LENGTH_M,
  coordinateEncoding: {
    origin: 'first coordinate of each chunk as [longitude, latitude]',
    offsets: 'local equirectangular [xEastMeters, yNorthMeters] integer pairs',
    quantizationM: QUANTIZATION_M,
    warning: 'Quantization is a storage choice, not a claim about source accuracy.'
  },
  topologyPolicy: 'Source features remain independent. This compiler does not infer connections between separate road features.',
  matchedSourceFeatures: matchedFeatures,
  chunkCount: compiled.length,
  chunks: []
};
for (const chunk of compiled) {
  const fileName = `${chunk.id}.json.gz`;
  const bytes = await gzip(Buffer.from(JSON.stringify(chunk)), { level: 9 });
  await fs.writeFile(path.join(outputDir, fileName), bytes);
  manifest.chunks.push({
    id: chunk.id,
    file: fileName,
    compressedBytes: bytes.length,
    sha256: createHash('sha256').update(bytes).digest('hex'),
    sourceFeatureId: chunk.sourceFeatureId,
    coordinateCount: chunk.xyMeters.length,
    attributes: chunk.attributes
  });
}
await fs.writeFile(path.join(outputDir, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n');
console.log(JSON.stringify({ routeRef: requestedRef, matchedFeatures, chunks: compiled.length, outputDir }, null, 2));
