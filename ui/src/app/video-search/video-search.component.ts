import {Component, HostListener, OnDestroy, OnInit} from '@angular/core';
import {Subscription, finalize} from 'rxjs';
import {readSearchImage, SearchImage} from '../video/image-search';
import {VideoLibraryService, videoError} from '../video/video-library.service';
import {VideoSettingsService} from '../video/video-settings.service';
import {timestamp, VideoMatch, VideoSettings} from '../video/video.model';
import {readSearchVideo, SearchVideo} from '../video/video-search';

@Component({selector: 'app-video-search', templateUrl: './video-search.component.html', styleUrls: ['./video-search.component.scss']})
export class VideoSearchComponent implements OnInit, OnDestroy {
  description = this.library.lastDescription;
  mode = this.library.lastMode;
  image: SearchImage | null = this.library.lastImage;
  videoQuery: SearchVideo | null = this.library.lastVideo;
  results: VideoMatch[] = this.library.lastResults || [];
  searched = this.library.lastResults !== null;
  busy = false;
  imageReading = false;
  videoReading = false;
  readonly format = timestamp;
  error = '';
  settingsMessage = '';
  checking = false;
  draft: VideoSettings = {...this.settings.value};
  private request?: Subscription;
  private imageVersion = 0;
  private videoReader?: AbortController;

  constructor(public library: VideoLibraryService, public settings: VideoSettingsService) {}

  ngOnInit(): void {
    if (!this.searched) this.browse();
  }

  ngOnDestroy(): void { this.request?.unsubscribe(); this.imageVersion++; this.videoReader?.abort(); }

  changeMode(index: number): void { this.mode = index; this.library.lastMode = index; this.error = ''; }

  search(): void {
    if (this.busy || this.imageReading || this.videoReading) return;
    this.error = '';
    if (this.mode === 0 && !this.description.trim()) { this.error = 'Describe the scene you want to find.'; return; }
    if (this.mode === 1 && !this.image) { this.error = 'Upload a JPG or PNG, or paste a screenshot first.'; return; }
    if (this.mode === 2 && !this.videoQuery) { this.error = 'Choose an MP4 or WebM video first.'; return; }
    this.request?.unsubscribe();
    this.busy = true;
    this.results = [];
    this.searched = true;
    const search = this.mode === 0 ? this.library.searchText(this.description)
      : this.mode === 1 ? this.library.searchImage(this.image!) : this.library.searchVideo(this.videoQuery!);
    this.request = search.pipe(finalize(() => this.busy = false)).subscribe({
      next: results => { this.results = results; this.library.lastResults = results; },
      error: error => { this.error = videoError(error); this.library.lastResults = null; }
    });
  }

  browse(): void {
    this.error = ''; this.searched = false;
    this.library.lastResults = null; this.library.lastQueryLabel = '';
    this.request?.unsubscribe();
    this.request = this.library.browse().subscribe({next: results => this.results = results, error: error => this.error = videoError(error)});
  }

  async chooseImage(file: File | null): Promise<void> {
    if (!file || this.busy || this.videoReading) return;
    const version = ++this.imageVersion;
    this.imageReading = true; this.error = ''; this.image = null; this.library.lastImage = null;
    try {
      const image = await readSearchImage(file);
      if (version === this.imageVersion) { this.image = image; this.library.lastImage = image; this.changeMode(1); }
    } catch (error) { if (version === this.imageVersion) this.error = videoError(error); }
    finally { if (version === this.imageVersion) this.imageReading = false; }
  }

  fileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    void this.chooseImage(input.files?.item(0) || null);
    input.value = '';
  }

  clearImage(): void { this.imageVersion++; this.imageReading = false; this.image = null; this.library.lastImage = null; }

  async chooseVideo(file: File | null): Promise<void> {
    if (!file || this.busy || this.imageReading) return;
    this.clearVideo();
    const reader = new AbortController();
    this.videoReader = reader;
    this.videoReading = true;
    this.changeMode(2);
    try {
      const video = await readSearchVideo(file, reader.signal);
      if (reader.signal.aborted) { URL.revokeObjectURL(video.previewUrl); return; }
      this.videoQuery = video;
      this.library.setSearchVideo(video);
    } catch (error) {
      if (!reader.signal.aborted) this.error = videoError(error);
    } finally {
      if (this.videoReader === reader) this.videoReading = false;
    }
  }

  videoSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    void this.chooseVideo(input.files?.item(0) || null);
    input.value = '';
  }

  clearVideo(): void {
    this.videoReader?.abort();
    this.videoReading = false;
    this.videoQuery = null;
    this.library.setSearchVideo(null);
  }

  @HostListener('document:paste', ['$event'])
  paste(event: ClipboardEvent): void {
    const file = Array.from(event.clipboardData?.items || []).find(item => item.kind === 'file' && item.type.startsWith('image/'))?.getAsFile();
    if (file && !this.busy) { event.preventDefault(); void this.chooseImage(file); }
  }

  drop(event: DragEvent): void {
    event.preventDefault();
    const file = event.dataTransfer?.files.item(0) || null;
    if (file && (file.type.startsWith('video/') || /\.(mp4|webm)$/i.test(file.name))) void this.chooseVideo(file);
    else void this.chooseImage(file);
  }

  dropVideo(event: DragEvent): void { event.preventDefault(); void this.chooseVideo(event.dataTransfer?.files.item(0) || null); }

  saveSettings(): void {
    if (this.draft.source === 'vitrivr' && (!/^https?:\/\//.test(this.draft.apiBaseUrl) || !this.draft.collection.trim() ||
        !this.draft.clipField.trim() || !/^https?:\/\//.test(this.draft.mediaUrlTemplate) || !/^https?:\/\//.test(this.draft.thumbnailUrlTemplate))) {
      this.settingsMessage = 'Enter an HTTP(S) API URL, collection, CLIP field, and HTTP(S) media and thumbnail templates.'; return;
    }
    this.request?.unsubscribe(); this.settings.save(this.draft); this.draft = {...this.settings.value};
    this.settingsMessage = 'Collection settings saved.'; this.browse();
  }

  checkConnection(): void {
    this.checking = true; this.settingsMessage = '';
    this.library.checkConnection(this.draft).pipe(finalize(() => this.checking = false)).subscribe({
      next: names => this.settingsMessage = `Connected. Available collections: ${names.join(', ') || 'none'}.`,
      error: error => this.settingsMessage = videoError(error)
    });
  }
}
