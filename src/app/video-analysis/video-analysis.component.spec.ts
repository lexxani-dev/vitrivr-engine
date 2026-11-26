import {ElementRef} from '@angular/core';
import {convertToParamMap, ActivatedRoute, Router} from '@angular/router';
import {BehaviorSubject, of} from 'rxjs';
import {VideoAnalysisComponent} from './video-analysis.component';
import {VideoLibraryService} from '../video/video-library.service';
import {VideoItem} from '../video/video.model';

describe('Analysis player seeking', () => {
  const video: VideoItem = {id: 'v1', title: 'Test', mediaUrl: 'video.mp4', duration: 12, segments: [
    {id: 's1', videoId: 'v1', start: 3, end: 6, thumbnailUrl: 'one.jpg'},
    {id: 's2', videoId: 'v1', start: 6, end: 9, thumbnailUrl: 'two.jpg'}
  ]};
  let component: VideoAnalysisComponent;
  let player: HTMLVideoElement;
  let router: jasmine.SpyObj<Router>;

  beforeEach(() => {
    const query = convertToParamMap({segment: 's1', time: '3'});
    const route = {paramMap: new BehaviorSubject(convertToParamMap({videoId: 'v1'})),
      queryParamMap: new BehaviorSubject(query), snapshot: {queryParamMap: query}} as unknown as ActivatedRoute;
    router = jasmine.createSpyObj<Router>('Router', ['navigate']);
    router.navigate.and.resolveTo(true);
    component = new VideoAnalysisComponent({video: () => of(video)} as unknown as VideoLibraryService, route, router);
    player = document.createElement('video');
    Object.defineProperties(player, {readyState: {value: 1}, duration: {value: 12}});
    component.player = new ElementRef(player);
    component.ngOnInit();
  });
  afterEach(() => component.ngOnDestroy());

  it('waits for metadata and seeks to the result segment', () => {
    component.metadataLoaded();
    expect(player.currentTime).toBe(3);
    expect(component.isActive(video.segments[0])).toBeTrue();
  });

  it('seeks timeline clicks, updates the URL and clamps out-of-range times', () => {
    component.metadataLoaded();
    component.selectSegment(video.segments[1]);
    expect(player.currentTime).toBe(6);
    expect(router.navigate).toHaveBeenCalled();
    component.seek(999);
    expect(player.currentTime).toBeLessThan(12);
    component.seek(-20);
    expect(player.currentTime).toBe(0);
  });
});
