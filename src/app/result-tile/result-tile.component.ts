import {Component, Input} from '@angular/core';
import {VideoMatch, timestamp} from '../video/video.model';
import {VideoLibraryService} from '../video/video-library.service';

@Component({selector: 'app-result-tile', templateUrl: './result-tile.component.html', styleUrls: ['./result-tile.component.scss']})
export class ResultTileComponent {
  @Input() match!: VideoMatch;
  readonly format = timestamp;
  constructor(public library: VideoLibraryService) {}
  thumbnailFailed(event: Event): void {
    const image = event.target as HTMLImageElement;
    image.onerror = null;
    image.src = 'assets/images/video-placeholder.svg';
  }
}
