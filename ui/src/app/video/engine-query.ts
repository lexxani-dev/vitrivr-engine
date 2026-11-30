import {EngineResult, EngineRetrievable, SearchInput, VideoItem, VideoMatch, VideoSettings} from './video.model';

/** The original generated client uses type/input/properties; current engine uses factory/inputs/parameters. */
export function buildVideoQuery(input: SearchInput, settings: VideoSettings): object {
  if (settings.queryDialect === 'current') {
    return {
      inputs: {query: input},
      operations: {
        scene: {field: settings.clipField, inputs: {[input.type === 'IMAGE' ? 'image' : 'text']: 'query'}, parameters: {limit: '100'}},
        relations: {factory: 'RelationExpander', inputs: {in: 'scene'}, parameters: {outgoing: 'partOf'}},
        time: {factory: 'FieldLookup', inputs: {in: 'relations'}, parameters: {field: 'time', keys: 'start, end'}},
        files: {factory: 'ObjectFieldLookup', inputs: {in: 'time'}, parameters: {field: 'file', predicates: 'partOf', keys: 'path'}}
      }, output: 'files'
    };
  }
  return {
    inputs: {query: input},
    operations: {
      scene: {type: 'RETRIEVER', field: settings.clipField, input: 'query'},
      relations: {type: 'TRANSFORMER', transformerName: 'RelationExpander', input: 'scene', properties: {outgoing: 'partOf'}},
      time: {type: 'TRANSFORMER', transformerName: 'FieldLookup', input: 'relations', properties: {field: 'time', keys: 'start, end'}},
      files: {type: 'TRANSFORMER', transformerName: 'FieldLookup', input: 'time', properties: {field: 'file', keys: 'path'}}
    }, context: {global: {limit: '100'}, local: {}}, output: 'files'
  };
}

function value(item: EngineRetrievable, key: string): string {
  const field = key === 'path' ? 'file' : 'time';
  const property = item.properties?.[key] ?? item.descriptors?.[`${field}.${key}`];
  if (typeof property === 'object' && property !== null && 'value' in property) {
    return String((property as {value: unknown}).value);
  }
  return property === null || property === undefined ? '' : String(property);
}

export function mediaUrl(template: string, settings: VideoSettings, sourceId: string, path: string, segmentId = ''): string {
  const normalized = path.replace(/\\/g, '/');
  const filename = normalized.split('/').pop() || sourceId + '.mp4';
  const tokens: Record<string, string> = {collection: settings.collection, videoId: sourceId,
    filename, path: normalized.replace(/^\/+/, ''), segmentId,
    prefix1: segmentId.slice(0, 2), prefix2: segmentId.slice(2, 4)};
  return template.replace(/\{(\w+)\}/g, (_, key: string) =>
    key === 'path' ? (tokens[key] || '').split('/').map(encodeURIComponent).join('/') : encodeURIComponent(tokens[key] || ''));
}

export function parseVideoMatches(result: EngineResult, settings: VideoSettings): VideoMatch[] {
  if (!Array.isArray(result.retrievables)) throw new Error('The engine returned no retrievables array. Check the API version.');
  const byId = new Map(result.retrievables.map(item => [item.id, {...item, parts: [...(item.parts || [])]}]));
  // New engine responses carry the source under segment.relationship.partOf instead of source.parts.
  for (const segment of result.retrievables) {
    const parent = segment.relationship?.['partOf'];
    if (!parent || parent.id === segment.id) continue;
    const existing = byId.get(parent.id);
    const source = {...parent, ...existing, properties: {...parent.properties, ...existing?.properties},
      descriptors: {...parent.descriptors, ...existing?.descriptors}, parts: [...(existing?.parts || parent.parts || [])]};
    if (!source.parts.includes(segment.id)) source.parts.push(segment.id);
    byId.set(source.id, source);
  }
  const content = Array.from(byId.values());
  const divisor = settings.timeUnit === 'nanoseconds' ? 1e9 : settings.timeUnit === 'milliseconds' ? 1e3 : 1;
  const matches: VideoMatch[] = [];
  for (const source of content.filter(item => item.type === 'source' || item.type === 'SOURCE:VIDEO')) {
    const path = value(source, 'path');
    if (!path) continue;
    const name = path.replace(/\\/g, '/').split('/').pop() || source.id;
    const video: VideoItem = {id: source.id, title: value(source, 'title') || name,
      mediaUrl: mediaUrl(settings.mediaUrlTemplate, settings, source.id, path), segments: []};
    const visited = new Set<string>();
    const addParts = (ids: string[]) => {
      for (const id of ids) {
        if (visited.has(id)) continue;
        visited.add(id);
        const item = byId.get(id);
        if (!item) continue;
        if (item.type.toLowerCase() === 'segment' || item.type === '') {
          const startValue = value(item, 'start');
          const endValue = value(item, 'end');
          const start = Number(startValue) / divisor;
          const end = Number(endValue) / divisor;
          if (!startValue || !endValue || !Number.isFinite(start) || !Number.isFinite(end) || start < 0 || end < start) continue;
          const segment = {id, videoId: source.id, start, end,
            thumbnailUrl: mediaUrl(settings.thumbnailUrlTemplate, settings, source.id, path, id)};
          video.segments.push(segment);
          matches.push({segment, video, score: Number.isFinite(item.score) ? item.score : 0});
        } else { addParts(item.parts || []); }
      }
    };
    addParts(source.parts || []);
    video.segments.sort((a, b) => a.start - b.start);
  }
  if (content.length && !matches.length) {
    throw new Error('No playable segments were returned. Check source partOf relations, file.path and time.start/end fields.');
  }
  return matches.sort((a, b) => b.score - a.score);
}
