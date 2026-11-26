import {Component, ElementRef, OnDestroy, OnInit, ViewChild} from '@angular/core';
import {ActivatedRoute, Router} from '@angular/router';
import {combineLatest, Subscription, switchMap, of} from 'rxjs';
import {VideoLibraryService, videoError} from '../video/video-library.service';
import {VideoItem, VideoSegment, timestamp} from '../video/video.model';

@Component({selector: 'app-video-analysis', templateUrl: './video-analysis.component.html', styleUrls: ['./video-analysis.component.scss']})
export class VideoAnalysisComponent implements OnInit, OnDestroy {
  @ViewChild('player') player?: ElementRef<HTMLVideoElement>;
  video: VideoItem | null = null;
  currentTime = 0;
  duration = 0;
  loading = false;
  error = '';
  playbackError = '';
  readonly format = timestamp;
  private requestedTime = 0;
  private subscription?: Subscription;

  constructor(public library: VideoLibraryService, private route: ActivatedRoute, private router: Router) {}

  ngOnInit(): void {
    this.subscription = combineLatest([this.route.paramMap, this.route.queryParamMap]).pipe(switchMap(([params, query]) => {
      const id = params.get('videoId');
      const time = Number(query.get('time') || 0);
      this.requestedTime = Number.isFinite(time) ? Math.max(0, time) : 0;
      this.error = ''; this.loading = !!id;
      return id ? this.library.video(id) : of(null);
    })).subscribe({
      next: video => {
        const sameVideo = video?.id === this.video?.id;
        this.video = video; this.loading = false;
        if (!sameVideo) { this.playbackError = ''; this.duration = video?.duration || 0; }
        const segmentId = this.route.snapshot.queryParamMap.get('segment');
        const segment = video?.segments.find(segment => segment.id === segmentId);
        this.requestedTime = segment?.start ?? this.requestedTime;
        this.currentTime = this.requestedTime;
        const player = this.player?.nativeElement;
        if (sameVideo && player && player.readyState >= 1) this.seek(this.requestedTime);
      },
      error: error => { this.error = videoError(error); this.loading = false; }
    });
  }

  ngOnDestroy(): void { this.subscription?.unsubscribe(); this.player?.nativeElement.pause(); }

  metadataLoaded(): void {
    const player = this.player?.nativeElement;
    if (!player) return;
    this.duration = Number.isFinite(player.duration) ? player.duration : this.video?.duration || 0;
    this.seek(this.requestedTime);
  }

  seek(seconds: number): void {
    if (!Number.isFinite(seconds)) return;
    const target = Math.max(0, Math.min(seconds, this.duration ? this.duration - 0.01 : seconds));
    this.currentTime = target; this.requestedTime = target;
    if (this.player && this.player.nativeElement.readyState >= 1) this.player.nativeElement.currentTime = target;
  }

  selectSegment(segment: VideoSegment): void {
    this.seek(segment.start);
    void this.router.navigate([], {relativeTo: this.route, queryParams: {segment: segment.id, time: segment.start}, replaceUrl: true});
  }

  timeUpdated(): void { this.currentTime = this.player?.nativeElement.currentTime || 0; }

  isActive(segment: VideoSegment): boolean { return this.currentTime >= segment.start && this.currentTime < segment.end; }

  thumbnailFailed(event: Event): void {
    const image = event.target as HTMLImageElement;
    image.onerror = null; image.src = 'assets/images/video-placeholder.svg';
  }
}
