import {Injectable} from '@angular/core';
import {BehaviorSubject} from 'rxjs';
import {Settings} from '../settings.model';
import {VideoSettings} from './video.model';

export const DEFAULT_VIDEO_SETTINGS: VideoSettings = {
  source: 'demo',
  apiBaseUrl: Settings.engineBasePath,
  collection: Settings.schema,
  queryDialect: 'legacy',
  clipField: 'clip',
  timeUnit: 'nanoseconds',
  mediaUrlTemplate: `${Settings.objectBasePath}/{collection}/{filename}`,
  thumbnailUrlTemplate: `${Settings.thumbnailBasePath}/{collection}/{prefix1}/{prefix2}/{segmentId}.jpg`
};

@Injectable({providedIn: 'root'})
export class VideoSettingsService {
  private readonly key = 'tibava.video.settings';
  readonly changes = new BehaviorSubject<VideoSettings>(this.load());

  get value(): VideoSettings { return this.changes.value; }

  save(settings: VideoSettings): void {
    const value = {...settings, collection: settings.collection.trim(),
      apiBaseUrl: settings.apiBaseUrl.trim().replace(/\/+$/, ''), clipField: settings.clipField.trim(),
      mediaUrlTemplate: settings.mediaUrlTemplate.trim(), thumbnailUrlTemplate: settings.thumbnailUrlTemplate.trim()};
    try { localStorage.setItem(this.key, JSON.stringify(value)); } catch { /* Session settings still work. */ }
    this.changes.next(value);
  }

  private load(): VideoSettings {
    try {
      const stored = JSON.parse(localStorage.getItem(this.key) || 'null') as Partial<VideoSettings> | null;
      return {...DEFAULT_VIDEO_SETTINGS, ...stored};
    } catch { return {...DEFAULT_VIDEO_SETTINGS}; }
  }
}
