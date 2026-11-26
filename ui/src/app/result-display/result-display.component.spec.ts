import {ResultDisplayComponent} from './result-display.component';
import {VideoMatch} from '../video/video.model';

describe('Result display identity', () => {
  it('distinguishes segment IDs in different videos', () => {
    const component = new ResultDisplayComponent();
    const first = {video: {id: 'one'}, segment: {id: 'segment'}} as VideoMatch;
    const second = {video: {id: 'two'}, segment: {id: 'segment'}} as VideoMatch;
    expect(component.trackBySegment(0, first)).not.toBe(component.trackBySegment(1, second));
  });
});
