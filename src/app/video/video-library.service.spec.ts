import {TestBed} from '@angular/core/testing';
import {HttpClientTestingModule, HttpTestingController} from '@angular/common/http/testing';
import {HttpClient} from '@angular/common/http';
import {VideoLibraryService} from './video-library.service';
import {DEFAULT_VIDEO_SETTINGS, VideoSettingsService} from './video-settings.service';
import {VideoItem} from './video.model';
import {SearchVideo} from './video-search';

describe('Video collection search', () => {
  let library: VideoLibraryService;
  let http: HttpTestingController;
  let settings: VideoSettingsService;
  const videos: VideoItem[] = [{id: 'flowers', title: 'Flowers', mediaUrl: 'assets/demo/flowers.mp4', segments: [
    {id: 's0', videoId: 'flowers', start: 0, end: 3, thumbnailUrl: 'flowers.jpg', description: 'Orange flowers blooming in a garden', descriptor: [20, 60, 80]},
    {id: 's1', videoId: 'flowers', start: 3, end: 5, thumbnailUrl: 'flowers2.jpg', description: 'Orange flowers blooming in a garden', descriptor: [200, 100, 20]}
  ]}];

  beforeEach(() => {
    TestBed.configureTestingModule({imports: [HttpClientTestingModule]});
    settings = TestBed.inject(VideoSettingsService);
    settings.save({...DEFAULT_VIDEO_SETTINGS});
    library = TestBed.inject(VideoLibraryService);
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => { http.verify(); localStorage.removeItem('tibava.video.settings'); sessionStorage.removeItem('tibava.selected-video'); });

  it('searches indexed captions and returns no fabricated matches for unrelated text', () => {
    library.searchText('a flower in a garden').subscribe(matches => expect(matches.length).toBe(2));
    http.expectOne('assets/demo/index.json').flush(videos);
    library.searchText('a spacecraft on Mars').subscribe(matches => expect(matches).toEqual([]));
  });

  it('ranks uploaded image content against the precomputed frame descriptors', () => {
    library.searchImage({name: 'frame.png', dataUrl: '', base64: '', descriptor: [200, 100, 20]})
      .subscribe(matches => expect(matches[0].segment.id).toBe('s1'));
    http.expectOne('assets/demo/index.json').flush(videos);
  });

  it('searches uploaded video frames by visual content', () => {
    const video = {name: 'unrelated-filename.mp4', frames: [
      {descriptor: [0, 0, 0]}, {descriptor: [200, 100, 20]}
    ]} as SearchVideo;
    library.searchVideo(video).subscribe(matches => expect(matches[0].segment.id).toBe('s1'));
    http.expectOne('assets/demo/index.json').flush(videos);
  });

  it('checks the collection once, queries video frames, and combines their matches', () => {
    settings.save({...DEFAULT_VIDEO_SETTINGS, source: 'vitrivr'});
    const video = {name: 'reference.mp4', frames: [{base64: 'frame-one'}, {base64: 'frame-two'}]} as SearchVideo;
    let ids: string[] = [];
    library.searchVideo(video).subscribe(matches => {
      ids = matches.map(match => match.segment.id);
      expect(matches[0].score).toBe(0.9);
      expect(matches[0].video.segments.length).toBe(2);
    });
    http.expectOne('http://localhost:7070/api/schema/list').flush(['V3C']);
    const queries = http.match('http://localhost:7070/api/V3C/query');
    expect(queries.length).toBe(2);
    expect(queries.map(query => query.request.body.inputs.query)).toEqual([
      {type: 'IMAGE', data: 'frame-one'}, {type: 'IMAGE', data: 'frame-two'}
    ]);
    const source = {id: 'v1', type: 'source', score: 0, properties: {path: 'video.mp4'}};
    queries[0].flush({retrievables: [
      {id: 's0', type: 'segment', score: 0.5, properties: {start: '0', end: '3000000000'}},
      {...source, parts: ['s0']}
    ]});
    queries[1].flush({retrievables: [
      {id: 's0', type: 'segment', score: 0.9, properties: {start: '0', end: '3000000000'}},
      {id: 's1', type: 'segment', score: 0.8, properties: {start: '3000000000', end: '6000000000'}},
      {...source, parts: ['s0', 's1']}
    ]});
    expect(ids).toEqual(['s0', 's1']);
    http.expectNone('http://localhost:7070/api/schema/list');
  });

  it('checks the full collection name before posting an IMAGE query', () => {
    settings.save({...DEFAULT_VIDEO_SETTINGS, source: 'vitrivr', collection: 'TiBaVA MP4'});
    library.searchImage({name: 'frame.png', dataUrl: 'data:image/png;base64,aGVsbG8=', base64: 'aGVsbG8=', descriptor: []}).subscribe();
    http.expectOne('http://localhost:7070/api/schema/list').flush(['TiBaVA MP4']);
    const request = http.expectOne('http://localhost:7070/api/TiBaVA%20MP4/query');
    expect(request.request.method).toBe('POST');
    expect(request.request.body.inputs.query).toEqual({type: 'IMAGE', data: 'aGVsbG8='});
    request.flush({retrievables: []});
  });

  it('reports a missing collection without running a query against another schema', () => {
    settings.save({...DEFAULT_VIDEO_SETTINGS, source: 'vitrivr', collection: 'missing'});
    let error = '';
    library.searchText('flowers').subscribe({error: result => error = result.message});
    http.expectOne('http://localhost:7070/api/schema/list').flush(['V3C']);
    expect(error).toContain('Collection "missing" was not found');
    http.expectNone('http://localhost:7070/api/missing/query');
  });

  it('retains selected video metadata through a page refresh in the same collection', () => {
    settings.save({...DEFAULT_VIDEO_SETTINGS, source: 'vitrivr'});
    library.remember(videos[0]);
    const restored = new VideoLibraryService(TestBed.inject(HttpClient), settings);
    restored.video('flowers').subscribe(video => expect(video.id).toBe('flowers'));
  });
});
