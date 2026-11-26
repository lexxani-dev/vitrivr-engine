export interface VideoSegment {
  id: string;
  videoId: string;
  start: number;
  end: number;
  thumbnailUrl: string;
  description?: string;
  descriptor?: number[];
}

export interface VideoItem {
  id: string;
  title: string;
  mediaUrl: string;
  duration?: number;
  segments: VideoSegment[];
}

export interface VideoMatch {
  segment: VideoSegment;
  video: VideoItem;
  score: number;
}

export interface VideoSettings {
  source: 'demo' | 'vitrivr';
  apiBaseUrl: string;
  collection: string;
  queryDialect: 'legacy' | 'current';
  clipField: string;
  timeUnit: 'nanoseconds' | 'milliseconds' | 'seconds';
  mediaUrlTemplate: string;
  thumbnailUrlTemplate: string;
}

export type SearchInput = {type: 'TEXT' | 'IMAGE'; data: string};

export interface EngineRetrievable {
  id: string;
  type: string;
  score: number;
  parts?: string[];
  properties?: Record<string, unknown>;
  descriptors?: Record<string, unknown>;
  relationship?: Record<string, EngineRetrievable>;
}

export interface EngineResult {
  retrievables?: EngineRetrievable[];
}

export function timestamp(seconds: number): string {
  const value = Math.floor(Number.isFinite(seconds) ? Math.max(0, seconds) : 0);
  const hours = Math.floor(value / 3600);
  const minutes = Math.floor(value / 60) % 60;
  const rest = value % 60;
  return (hours ? `${hours}:` : '') + `${minutes.toString().padStart(2, '0')}:${rest.toString().padStart(2, '0')}`;
}
