import {Component, Input} from '@angular/core';
import {VideoMatch} from '../video/video.model';

@Component({selector: 'app-result-display', templateUrl: './result-display.component.html', styleUrls: ['./result-display.component.scss']})
export class ResultDisplayComponent {
  @Input() matches: VideoMatch[] = [];
  trackBySegment(_: number, match: VideoMatch): string { return match.video.id + ':' + match.segment.id; }
}
