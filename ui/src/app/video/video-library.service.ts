import {Injectable} from '@angular/core';
import {HttpClient, HttpErrorResponse} from '@angular/common/http';
import {forkJoin, map, Observable, of, shareReplay, switchMap, throwError, timeout} from 'rxjs';
import {buildVideoQuery, parseVideoMatches} from './engine-query';
import {EngineResult, SearchInput, VideoItem, VideoMatch, VideoSettings} from './video.model';
import {VideoSettingsService} from './video-settings.service';
import {imageSimilarity, SearchImage} from './image-search';
import {mergeFrameMatches, SearchVideo} from './video-search';

@Injectable({providedIn: 'root'})
export class VideoLibraryService {
  private readonly catalog = this.http.get<VideoItem[]>('assets/demo/index.json').pipe(shareReplay(1));
  private readonly videos = new Map<string, VideoItem>();
  lastResults: VideoMatch[] | null = null;
  lastDescription = '';
  lastMode = 0;
  lastImage: SearchImage | null = null;
  lastVideo: SearchVideo | null = null;
  lastQueryLabel = '';

  constructor(private http: HttpClient, public settings: VideoSettingsService) {
    this.settings.changes.subscribe(() => {
      this.videos.clear(); this.lastResults = null; this.lastQueryLabel = '';
    });
  }

  browse(): Observable<VideoMatch[]> {
    if (this.settings.value.source !== 'demo') return of([]);
    return this.catalog.pipe(map(videos => this.flatten(videos)));
  }

  searchText(description: string): Observable<VideoMatch[]> {
    const text = description.trim();
    this.lastDescription = description;
    this.lastQueryLabel = text;
    if (this.settings.value.source === 'vitrivr') return this.query({type: 'TEXT', data: text});
    const stop = new Set(['a', 'an', 'the', 'in', 'on', 'at', 'of', 'to', 'and', 'with', 'is', 'are', 'by', 'beside', 'some', 'show', 'me']);
    const words = (value: string) => (value.toLowerCase().match(/[a-z0-9]+/g) || []).map(word => word.replace(/s$/, ''));
    const terms = [...new Set(words(text).filter(word => !stop.has(word)))];
    return this.browse().pipe(map(matches => matches.map(match => {
      const indexed = new Set(words(match.segment.description || match.video.title));
      return {...match, score: terms.filter(term => indexed.has(term)).length / Math.max(1, terms.length)};
    }).filter(match => match.score > 0).sort((a, b) => b.score - a.score)));
  }

  searchImage(image: SearchImage): Observable<VideoMatch[]> {
    this.lastQueryLabel = image.name;
    if (this.settings.value.source === 'vitrivr') return this.query({type: 'IMAGE', data: image.base64});
    return this.browse().pipe(map(matches => matches.map(match => ({...match,
      score: imageSimilarity(image.descriptor, match.segment.descriptor || [])
    })).sort((a, b) => b.score - a.score)));
  }

  setSearchVideo(video: SearchVideo | null): void {
    if (this.lastVideo && this.lastVideo.previewUrl !== video?.previewUrl) URL.revokeObjectURL(this.lastVideo.previewUrl);
    this.lastVideo = video;
  }

  searchVideo(video: SearchVideo): Observable<VideoMatch[]> {
    this.lastQueryLabel = video.name;
    if (!video.frames.length) return throwError(() => new Error('No video frames are available. Choose the video again.'));
    if (this.settings.value.source === 'demo') {
      return this.browse().pipe(map(matches => matches.map(match => ({...match,
        score: Math.max(...video.frames.map(frame => imageSimilarity(frame.descriptor, match.segment.descriptor || [])))
      })).sort((a, b) => b.score - a.score)));
    }
    const settings = {...this.settings.value};
    return this.checkCollection(settings).pipe(
      switchMap(() => forkJoin(video.frames.map(frame => this.executeQuery({type: 'IMAGE', data: frame.base64}, settings)))),
      map(groups => {
        const matches = mergeFrameMatches(groups);
        matches.forEach(match => this.videos.set(match.video.id, match.video));
        return matches;
      })
    );
  }

  checkConnection(settings = this.settings.value): Observable<string[]> {
    if (settings.source === 'demo') return of(['Demo collection']);
    return this.http.get<unknown>(`${settings.apiBaseUrl.replace(/\/+$/, '')}/api/schema/list`).pipe(
      timeout(8000), map(response => {
        
        let schemas: unknown = response;
        if (typeof response === 'object' && response !== null && 'schemas' in response) {
          schemas = response.schemas;
        }
      
        if (!Array.isArray(schemas) || !schemas.every(name => typeof name === 'string')) {
          throw new Error('The collection endpoint did not return a list of schema names. Check the API URL.');
        }
        return schemas as string[];
      }));
  }

  remember(video: VideoItem): void {
    this.videos.set(video.id, video);
    try { sessionStorage.setItem('tibava.selected-video', JSON.stringify({key: this.collectionKey(), video})); } catch { /* Cache is optional. */ }
  }

  video(id: string): Observable<VideoItem> {
    if (this.settings.value.source === 'demo') return this.catalog.pipe(map(videos => {
      const video = videos.find(item => item.id === id);
      if (!video) throw new Error('This video is not in the demo collection. Return to Video Search.');
      return video;
    }));
    return of(null).pipe(map(() => {
      let video = this.videos.get(id);
      if (!video) {
        try {
          const stored = JSON.parse(sessionStorage.getItem('tibava.selected-video') || 'null');
          if (stored?.key === this.collectionKey() && stored.video?.id === id) video = stored.video as VideoItem;
        } catch { /* Return an actionable message below. */ }
      }
      if (!video) throw new Error('Search this collection and open a result to load its video and segments.');
      return video;
    }));
  }

  private collectionKey(): string { return JSON.stringify(this.settings.value); }

  private flatten(videos: VideoItem[]): VideoMatch[] {
    return videos.flatMap(video => video.segments.map(segment => ({video, segment, score: 0})));
  }

  private query(input: SearchInput): Observable<VideoMatch[]> {
    const settings: VideoSettings = {...this.settings.value};
    return this.checkCollection(settings).pipe(switchMap(() => this.executeQuery(input, settings)));
  }

  private checkCollection(settings: VideoSettings): Observable<void> {
    return this.checkConnection(settings).pipe(map(collections => {
      if (!collections.includes(settings.collection)) {
        throw new Error(`Collection "${settings.collection}" was not found. Available collections: ${collections.join(', ') || 'none'}.`);
      }
    }));
  }

  private executeQuery(input: SearchInput, settings: VideoSettings): Observable<VideoMatch[]> {
    return this.http.post<EngineResult>(`${settings.apiBaseUrl}/api/${encodeURIComponent(settings.collection)}/query`,
      buildVideoQuery(input, settings)).pipe(timeout(30000), map(response => {
      const matches = parseVideoMatches(response, settings);
      matches.forEach(match => this.videos.set(match.video.id, match.video));
      return matches;
    }));
  }
}

export function videoError(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) return 'Cannot reach the video service. Check its URL, that it is running, and its CORS settings.';
    return `The video service returned HTTP ${error.status}. Check the collection and API version in Collection settings.`;
  }
  if (error instanceof Error && error.name === 'TimeoutError') return 'The video service timed out. Check the connection and try again.';
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.';
}
