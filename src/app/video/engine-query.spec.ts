import {buildVideoQuery, parseVideoMatches} from './engine-query';
import {DEFAULT_VIDEO_SETTINGS} from './video-settings.service';
import {EngineResult, timestamp} from './video.model';

describe('Vitrivr video adapter', () => {
  const settings = {...DEFAULT_VIDEO_SETTINGS, source: 'vitrivr' as const};
  const response: EngineResult = {retrievables: [
    {id: 'clip-2', type: 'segment', score: 0.9, properties: {start: '3500000000', end: '6000000000'}},
    {id: 'clip-1', type: 'segment', score: 0.8, properties: {start: '0', end: '3500000000'}},
    {id: 'video-1', type: 'source', score: 0, parts: ['clip-2', 'clip-1'], properties: {path: 'C:\\media\\my.video final.mp4'}}
  ]};

  it('preserves MP4 filenames with dots and spaces and converts nanoseconds once', () => {
    const matches = parseVideoMatches(response, settings);
    expect(matches.length).toBe(2);
    expect(matches[0].segment.start).toBe(3.5);
    expect(matches[0].video.mediaUrl).toBe('http://localhost:8080/media/V3C/my.video%20final.mp4');
    expect(matches[0].video.segments.map(segment => segment.start)).toEqual([0, 3.5]);
    expect(matches[0].segment.thumbnailUrl).toContain('/V3C/cl/ip/clip-2.jpg');
  });

  it('accepts current engine relationship and descriptor serialization', () => {
    const matches = parseVideoMatches({retrievables: [{id: 's1', type: 'segment', score: 0.7,
      descriptors: {'time.start': 2e9, 'time.end': 4e9}, relationship: {partOf: {
        id: 'v1', type: 'source', score: 0, descriptors: {'file.path': '/media/clip.one.mp4'}
      }}}]}, settings);
    expect(matches[0].segment.start).toBe(2);
    expect(matches[0].video.mediaUrl).toContain('/clip.one.mp4');
  });

  it('handles empty results and rejects incomplete playable metadata', () => {
    expect(parseVideoMatches({retrievables: []}, settings)).toEqual([]);
    expect(() => parseVideoMatches({retrievables: [{id: 'orphan', type: 'segment', score: 1}]}, settings)).toThrowError(/No playable segments/);
  });

  it('uses the selected time unit and formats long timestamps', () => {
    const result = parseVideoMatches(response, {...settings, timeUnit: 'milliseconds'});
    expect(result[0].segment.start).toBe(3500000);
    expect(timestamp(3661.7)).toBe('1:01:01');
    expect(timestamp(NaN)).toBe('00:00');
  });

  it('sends raw image base64 through the same CLIP pipeline as text', () => {
    const input = {type: 'IMAGE' as const, data: 'abc123=='};
    const query = buildVideoQuery(input, settings) as {inputs: unknown; operations: Record<string, unknown>};
    expect(query.inputs).toEqual({query: input});
    expect(query.operations['scene']).toEqual({type: 'RETRIEVER', field: 'clip', input: 'query'});
    const current = buildVideoQuery(input, {...settings, queryDialect: 'current'}) as typeof query;
    expect(current.operations['scene']).toEqual({field: 'clip', inputs: {image: 'query'}, parameters: {limit: '100'}});
  });
});
