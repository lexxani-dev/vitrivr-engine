import {TestBed} from '@angular/core/testing';
import {HttpClientTestingModule} from '@angular/common/http/testing';
import {RouterTestingModule} from '@angular/router/testing';
import {Router} from '@angular/router';
import {MatCardModule} from '@angular/material/card';
import {MatIconModule} from '@angular/material/icon';
import {ResultTileComponent} from './result-tile.component';
import {VideoLibraryService} from '../video/video-library.service';

describe('Video result card', () => {
  it('links the title and timestamp to video playback', async () => {
    await TestBed.configureTestingModule({
      imports: [HttpClientTestingModule, RouterTestingModule, MatCardModule, MatIconModule],
      declarations: [ResultTileComponent]
    }).compileComponents();
    const fixture = TestBed.createComponent(ResultTileComponent);
    fixture.componentInstance.match = {score: 1,
      video: {id: 'bear', title: 'Wildlife', mediaUrl: 'bear.mp4', segments: []},
      segment: {id: 'scene-2', videoId: 'bear', start: 3, end: 6, thumbnailUrl: 'bear.jpg'}};
    fixture.detectChanges();
    const link = fixture.nativeElement.querySelector('a') as HTMLAnchorElement;
    expect(link.getAttribute('href')).toBe('/video/bear?segment=scene-2&time=3');
    expect(link.textContent).toContain('Wildlife');
    expect(link.textContent).toContain('00:03');
    const remember = spyOn(TestBed.inject(VideoLibraryService), 'remember');
    spyOn(TestBed.inject(Router), 'navigateByUrl').and.resolveTo(true);
    link.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}));
    expect(remember).toHaveBeenCalledWith(fixture.componentInstance.match.video);
  });
});
