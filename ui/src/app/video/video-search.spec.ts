import {mergeFrameMatches, readSearchVideo} from './video-search';
import {VideoMatch} from './video.model';

describe('Video search input', () => {
  it('rejects unsupported, empty, and oversized videos before decoding', async () => {
    await expectAsync(readSearchVideo(new File(['text'], 'notes.txt', {type: 'text/plain'}))).toBeRejectedWithError(/MP4 or WebM/);
    await expectAsync(readSearchVideo(new File([], 'empty.mp4', {type: 'video/mp4'}))).toBeRejectedWithError(/empty/);
    await expectAsync(readSearchVideo({type: 'video/mp4', size: 100 * 1024 * 1024 + 1} as File)).toBeRejectedWithError(/100 MB/);
  });

  it('releases the preview URL when a video cannot be decoded', async () => {
    const revoke = spyOn(URL, 'revokeObjectURL').and.callThrough();
    await expectAsync(readSearchVideo(new File(['invalid video bytes'], 'broken.mp4', {type: 'video/mp4'})))
      .toBeRejectedWithError(/Cannot read this video/);
    expect(revoke).toHaveBeenCalledTimes(1);
  });

  it('cancels reading and releases the object URL when another file is selected', async () => {
    const controller = new AbortController();
    const revoke = spyOn(URL, 'revokeObjectURL').and.callThrough();
    const reading = readSearchVideo(new File(['bytes'], 'cancelled.mp4', {type: 'video/mp4'}), controller.signal);
    controller.abort();
    await expectAsync(reading).toBeRejectedWith(jasmine.objectContaining({name: 'AbortError'}));
    expect(revoke).toHaveBeenCalledTimes(1);
  });
});

describe('Combining video frame results', () => {
  const makeMatch = (id: string, start: number, score: number, videoId = 'v1'): VideoMatch => {
    const segment = {id, videoId, start, end: start + 3, thumbnailUrl: `${id}.jpg`};
    return {segment, score, video: {id: videoId, title: 'Video', mediaUrl: 'video.mp4', segments: [segment]}};
  };

  it('deduplicates segments by their best frame score and combines the returned timeline', () => {
    const first = makeMatch('s1', 0, 0.5);
    const second = makeMatch('s2', 3, 0.9);
    const matches = mergeFrameMatches([[first], [second, makeMatch('s1', 0, 0.8)], []]);
    expect(matches.map(match => [match.segment.id, match.score])).toEqual([['s2', 0.9], ['s1', 0.8]]);
    expect(matches[0].video).toBe(matches[1].video);
    expect(matches[0].video.segments.map(segment => segment.id)).toEqual(['s1', 's2']);
    expect(first.video.segments.length).toBe(1);
  });

  it('keeps segments with the same ID in different videos distinct', () => {
    expect(mergeFrameMatches([[makeMatch('s1', 0, 0.8)], [makeMatch('s1', 0, 0.9, 'v2')]]).length).toBe(2);
  });
});
